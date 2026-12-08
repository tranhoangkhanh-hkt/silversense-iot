"""Runs the scheduler against the real world (K7, F04/F05, demo mode).

  every 1 s  : tick the scheduler with the VIRTUAL time, carry out its actions
  every 1 s  : read new room-node events from CoreIOT (motion, bathroom_occupied, pill_taken, sos)
  every 1 s  : scripted scenario (demo only): hand the due sensor steps to the scheduler (scenario.py)
  every 10 s : publish virtual_time as ss-gateway telemetry (dashboard + demo video)
  every 10 s : re-send the virtual clock to the room-node LCD while time runs fast (60 s at x1)
  on change  : shared attributes of ss-gateway (demo_mode, time_scale, pill_schedule, ...)
  every 10 s : AI routine check (K9): anomaly_score; anomaly_type + anomaly_info when the verdict changes
  each virtual hour: daily_summary (K10) = today's facts as short text, for the dashboard
  on RPC     : demoJump {"hhmm": "05:55"}, setTimeScale {"scale": 120}, demoReal {} (back to real time),
               loadScenario {"name": "normal_morning"}
  status()   : snapshot for the web UI (K8)
Every telemetry message carries virtual_time, so the alarm text on Telegram shows the right home time.
"""
import logging
import queue
import threading
import time
from collections import deque
from datetime import datetime

import daily_summary
from anomaly import MODEL_FILE, Baseline, explain
from room_client import RoomClient
from scenario import SCENARIOS, SCRIPTED_KEYS, ScenarioPlayer
from scheduler import Rpc, Scheduler, Telemetry, day
from virtual_clock import VirtualClock

log = logging.getLogger("sched")

SHARED_KEYS = ["demo_mode", "time_scale", "pill_schedule", "pill_window_min", "bathroom_limit_min", "wakeup_limit"]
EVENT_KEYS = ["motion", "bathroom_occupied", "pill_taken", "sos"]   # sos: only shown in the web UI
# One-way RPC: REST -> CoreIOT -> MQTT -> room-node takes about this long (lab 05/12: round trip 0.7-2.1 s).
# The clock sent to the LCD is moved ahead by this much, so at x120 the LCD is not 1-2 virtual minutes late.
RPC_DELAY_S = 0.7
PAUSED_LCD_SCALE = 0.001       # the firmware refuses scale 0; this keeps the LCD still (4 s per hour)
# The firmware keeps a message on the LCD for 5 s, then draws the clock again. At x120 the 07:00 reminder
# was gone before anyone could read it (lab 08/12), so while a dose is waiting the gateway re-sends it.
REMINDER_REFRESH_S = 4


def to_bool(value) -> bool:
    return value in (True, 1, "true", "True", "1")


class SchedulerService:
    def __init__(self, room: RoomClient, publish_telemetry):
        self.room = room
        self._publish = publish_telemetry                   # callback: values -> ss-gateway telemetry
        self.clock = VirtualClock()
        self.scheduler = Scheduler()
        self.demo_mode, self.time_scale = False, 120.0
        self.since_ms = int(time.time() * 1000) - 5000     # ignore room-node history older than our start
        self.lock = threading.Lock()                        # MQTT callbacks, web UI and the loop share the state
        self.rpc_queue = queue.Queue()                      # slow REST calls happen in their own thread
        self.model = Baseline.load() if MODEL_FILE.exists() else None   # trained by ai/train_eval.py
        if self.model is None:
            log.warning("no AI model at %s: run ai/synth.py + ai/train_eval.py (AI check disabled)", MODEL_FILE)
        self.summary_hour = None                            # virtual hour of the last daily_summary
        self.ai = {"score": 0.0, "type": None, "info": "", "z": {}}    # last AI verdict (None = not judged yet)
        self.player = None                                  # ScenarioPlayer while a scripted scene runs
        self.events = deque(maxlen=12)                      # last events, newest first (web UI)
        self.last_poll = self.last_publish = self.last_clock_sync = self.last_reminder = 0.0
        self.device_ids = []                                # for clear_alarms (looked up once)

    def publish_telemetry(self, values: dict):
        """Every message gets the current virtual time: the rule chain reads the latest virtual_time
        for the Telegram text, and the 10-second one is up to 20 virtual minutes old at x120."""
        self._publish({**values, "virtual_time": self.clock.hhmm()})

    # ------------------------------------------------------------ from CoreIOT (MQTT thread)
    def on_attributes(self, attrs: dict):
        """Shared attributes of ss-gateway changed (or arrived at start-up)."""
        with self.lock:
            self.scheduler.settings.update(attrs)
            if "time_scale" in attrs:
                self.time_scale = float(attrs["time_scale"])
            if "demo_mode" in attrs:
                self.demo_mode = to_bool(attrs["demo_mode"])
            if self.player is None:                         # a playing scenario owns the clock
                self._apply_clock()
        log.info("settings %s | demo_mode=%s scale=x%g", self.scheduler.settings, self.demo_mode, self.clock.scale)

    def on_rpc(self, method: str, params) -> dict:
        """RPC sent to ss-gateway itself (dashboard demo buttons), also used by the web UI."""
        if method == "loadScenario":
            name = params.get("name") if isinstance(params, dict) else str(params)
            return self.play_scenario(name)
        with self.lock:
            if method == "demoJump":
                hhmm = params.get("hhmm") if isinstance(params, dict) else str(params)
                self.player = None
                self.scheduler.reset(self.clock.jump(hhmm))
                self._sync_room_clock()
            elif method == "setTimeScale":
                scale = params.get("scale") if isinstance(params, dict) else params
                self.time_scale, self.demo_mode = float(scale), True
                self._apply_clock()
            elif method == "demoReal":
                self.player = None
                self.demo_mode = False
                self._apply_clock()
            else:
                return {"error": f"unknown method {method}"}
            now = self.clock.hhmm()
        log.info("%s %s -> virtual time %s x%g", method, params, now, self.clock.scale)
        self.publish_telemetry({})
        return {"virtual_time": now, "scale": self.clock.scale}

    def _apply_clock(self):
        if self.demo_mode:
            self.clock.set_scale(self.time_scale)
        elif self.clock.scale != 1 or abs(self.clock.now() - time.time()) > 1:
            self.clock.reset_to_real()                      # demo off: back to real time
            self.scheduler.reset(self.clock.now())
        self._sync_room_clock()

    def _sync_room_clock(self):
        """Tell the room-node the virtual time so its LCD shows the same clock.
        params=None: the RPC worker reads the clock at SEND time (a queued RPC would otherwise be late)."""
        self.rpc_queue.put(Rpc("setClock", None))
        self.last_clock_sync = time.time()

    def clock_params(self) -> dict:
        with self.lock:
            scale = self.clock.scale
            return {"epoch": int(self.clock.now() + RPC_DELAY_S * scale),
                    "scale": scale if scale > 0 else PAUSED_LCD_SCALE}

    # ------------------------------------------------------------ scripted scenarios (scenario.py)
    def play_scenario(self, name: str) -> dict:
        """Clear old alarms (so Telegram fires again), jump to the scenario's start on a FRESH day, play."""
        scenario = SCENARIOS.get(name)
        if scenario is None:
            return {"error": f"unknown scenario {name!r}; known: {', '.join(SCENARIOS)}"}
        cleared = self.clear_alarms()                       # REST, outside the lock
        with self.lock:
            self.demo_mode, self.time_scale = True, scenario.scale
            self.clock.set_scale(scenario.scale)
            vnow = self.clock.jump(scenario.start)
            self.scheduler.reset(vnow)
            self.scheduler.log.pop(day(vnow), None)         # nothing left over from an earlier take
            self.scheduler.motion_on = self.scheduler.motion_after_jump = False   # real PIR muted in the scene
            self.ai = {"score": 0.0, "type": None, "info": "", "z": {}}
            self.events.clear()                             # the list on screen shows this scene only
            self.player = ScenarioPlayer(scenario, vnow)
            self._sync_room_clock()
            now = self.clock.hhmm()
        log.info("scenario %s started at virtual %s x%g (%s alarm(s) cleared)", name, now, scenario.scale, cleared)
        self.publish_telemetry({})
        return {"scenario": name, "virtual_time": now, "scale": scenario.scale, "alarms_cleared": cleared}

    def stop_scenario(self) -> dict:
        with self.lock:
            self.player = None
        return {"scenario": None}

    def _tick_to(self, vts: float) -> list:
        """Tick up to vts first, so scheduled things before a step happen before it (07:00 pill, then 07:10 taken)."""
        last = self.scheduler.last_tick
        return self.scheduler.tick(vts) if last is None or vts > last else []

    def _scenario_step(self) -> list:
        with self.lock:
            if self.player is None or self.player.finished:
                return []
            vnow = self.clock.now()
            actions = []
            for vts, step in self.player.due(vnow):
                actions += self._tick_to(vts)
                actions += self.scheduler.on_event(step.key, step.value, vts)
                self._remember(step.key, step.value, vts, "scenario")
            if vnow >= self.player.end_vts:
                actions += self._tick_to(self.player.end_vts)
                self.clock.pause_at(self.player.end_vts)    # stop here: no 12:00 pills between scenes
                self.player.finished = True
                self._sync_room_clock()
                log.info("scenario %s finished, clock paused at %s", self.player.scenario.name, self.clock.hhmm())
        return actions

    def _remember(self, key, value, vts, source):
        self.events.appendleft({"real": time.strftime("%H:%M:%S"), "virtual": datetime.fromtimestamp(vts).strftime("%H:%M"),
                                "key": key, "value": value, "source": source})

    # ------------------------------------------------------------ demo helpers (web UI buttons)
    def clear_alarms(self) -> int | None:
        """Clear the active alarms of the 3 devices; None if CoreIOT could not be reached."""
        try:
            if not self.device_ids:
                self.device_ids = [self.room.device_id] + [self.room.find_device(n)
                                                           for n in ("ss-gateway", "ss-actuator-node")]
            return self.room.clear_alarms(self.device_ids)
        except Exception as e:
            log.warning("clear alarms failed: %r", e)
            return None

    # ------------------------------------------------------------ web UI
    def status(self) -> dict:
        """Everything the web UI shows about time and today's routine (a copy, safe to send as JSON)."""
        with self.lock:
            vnow = self.clock.now()
            settings = self.scheduler.settings
            today = self.scheduler.day_log(vnow)
            return {
                "virtual_time": self.clock.hhmm(), "scale": self.clock.scale, "demo_mode": self.demo_mode,
                "settings": {"pill_schedule": list(settings.pill_schedule), "pill_window_min": settings.pill_window_min,
                             "bathroom_limit_min": settings.bathroom_limit_min, "wakeup_limit": settings.wakeup_limit},
                "pill_due": self.scheduler.pill_due[0] if self.scheduler.pill_due else None,
                "in_bathroom_min": round((vnow - self.scheduler.bath_start) / 60) if self.scheduler.bath_start else None,
                "today": {"pills": dict(today["pills"]), "wakeup": today["wakeup"], "late_wakeup": today["late_wakeup"],
                          "bathroom_visits": list(today["bathroom_visits"])},
                "ai": {k: self.ai[k] for k in ("score", "type", "info")} if self.model else None,
                "scenario": self.player.status() if self.player else None,
                "events": list(self.events),
            }

    def publish_summary(self):
        """Once per virtual hour: daily_summary telemetry (local facts only, no LLM: free and always works)."""
        hour = self.clock.hhmm()[:2]
        if hour != self.summary_hour:
            self.summary_hour = hour
            self.publish_telemetry({"daily_summary": daily_summary.template(daily_summary.facts(self.status()))})

    # ------------------------------------------------------------ AI (K9, T09)
    def check_routine(self) -> dict | None:
        """Judge today so far against the learned baseline; publish the verdict.
        anomaly_type is sent ONLY when it changes, so the rule chain makes one alarm, not one every 10 s."""
        if self.model is None:
            return None
        with self.lock:
            vnow = self.clock.now()
            t = datetime.fromtimestamp(vnow)
            today = self.scheduler.day_log(vnow)
            bath = self.scheduler.bath_start
            score, kind, z = self.model.detect(
                today, now_min=t.hour * 60 + t.minute, observed_from=today["since"],
                in_bathroom_min=(vnow - bath) / 60 if bath else None,
                activity=self.clock.scale == 1)               # motion counts only mean something in real time
        values = {"anomaly_score": score}
        info = explain(kind, z, self.model)                 # web UI + bot: always the latest numbers
        if kind != self.ai["type"]:
            values.update(anomaly_type=kind, anomaly_info=info)
            log.info("AI: %s (score %.1f) %s", kind, score, info)
        self.ai.update(type=kind, info=info, score=score, z={k: round(v, 2) for k, v in z.items()})
        self.publish_telemetry(values)
        return values

    # ------------------------------------------------------------ actions
    def execute(self, actions: list):
        for action in actions:
            if isinstance(action, Telemetry):
                self.publish_telemetry(action.values)
            else:
                self.rpc_queue.put(action)

    def _rpc_worker(self):
        while True:
            action = self.rpc_queue.get()
            try:
                params = self.clock_params() if action.method == "setClock" else action.params
                if action.quiet:
                    self.room.rpc(action.method, params, quiet=True)
                else:
                    self.room.rpc(action.method, params)
            except Exception as e:                          # network hiccup: log and keep going
                log.warning("RPC %s failed: %r", action.method, e)

    # ------------------------------------------------------------ main loop
    def _poll_room(self):
        """Feed new room-node events to the scheduler.
        Time of an event = virtual time when WE see it (<= 1 s late), not the server timestamp:
        the server clock may differ from the laptop's by seconds, which x120 would turn into minutes.
        While a scenario plays, the real motion / pill / bathroom events are shown but not used."""
        for ts, key, value in self.room.events_since(EVENT_KEYS, self.since_ms):
            self.since_ms = max(self.since_ms, ts + 1)
            with self.lock:
                vts = self.clock.now()
                muted = self.player is not None and not self.player.finished and key in SCRIPTED_KEYS
                self._remember(key, value, vts, "sensor (not used: scripted scene)" if muted else "sensor")
                actions = [] if muted else self.scheduler.on_event(
                    key, to_bool(value) if key in ("motion", "bathroom_occupied") else value, vts)
            log.info("event %s=%s at virtual %s%s", key, value, time.strftime("%H:%M", time.localtime(vts)),
                     " (ignored: scripted scene)" if muted else "")
            self.execute(actions)

    def loop_once(self, now: float):
        """One round of the 1-second loop (separate from run() so tests can drive it with a fake clock)."""
        try:
            if now - self.last_poll >= 1:
                self.last_poll = now
                self._poll_room()
            self.execute(self._scenario_step())
            with self.lock:
                actions = self.scheduler.tick(self.clock.now())
            self.execute(actions)
            self.execute(self._pill_reminder(now))
            fast = self.clock.scale > 1                     # x1 or paused: once a minute is plenty
            if now - self.last_clock_sync >= (10 if fast else 60) and self.rpc_queue.empty():
                self._sync_room_clock()                     # a lost setClock RPC heals itself
            if now - self.last_publish >= 10:
                self.last_publish = now
                self.publish_telemetry({})
                self.check_routine()
                self.publish_summary()
        except Exception as e:                              # CoreIOT unreachable for a moment: retry next round
            log.warning("scheduler loop: %r", e)

    def _pill_reminder(self, now: float) -> list:
        """Keep 'Uong thuoc / 07:00' on the LCD for as long as the dose is waiting."""
        due = self.scheduler.pill_due
        if due is None or now - self.last_reminder < REMINDER_REFRESH_S or not self.rpc_queue.empty():
            return []
        self.last_reminder = now
        return [Rpc("showMessage", {"l1": "Uong thuoc", "l2": due[0]}, quiet=True)]

    def run(self):
        threading.Thread(target=self._rpc_worker, daemon=True).start()
        while True:
            self.loop_once(time.time())
            time.sleep(1)

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="scheduler").start()
