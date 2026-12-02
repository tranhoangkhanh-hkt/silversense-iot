"""Demo remote control: send demo commands to the running gateway (through CoreIOT, like a dashboard button).

  python gateway/demo.py speed 120     # time runs 120x faster (1 real second = 2 virtual minutes)
  python gateway/demo.py jump 06:55    # jump forward to 06:55
  python gateway/demo.py speed 1       # normal speed again

gateway/main.py must be running. K8 turns these into buttons on the web UI / dashboard.
"""
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))
BASE = f"https://{os.environ['COREIOT_HOST']}"

COMMANDS = {"speed": lambda v: ("setTimeScale", {"scale": float(v)}),
            "jump": lambda v: ("demoJump", {"hhmm": v})}

if len(sys.argv) != 3 or sys.argv[1] not in COMMANDS:
    sys.exit(__doc__)
method, params = COMMANDS[sys.argv[1]](sys.argv[2])

login = requests.post(f"{BASE}/api/auth/login", timeout=10, json={
    "username": os.environ["COREIOT_USERNAME"], "password": os.environ["COREIOT_PASSWORD"]})
login.raise_for_status()
headers = {"X-Authorization": f"Bearer {login.json()['token']}"}
gateway_id = requests.get(f"{BASE}/api/tenant/devices", params={"deviceName": "ss-gateway"},
                          headers=headers, timeout=10).json()["id"]["id"]
r = requests.post(f"{BASE}/api/rpc/twoway/{gateway_id}", json={"method": method, "params": params},
                  headers=headers, timeout=15)
if r.ok:
    print(f"OK  {method} {params} -> gateway says {r.json()}")
else:
    print(f"FAILED HTTP {r.status_code}: is gateway/main.py running? {r.text[:200]}")
