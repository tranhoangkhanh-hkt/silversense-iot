"""Train the routine baseline and measure it (K9, T09).

  1. train : Baseline.fit() on the 30 normal "learning period" days -> gateway/model/baseline.json
  2. test  : judge each of the 30 test days at end of day -> anomaly / normal
  3. score : confusion matrix, precision, recall, F1, and how the threshold changes them
  4. report: ai/results/metrics.md + two PNG charts for the report

Run:  python ai/synth.py && python ai/train_eval.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "gateway"))
from anomaly import THRESHOLD, Baseline  # noqa: E402

DATA = Path(__file__).with_name("data") / "synthetic_days.json"
RESULTS = Path(__file__).with_name("results")


def evaluate(model: Baseline, days: list[dict], threshold: float) -> dict:
    """Day-level binary evaluation: positive = abnormal day."""
    tp = fp = fn = tn = 0
    rows = []
    for d in days:
        score, _, z = model.detect(d["log"])
        kind = max(z, key=z.get) if score > threshold else "none"
        truth, pred = d["label"] != "normal", score > threshold
        tp += truth and pred
        fp += (not truth) and pred
        fn += truth and not pred
        tn += (not truth) and not pred
        rows.append({"date": d["date"], "label": d["label"], "score": score, "predicted": kind, "z": z})
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn, "precision": precision, "recall": recall, "f1": f1,
            "accuracy": (tp + tn) / len(days), "rows": rows}


def charts(result: dict, threshold: float):
    """Two PNGs for the report: score per test day, and the confusion matrix."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    ink, ink2, grid, normal_c, abnormal_c = "#191919", "#666666", "#e7e7e7", "#257de0", "#f47230"
    rows = result["rows"]

    fig, ax = plt.subplots(figsize=(10, 4), dpi=150)
    x = range(len(rows))
    colors = [abnormal_c if r["label"] != "normal" else normal_c for r in rows]
    ax.bar(x, [r["score"] for r in rows], color=colors, width=0.7, edgecolor="white", linewidth=1)
    ax.axhline(threshold, color=ink2, linestyle="--", linewidth=1.5)
    ax.text(-0.6, threshold + 0.25, f"threshold z = {threshold}", ha="left", color=ink2, fontsize=8)
    ax.set_ylim(0, max(r["score"] for r in rows) + 2.5)
    for i, r in enumerate(rows):
        if r["label"] != "normal":
            ax.text(i, r["score"] + 0.3, r["label"].replace("_", "\n"), ha="center", fontsize=7, color=ink)
    ax.set_xticks(list(x), [r["date"][5:] for r in rows], rotation=90, fontsize=7, color=ink2)
    ax.set_ylabel("anomaly score (max z)", color=ink2)
    ax.set_title("SilverSense AI: anomaly score of each test day (synthetic data)", color=ink, fontsize=11)
    ax.grid(axis="y", color=grid, linewidth=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=normal_c), plt.Rectangle((0, 0), 1, 1, color=abnormal_c)],
              labels=["normal day (truth)", "abnormal day (truth)"], frameon=False, loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(RESULTS / "scores_per_day.png")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(4.2, 3.6), dpi=150)
    cells = [[result["tn"], result["fp"]], [result["fn"], result["tp"]]]
    ax.imshow(cells, cmap=matplotlib.colors.LinearSegmentedColormap.from_list("b", ["#ffffff", "#1b64be"]),
              vmin=0, vmax=max(max(r) for r in cells))
    labels = [["TN", "FP"], ["FN", "TP"]]
    for i in range(2):
        for j in range(2):
            dark = cells[i][j] > max(max(r) for r in cells) * 0.5
            ax.text(j, i, f"{labels[i][j]}\n{cells[i][j]}", ha="center", va="center", fontsize=12,
                    color="#ffffff" if dark else ink)
    ax.set_xticks([0, 1], ["normal", "anomaly"])
    ax.set_yticks([0, 1], ["normal", "anomaly"])
    ax.set_xlabel("predicted", color=ink2)
    ax.set_ylabel("truth", color=ink2)
    ax.set_title(f"Confusion matrix (30 test days, z > {threshold})", fontsize=10, color=ink)
    fig.tight_layout()
    fig.savefig(RESULTS / "confusion_matrix.png")
    plt.close(fig)


def main():
    days = json.loads(DATA.read_text(encoding="utf-8"))
    train = [d["log"] for d in days if d["split"] == "train"]
    test = [d for d in days if d["split"] == "test"]

    model = Baseline.fit(train)
    model.save()
    print(f"baseline learned from {model.days} days: wake-up {model.wakeup_mean / 60:.0f}h{model.wakeup_mean % 60:02.0f} "
          f"+- {model.wakeup_std:.0f} min, bathroom visit {model.bath_mean:.1f} +- {model.bath_std:.1f} min")

    result = evaluate(model, test, THRESHOLD)
    sweep = [(t, evaluate(model, test, t)) for t in (2.0, 2.5, 3.0, 3.5, 4.0)]

    RESULTS.mkdir(exist_ok=True)
    charts(result, THRESHOLD)
    lines = [
        "# K9 results: routine anomaly detection (synthetic data)", "",
        f"Train: {model.days} normal days. Test: {len(test)} days, "
        f"{sum(d['label'] != 'normal' for d in test)} abnormal. Threshold: z > {THRESHOLD}.", "",
        "| | predicted normal | predicted anomaly |", "|---|---|---|",
        f"| **truth normal** | TN = {result['tn']} | FP = {result['fp']} |",
        f"| **truth anomaly** | FN = {result['fn']} | TP = {result['tp']} |", "",
        f"Precision = {result['precision']:.2f}, Recall = {result['recall']:.2f}, "
        f"F1 = {result['f1']:.2f}, Accuracy = {result['accuracy']:.2f}", "",
        "## Threshold trade-off", "", "| z threshold | Precision | Recall | F1 | FP | FN |", "|---|---|---|---|---|---|",
        *[f"| {t} | {r['precision']:.2f} | {r['recall']:.2f} | {r['f1']:.2f} | {r['fp']} | {r['fn']} |" for t, r in sweep],
        "", "## Abnormal and misjudged days", "", "| date | truth | predicted | score | z per check |", "|---|---|---|---|---|",
    ]
    for r in result["rows"]:
        if r["label"] != "normal" or r["predicted"] != "none":
            z = ", ".join(f"{k} {v:.1f}" for k, v in r["z"].items())
            lines.append(f"| {r['date']} | {r['label']} | {r['predicted']} | {r['score']} | {z} |")
    (RESULTS / "metrics.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print("\n".join(lines[4:9]))
    print("\nthreshold sweep:")
    for t, r in sweep:
        print(f"  z>{t}: precision {r['precision']:.2f} recall {r['recall']:.2f} F1 {r['f1']:.2f}")
    print(f"\n-> {RESULTS / 'metrics.md'}, scores_per_day.png, confusion_matrix.png; model -> gateway/model/baseline.json")


if __name__ == "__main__":
    main()
