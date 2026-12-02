"""Room-node simulator: pretends to be the YoloUNO (ss-room-node) until the real board is ready.

- Publishes environment telemetry every 10 s and events immediately (docs/contracts.md §3).
- Answers every RPC from CoreIOT (dispensePill, showMessage, setStatus, setBedsideFan, setClock).
- Reads shared attributes (temp_warm, temp_hot, light_night, bathroom_presence_cm).
- Type commands in the console to fake physical actions (hot, dark, motion, sos, ...).

Run:  python sim/room_node_sim.py
"""
import json
import os
import random
import threading
import time
from pathlib import Path

import paho.mqtt.client as mqtt
from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[1] / "gateway" / ".env")
HOST = os.environ["COREIOT_HOST"]
PORT = int(os.getenv("COREIOT_MQTT_PORT", "1883"))
TOKEN = os.environ["ROOM_NODE_TOKEN"]

TELEMETRY_PERIOD_S = 10
TOPIC_TELEMETRY = "v1/devices/me/telemetry"
TOPIC_ATTRIBUTES = "v1/devices/me/attributes"
TOPIC_RPC_REQUEST = "v1/devices/me/rpc/request/"

HELP = """commands:
  hot | warm | cool      set temperature ~34 / ~31 / ~27 C
  dark | bright          set light 5 % / 80 %
  motion                 one motion pulse (true, then false after 5 s)
  bath                   toggle someone in the bathroom
  pill                   press 'pill taken' on the remote
  sos                    press SOS on the remote
  status                 print current state
  quit"""


class RoomNodeSim:
    def __init__(self):
        self.env = {"temperature": 27.0, "humidity": 65.0, "light": 80, "distance_cm": 150.0}
        self.shared = {"temp_warm": 30, "temp_hot": 33, "light_night": 20, "bathroom_presence_cm": 50}
        self.target_temp = 27.0
        self.bathroom_occupied = False
        self.lcd = ("SilverSense", "sim ready")
        self.status_color = "green"
        self.bedside_fan = 0
        self.connected = threading.Event()

        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="ss-room-node-sim")
        self.client.username_pw_set(TOKEN)
        self.client.on_connect = self.on_connect
        self.client.on_message = self.on_message

    # ------------------------------------------------------------ MQTT callbacks
    def on_connect(self, client, userdata, flags, reason_code, properties):
        """Called every time the broker accepts (or refuses) our login; (re)subscribe here."""
        if reason_code.is_failure:
            print(f"[mqtt] refused: {reason_code}")
            return
        print("[mqtt] connected to CoreIOT as ss-room-node")
        self.connected.set()
        client.subscribe(TOPIC_RPC_REQUEST + "+", qos=1)
        client.subscribe(TOPIC_ATTRIBUTES, qos=1)
        client.subscribe(TOPIC_ATTRIBUTES + "/response/+", qos=1)
        # ask the server for the current shared attributes once
        keys = ",".join(self.shared)
        client.publish(TOPIC_ATTRIBUTES + "/request/1", json.dumps({"sharedKeys": keys}), qos=1)

    def on_message(self, client, userdata, msg):
        """Route every incoming message by topic: RPC request or shared-attribute update."""
        data = json.loads(msg.payload or b"{}")
        if msg.topic.startswith(TOPIC_RPC_REQUEST):
            request_id = msg.topic.rsplit("/", 1)[1]
            response = self.handle_rpc(data.get("method"), data.get("params") or {})
            client.publish(f"v1/devices/me/rpc/response/{request_id}", json.dumps(response), qos=1)
        else:
            updates = data.get("shared", data)  # response to our request vs. pushed update
            self.shared.update({k: v for k, v in updates.items() if k in self.shared})
            print(f"[attr] shared attributes now {self.shared}")

    # ------------------------------------------------------------ RPC
    def handle_rpc(self, method, params):
        """Do what the real board would do for each RPC in contracts §3 and return the response."""
        print(f"[rpc ] {method} {params}")
        if method == "dispensePill":
            self.lcd = ("Uong thuoc", "Bam nut xac nhan")
            self.status_color = "yellow"
            return {"ok": True}
        if method == "showMessage":
            self.lcd = (str(params.get("l1", ""))[:16], str(params.get("l2", ""))[:16])
            return {"ok": True}
        if method == "setStatus":
            self.status_color = params.get("color", "green")
            return {"ok": True}
        if method == "setBedsideFan":
            # dashboard sliders may send {"speed": 60} or just 60 -> accept both
            speed = params.get("speed", 0) if isinstance(params, dict) else params
            self.bedside_fan = max(0, min(100, int(float(speed))))
            self.send({"bedside_fan": self.bedside_fan})
            return {"speed": self.bedside_fan}
        if method == "setClock":
            # the real LCD shows this virtual time; the sim just prints it
            epoch, scale = params.get("epoch", time.time()), params.get("scale", 1)
            print(f"[lcd ] virtual clock {time.strftime('%H:%M', time.localtime(epoch))} x{scale}")
            return {"ok": True}
        return {"error": f"unknown method {method}"}

    # ------------------------------------------------------------ publishing
    def send(self, values: dict):
        """Publish one telemetry message."""
        self.client.publish(TOPIC_TELEMETRY, json.dumps(values), qos=1)
        print(f"[send] {values}")

    def periodic_loop(self):
        """Every 10 s: drift sensor values a little (like real noise) and publish them."""
        while True:
            t = self.env["temperature"]
            t += (self.target_temp - t) * 0.5 + random.uniform(-0.2, 0.2)
            self.env["temperature"] = round(t, 1)
            self.env["humidity"] = round(min(90, max(40, self.env["humidity"] + random.uniform(-1, 1))), 1)
            self.env["distance_cm"] = round(self.env["distance_cm"] + random.uniform(-1, 1), 1)
            self.send(self.env)
            time.sleep(TELEMETRY_PERIOD_S)

    # ------------------------------------------------------------ console commands
    def command(self, cmd: str):
        """Fake a physical action. Events are sent immediately, like the real firmware."""
        temps = {"hot": 34.0, "warm": 31.0, "cool": 27.0}
        if cmd in temps:
            self.target_temp = temps[cmd]
            print(f"temperature will move towards {self.target_temp} C")
        elif cmd in ("dark", "bright"):
            self.env["light"] = 5 if cmd == "dark" else 80
            self.send({"light": self.env["light"]})
        elif cmd == "motion":
            self.send({"motion": True})
            threading.Timer(5, lambda: self.send({"motion": False})).start()
        elif cmd == "bath":
            self.bathroom_occupied = not self.bathroom_occupied
            self.env["distance_cm"] = 30.0 if self.bathroom_occupied else 150.0
            self.send({"bathroom_occupied": self.bathroom_occupied, "distance_cm": self.env["distance_cm"]})
        elif cmd == "pill":
            self.status_color = "green"
            self.lcd = ("Da uong thuoc", "Cam on ba!")
            self.send({"pill_taken": 1})
        elif cmd == "sos":
            self.status_color = "red"
            self.send({"sos": 1})
        elif cmd == "status":
            print(f"env={self.env} fan={self.bedside_fan} lcd={self.lcd} led={self.status_color}")
        elif cmd:
            print(HELP)

    def run(self):
        self.client.connect(HOST, PORT, keepalive=60)
        self.client.loop_start()
        if not self.connected.wait(timeout=10):
            raise SystemExit("[mqtt] no answer from CoreIOT (port 1883 blocked? wrong token?)")
        # report the initial state once at boot, so every key exists on the server from the start
        self.send({"motion": False, "bathroom_occupied": self.bathroom_occupied, "bedside_fan": self.bedside_fan})
        threading.Thread(target=self.periodic_loop, daemon=True).start()
        print(HELP)
        while (cmd := input().strip().lower()) != "quit":
            self.command(cmd)
        self.client.loop_stop()
        self.client.disconnect()


if __name__ == "__main__":
    RoomNodeSim().run()
