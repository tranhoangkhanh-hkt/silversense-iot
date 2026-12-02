"""Web UI endpoints with fake gateway/room objects (no CoreIOT, no simulator needed)."""
import pytest

from scheduler_service import SchedulerService
from web import create_app


class FakeGateway:
    def __init__(self, online=True):
        self.state = {"actuator": {"ceiling_fan": False, "night_light": True}}
        self.link_up = online
        self.sent = []

    def send_local_rpc(self, short, method, params):
        if not self.link_up:
            return False
        self.sent.append((short, method, params))
        return True


class FakeRoom:
    def __init__(self, fail=False):
        self.fail = fail
        self.rpcs = []

    def latest(self, keys):
        if self.fail:
            raise ConnectionError("no internet")
        return {"temperature": 27.5, "motion": False}

    def rpc(self, method, params):
        self.rpcs.append(method)


def make_client(online=True, room_fails=False):
    service = SchedulerService(FakeRoom(), publish_telemetry=lambda values: None)
    gateway = FakeGateway(online)
    app = create_app(gateway, service, FakeRoom(fail=room_fails))
    return app.test_client(), gateway, service


def test_status_has_room_actuator_and_time():
    client, _, _ = make_client()
    s = client.get("/api/status").get_json()
    assert s["room"]["temperature"] == 27.5
    assert s["actuator"] == {"ceiling_fan": False, "night_light": True, "online": True}
    assert s["demo_mode"] is False and len(s["virtual_time"]) == 5


def test_status_still_works_without_internet():
    client, _, _ = make_client(room_fails=True)
    s = client.get("/api/status").get_json()
    assert s["room"] == {} and "unreachable" in s["room_error"]
    assert s["actuator"]["online"] is True                       # local control is unaffected


def test_actuator_command_goes_down_local_link():
    client, gateway, _ = make_client()
    assert client.post("/api/actuator", json={"method": "setCeilingFan", "on": True}).status_code == 200
    assert gateway.sent == [("actuator", "setCeilingFan", {"on": True})]


@pytest.mark.parametrize("body, code", [({"method": "reboot"}, 400), ({}, 400)])
def test_actuator_rejects_unknown_methods(body, code):
    client, gateway, _ = make_client()
    assert client.post("/api/actuator", json=body).status_code == code
    assert gateway.sent == []


def test_actuator_offline_returns_503():
    client, _, _ = make_client(online=False)
    assert client.post("/api/actuator", json={"method": "setNightLight", "on": True}).status_code == 503


def test_demo_speed_jump_and_back_to_real():
    client, _, service = make_client()
    assert client.post("/api/demo", json={"action": "speed", "value": "120"}).get_json()["scale"] == 120
    assert client.post("/api/demo", json={"action": "jump", "value": "06:55"}).get_json()["virtual_time"] == "06:55"
    assert service.status()["demo_mode"] is True
    real = client.post("/api/demo", json={"action": "real"}).get_json()
    assert real["scale"] == 1 and service.status()["demo_mode"] is False


@pytest.mark.parametrize("body", [{"action": "speed", "value": "fast"}, {"action": "jump", "value": "25:99"},
                                  {"action": "explode"}])
def test_demo_rejects_bad_input(body):
    client, _, _ = make_client()
    assert client.post("/api/demo", json=body).status_code == 400
