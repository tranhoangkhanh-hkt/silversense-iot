"""Export SilverSense rule chains and dashboards from CoreIOT into this folder (JSON, importable in the UI).

Run:  python coreiot/export_config.py
Exports every rule chain / dashboard whose name starts with "SilverSense".
Secrets (Telegram token, chat id) are stored as device server attributes, NOT in these files.
"""
import json
import os
import re
from pathlib import Path

import requests
from dotenv import load_dotenv

HERE = Path(__file__).resolve().parent
load_dotenv(HERE.parent / "gateway" / ".env")
BASE_URL = f"https://{os.environ['COREIOT_HOST']}"
PREFIX = "SilverSense"


def login() -> dict:
    """Log in with the tenant account and return the auth header for later calls."""
    r = requests.post(f"{BASE_URL}/api/auth/login", timeout=10, json={
        "username": os.environ["COREIOT_USERNAME"], "password": os.environ["COREIOT_PASSWORD"]})
    r.raise_for_status()
    return {"X-Authorization": f"Bearer {r.json()['token']}"}


def slug(name: str) -> str:
    """'SilverSense – Family' -> 'silversense_family' (safe file name)."""
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def export_rule_chains(h: dict):
    """Save each SilverSense rule chain in the same {ruleChain, metadata} format as the UI export."""
    chains = requests.get(f"{BASE_URL}/api/ruleChains", params={"pageSize": 100, "page": 0},
                          headers=h, timeout=10).json()["data"]
    for rc in (c for c in chains if c["name"].startswith(PREFIX)):
        meta = requests.get(f"{BASE_URL}/api/ruleChain/{rc['id']['id']}/metadata", headers=h, timeout=10).json()
        for node in meta["nodes"]:          # server-specific ids are not needed for import
            for key in ("id", "ruleChainId", "createdTime"):
                node.pop(key, None)
        meta.pop("ruleChainId", None)
        out = {
            "ruleChain": {k: rc.get(k) for k in ("name", "type", "root", "debugMode", "configuration", "additionalInfo")}
            | {"firstRuleNodeId": None, "root": False},
            "metadata": meta,
        }
        write(f"rulechain_{slug(rc['name'])}.json", out)


def export_dashboards(h: dict):
    """Save each SilverSense dashboard (full configuration: widgets, aliases, layout)."""
    page = requests.get(f"{BASE_URL}/api/tenant/dashboards", params={"pageSize": 100, "page": 0, "textSearch": PREFIX},
                        headers=h, timeout=10).json()["data"]
    for d in page:
        full = requests.get(f"{BASE_URL}/api/dashboard/{d['id']['id']}", headers=h, timeout=10).json()
        for key in ("id", "tenantId", "createdTime", "assignedCustomers", "externalId", "version"):
            full.pop(key, None)
        write(f"dashboard_{slug(d['title'])}.json", full)


def write(filename: str, data: dict):
    path = HERE / filename
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"exported {path.relative_to(HERE.parent)}")


if __name__ == "__main__":
    headers = login()
    export_rule_chains(headers)
    export_dashboards(headers)
