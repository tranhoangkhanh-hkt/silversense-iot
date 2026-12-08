"""SilverSense IoT gateway (T08 + T15).

Local devices  <--serial/tcp JSON lines-->  this program  <--MQTT Gateway API-->  CoreIOT
- Upstream:   telemetry lines from actuator-node -> v1/gateway/telemetry (as child "ss-actuator-node")
- Downstream: RPC from dashboard/RuleChain -> v1/gateway/rpc -> JSON line to the device -> reply back
- If the link to the devices drops (cable pulled, simulator closed): children go offline, gateway retries.
- Scheduler (K7): pills, bathroom, wake-up on a virtual clock; reads/commands ss-room-node via REST.
- Web UI (K8): http://localhost:5000 for the caregiver: status, fan/light switches, demo panel.
- Telegram assistant (K10): the family asks "Hôm nay bà thế nào?"; Gemini answers from today's facts.

Run:  python gateway/main.py        (TRANSPORT in gateway/.env chooses serial or simulator)
"""
import json
import logging
import itertools
import os
import threading
import time
from pathlib import Path

from dotenv import load_dotenv

import daily_summary
from assistant import DEFAULT_MODELS, Assistant
from coreiot_gateway import CoreIOTGateway
from room_client import RoomClient
from scheduler_service import SHARED_KEYS, SchedulerService
from telegram_bot import TelegramBot
from web import start_web
from transport import open_transport

log = logging.getLogger("gateway")

# short id used on the serial link  ->  (device name on CoreIOT, device profile)
DEVICES = {"actuator": ("ss-actuator-node", "ss-actuator")}
NAME_TO_SHORT = {name: short for short, (name, _) in DEVICES.items()}
# ESP-NOW retry copies: when the sender misses the radio ACK it sends the same JSON line again,
# although the bridge already got it (seen at the lab: 2-4 copies within ~100 ms). Real repeats
# (30 s heartbeat, a new button press = a different state) are never this close together.
DUPLICATE_WINDOW_S = 1.0


class Gateway:
    def __init__(self, transport_spec: str, coreiot: CoreIOTGateway):
        self.transport_spec = transport_spec
        self.coreiot = coreiot
        self.link = None                     # current transport, None while disconnected
        self.link_lock = threading.Lock()
        self.state = {short: {} for short in DEVICES}   # last telemetry of each local device (web UI)
        self.local_ids = itertools.count(1)
        self.recent_lines = {}               # line -> monotonic time it was last handled

    def is_duplicate(self, line: str, now: float) -> bool:
        """True for an identical line seen less than DUPLICATE_WINDOW_S ago (ESP-NOW retry copy)."""
        self.recent_lines = {l: t for l, t in self.recent_lines.items() if now - t < DUPLICATE_WINDOW_S}
        if line in self.recent_lines:
            return True
        self.recent_lines[line] = now
        return False

    # ---------------------------------------------------------------- upstream: device -> CoreIOT
    def handle_line(self, line: str):
        """Route one JSON line from a local device to the right Gateway API call."""
        if self.is_duplicate(line.strip(), time.monotonic()):
            return
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            log.warning("ignored non-JSON line: %r", line)   # boot messages, debug prints...
            return
        kind, short = msg.get("type"), msg.get("dev")
        if kind == "log":
            log.info("[%s] %s", short, msg.get("msg"))
            return
        if short not in DEVICES:
            log.warning("unknown device %r in %s", short, msg)
            return
        name, dev_type = DEVICES[short]
        if name not in self.coreiot.online:
            self.coreiot.connect_device(name, dev_type)
        if kind == "telemetry":
            self.state[short].update(msg.get("data", {}))
            self.coreiot.send_telemetry(name, msg.get("data", {}))
        elif kind == "rpc_resp":
            if str(msg.get("id")).startswith("local-"):         # answer to a web UI command: stays local
                log.info("local RPC reply %s: %s", msg.get("id"), msg.get("data"))
            else:
                self.coreiot.reply_rpc(name, msg.get("id"), msg.get("data", {}))

    # ---------------------------------------------------------------- downstream: CoreIOT -> device
    def on_device_rpc(self, name: str, rpc_id, method: str, params):
        """Forward an RPC from CoreIOT to the device as one JSON line (contracts §6)."""
        short = NAME_TO_SHORT.get(name)
        with self.link_lock:
            link = self.link
        if short is None or link is None:
            self.coreiot.reply_rpc(name, rpc_id, {"error": "device offline"})
            return
        link.send_line(json.dumps({"dev": short, "type": "rpc", "id": rpc_id, "method": method, "params": params}))

    def send_local_rpc(self, short: str, method: str, params) -> bool:
        """Command from the web UI straight down the local link: works even without Internet (T10).
        The device's telemetry afterwards still goes up to CoreIOT, so the dashboard stays in sync."""
        with self.link_lock:
            link = self.link
        if link is None or short not in DEVICES:
            return False
        rpc_id = f"local-{next(self.local_ids)}"
        link.send_line(json.dumps({"dev": short, "type": "rpc", "id": rpc_id, "method": method, "params": params}))
        log.info("local RPC %s -> %s: %s %s", rpc_id, short, method, params)
        return True

    @property
    def link_up(self) -> bool:
        return self.link is not None

    # ---------------------------------------------------------------- main loop
    def run(self):
        """Open the link, read lines forever; on any link error mark children offline and retry."""
        while True:
            try:
                link = open_transport(self.transport_spec)
            except (OSError, ValueError) as e:
                log.warning("cannot open %s (%s), retry in 3 s", self.transport_spec, e)
                time.sleep(3)
                continue
            log.info("local link open: %s", self.transport_spec)
            with self.link_lock:
                self.link = link
            for name, dev_type in DEVICES.values():
                self.coreiot.connect_device(name, dev_type)
            try:
                while True:
                    line = link.read_line()
                    if line:
                        self.handle_line(line)
            except OSError as e:                     # serial unplugged / simulator closed
                log.warning("local link lost (%s)", e)
            finally:
                with self.link_lock:
                    self.link = None
                link.close()
                for name, _ in DEVICES.values():
                    self.coreiot.disconnect_device(name)
            time.sleep(3)


def start_bot(scheduler: SchedulerService, room: RoomClient):
    """K10: Telegram assistant, only if the bot token and the family chat id are set in .env."""
    token, chat = os.getenv("TELEGRAM_BOT_TOKEN", ""), os.getenv("TELEGRAM_CHAT_ID", "")
    if not token or token.startswith("PASTE") or not chat or chat.startswith("PASTE"):
        log.warning("Telegram assistant off: set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID in .env")
        return
    devices = []

    def get_facts() -> dict:
        """Today's facts, read fresh for every question; CoreIOT down -> answer from local data only."""
        values, alarms = {}, []
        try:
            if not devices:
                devices.extend([room.device_id, room.find_device("ss-gateway")])
            values = room.latest(["temperature", "humidity", "light"])
            alarms = room.active_alarms(devices)
        except Exception as e:
            log.warning("bot: CoreIOT unreachable (%r), answering from local data", e)
        return daily_summary.facts(scheduler.status(), values, alarms)

    assistant = Assistant(os.getenv("LLM_API_KEY"), os.getenv("LLM_MODEL") or DEFAULT_MODELS)
    TelegramBot(token, chat, get_facts, assistant).start()


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s.%(msecs)03d %(name)-8s %(message)s",
                        datefmt="%H:%M:%S")
    load_dotenv(Path(__file__).with_name(".env"))
    gateway = None
    coreiot = CoreIOTGateway(os.environ["COREIOT_HOST"], int(os.getenv("COREIOT_MQTT_PORT", "1883")),
                             os.environ["GATEWAY_TOKEN"],
                             on_device_rpc=lambda *args: gateway.on_device_rpc(*args))
    gateway = Gateway(os.getenv("TRANSPORT", "tcp:localhost:7000"), coreiot)

    room = RoomClient(os.environ["COREIOT_HOST"], os.environ["COREIOT_USERNAME"], os.environ["COREIOT_PASSWORD"],
                      os.environ["ROOM_NODE_DEVICE_ID"])
    scheduler = SchedulerService(room, coreiot.send_own_telemetry)
    coreiot.on_attributes, coreiot.on_own_rpc = scheduler.on_attributes, scheduler.on_rpc
    coreiot.shared_keys = SHARED_KEYS

    coreiot.start()
    scheduler.start()
    start_web(gateway, scheduler, room, os.getenv("WEB_HOST", "127.0.0.1"), int(os.getenv("WEB_PORT", "5000")))
    start_bot(scheduler, room)
    try:
        gateway.run()
    except KeyboardInterrupt:
        log.info("stopping")
    finally:
        coreiot.stop()


if __name__ == "__main__":
    main()
