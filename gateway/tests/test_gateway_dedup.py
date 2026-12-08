"""ESP-NOW retry copies are dropped once; real repeats (heartbeat, new state) still go through."""
from main import Gateway


class FakeCoreIOT:
    def __init__(self):
        self.online = {"ss-actuator-node"}
        self.telemetry, self.replies = [], []

    def send_telemetry(self, name, data):
        self.telemetry.append(data)

    def reply_rpc(self, name, rpc_id, data):
        self.replies.append((rpc_id, data))


TELEMETRY = '{"dev":"actuator","type":"telemetry","data":{"ceiling_fan":true,"night_light":false}}'
REPLY = '{"dev":"actuator","type":"rpc_resp","id":7,"data":{"ceiling_fan":true}}'


def make():
    cloud = FakeCoreIOT()
    return Gateway("tcp:localhost:7000", cloud), cloud


def test_retry_copies_are_dropped_even_when_interleaved():
    gw, cloud = make()
    for line in [REPLY, REPLY, TELEMETRY, REPLY, TELEMETRY]:
        gw.handle_line(line)
    assert cloud.replies == [(7, {"ceiling_fan": True})]
    assert cloud.telemetry == [{"ceiling_fan": True, "night_light": False}]


def test_same_line_after_the_window_is_kept():
    gw, _ = make()
    assert not gw.is_duplicate(TELEMETRY, now=100.0)
    assert gw.is_duplicate(TELEMETRY, now=100.5)
    assert not gw.is_duplicate(TELEMETRY, now=130.0)     # 30 s heartbeat with the same state


def test_different_state_is_not_a_duplicate():
    gw, _ = make()
    assert not gw.is_duplicate(TELEMETRY, now=1.0)
    assert not gw.is_duplicate(TELEMETRY.replace('"ceiling_fan":true', '"ceiling_fan":false'), now=1.1)
