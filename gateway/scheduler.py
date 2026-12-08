"""Time-based logic of SilverSense (F04 pills, F05 bathroom, late wake-up, activity level).

Pure logic: no MQTT, no REST, no real clock. It is fed
  - on_event(key, value, vts): what the room-node reported (motion, bathroom_occupied, pill_taken),
  - tick(vnow):                the current VIRTUAL time, about once per real second,
and returns a list of actions; scheduler_service.py carries them out.
Because of that, tests can replay a whole day in milliseconds (gateway/tests/test_scheduler.py).
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta


@dataclass
class Rpc:                 # command to ss-room-node
    method: str
    params: dict
    quiet: bool = field(default=False, compare=False)   # repeated refresh: do not fill the log


@dataclass
class Telemetry:           # value published as ss-gateway telemetry (RuleChain turns events into alarms)
    values: dict


@dataclass
class Settings:            # = shared attributes of ss-gateway (contracts §4), changeable from the dashboard
    pill_schedule: list = field(default_factory=lambda: ["07:00", "12:00", "19:00"])
    pill_window_min: float = 30
    bathroom_limit_min: float = 20
    wakeup_limit: str = "08:00"

    def update(self, attrs: dict):
        """Apply shared attributes coming from CoreIOT; ignore unknown keys and bad values."""
        if "pill_schedule" in attrs:
            self.pill_schedule = [t.strip() for t in str(attrs["pill_schedule"]).split(",") if t.strip()]
        for key in ("pill_window_min", "bathroom_limit_min"):
            if key in attrs:
                setattr(self, key, float(attrs[key]))
        if "wakeup_limit" in attrs:
            self.wakeup_limit = str(attrs["wakeup_limit"])


WAKE_FROM_HOUR = 4         # motion before 04:00 is "going to the toilet at night", not waking up


def hhmm(vts: float) -> str:
    return datetime.fromtimestamp(vts).strftime("%H:%M")


def day(vts: float) -> str:
    return datetime.fromtimestamp(vts).strftime("%Y-%m-%d")


def crossings(clock_time: str, start: float, end: float) -> list[float]:
    """Every moment in (start, end] when the wall clock shows clock_time ("07:00"). Handles midnight."""
    hour, minute = (int(x) for x in clock_time.split(":"))
    result = []
    d = datetime.fromtimestamp(start).date()
    while d <= datetime.fromtimestamp(end).date():
        t = datetime(d.year, d.month, d.day, hour, minute).timestamp()
        if start < t <= end:
            result.append(t)
        d += timedelta(days=1)
    return result


class Scheduler:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings()
        self.last_tick = None          # virtual time of the previous tick; None = not started
        self.pill_due = None           # (dose "07:00", virtual time it became due) while waiting for pill_taken
        self.bath_start = None         # virtual time someone entered the bathroom
        self.bath_alerted = False
        self.motion_count = 0          # motion pulses in the current virtual hour
        self.motion_on = False         # PIR output right now (stays true while someone keeps moving)
        self.motion_after_jump = False # PIR was still true at a demo jump: count it once at the new time
        self.log = {}                  # per virtual day: what happened (for the web UI, AI and the LLM bot)

    def day_log(self, vts: float) -> dict:
        t = datetime.fromtimestamp(vts)
        return self.log.setdefault(day(vts), {"pills": {}, "wakeup": None, "late_wakeup": False,
                                              "bathroom_visits": [], "activity": {},
                                              "since": t.hour * 60 + t.minute})   # when we started watching

    # ------------------------------------------------------------ input 1: room-node events
    def on_event(self, key: str, value, vts: float) -> list:
        if key == "pill_taken":
            return self._pill_taken(vts)
        if key == "bathroom_occupied":
            return self._bathroom(bool(value), vts)
        if key == "motion":
            self.motion_on = bool(value)
            if not value:
                self.motion_after_jump = False
            return self._motion(vts) if value else []
        return []

    def _pill_taken(self, vts):
        if self.pill_due is None:
            return []                  # button pressed with no dose pending: nothing to confirm
        dose, _ = self.pill_due
        self.pill_due = None
        self.day_log(vts)["pills"][dose] = f"taken {hhmm(vts)}"
        return [Rpc("setStatus", {"color": "green"}), Rpc("showMessage", {"l1": "Da uong thuoc", "l2": dose})]

    def _bathroom(self, occupied, vts):
        if occupied and self.bath_start is None:
            self.bath_start, self.bath_alerted = vts, False
            return []
        if not occupied and self.bath_start is not None:
            duration = int(vts - self.bath_start)
            self.day_log(vts)["bathroom_visits"].append({"at": hhmm(self.bath_start), "minutes": round(duration / 60)})
            actions = [Telemetry({"bathroom_duration_s": duration})]
            if self.bath_alerted:
                actions.append(Rpc("setStatus", {"color": "green"}))
            self.bath_start = None
            return actions
        return []

    def _motion(self, vts):
        self.motion_count += 1
        log = self.day_log(vts)
        if log["wakeup"] is None and datetime.fromtimestamp(vts).hour >= WAKE_FROM_HOUR:
            log["wakeup"] = hhmm(vts)
            return [Telemetry({"wakeup_time": log["wakeup"]})]
        return []

    # ------------------------------------------------------------ input 2: time passes
    def tick(self, vnow: float) -> list:
        if self.last_tick is None or vnow <= self.last_tick:
            self.last_tick = vnow      # first tick (or clock went back): only remember where we are
            return []
        start, self.last_tick = self.last_tick, vnow
        return self._pills(start, vnow) + self._bathroom_limit(vnow) + self._still_moving(vnow) \
            + self._wakeup(start, vnow) + self._activity(start, vnow)

    def _still_moving(self, vnow):
        """The room-node sends motion only when it CHANGES. If the PIR was already true before a demo
        jump (someone kept moving in front of it), no new 'true' arrives after the jump, yet she is up.
        Seen at the lab: waving for a long time after the jump never counted as waking up."""
        if self.motion_after_jump and datetime.fromtimestamp(vnow).hour >= WAKE_FROM_HOUR:
            self.motion_after_jump = False
            return self._motion(vnow)
        return []

    def _pills(self, start, vnow):
        actions = []
        if self.pill_due is not None:                         # waiting: has the window closed?
            dose, due_at = self.pill_due
            if vnow > due_at + self.settings.pill_window_min * 60:
                self.pill_due = None
                self.day_log(due_at)["pills"][dose] = "missed"
                actions += [Telemetry({"pill_missed": 1, "pill_dose": dose}),
                            Rpc("setStatus", {"color": "red"}),
                            Rpc("showMessage", {"l1": "Quen uong thuoc", "l2": dose})]
        for dose in self.settings.pill_schedule:              # did a dose time just pass?
            for due_at in crossings(dose, start, vnow):
                self.pill_due = (dose, due_at)
                self.day_log(due_at)["pills"][dose] = "due"
                actions += [Rpc("dispensePill", {}),
                            Rpc("showMessage", {"l1": "Uong thuoc", "l2": dose}),
                            Rpc("setStatus", {"color": "yellow"})]
        return actions

    def _bathroom_limit(self, vnow):
        if self.bath_start is None or self.bath_alerted:
            return []
        if vnow - self.bath_start <= self.settings.bathroom_limit_min * 60:
            return []
        self.bath_alerted = True
        return [Telemetry({"bathroom_alert": 1, "bathroom_duration_s": int(vnow - self.bath_start)}),
                Rpc("setStatus", {"color": "red"})]

    def _wakeup(self, start, vnow):
        actions = []
        for limit_at in crossings(self.settings.wakeup_limit, start, vnow):
            log = self.day_log(limit_at)
            if log["wakeup"] is None:
                log["late_wakeup"] = True
                actions.append(Telemetry({"late_wakeup": 1}))
        return actions

    def _activity(self, start, vnow):
        """At each virtual full hour, publish how many motion pulses the past hour had (input for the AI)."""
        actions = []
        hour_marks = [t for h in range(24) for t in crossings(f"{h:02d}:00", start, vnow)]
        for t in sorted(hour_marks):
            hour = datetime.fromtimestamp(t - 1).hour
            self.day_log(t - 1)["activity"][hour] = self.motion_count
            actions.append(Telemetry({"activity_level": self.motion_count}))
            self.motion_count = 0
        return actions

    # ------------------------------------------------------------ demo jump
    def reset(self, vnow: float):
        """After demoJump: do not fire everything that was skipped; drop half-finished states."""
        self.last_tick = vnow
        self.pill_due = None
        self.bath_start = None
        self.motion_count = 0
        self.motion_after_jump = self.motion_on
