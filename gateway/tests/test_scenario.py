"""Scripted demo scenes (scenario.py) played through the real SchedulerService with a fake clock and a
fake CoreIOT: what the video will show must happen the same way every time."""
from datetime import datetime

from scenario import SCENARIOS, ScenarioPlayer
from scheduler import Scheduler, Settings
from scheduler_service import PAUSED_LCD_SCALE, RPC_DELAY_S, SchedulerService
from virtual_clock import VirtualClock
from web import create_app


class FakeReal:
    def __init__(self):
        self.t = datetime(2026, 12, 3, 14, 0).timestamp()     # the lab, 14:00 real time

    def __call__(self):
        return self.t


class FakeRoom:
    device_id = "room-id"

    def __init__(self):
        self.pending = []          # events the "room-node" will report at the next poll
        self.shared = {}
        self.cleared_calls = 0

    def events_since(self, keys, since_ms):
        out, self.pending = self.pending, []
        return out

    def find_device(self, name):
        return name + "-id"

    def clear_alarms(self, device_ids):
        self.cleared_calls += 1
        return 2

    def latest(self, keys):
        return {"temperature": 27.34, "motion": False}

    def set_shared(self, values):
        self.shared.update(values)

    def rpc(self, method, params):
        pass


def make_service():
    real, room, sent = FakeReal(), FakeRoom(), []
    service = SchedulerService(room, publish_telemetry=sent.append)
    service.clock = VirtualClock(real=real)
    return service, real, room, sent


def run_for(service, real, seconds):
    for _ in range(seconds):
        real.t += 1
        service.loop_once(real.t)


def first(sent, key, value=None):
    """Index of the first published message containing key (and value)."""
    return next(i for i, v in enumerate(sent) if key in v and (value is None or v[key] == value))


def queued_rpcs(service):
    return [a.method for a in list(service.rpc_queue.queue)]


# ---------------------------------------------------------------- scene 1
def test_normal_morning_is_quiet_and_complete():
    service, real, room, sent = make_service()
    result = service.play_scenario("normal_morning")
    assert result["virtual_time"] == "05:55" and result["alarms_cleared"] == 2
    run_for(service, real, 60)                                 # 105 virtual min at x120 = 52.5 s

    s = service.status()
    assert s["today"]["wakeup"] == "06:20"
    assert s["today"]["pills"]["07:00"] == "taken 07:20"
    assert s["today"]["bathroom_visits"] == [{"at": "07:25", "minutes": 12}]
    assert not any(k in v for v in sent for k in ("pill_missed", "late_wakeup", "bathroom_alert"))
    assert all(v.get("anomaly_type", "none") == "none" for v in sent)
    assert "dispensePill" in queued_rpcs(service)
    assert s["scenario"]["finished"] and all(step["done"] for step in s["scenario"]["steps"])
    assert s["virtual_time"] == "07:45" and s["scale"] == 0  # paused: no 12:00 pills between scenes
    run_for(service, real, 30)
    assert service.status()["virtual_time"] == "07:45"


# ---------------------------------------------------------------- scene 2
def test_grandma_not_up_raises_the_four_alerts_in_story_order():
    service, real, room, sent = make_service()
    service.play_scenario("normal_morning")
    run_for(service, real, 60)
    sent.clear()
    assert service.play_scenario("grandma_not_up")["virtual_time"] == "05:55"   # next morning
    assert service.status()["today"]["wakeup"] is None                          # a fresh day
    run_for(service, real, 95)                                 # 175 virtual min = 87.5 s

    ai = first(sent, "anomaly_type", "late_wakeup")
    missed = first(sent, "pill_missed")
    late = first(sent, "late_wakeup", 1)
    bath = first(sent, "bathroom_alert")
    assert ai < missed < late < bath
    assert sent[missed]["virtual_time"] in ("07:31", "07:32")  # Telegram shows the right home time
    assert sent[late]["virtual_time"] in ("08:01", "08:02")    # (one loop round = 2 virtual minutes)
    s = service.status()
    assert s["today"]["wakeup"] == "08:10" and s["today"]["pills"]["07:00"] == "missed"
    assert s["virtual_time"] == "08:50" and s["scale"] == 0


def test_every_message_carries_virtual_time():
    service, real, room, sent = make_service()
    service.play_scenario("normal_morning")
    run_for(service, real, 60)
    assert sent and all("virtual_time" in v for v in sent)


# ---------------------------------------------------------------- real sensors during a scene
def test_real_sensor_events_are_shown_but_not_used_during_a_scene():
    service, real, room, sent = make_service()
    service.play_scenario("grandma_not_up")
    run_for(service, real, 5)
    room.pending = [(1, "motion", True)]                       # someone walks past the PIR
    run_for(service, real, 2)
    s = service.status()
    assert s["today"]["wakeup"] is None
    assert s["events"][0]["source"].startswith("sensor (not used")
    run_for(service, real, 90)                                 # scene over: sensors count again
    room.pending = [(2, "pill_taken", 1), (3, "sos", 1)]
    run_for(service, real, 2)
    assert [e["source"] for e in service.status()["events"][:2]] == ["sensor", "sensor"]


def test_jump_or_real_time_stops_the_scene():
    service, real, room, sent = make_service()
    service.play_scenario("normal_morning")
    service.on_rpc("demoReal", {})
    assert service.status()["scenario"] is None
    assert service.play_scenario("nope")["error"].startswith("unknown scenario")


def test_load_scenario_rpc_from_dashboard():
    service, real, room, sent = make_service()
    assert service.on_rpc("loadScenario", {"name": "grandma_not_up"})["scenario"] == "grandma_not_up"


# ---------------------------------------------------------------- LCD clock (lab: frozen / minutes late)
def test_lcd_clock_is_read_when_sent_and_moved_ahead_by_the_rpc_delay():
    service, real, room, sent = make_service()
    service.play_scenario("normal_morning")
    real.t += 5                                                # the RPC waited 5 s in the queue
    params = service.clock_params()
    assert params["scale"] == 120
    assert params["epoch"] == int(service.clock.now() + RPC_DELAY_S * 120)
    run_for(service, real, 60)
    assert service.clock_params()["scale"] == PAUSED_LCD_SCALE  # firmware refuses 0


def test_lcd_clock_is_resent_regularly(monkeypatch):
    service, real, room, sent = make_service()
    service.on_rpc("setTimeScale", {"scale": 120})
    while not service.rpc_queue.empty():
        service.rpc_queue.get()
    monkeypatch.setattr("scheduler_service.time.time", lambda: real.t)
    service.last_clock_sync = real.t
    run_for(service, real, 11)
    assert queued_rpcs(service).count("setClock") == 1


# ---------------------------------------------------------------- PIR stuck "true" across a jump
def test_pir_still_on_after_jump_counts_as_up():
    s = Scheduler(Settings())
    s.tick(datetime(2026, 12, 3, 21, 0).timestamp())
    s.on_event("motion", True, datetime(2026, 12, 3, 21, 1).timestamp())   # PIR goes true and stays
    jump = datetime(2026, 12, 4, 5, 55).timestamp()
    s.reset(jump)
    s.tick(jump + 60)
    assert s.log["2026-12-04"]["wakeup"] == "05:56"


def test_pir_off_before_jump_does_not_count():
    s = Scheduler(Settings())
    s.on_event("motion", True, datetime(2026, 12, 3, 21, 1).timestamp())
    s.on_event("motion", False, datetime(2026, 12, 3, 21, 2).timestamp())
    jump = datetime(2026, 12, 4, 5, 55).timestamp()
    s.reset(jump)
    s.tick(jump + 60)
    assert s.day_log(jump)["wakeup"] is None


# ---------------------------------------------------------------- player
def test_player_hands_out_each_step_once_in_order():
    start = datetime(2026, 12, 4, 5, 55).timestamp()
    p = ScenarioPlayer(SCENARIOS["normal_morning"], start)
    first_batch = p.due(datetime(2026, 12, 4, 7, 0).timestamp())
    assert [s.at for _, s in first_batch] == ["06:20", "06:22", "06:40", "06:42"]
    assert p.due(datetime(2026, 12, 4, 7, 0).timestamp()) == []


# ---------------------------------------------------------------- web buttons
class FakeGateway:
    state = {"actuator": {}}
    link_up = True


def test_web_scenario_and_demo_helpers():
    service, real, room, sent = make_service()
    client = create_app(FakeGateway(), service, room).test_client()
    assert client.post("/api/demo", json={"action": "scenario", "value": "normal_morning"}).status_code == 200
    assert client.get("/api/status").get_json()["scenario"]["name"] == "normal_morning"
    assert client.post("/api/demo", json={"action": "scenario", "value": "x"}).status_code == 400
    assert client.post("/api/demo", json={"action": "stop_scenario"}).status_code == 200
    assert client.post("/api/demo", json={"action": "clear_alarms"}).get_json() == {"alarms_cleared": 2}
    assert client.post("/api/demo", json={"action": "heat"}).get_json() == {"temp_warm": 28.3, "temp_hot": 29.3}
    assert room.shared == {"temp_warm": 28.3, "temp_hot": 29.3}
    client.post("/api/demo", json={"action": "heat_reset"})
    assert room.shared == {"temp_warm": 30, "temp_hot": 33}


# ---------------------------------------------------------------- pill reminder stays on the LCD
def test_pill_reminder_is_resent_while_the_dose_waits():
    """Lab 08/12: at x120 the firmware's 5 s message hold made 'Uong thuoc' vanish before anyone read it."""
    service, real, room, sent = make_service()
    service.play_scenario("grandma_not_up")                    # nobody presses A: 07:00 dose waits 30 min
    shown = []                                                 # (virtual hh:mm, l1) of every showMessage sent
    for _ in range(90):
        real.t += 1
        service.loop_once(real.t)
        while not service.rpc_queue.empty():                   # the RPC worker would send them right away
            rpc = service.rpc_queue.get()
            if rpc.method == "showMessage":
                shown.append((service.status()["virtual_time"], rpc.params["l1"]))
    reminders = [t for t, l1 in shown if l1 == "Uong thuoc"]
    assert len(reminders) >= 4                                 # 07:00..07:30 = 15 s real, every 4 s
    assert all("07:00" <= t <= "07:32" for t in reminders)
    missed_at = next(t for t, l1 in shown if l1 == "Quen uong thuoc")
    assert all(t <= missed_at for t in reminders)              # stops once the dose is missed
