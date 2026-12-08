"""Scripted demo scenarios (demo mode only): replay Grandma's SENSOR events at fixed virtual times.

Why: a time-compressed morning (x120: 1 real second = 2 virtual minutes) cannot be acted out by hand.
At the lab (07/12) one PIR that stayed "true", or one remote press the receiver missed, turned a
normal morning into "late wake-up" + "pill missed" and the whole take had to start again.

What is scripted and what is live:
  scripted  only the 3 inputs from Grandma: motion (PIR), pill_taken (remote), bathroom_occupied (ultrasonic).
            They enter Scheduler.on_event() exactly where real room-node events enter.
  live      everything after that: virtual clock, scheduler, pill box servo, LCD, status light, AI check,
            rule chains, alarms, Telegram, dashboard.
While a scenario plays, real events of those 3 keys are shown in the web UI but NOT used, so someone
walking past the PIR cannot change the story. The web UI says on screen that the scene is scripted.
"""
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class Step:
    at: str              # virtual "HH:MM"
    key: str             # motion | pill_taken | bathroom_occupied
    value: object
    note: str            # shown in the web UI ("" = do not show, e.g. the PIR going quiet again)


@dataclass(frozen=True)
class Scenario:
    name: str
    title: str
    start: str           # the clock jumps here (always to a fresh day)
    end: str             # the clock pauses here, so nothing else (12:00 pills...) fires between scenes
    scale: float
    steps: tuple


SCENARIOS = {s.name: s for s in [
    Scenario("normal_morning", "A normal morning", start="05:55", end="07:45", scale=120, steps=(
        Step("06:20", "motion", True, "Grandma gets up"),
        Step("06:22", "motion", False, ""),
        Step("06:40", "motion", True, "Walks around the room"),
        Step("06:42", "motion", False, ""),
        Step("07:20", "pill_taken", 1, "Presses A on the remote: pill taken"),   # 10 s real of yellow + LCD
        Step("07:25", "bathroom_occupied", True, "Goes into the bathroom"),
        Step("07:37", "bathroom_occupied", False, "Leaves the bathroom (12 min)"),
    )),
    Scenario("grandma_not_up", "Grandma does not get up", start="05:55", end="08:50", scale=120, steps=(
        Step("08:10", "motion", True, "Grandma finally gets up, very late"),
        Step("08:12", "motion", False, ""),
        Step("08:15", "bathroom_occupied", True, "Goes into the bathroom"),
        Step("08:45", "bathroom_occupied", False, "Leaves the bathroom (30 min)"),
    )),
]}

SCRIPTED_KEYS = {"motion", "pill_taken", "bathroom_occupied"}


def on_day(day_ts: float, hhmm: str) -> float:
    """Virtual epoch of HH:MM on the same day as day_ts."""
    hour, minute = (int(x) for x in hhmm.split(":"))
    return datetime.fromtimestamp(day_ts).replace(hour=hour, minute=minute, second=0, microsecond=0).timestamp()


class ScenarioPlayer:
    """Hands out the steps whose virtual time has come. Pure logic: no clock, no I/O."""

    def __init__(self, scenario: Scenario, start_vts: float):
        self.scenario = scenario
        self.queue = [(on_day(start_vts, s.at), s) for s in scenario.steps]   # already in time order
        self.done = 0
        self.end_vts = on_day(start_vts, scenario.end)
        self.finished = False

    def due(self, vnow: float) -> list[tuple[float, Step]]:
        """Steps with time <= vnow that were not handed out yet, oldest first."""
        out = []
        while self.done < len(self.queue) and self.queue[self.done][0] <= vnow:
            out.append(self.queue[self.done])
            self.done += 1
        return out

    def status(self) -> dict:
        return {"name": self.scenario.name, "title": self.scenario.title, "finished": self.finished,
                "end": self.scenario.end,
                "steps": [{"at": s.at, "note": s.note, "done": i < self.done}
                          for i, (_, s) in enumerate(self.queue) if s.note]}
