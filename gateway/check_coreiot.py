"""K1 check: send one telemetry message to ss-room-node over MQTT,
then read it back through the CoreIOT REST API.

Run:  python gateway/check_coreiot.py
"""
import json
import os
import random
import sys
import threading
import time
from pathlib import Path

import paho.mqtt.client as mqtt
import requests
from dotenv import load_dotenv

# ---------------------------------------------------------------- Block 1: config
load_dotenv(Path(__file__).with_name(".env"))

HOST = os.environ["COREIOT_HOST"]
MQTT_PORT = int(os.getenv("COREIOT_MQTT_PORT", "1883"))
ROOM_TOKEN = os.environ["ROOM_NODE_TOKEN"]
ROOM_ID = os.environ["ROOM_NODE_DEVICE_ID"]
USERNAME = os.environ["COREIOT_USERNAME"]
PASSWORD = os.environ["COREIOT_PASSWORD"]
BASE_URL = f"https://{HOST}"


# ---------------------------------------------------------------- Block 2: MQTT publish
def send_telemetry(payload: dict) -> None:
    """Pretend to be the YoloUNO: log in with its token and publish one message."""
    connected = threading.Event()
    result = {}

    def on_connect(client, userdata, flags, reason_code, properties):
        result["rc"] = reason_code
        connected.set()

    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="k1-check")
    client.username_pw_set(ROOM_TOKEN)          # token = username, no password
    client.on_connect = on_connect
    client.connect(HOST, MQTT_PORT, keepalive=30)
    client.loop_start()                         # background thread handles network I/O

    if not connected.wait(timeout=10):
        sys.exit("MQTT: broker did not answer (port 1883 blocked? wrong host?)")
    if result["rc"].is_failure:
        sys.exit(f"MQTT: broker refused the connection: {result['rc']} (wrong token?)")

    info = client.publish("v1/devices/me/telemetry", json.dumps(payload), qos=1)
    info.wait_for_publish(timeout=10)
    print(f"MQTT  : sent {payload}")

    client.loop_stop()
    client.disconnect()


# ---------------------------------------------------------------- Block 3: REST login
def login() -> str:
    """Log in like a user on the website and get a JWT for later API calls."""
    r = requests.post(
        f"{BASE_URL}/api/auth/login",
        json={"username": USERNAME, "password": PASSWORD},
        timeout=10,
    )
    r.raise_for_status()
    return r.json()["token"]


# ---------------------------------------------------------------- Block 4: REST read telemetry
def read_latest(jwt: str, keys: list[str]) -> dict:
    """Ask CoreIOT for the latest values of some telemetry keys of ss-room-node."""
    r = requests.get(
        f"{BASE_URL}/api/plugins/telemetry/DEVICE/{ROOM_ID}/values/timeseries",
        params={"keys": ",".join(keys)},
        headers={"X-Authorization": f"Bearer {jwt}"},
        timeout=10,
    )
    r.raise_for_status()
    return r.json()


# ---------------------------------------------------------------- Block 5: main
if __name__ == "__main__":
    sent = {"temperature": round(random.uniform(25, 35), 1), "humidity": random.randint(50, 80)}
    send_telemetry(sent)

    time.sleep(2)  # give the server a moment to store it

    jwt = login()
    print("REST  : login OK")

    latest = read_latest(jwt, list(sent))
    for key, value in sent.items():
        got = latest.get(key, [{}])[0]
        same = str(got.get("value")) == str(value)
        print(f"REST  : {key:<12} sent={value:<6} read={got.get('value')!s:<6} {'OK' if same else 'MISMATCH'}")
