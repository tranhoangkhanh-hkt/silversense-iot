"""Clear every active alarm of the 3 SilverSense devices (reset between demo takes). Safe to run again.

Run:  python coreiot/clear_alarms.py          # clear all active alarms
      python coreiot/clear_alarms.py --list   # only list them, change nothing

Why: "Created" alarms send Telegram only when they are NEW. If an alarm from the last take is still
active, the next take only updates it and no Telegram message is sent.
"""
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "gateway" / ".env")
BASE = f"https://{os.environ['COREIOT_HOST']}"
DEVICES = ["ss-room-node", "ss-gateway", "ss-actuator-node"]


def main():
    only_list = "--list" in sys.argv
    login = requests.post(f"{BASE}/api/auth/login", timeout=10, json={
        "username": os.environ["COREIOT_USERNAME"], "password": os.environ["COREIOT_PASSWORD"]})
    login.raise_for_status()
    h = {"X-Authorization": f"Bearer {login.json()['token']}"}
    total = 0
    for name in DEVICES:
        r = requests.get(f"{BASE}/api/tenant/devices", params={"deviceName": name}, headers=h, timeout=10)
        if not r.ok:
            print(f"{name}: not found")
            continue
        dev_id = r.json()["id"]["id"]
        alarms = requests.get(f"{BASE}/api/alarm/DEVICE/{dev_id}", headers=h, timeout=10, params={
            "searchStatus": "ACTIVE", "pageSize": 100, "page": 0}).json()["data"]
        for a in alarms:
            print(f"{name}: {a['type']} ({a['severity']})" + ("" if only_list else " -> cleared"))
            if not only_list:
                requests.post(f"{BASE}/api/alarm/{a['id']['id']}/clear", headers=h, timeout=10).raise_for_status()
            total += 1
    print(f"{total} active alarm(s)" + (" listed" if only_list else " cleared"))


if __name__ == "__main__":
    main()
