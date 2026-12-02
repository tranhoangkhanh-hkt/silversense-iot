"""Synthetic daily routines of one elderly person (K9, T09). SYNTHETIC DATA - declared in the report.

Why synthetic: we have no months of real data from a real grandmother (and should not, privacy-wise).
We write down a plausible routine, add random noise, and inject labelled abnormal days.

  train: 30 normal days   = the "learning period" (we assume the first month is normal)
  test : 30 days, 9 of them abnormal (3 per type, one of each is a deliberately HARD, mild case)

Each day has the SAME shape as the gateway's scheduler.log, so the detector reads both the same way:
  {"wakeup": "06:31", "bathroom_visits": [{"at": "06:52", "minutes": 14}, ...],
   "activity": {"7": 9, ...}, "pills": {"07:00": "taken 07:04", ...}}

Run:  python ai/synth.py      -> ai/data/synthetic_days.json  (fixed seed: same file every time)
"""
import json
from datetime import date, timedelta
from pathlib import Path

import numpy as np

OUT = Path(__file__).with_name("data") / "synthetic_days.json"
SEED = 261

# the routine: usual motion pulses per hour while awake (busy mornings, a nap after lunch, quieter evening)
LAMBDA = {6: 6, 7: 10, 8: 9, 9: 8, 10: 7, 11: 8, 12: 6, 13: 3, 14: 3, 15: 6, 16: 7, 17: 8, 18: 9,
          19: 7, 20: 6, 21: 3}
WAKE_MEAN, WAKE_STD = 6 * 60 + 30, 15          # wakes up around 06:30 +- 15 min
SLEEP_MEAN, SLEEP_STD = 21 * 60 + 30, 20       # goes to bed around 21:30
PILLS = ["07:00", "12:00", "19:00"]

# test-set anomalies: day index in the test set -> (type, parameters). "hard" = mild, may be missed on purpose.
ANOMALIES = {
    3: ("late_wakeup", {"wake": "09:30"}),
    8: ("late_wakeup", {"wake": "08:15"}),
    13: ("late_wakeup", {"wake": "07:10"}),                       # hard: only 40 min late
    5: ("long_bathroom", {"minutes": 45}),
    11: ("long_bathroom", {"minutes": 32}),
    17: ("long_bathroom", {"minutes": 22}),                       # hard: a slightly long shower
    20: ("low_activity", {"hours": range(8, 21), "factor": 0.3}),   # sick all day
    24: ("low_activity", {"hours": range(13, 19), "factor": 0.15}), # sick afternoon
    27: ("low_activity", {"hours": range(9, 12), "factor": 0.6}),   # hard: a bit tired in the morning
}


def hhmm(minutes: float) -> str:
    minutes = int(round(minutes)) % (24 * 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def make_day(rng: np.random.Generator, anomaly: tuple | None = None) -> dict:
    kind, p = anomaly or (None, {})
    wake = WAKE_MEAN + rng.normal(0, WAKE_STD) if kind != "late_wakeup" else WAKE_MEAN + (
        int(p["wake"][:2]) * 60 + int(p["wake"][3:]) - WAKE_MEAN)
    sleep = SLEEP_MEAN + rng.normal(0, SLEEP_STD)

    # motion per hour = Poisson(usual rate x fraction of that hour she is awake)
    activity = {}
    for h in range(24):
        awake = max(0.0, min(h * 60 + 60, sleep) - max(h * 60, wake)) / 60
        rate = LAMBDA.get(h, 0) * awake
        if kind == "low_activity" and h in p["hours"]:
            rate *= p["factor"]
        activity[str(h)] = int(rng.poisson(rate))

    # bathroom: morning shower ~15 min, 2-4 short visits ~5 min, maybe one at night
    visits = [(wake + rng.normal(20, 8), rng.normal(15, 3))]
    for _ in range(rng.integers(2, 5)):
        visits.append((rng.uniform(wake + 60, sleep - 30), rng.normal(5, 2)))
    if rng.random() < 0.6:                                  # night toilet around 02:00 (before 04:00: not "waking up")
        night = rng.normal(2 * 60, 30)
        visits.append((night, rng.normal(4, 1)))
        activity[str(int(night // 60))] += 1
    if kind == "long_bathroom":
        visits[1] = (visits[1][0], p["minutes"])
    bathroom_visits = sorted(({"at": hhmm(at), "minutes": max(1, int(round(m)))} for at, m in visits),
                             key=lambda v: v["at"])

    pills = {}
    for dose in PILLS:
        delay = rng.normal(6, 5)
        pills[dose] = f"taken {hhmm(int(dose[:2]) * 60 + max(0, delay))}" if delay < 30 else "missed"

    return {"wakeup": hhmm(wake), "bathroom_visits": bathroom_visits, "activity": activity, "pills": pills}


def main():
    rng = np.random.default_rng(SEED)
    start = date(2026, 10, 1)
    days = []
    for i in range(60):
        split, idx = ("train", i) if i < 30 else ("test", i - 30)
        anomaly = ANOMALIES.get(idx) if split == "test" else None
        days.append({"date": str(start + timedelta(days=i)), "split": split,
                     "label": anomaly[0] if anomaly else "normal", "log": make_day(rng, anomaly)})
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(days, indent=1), encoding="utf-8")
    abnormal = sum(d["label"] != "normal" for d in days)
    print(f"wrote {len(days)} days ({abnormal} abnormal, all in test) -> {OUT}")


if __name__ == "__main__":
    main()
