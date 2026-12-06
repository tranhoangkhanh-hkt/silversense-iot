"""K7 setup on CoreIOT for ss-gateway (run once; safe to run again):

1. Shared attributes of ss-gateway (contracts §4) - only the missing ones, your dashboard changes are kept.
2. Copy telegram_token / telegram_chat_id (server attributes) from ss-room-node to ss-gateway,
   so the gateway's alarms can be sent to Telegram too. Secrets stay on the server, never printed.
3. Rule chain "SilverSense Gateway": save telemetry, deliver RPCs, and turn gateway events
   (pill_missed, bathroom_alert, late_wakeup) into alarms + Telegram;
   AI verdict (anomaly_type, K9): create "Routine anomaly (AI)" alarm, clear it when back to "none".
4. Use that rule chain for device profile ss-gateway.

Run:  python coreiot/setup_gateway.py
then: python coreiot/update_alerts.py   (final English alarm details + Telegram texts for both rule chains)
"""
import json
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "gateway" / ".env")
BASE = f"https://{os.environ['COREIOT_HOST']}"
CHAIN_NAME = "SilverSense Gateway"

DEFAULT_SHARED = {"demo_mode": False, "time_scale": 120, "pill_schedule": "07:00,12:00,19:00",
                  "pill_window_min": 30, "bathroom_limit_min": 20, "wakeup_limit": "08:00"}

EVENT_SWITCH = """var out = [];
if (msg.pill_missed == 1) { out.add("Pill missed"); }
if (msg.bathroom_alert == 1) { out.add("Long bathroom"); }
if (msg.late_wakeup == 1) { out.add("Late wakeup"); }
if (msg.anomaly_type != null) {
  if (msg.anomaly_type == "none") { out.add("AI normal"); } else { out.add("AI anomaly"); }
}
return out;"""

AI_ALARM = "Routine anomaly (AI)"
AI_DETAILS = 'return {info: "AI: " + msg.anomaly_info + " (" + msg.anomaly_type + ", điểm " + msg.anomaly_score + ")"};'

TELEGRAM_TEXT = """var text;
if (msg.cleared == true) {
  text = "✅ SilverSense: " + msg.type + " đã hết\\nThiết bị: " + metadata.deviceName;
} else {
  var icon = msg.severity == "CRITICAL" ? "🚨" : "⚠️";
  text = icon + " SilverSense: " + msg.type + " (" + msg.severity + ")\\nThiết bị: " + metadata.deviceName;
}
if (msg.details != null && msg.details.info != null) { text = text + "\\n" + msg.details.info; }
return {msg: {chat_id: metadata.ss_telegram_chat_id, text: text}, metadata: metadata, msgType: msgType};"""

# (switch relation, alarm type, severity, details script) - details are shown in the alarm and the Telegram text
ALARMS = [
    ("Pill missed", "Pill missed", "MAJOR", 'return {info: "Liều " + msg.pill_dose + " chưa uống"};'),
    ("Long bathroom", "Long bathroom stay", "CRITICAL",
     'return {info: "Ở nhà tắm quá lâu: " + msg.bathroom_duration_s + " s (giờ ảo)"};'),
    ("Late wakeup", "Late wakeup", "MAJOR", 'return {info: "Chưa thấy cử động trước giờ dậy"};'),
]


class Api:
    def __init__(self):
        r = requests.post(f"{BASE}/api/auth/login", timeout=10, json={
            "username": os.environ["COREIOT_USERNAME"], "password": os.environ["COREIOT_PASSWORD"]})
        r.raise_for_status()
        self.h = {"X-Authorization": f"Bearer {r.json()['token']}"}

    def get(self, path, **params):
        r = requests.get(BASE + path, headers=self.h, params=params, timeout=10)
        r.raise_for_status()
        return r.json() if r.text else None

    def post(self, path, body):
        r = requests.post(BASE + path, headers=self.h, json=body, timeout=10)
        r.raise_for_status()
        return r.json() if r.text else None


def node(rule_type, name, config, x, y):
    return {"type": f"org.thingsboard.rule.engine.{rule_type}", "name": name, "configuration": config,
            "debugMode": False, "additionalInfo": {"description": "", "layoutX": x, "layoutY": y}}


def build_chain_metadata() -> tuple[list, list]:
    """Nodes are copied from the exported SilverSense Room chain where possible (same proven configs)."""
    room = json.loads((ROOT / "coreiot" / "rulechain_silversense_room.json").read_text(encoding="utf-8"))
    by_name = {n["name"]: n for n in room["metadata"]["nodes"]}
    cfg = lambda name: by_name[name]["configuration"]
    alarm_cfg = cfg("SOS alarm")

    nodes = [
        node("filter.TbMsgTypeSwitchNode", "Message Type Switch", cfg("Message Type Switch"), 300, 150),  # 0
        node("telemetry.TbMsgTimeseriesNode", "Save Timeseries", cfg("Save Timeseries"), 600, 50),        # 1
        node("telemetry.TbMsgAttributesNode", "Save Attributes", cfg("Save Attributes"), 600, 150),       # 2
        node("rpc.TbSendRPCRequestNode", "RPC Call Request", cfg("RPC Call Request"), 600, 250),          # 3
        node("metadata.TbGetAttributesNode", "Get Telegram settings", {                                   # 4
            "tellFailureIfAbsent": False, "fetchTo": "METADATA", "clientAttributeNames": [],
            "sharedAttributeNames": [], "serverAttributeNames": ["telegram_token", "telegram_chat_id"],
            "latestTsKeyNames": [], "getLatestValueWithTs": False}, 900, 50),
        node("filter.TbJsSwitchNode", "Gateway event", {"scriptLang": "TBEL", "tbelScript": EVENT_SWITCH,  # 5
                                                         "jsScript": "return [];"}, 1200, 50),
    ]
    connections = [
        {"fromIndex": 0, "toIndex": 1, "type": "Post telemetry"},
        {"fromIndex": 0, "toIndex": 2, "type": "Post attributes"},
        {"fromIndex": 0, "toIndex": 3, "type": "RPC Request to Device"},
        {"fromIndex": 1, "toIndex": 4, "type": "Success"},
        {"fromIndex": 4, "toIndex": 5, "type": "Success"},
    ]
    telegram_text = len(nodes) + len(ALARMS)
    for i, (relation, alarm_type, severity, details) in enumerate(ALARMS):
        config = {**alarm_cfg, "alarmType": alarm_type, "severity": severity, "alarmDetailsBuildTbel": details}
        nodes.append(node("action.TbCreateAlarmNode", f"{alarm_type} alarm", config, 1500, 50 + i * 100))
        idx = len(nodes) - 1
        connections += [{"fromIndex": 5, "toIndex": idx, "type": relation},
                        {"fromIndex": idx, "toIndex": telegram_text, "type": "Created"},
                        {"fromIndex": idx, "toIndex": telegram_text, "type": "Updated"}]
    # AI verdict: one alarm, created when the type leaves "none" and cleared when it returns.
    # Only "Created"/"Cleared" go to Telegram (not "Updated"), so a changing score does not spam the family.
    ai_cfg = {**alarm_cfg, "alarmType": AI_ALARM, "severity": "MAJOR", "alarmDetailsBuildTbel": AI_DETAILS}
    nodes.append(node("action.TbCreateAlarmNode", "AI anomaly alarm", ai_cfg, 1500, 50 + len(ALARMS) * 100))
    ai_create = len(nodes) - 1
    nodes.append(node("action.TbClearAlarmNode", "Clear AI anomaly",
                      {**cfg("Clear high temperature"), "alarmType": AI_ALARM}, 1500, 50 + (len(ALARMS) + 1) * 100))
    ai_clear = len(nodes) - 1
    telegram_text = len(nodes)
    for c in connections:                                   # Telegram node index moved by the 2 new nodes
        if c["toIndex"] == telegram_text - 2:
            c["toIndex"] = telegram_text
    connections += [{"fromIndex": 5, "toIndex": ai_create, "type": "AI anomaly"},
                    {"fromIndex": ai_create, "toIndex": telegram_text, "type": "Created"},
                    {"fromIndex": 5, "toIndex": ai_clear, "type": "AI normal"},
                    {"fromIndex": ai_clear, "toIndex": telegram_text, "type": "Cleared"}]
    nodes.append(node("transform.TbTransformMsgNode", "Build Telegram message",
                      {"scriptLang": "TBEL", "tbelScript": TELEGRAM_TEXT,
                       "jsScript": "return {msg: msg, metadata: metadata, msgType: msgType};"}, 1800, 150))
    nodes.append(node("rest.TbRestApiCallNode", "Send Telegram", cfg("Send Telegram"), 2100, 150))
    connections.append({"fromIndex": telegram_text, "toIndex": telegram_text + 1, "type": "Success"})
    return nodes, connections


def main():
    api = Api()
    gw = api.get("/api/tenant/devices", deviceName="ss-gateway")
    gw_id, room_id = gw["id"]["id"], os.environ["ROOM_NODE_DEVICE_ID"]

    # 1. shared attributes (only missing keys)
    existing = {a["key"] for a in api.get(f"/api/plugins/telemetry/DEVICE/{gw_id}/values/attributes/SHARED_SCOPE")}
    missing = {k: v for k, v in DEFAULT_SHARED.items() if k not in existing}
    if missing:
        api.post(f"/api/plugins/telemetry/DEVICE/{gw_id}/attributes/SHARED_SCOPE", missing)
    print(f"1. shared attributes on ss-gateway: added {sorted(missing) or 'nothing (all present)'}")

    # 2. telegram settings: room-node -> gateway (server scope, values not printed)
    room_attrs = api.get(f"/api/plugins/telemetry/DEVICE/{room_id}/values/attributes/SERVER_SCOPE",
                         keys="telegram_token,telegram_chat_id")
    telegram = {a["key"]: a["value"] for a in room_attrs}
    if len(telegram) == 2:
        api.post(f"/api/plugins/telemetry/DEVICE/{gw_id}/attributes/SERVER_SCOPE", telegram)
        print("2. telegram_token + telegram_chat_id copied to ss-gateway (server attributes)")
    else:
        print("2. WARNING: ss-room-node has no Telegram attributes; run gateway/telegram_setup.py first")

    # 3. rule chain (create once, then always overwrite its nodes)
    chains = api.get("/api/ruleChains", pageSize=100, page=0, textSearch=CHAIN_NAME)["data"]
    chain = next((c for c in chains if c["name"] == CHAIN_NAME), None) \
        or api.post("/api/ruleChain", {"name": CHAIN_NAME, "type": "CORE", "debugMode": False})
    nodes, connections = build_chain_metadata()
    api.post("/api/ruleChain/metadata", {"ruleChainId": chain["id"], "firstNodeIndex": 0,
                                         "nodes": nodes, "connections": connections})
    print(f"3. rule chain '{CHAIN_NAME}': {len(nodes)} nodes, {len(connections)} connections")

    # 4. device profile ss-gateway -> this rule chain
    profile_id = gw["deviceProfileId"]["id"]
    profile = api.get(f"/api/deviceProfile/{profile_id}")
    profile["defaultRuleChainId"] = chain["id"]
    api.post("/api/deviceProfile", profile)
    print("next: python coreiot/update_alerts.py  (final alert texts)")
    print(f"4. device profile '{profile['name']}' now uses rule chain '{CHAIN_NAME}'")


if __name__ == "__main__":
    main()
