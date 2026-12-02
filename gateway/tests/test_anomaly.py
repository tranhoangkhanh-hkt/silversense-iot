"""AI routine-anomaly detector (K9): the z-score checks, and how the gateway publishes the verdict."""
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

from anomaly import THRESHOLD, Baseline, explain
from scheduler_service import SchedulerService

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "ai"))
import synth  # noqa: E402


def normal_day(wakeup="06:30", visits=(15, 5, 5), per_hour=8):
    return {"wakeup": wakeup, "bathroom_visits": [{"minutes": m} for m in visits],
            "activity": {str(h): (per_hour if 7 <= h <= 21 else 0) for h in range(24)}}


def model():
    days = [normal_day(w, v, a) for w, v, a in [("06:20", (14, 4, 6), 7), ("06:30", (16, 5, 5), 9),
                                                ("06:40", (15, 6, 4), 8), ("06:30", (13, 5, 6), 8)]]
    return Baseline.fit(days)


def test_fit_learns_mean_and_floors_tiny_spread():
    m = model()
    assert m.wakeup_mean == 6 * 60 + 30
    assert m.wakeup_std == 10.0                              # real spread ~7 min -> floor of 10
    assert m.days == 4 and m.act_mean["8"] == 8


def test_late_wakeup_and_early_wakeup():
    m = model()
    assert m.detect(normal_day(wakeup="08:00"))[1] == "late_wakeup"
    score, kind, _ = m.detect(normal_day(wakeup="05:30"))    # early bird: z negative -> not a problem
    assert kind == "none" and score < THRESHOLD


def test_no_wakeup_yet_counts_only_after_usual_time_and_if_we_were_watching():
    m = model()
    day = normal_day(wakeup=None)
    assert m.detect(day, now_min=6 * 60)[1] == "none"                         # too early to tell
    assert m.detect(day, now_min=7 * 60 + 30)[1] == "late_wakeup"             # 07:30, still nothing
    assert "late_wakeup" not in m.scores(day, now_min=10 * 60, observed_from=9 * 60)   # gateway started at 09:00


def test_bathroom_visit_in_progress_counts():
    m = model()
    assert m.detect(normal_day(), in_bathroom_min=60)[1] == "long_bathroom"


def test_low_activity_needs_three_complete_watched_hours():
    m = model()
    quiet = normal_day()
    for h in (13, 14, 15):
        quiet["activity"][str(h)] = 0
    assert m.detect(quiet)[1] == "low_activity"
    assert "low_activity" not in m.scores(quiet, activity=False)              # demo mode: skipped
    assert m.scores(quiet, now_min=13 * 60 + 59).get("low_activity", 0) < THRESHOLD   # hour 13 not over yet


def test_explain_is_readable():
    m = model()
    assert "06:30" in explain("late_wakeup", {"late_wakeup": 9.0}, m)
    assert explain("none", {}, m).startswith("Sinh hoạt bình thường")


def test_synthetic_evaluation_stays_good():
    """Regression guard: on the synthetic test month the detector keeps precision/recall >= 0.75."""
    rng = np.random.default_rng(synth.SEED)
    days = [synth.make_day(rng) for _ in range(30)]
    m = Baseline.fit(days)
    test = [(idx in synth.ANOMALIES, synth.make_day(rng, synth.ANOMALIES.get(idx))) for idx in range(30)]
    pred = [(truth, m.detect(d)[1] != "none") for truth, d in test]
    tp = sum(t and p for t, p in pred)
    assert tp / sum(p for _, p in pred) >= 0.75 and tp / sum(t for t, _ in pred) >= 0.75


class FakeRoom:
    def rpc(self, method, params):
        pass


def test_service_publishes_type_only_when_it_changes():
    sent = []
    service = SchedulerService(FakeRoom(), publish_telemetry=sent.append)
    service.model = model()
    service.clock.now = lambda: datetime(2026, 12, 4, 7, 30).timestamp()      # 07:30, nobody moved yet
    service.scheduler.day_log(datetime(2026, 12, 4, 5, 0).timestamp())        # gateway watching since 05:00

    first = service.check_routine()
    assert first["anomaly_type"] == "late_wakeup" and "anomaly_info" in first
    assert "anomaly_type" not in service.check_routine()                       # same verdict: score only
    assert service.status()["ai"]["type"] == "late_wakeup"

    service.scheduler.on_event("motion", True, service.clock.now())            # she gets up at 07:30:
    assert "anomaly_type" not in service.check_routine()                       # still a late day, no new alarm

    service.clock.now = lambda: datetime(2026, 12, 5, 6, 35).timestamp()      # next morning, all fine
    back = service.check_routine()
    assert back["anomaly_type"] == "none"                                      # -> rule chain clears the alarm
