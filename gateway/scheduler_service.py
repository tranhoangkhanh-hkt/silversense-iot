"""Runs the scheduler against the real world (K7, F04/F05, demo mode).

  every 1 s  : tick the scheduler with the VIRTUAL time, carry out its actions
  every 1 s  : read new room-node events from CoreIOT (motion, bathroom_occupied, pill_taken)
  every 10 s : publish virtual_time as ss-gateway telemetry (dashboard + demo video)
  on change  : shared attributes of ss-gateway (demo_mode, time_scale, pill_schedule, ...)
  every 10 s : AI routine check (K9): anomaly_score; anomaly_type + anomaly_info when the verdict changes
  each virtual hour: daily_summary (K10) = today's facts as short text, for the dashboard
  on RPC     : demoJump {"hhmm": "05:55"}, setTimeScale {"scale": 120}, demoReal {} (back to real time)
  status()   : snapshot for the web UI (K8)
"""
import logging
import queue
import threading
import time
from datetime import datetime

import daily_summary
from anomaly import MODEL_FILE, Baseline, explain
from room_client import RoomClient
from scheduler import Rpc, Scheduler, Telemetry
from virtual_clock import VirtualClock

log = logging.getLogger("sched")

SHARED_KEYS = ["demo_mode", "time_scale", "pill_schedule", "pill_window_min", "bathroom_limit_min", "wakeup_limit"]
EVENT_KEYS = ["motion", "bathroom_occupied", "pill_taken"]


def to_bool(value) -> bool:
    return value in (True, 1, "true", "True", "1")


class SchedulerService:
    def __init__(self, room: RoomClient, publish_telemetry):
        self.room = room
        self.publish_telemetry = publish_telemetry         # callback: values -> ss-gateway telemetry
        self.clock = VirtualClock()
        self.scheduler = Scheduler()
        self.demo_mode, self.time_scale = False, 120.0
        self.since_ms = int(time.time() * 1000) - 5000     # ignore room-node history older than our start
        self.lock = threading.Lock()                        # MQTT callbacks and the loop share the state
        self.rpc_queue = queue.Queue()                      # slow REST calls happen in their own thread
        self.model = Baseline.load() if MODEL_FILE.exists() else None   # trained by ai/train_eval.py
        if self.model is None:
            log.warning("no AI model at %s: run ai/synth.py + ai/train_eval.py (AI check disabled)", MODEL_FILE)
        self.summary_hour = None                            # virtual hour of the last daily_summary
        self.ai = {"score": 0.0, "type": None, "info": "", "z": {}}    # last AI verdict (None = not judged yet)

    # ------------------------------------------------------------ from CoreIOT (MQTT thread)
    def on_attributes(self, attrs: dict):
        """Shared attributes of ss-gateway changed (or arrived at start-up)."""
        with self.lock:
            self.scheduler.settings.update(attrs)
            if "time_scale" in attrs:
                self.time_scale = float(attrs["time_scale"])
            if "demo_mode" in attrs:
                self.demo_mode = to_bool(attrs["demo_mode"])
            self._apply_clock()
        log.info("settings %s | demo_mode=%s scale=x%g", self.scheduler.settings, self.demo_mode, self.clock.scale)

    def on_rpc(self, method: str, params) -> dict:
        """RPC sent to ss-gateway itself (dashboard demo buttons)."""
        with self.lock:
            if method == "demoJump":
                hhmm = params.get("hhmm") if isinstance(params, dict) else str(params)
                self.scheduler.reset(self.clock.jump(hhmm))
                self._sync_room_clock()
            elif method == "setTimeScale":
                scale = params.get("scale") if isinstance(params, dict) else params
                self.time_scale, self.demo_mode = float(scale), True
                self._apply_clock()
            elif method == "demoReal":
                self.demo_mode = False
                self._apply_clock()
            else:
                return {"error": f"unknown method {method}"}
            now = self.clock.hhmm()
        log.info("%s %s -> virtual time %s x%g", method, params, now, self.clock.scale)
        self.publish_telemetry({"virtual_time": now})
        return {"virtual_time": now, "scale": self.clock.scale}

    def _apply_clock(self):
        if self.demo_mode:
            self.clock.set_scale(self.time_scale)
        elif self.clock.scale != 1 or abs(self.clock.now() - time.time()) > 1:
            self.clock.reset_to_real()                      # demo off: back to real time
            self.scheduler.reset(self.clock.now())
        self._sync_room_clock()

    def _sync_room_clock(self):
        """Tell the room-node the virtual time so its LCD shows the same clock."""
        self.rpc_queue.put(Rpc("setClock", {"epoch": int(self.clock.now()), "scale": self.clock.scale}))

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
        if kind != self.ai["type"]:
            info = explain(kind, z, self.model)
            values.update(anomaly_type=kind, anomaly_info=info)
            log.info("AI: %s (score %.1f) %s", kind, score, info)
            self.ai.update(type=kind, info=info)
        self.ai.update(score=score, z={k: round(v, 2) for k, v in z.items()})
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
                self.room.rpc(action.method, action.params)
            except Exception as e:                          # network hiccup: log and keep going
                log.warning("RPC %s failed: %r", action.method, e)

    # ------------------------------------------------------------ main loop
    def _poll_room(self):
        """Feed new room-node events to the scheduler.
        Time of an event = virtual time when WE see it (<= 1 s late), not the server timestamp:
        the server clock may differ from the laptop's by seconds, which x120 would turn into minutes."""
        for ts, key, value in self.room.events_since(EVENT_KEYS, self.since_ms):
            self.since_ms = max(self.since_ms, ts + 1)
            with self.lock:
                vts = self.clock.now()
                actions = self.scheduler.on_event(key, to_bool(value) if key != "pill_taken" else value, vts)
            log.info("event %s=%s at virtual %s", key, value, time.strftime("%H:%M", time.localtime(vts)))
            self.execute(actions)

    def run(self):
        threading.Thread(target=self._rpc_worker, daemon=True).start()
        last_poll = last_time = 0.0
        while True:
            now = time.time()
            try:
                if now - last_poll >= 1:
                    last_poll = now
                    self._poll_room()
                with self.lock:
                    actions = self.scheduler.tick(self.clock.now())
                self.execute(actions)
                if now - last_time >= 10:
                    last_time = now
                    self.publish_telemetry({"virtual_time": self.clock.hhmm()})
                    self.check_routine()
                    self.publish_summary()
            except Exception as e:                          # CoreIOT unreachable for a moment: retry next round
                log.warning("scheduler loop: %r", e)
            time.sleep(1)

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="scheduler").start()
