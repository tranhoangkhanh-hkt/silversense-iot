"""Family-friendly Telegram alerts + "room sensor offline" alarm (T12, T13). Safe to run again.

Run:  python coreiot/update_alerts.py          # test the scripts on CoreIOT, then save both rule chains
      python coreiot/update_alerts.py --test   # only test (prints sample messages, changes nothing)

What it changes:
1. One message builder (TBEL) for both rule chains: per alarm type, in plain English, with the value,
   the threshold, the time and what the family should do. A repeated SOS press says "again".
2. Alarm details carry the numbers the message needs (temperature, threshold, dose, minutes...).
3. Rule chain "SilverSense Room": Inactivity / Activity events of ss-room-node -> alarm
   "Room sensor offline" (MAJOR) + Telegram, cleared when the device is back.
4. ss-room-node server attribute inactivityTimeout = 60 s (CoreIOT default is much longer).
Secrets (bot token, chat id) stay in server attributes; this file never reads or prints them.
"""
import json
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "gateway" / ".env")
BASE = f"https://{os.environ['COREIOT_HOST']}"
H = {}
OFFLINE_ALARM = "Room sensor offline"
INACTIVITY_TIMEOUT_MS = 60_000

TELEGRAM_TEXT = r'''function clock(ms) {
  var t = ((ms / 1000) + 25200) % 86400;
  var h = Math.floor(t / 3600).intValue();
  var m = Math.floor((t % 3600) / 60).intValue();
  return (h < 10 ? "0" : "") + h + ":" + (m < 10 ? "0" : "") + m;
}
var d = msg.details != null ? msg.details : {};
var ts = msg.cleared == true && msg.clearTs != null && msg.clearTs > 0 ? msg.clearTs : msg.endTs;
var at = metadata.virtual_time != null ? metadata.virtual_time + " (home clock)" : clock(ts);
var repeat = metadata.isExistingAlarm == "true";
var type = msg.type;
var text;
if (msg.cleared == true) {
  if (type == "SOS") { text = "✅ SOS handled: the alarm was closed at " + at + "."; }
  else if (type == "High temperature") { text = "✅ Grandma's room has cooled down" + (d.temperature != null ? " (" + d.temperature + " °C)" : "") + ". The ceiling fan is off again."; }
  else if (type == "Routine anomaly (AI)") { text = "✅ AI: Grandma's routine looks normal again."; }
  else if (type == "Room sensor offline") { text = "✅ The room sensor is back online (" + at + ")."; }
  else { text = "✅ Resolved: " + type + " (" + at + ")."; }
} else if (type == "SOS") {
  text = repeat
    ? "🆘 SOS AGAIN at " + at + ": Grandma is still asking for help!\nPlease call her now."
    : "🆘 SOS: Grandma pressed the emergency button at " + at + ".\nPlease call her now, or ask a neighbour to check on her.";
} else if (type == "High temperature") {
  text = "🌡️ Grandma's room is too hot: " + d.temperature + " °C (limit " + d.threshold + " °C).\nThe ceiling fan was switched on automatically.";
} else if (type == "Pill missed") {
  text = "💊 Grandma has not taken her " + d.dose + " pills (more than " + metadata.shared_pill_window_min + " min late).\nA quick call to remind her may help.";
} else if (type == "Long bathroom stay") {
  text = "🚿 Grandma has been in the bathroom for " + d.minutes + " min (limit " + metadata.shared_bathroom_limit_min + " min).\nShe may have fallen. Please call her now.";
} else if (type == "Late wakeup") {
  text = "⏰ It is past " + metadata.shared_wakeup_limit + " and there is no movement at home yet.\nGrandma may still be asleep or unwell. Please check on her.";
} else if (type == "Routine anomaly (AI)") {
  text = "🧠 The AI noticed an unusual routine: " + d.info + "\n(anomaly score " + d.score + ", alert above 3)";
} else if (type == "Room sensor offline") {
  text = "📡 The room sensor has been offline since " + at + ".\nCheck the power plug or Wi-Fi at Grandma's home.";
} else {
  text = "⚠️ " + type + " (" + msg.severity + ") at " + at + ".";
}
text = text + "\n— SilverSense";
return {msg: {chat_id: metadata.ss_telegram_chat_id, text: text}, metadata: metadata, msgType: msgType};'''

# alarm details: what each alarm remembers (shown in the alarm table "details" and used by the text above)
DETAILS = {
    "High temperature alarm": 'return {temperature: msg.temperature, threshold: metadata.shared_temp_hot};',
    "Clear high temperature": 'return {temperature: msg.temperature};',
    "Pill missed alarm": 'return {dose: msg.pill_dose};',
    "Long bathroom stay alarm": 'return {minutes: Math.round(msg.bathroom_duration_s / 60.0).intValue()};',
    "Late wakeup alarm": 'return {};',
    "AI anomaly alarm": 'return {info: msg.anomaly_info, type: msg.anomaly_type, score: msg.anomaly_score};',
}
ONLINE_SWITCH = 'return msgType == "INACTIVITY_EVENT" ? ["Offline"] : ["Online"];'


def call(method, path, **kw):
    r = requests.request(method, BASE + path, headers=H, timeout=20, **kw)
    r.raise_for_status()
    return r.json() if r.text else None


def test_script(script: str, msg: dict, meta: dict) -> str:
    body = {"script": script, "scriptType": "update", "argNames": ["msg", "metadata", "msgType"],
            "msgType": "ALARM", "msg": json.dumps(msg), "metadata": meta}
    out = call("POST", "/api/ruleChain/testScript", params={"scriptLang": "TBEL"}, json=body)
    if out.get("error"):
        sys.exit(f"SCRIPT ERROR: {out['error']}")
    return json.loads(out["output"])["msg"]["text"]


def run_tests():
    now = 1796583960000
    meta = {"ss_telegram_chat_id": "1", "shared_pill_window_min": "30", "shared_bathroom_limit_min": "20",
            "shared_wakeup_limit": "08:00"}
    cases = [
        ({"type": "SOS", "severity": "CRITICAL", "cleared": False, "endTs": now, "details": {}}, {"isExistingAlarm": "false"}),
        ({"type": "SOS", "severity": "CRITICAL", "cleared": False, "endTs": now, "details": {}}, {"isExistingAlarm": "true"}),
        ({"type": "SOS", "severity": "CRITICAL", "cleared": True, "endTs": now, "clearTs": now, "details": {}}, {}),
        ({"type": "High temperature", "severity": "MAJOR", "cleared": False, "endTs": now, "details": {"temperature": 34.1, "threshold": "33"}}, {}),
        ({"type": "High temperature", "severity": "MAJOR", "cleared": True, "endTs": now, "details": {"temperature": 31.2}}, {}),
        ({"type": "Pill missed", "severity": "MAJOR", "cleared": False, "endTs": now, "details": {"dose": "12:00"}}, {"virtual_time": "12:31"}),
        ({"type": "Long bathroom stay", "severity": "CRITICAL", "cleared": False, "endTs": now, "details": {"minutes": 21}}, {"virtual_time": "08:24"}),
        ({"type": "Late wakeup", "severity": "MAJOR", "cleared": False, "endTs": now, "details": {}}, {"virtual_time": "08:00"}),
        ({"type": "Routine anomaly (AI)", "severity": "MAJOR", "cleared": False, "endTs": now,
          "details": {"info": "Unusually late wake-up (usually 06:27 ± 11 min), z = 4.2", "score": 4.2}}, {}),
        ({"type": "Room sensor offline", "severity": "MAJOR", "cleared": False, "endTs": now, "details": {}}, {}),
    ]
    for alarm, extra in cases:
        print("-", test_script(TELEGRAM_TEXT, alarm, meta | extra).replace("\n", " | "))


def chain(name: str):
    chains = call("GET", "/api/ruleChains", params={"pageSize": 100, "page": 0})["data"]
    rc = next(c for c in chains if c["name"] == name)
    return call("GET", f"/api/ruleChain/{rc['id']['id']}/metadata")


def node(meta, name):
    return next(i for i, n in enumerate(meta["nodes"]) if n["name"] == name)


def connect(meta, a, b, rel):
    if not any(c["fromIndex"] == a and c["toIndex"] == b and c["type"] == rel for c in meta["connections"]):
        meta["connections"].append({"fromIndex": a, "toIndex": b, "type": rel})


def add_node(meta, template_idx, name, config, x, y) -> int:
    """Add a node copied from an existing one of the same type (keeps type/version), unless it exists."""
    for i, n in enumerate(meta["nodes"]):
        if n["name"] == name:
            n["configuration"].update(config)
            return i
    tpl = meta["nodes"][template_idx]
    meta["nodes"].append({"type": tpl["type"], "name": name, "debugSettings": tpl.get("debugSettings"),
                          "singletonMode": tpl.get("singletonMode", False), "queueName": tpl.get("queueName"),
                          "configurationVersion": tpl.get("configurationVersion", 0),
                          "configuration": json.loads(json.dumps(tpl["configuration"])) | config,
                          "additionalInfo": {"description": "", "layoutX": x, "layoutY": y}})
    return len(meta["nodes"]) - 1


def set_details(meta):
    for n in meta["nodes"]:
        if n["name"] in DETAILS:
            n["configuration"]["scriptLang"] = "TBEL"
            n["configuration"]["alarmDetailsBuildTbel"] = DETAILS[n["name"]]


def update_room():
    meta = chain("SilverSense Room")
    set_details(meta)
    tg = node(meta, "Build Telegram message")
    meta["nodes"][tg]["configuration"]["tbelScript"] = TELEGRAM_TEXT
    switch = node(meta, "Message Type Switch")
    get_tpl = node(meta, "Get thresholds")
    js_switch_tpl = node(meta, "Temperature level")
    create_tpl, clear_tpl = node(meta, "SOS alarm"), node(meta, "Clear high temperature")

    getter = add_node(meta, get_tpl, "Get Telegram settings (online)", {
        "serverAttributeNames": ["telegram_token", "telegram_chat_id"], "sharedAttributeNames": [],
        "clientAttributeNames": [], "latestTsKeyNames": []}, 1000, 600)
    online = add_node(meta, js_switch_tpl, "Online or offline?", {"scriptLang": "TBEL", "tbelScript": ONLINE_SWITCH}, 1250, 600)
    create = add_node(meta, create_tpl, "Room offline alarm", {
        "alarmType": OFFLINE_ALARM, "severity": "MAJOR", "scriptLang": "TBEL", "alarmDetailsBuildTbel": "return {};",
        "useMessageAlarmData": False, "overwriteAlarmDetails": False}, 1500, 550)
    clear = add_node(meta, clear_tpl, "Clear room offline", {
        "alarmType": OFFLINE_ALARM, "scriptLang": "TBEL", "alarmDetailsBuildTbel": "return {};"}, 1500, 650)
    connect(meta, switch, getter, "Inactivity Event")
    connect(meta, switch, getter, "Activity Event")
    connect(meta, getter, online, "Success")
    connect(meta, online, create, "Offline")
    connect(meta, online, clear, "Online")
    connect(meta, create, tg, "Created")
    connect(meta, clear, tg, "Cleared")
    call("POST", "/api/ruleChain/metadata", json=meta)
    print("saved rule chain: SilverSense Room")


def update_gateway():
    meta = chain("SilverSense Gateway")
    set_details(meta)
    meta["nodes"][node(meta, "Build Telegram message")]["configuration"]["tbelScript"] = TELEGRAM_TEXT
    getter = meta["nodes"][node(meta, "Get Telegram settings")]["configuration"]
    getter["sharedAttributeNames"] = ["pill_window_min", "bathroom_limit_min", "wakeup_limit"]
    getter["latestTsKeyNames"] = ["virtual_time"]
    call("POST", "/api/ruleChain/metadata", json=meta)
    print("saved rule chain: SilverSense Gateway")


def main():
    r = requests.post(f"{BASE}/api/auth/login", timeout=10, json={
        "username": os.environ["COREIOT_USERNAME"], "password": os.environ["COREIOT_PASSWORD"]})
    r.raise_for_status()
    H["X-Authorization"] = f"Bearer {r.json()['token']}"
    run_tests()
    if "--test" in sys.argv:
        return
    update_room()
    update_gateway()
    room = call("GET", "/api/tenant/devices", params={"deviceName": "ss-room-node"})["id"]["id"]
    call("POST", f"/api/plugins/telemetry/DEVICE/{room}/attributes/SERVER_SCOPE",
         json={"inactivityTimeout": INACTIVITY_TIMEOUT_MS})
    print(f"ss-room-node inactivityTimeout = {INACTIVITY_TIMEOUT_MS // 1000} s")


if __name__ == "__main__":
    main()
