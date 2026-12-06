"""AI routine-anomaly detector (K9, F11, T09): a per-person statistical baseline + z-scores.

Idea in one sentence: learn what a NORMAL day of this person looks like (mean and spread of
wake-up time, bathroom visit length, motion per hour), then flag today when it is too far
from normal, measured in standard deviations:   z = (today - mean) / std.

Three checks (each gives a z; the biggest |z| is the anomaly_score):
  late_wakeup    first motion after 04:00 is late (or still none) compared with her usual time
  long_bathroom  one bathroom visit is much longer than her usual visit
  low_activity   3 consecutive daytime hours with much less motion than usual for those hours

The same code is used by ai/train_eval.py (training + precision/recall on synthetic data)
and by the gateway at runtime (scheduler_service.py), so what we measure is what we run.
"""
import json
import math
from dataclasses import asdict, dataclass, field
from pathlib import Path
from statistics import mean, pstdev

MODEL_FILE = Path(__file__).with_name("model") / "baseline.json"
THRESHOLD = 3.0              # |z| above this = anomaly ("3 sigma": about 0.1-0.3 % false alarms if data were normal)
WINDOW_H = 3                 # low_activity looks at 3 hours together (one quiet hour is normal, three are not)
DAY_HOURS = range(8, 21)     # windows must lie inside 08:00-21:00 (no judging activity while she sleeps)
MIN_STD = {"wakeup": 10.0, "bathroom": 3.0, "activity": 1.0}   # floor: avoid dividing by ~0


def to_min(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


@dataclass
class Baseline:
    wakeup_mean: float = 0.0                 # minutes after midnight
    wakeup_std: float = 0.0
    bath_mean: float = 0.0                   # minutes per visit
    bath_std: float = 0.0
    act_mean: dict = field(default_factory=dict)   # hour (str "0".."23") -> mean motion count
    act_std: dict = field(default_factory=dict)
    days: int = 0                            # how many days it learned from

    # ------------------------------------------------------------ training
    @classmethod
    def fit(cls, days: list[dict]) -> "Baseline":
        """days: daily logs {"wakeup": "06:31", "bathroom_visits": [{"minutes": 14}], "activity": {7: 9, ...}}."""
        wake = [to_min(d["wakeup"]) for d in days if d.get("wakeup")]
        bath = [v["minutes"] for d in days for v in d.get("bathroom_visits", [])]
        b = cls(wakeup_mean=mean(wake), wakeup_std=max(pstdev(wake), MIN_STD["wakeup"]),
                bath_mean=mean(bath), bath_std=max(pstdev(bath), MIN_STD["bathroom"]), days=len(days))
        for h in range(24):
            counts = [d["activity"].get(h, d["activity"].get(str(h))) for d in days]
            counts = [c for c in counts if c is not None]
            if counts:
                b.act_mean[str(h)] = round(mean(counts), 3)
                b.act_std[str(h)] = round(max(pstdev(counts), MIN_STD["activity"]), 3)
        return b

    def save(self, path: Path = MODEL_FILE):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path = MODEL_FILE) -> "Baseline":
        return cls(**json.loads(path.read_text(encoding="utf-8")))

    # ------------------------------------------------------------ scoring
    def scores(self, day: dict, now_min: int = 24 * 60, observed_from: int = 0,
               in_bathroom_min: float | None = None, activity: bool = True) -> dict:
        """z-score of each check for one day, judged at minute now_min of that day.

        observed_from: minute of the day the gateway started watching; we do not blame her for
        what happened before we were looking (e.g. gateway started at 14:00 -> no wake-up seen).
        in_bathroom_min: she is in the bathroom right now, for this long (visit not finished yet).
        activity=False skips low_activity (demo mode: at x120 a virtual hour lasts 30 real seconds, so
        motion counts cannot be compared with a real person's hourly counts)."""
        z = {}
        # late_wakeup: one-sided, only "later than usual" counts
        if observed_from <= self.wakeup_mean:
            wake = to_min(day["wakeup"]) if day.get("wakeup") else (now_min if now_min > self.wakeup_mean else None)
            if wake is not None:
                z["late_wakeup"] = (wake - self.wakeup_mean) / self.wakeup_std
        # long_bathroom: longest visit today, including the one in progress
        visits = [v["minutes"] for v in day.get("bathroom_visits", [])]
        if in_bathroom_min is not None:
            visits.append(in_bathroom_min)
        if visits:
            z["long_bathroom"] = (max(visits) - self.bath_mean) / self.bath_std
        # low_activity: every complete 3-hour daytime window; keep the most negative z
        act = {int(h): c for h, c in day.get("activity", {}).items()} if activity else {}
        windows = []
        for start in DAY_HOURS:
            hours = range(start, start + WINDOW_H)
            if hours[-1] not in DAY_HOURS or (hours[-1] + 1) * 60 > now_min:
                continue                                    # window not finished yet
            if any(h not in act or h * 60 < observed_from for h in hours):
                continue                                    # we did not watch the whole window
            seen = sum(act[h] for h in hours)
            expected = sum(self.act_mean[str(h)] for h in hours)
            spread = math.sqrt(sum(self.act_std[str(h)] ** 2 for h in hours))
            windows.append((seen - expected) / spread)
        if windows:
            z["low_activity"] = -min(windows)               # sign flipped: positive = less active than usual
        return z

    def detect(self, day: dict, **kwargs) -> tuple[float, str, dict]:
        """-> (anomaly_score, anomaly_type, all z-scores). Type is "none" when every z <= THRESHOLD."""
        z = self.scores(day, **kwargs)
        if not z:
            return 0.0, "none", z
        kind, score = max(z.items(), key=lambda kv: kv[1])
        score = max(score, 0.0)                             # "earlier / more active than usual" is not a problem
        return round(score, 2), (kind if score > THRESHOLD else "none"), z


def explain(kind: str, z: dict, model: Baseline) -> str:
    """One line for the alarm / Telegram / web UI, in the family's language."""
    m = model
    usual = {
        "late_wakeup": f"Unusually late wake-up (she usually gets up at {int(m.wakeup_mean) // 60:02d}:"
                       f"{int(m.wakeup_mean) % 60:02d} ± {m.wakeup_std:.0f} min)",
        "long_bathroom": f"Unusually long bathroom visit (usually {m.bath_mean:.0f} ± {m.bath_std:.0f} min per visit)",
        "low_activity": "Unusually little movement for 3 hours compared with other days",
    }
    if kind == "none":
        return "Normal routine compared with her usual days"
    return f"{usual[kind]}, z = {z[kind]:.1f}"
