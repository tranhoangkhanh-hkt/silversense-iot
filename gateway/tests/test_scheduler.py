"""Replay virtual days through the scheduler and the virtual clock. Run: python -m pytest gateway/tests -q"""
from datetime import datetime

from scheduler import Rpc, Scheduler, Settings, Telemetry
from virtual_clock import VirtualClock


def at(hhmm: str, day: int = 3) -> float:
    h, m = (int(x) for x in hhmm.split(":"))
    return datetime(2026, 12, day, h, m).timestamp()


def run(s: Scheduler, start: str, end: str, step_s: int = 60, day: int = 3) -> list:
    """Tick every virtual minute from start to end and collect all actions."""
    actions, t = [], at(start, day)
    while t <= at(end, day):
        actions += s.tick(t)
        t += step_s
    return actions


def telemetry(actions) -> list[dict]:
    return [a.values for a in actions if isinstance(a, Telemetry)]


def methods(actions) -> list[str]:
    return [a.method for a in actions if isinstance(a, Rpc)]


# ---------------------------------------------------------------- F04 pills
def test_pill_due_then_taken_is_not_missed():
    s = Scheduler(Settings(pill_schedule=["07:00"], pill_window_min=30))
    due = run(s, "06:50", "07:05")
    assert methods(due) == ["dispensePill", "showMessage", "setStatus"]
    taken = s.on_event("pill_taken", 1, at("07:10"))
    assert Rpc("setStatus", {"color": "green"}) in taken
    assert not any("pill_missed" in t for t in telemetry(run(s, "07:06", "08:00")))
    assert s.log["2026-12-03"]["pills"]["07:00"] == "taken 07:10"


def test_pill_missed_after_window():
    s = Scheduler(Settings(pill_schedule=["07:00"], pill_window_min=30))
    actions = run(s, "06:50", "07:45")
    assert {"pill_missed": 1, "pill_dose": "07:00"} in telemetry(actions)
    assert s.log["2026-12-03"]["pills"]["07:00"] == "missed"


def test_pill_taken_without_due_is_ignored():
    assert Scheduler().on_event("pill_taken", 1, at("10:00")) == []


def test_first_tick_does_not_fire_past_doses():
    s = Scheduler(Settings(pill_schedule=["07:00"]))
    assert s.tick(at("14:00")) == []                           # gateway started in the afternoon
    assert telemetry(run(s, "14:01", "15:00")) == [{"activity_level": 0}]


# ---------------------------------------------------------------- F05 bathroom
def test_short_bathroom_visit_reports_duration_only():
    s = Scheduler(Settings(bathroom_limit_min=20))
    run(s, "08:00", "08:01")
    s.on_event("bathroom_occupied", True, at("08:01"))
    assert telemetry(run(s, "08:02", "08:10")) == []
    assert telemetry(s.on_event("bathroom_occupied", False, at("08:11"))) == [{"bathroom_duration_s": 600}]


def test_long_bathroom_visit_alerts_once():
    s = Scheduler(Settings(bathroom_limit_min=20))
    run(s, "08:00", "08:01")
    s.on_event("bathroom_occupied", True, at("08:01"))
    alerts = [t for t in telemetry(run(s, "08:02", "08:40")) if "bathroom_alert" in t]
    assert len(alerts) == 1
    leave = s.on_event("bathroom_occupied", False, at("08:41"))
    assert Rpc("setStatus", {"color": "green"}) in leave


# ---------------------------------------------------------------- late wake-up
def test_late_wakeup_when_no_motion_before_limit():
    s = Scheduler(Settings(wakeup_limit="08:00"))
    assert {"late_wakeup": 1} in telemetry(run(s, "05:55", "08:05"))


def test_no_late_wakeup_when_motion_in_morning():
    s = Scheduler(Settings(wakeup_limit="08:00"))
    run(s, "05:55", "06:30")
    assert telemetry(s.on_event("motion", True, at("06:31"))) == [{"wakeup_time": "06:31"}]
    assert {"late_wakeup": 1} not in telemetry(run(s, "06:32", "08:05"))


def test_night_motion_is_not_waking_up():
    s = Scheduler(Settings(wakeup_limit="08:00"))
    run(s, "02:00", "02:30")
    assert s.on_event("motion", True, at("02:31")) == []       # toilet at night
    assert {"late_wakeup": 1} in telemetry(run(s, "02:32", "08:05"))


# ---------------------------------------------------------------- settings from shared attributes
def test_settings_update_from_attributes():
    st = Settings()
    st.update({"pill_schedule": "06:30, 18:00", "pill_window_min": "15", "unknown": 1})
    assert st.pill_schedule == ["06:30", "18:00"] and st.pill_window_min == 15


# ---------------------------------------------------------------- virtual clock
class FakeReal:
    def __init__(self):
        self.t = at("10:00")

    def __call__(self):
        return self.t


def test_clock_scale_and_jump():
    real = FakeReal()
    clock = VirtualClock(scale=120, real=real)
    real.t += 60                                               # 1 real minute ...
    assert clock.now() == at("12:00")                          # ... = 2 virtual hours
    clock.jump("05:55")                                        # 05:55 already passed today -> tomorrow
    assert clock.now() == at("05:55", day=4)
    real.t += 30
    assert clock.hhmm() == "06:55"
    clock.set_scale(1)
    real.t += 60
    assert clock.hhmm() == "06:56"
