"""Build the "SilverSense - Family" dashboard on CoreIOT from code (T11), and share it by public link.

Run:  python coreiot/build_dashboard.py            # rebuild widgets + layout
      python coreiot/build_dashboard.py --public   # also make it public and print the link

Why code instead of clicking: the dashboard can be rebuilt identically at any time, and the
design is reviewable in git. Widget styles are cloned from widgets that were configured in the UI
(value card, chart, slider, switch, alarm table); only titles, keys and positions are set here.

Layout (24 columns):
  header ............................................................ (2 rows)
  6 value cards: temperature, humidity, light, bathroom distance, activity, AI score
  chart temperature & humidity            | chart light level
  home status | daily insight (AI)        | controls: bedside fan, ceiling fan, night light, pill, greeting
  alarms of all 3 devices                 | activity per virtual hour
"""
import copy
import json
import os
import sys
import uuid
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / "gateway" / ".env")
BASE = f"https://{os.environ['COREIOT_HOST']}"
TITLE = "SilverSense - Family"
TEMPLATE_FILE = ROOT / "coreiot" / "dashboard_silversense_family.json"   # widget styles to clone

H = {}


def call(method: str, path: str, **kw):
    r = requests.request(method, BASE + path, headers=H, timeout=20, **kw)
    r.raise_for_status()
    return r.json() if r.text else None


def login():
    r = requests.post(f"{BASE}/api/auth/login", timeout=10, json={
        "username": os.environ["COREIOT_USERNAME"], "password": os.environ["COREIOT_PASSWORD"]})
    r.raise_for_status()
    H["X-Authorization"] = f"Bearer {r.json()['token']}"


def device_id(name: str) -> str:
    return call("GET", "/api/tenant/devices", params={"deviceName": name})["id"]["id"]


def widget_default(fqn: str, search: str) -> dict:
    """Default config of a widget type that is not on the template dashboard yet."""
    found = call("GET", "/api/widgetTypes", params={"pageSize": 50, "page": 0, "textSearch": search})["data"]
    wt = call("GET", f"/api/widgetType/{next(w for w in found if w['fqn'] == fqn)['id']['id']}")
    return json.loads(wt["descriptor"]["defaultConfig"])


# ---------------------------------------------------------------- aliases
def single(alias: str, dev_id: str) -> dict:
    return {"id": str(uuid.uuid4()), "alias": alias, "filter": {
        "type": "singleEntity", "resolveMultiple": False,
        "singleEntity": {"entityType": "DEVICE", "id": dev_id}}}


def entity_list(alias: str, ids: list) -> dict:
    return {"id": str(uuid.uuid4()), "alias": alias, "filter": {
        "type": "entityList", "resolveMultiple": True, "entityType": "DEVICE", "entityList": ids}}


def key(name: str, label: str, ktype: str = "timeseries", color: str = "#2196f3", **extra) -> dict:
    return {"name": name, "type": ktype, "label": label, "color": color, "settings": {}, **extra}


def source(alias: dict, keys: list) -> dict:
    return {"type": "entity", "name": "", "entityAliasId": alias["id"], "dataKeys": keys,
            "alarmFilterConfig": {"statusList": ["ACTIVE"]}}


# ---------------------------------------------------------------- markdown (HTML) cards
HELPERS = r"""
var row = function (name) { for (var i = 0; i < data.length; i++) { if (data[i].entityName === name) return data[i]; } return {}; };
var has = function (x) { return x !== undefined && x !== null && x !== ''; };
var on = function (x) { return x === true || x === 'true' || x === 1 || x === '1'; };
var pill = function (ok, yes, no) {
  return '<span style="padding:2px 10px;border-radius:12px;font-weight:600;background:' +
    (ok ? '#e8f5e9;color:#2e7d32' : '#eceff1;color:#546e7a') + '">' + (ok ? yes : no) + '</span>';
};
var warn = function (text) { return '<span style="padding:2px 10px;border-radius:12px;font-weight:600;background:#ffebee;color:#c62828">' + text + '</span>'; };
"""

HEADER_FN = HELPERS + r"""
var g = row('ss-gateway');
var clock = has(g['Clock']) ? g['Clock'] : '--:--';
return '<div style="display:flex;justify-content:space-between;align-items:center;height:100%;padding:0 20px;' +
  'background:linear-gradient(90deg,#3949ab,#5c6bc0);color:#fff;border-radius:6px">' +
  '<div><div style="font-size:24px;font-weight:600">🏡 SilverSense · Grandma\'s home</div>' +
  '<div style="opacity:.85;font-size:13px">Privacy-first care: no camera · no microphone · no wearable</div></div>' +
  '<div style="text-align:right"><div style="font-size:12px;opacity:.85">Home clock</div>' +
  '<div style="font-size:28px;font-weight:600">' + clock + '</div></div></div>';
"""

STATUS_FN = HELPERS + r"""
var r = row('ss-room-node'), a = row('ss-actuator-node'), g = row('ss-gateway');
var fw = has(r['Firmware']) ? 'v' + r['Firmware'] : '—';
var dist = has(r['Distance']) ? Math.round(parseFloat(r['Distance'])) + ' cm' : '—';
var lines = [
  ['Room sensor node', pill(on(r['Online']), '● Online', '● Offline')],
  ['Home gateway', pill(on(g['Online']), '● Online', '● Offline')],
  ['Movement', pill(on(r['Motion']), '🚶 Detected', 'No movement')],
  ['Bathroom', on(r['Bathroom']) ? warn('🚿 Occupied') : pill(false, '', 'Free')],
  ['Bathroom sensor', dist],
  ['Bedside fan', (has(r['Bedside fan']) ? r['Bedside fan'] : 0) + ' %'],
  ['Ceiling fan (relay 1)', pill(on(a['Ceiling fan']), 'ON', 'OFF')],
  ['Night light (relay 2)', pill(on(a['Night light']), 'ON', 'OFF')],
  ['Room firmware', fw]
];
var html = '<table style="width:100%;border-collapse:collapse;font-size:14px">';
for (var i = 0; i < lines.length; i++) {
  html += '<tr style="border-bottom:1px solid #eee"><td style="padding:7px 4px;color:#555">' + lines[i][0] +
          '</td><td style="padding:7px 4px;text-align:right">' + lines[i][1] + '</td></tr>';
}
return html + '</table>';
"""

INSIGHT_FN = HELPERS + r"""
var g = row('ss-gateway');
var type = has(g['AI verdict']) ? g['AI verdict'] : 'none';
var score = has(g['AI score']) ? parseFloat(g['AI score']).toFixed(1) : '—';
var verdict = type === 'none' ? pill(true, '✅ Normal routine', '') : warn('⚠️ ' + String(type).replace('_', ' '));
var info = has(g['AI reason']) && type !== 'none' ? '<div style="margin:8px 0;padding:8px 10px;background:#fff8e1;border-left:4px solid #ffa000;font-size:13px">' + g['AI reason'] + '</div>' : '';
var rows = [
  ['Woke up at', has(g['Wake-up']) ? g['Wake-up'] : 'not yet'],
  ['Movements this hour', has(g['Activity']) ? g['Activity'] : '—'],
  ['Last bathroom visit', has(g['Bathroom time']) ? Math.round(parseFloat(g['Bathroom time']) / 60) + ' min' : '—'],
  ['Last missed pill', has(g['Missed dose']) ? g['Missed dose'] : 'none'],
  ['Anomaly score (alert > 3)', score]
];
var html = '<div style="font-size:14px"><div style="margin-bottom:6px">' + verdict + '</div>' + info +
  '<table style="width:100%;border-collapse:collapse">';
for (var i = 0; i < rows.length; i++) {
  html += '<tr style="border-bottom:1px solid #eee"><td style="padding:6px 4px;color:#555">' + rows[i][0] +
          '</td><td style="padding:6px 4px;text-align:right;font-weight:600">' + rows[i][1] + '</td></tr>';
}
html += '</table>';
if (has(g['Summary'])) {
  html += '<div style="margin-top:10px;color:#444;font-size:13px;white-space:pre-line"><b>Today:</b> ' + g['Summary'] + '</div>';
}
return html + '</div>';
"""


def main():
    login()
    tpl = json.loads(TEMPLATE_FILE.read_text(encoding="utf-8"))
    by_type = {}
    for w in tpl["configuration"]["widgets"].values():
        by_type.setdefault(w["typeFullFqn"], w)

    ids = {n: device_id(n) for n in ("ss-room-node", "ss-gateway", "ss-actuator-node")}
    room, gw, act = (single("Room", ids["ss-room-node"]), single("Gateway", ids["ss-gateway"]),
                     single("Actuator", ids["ss-actuator-node"]))
    every = entity_list("All SilverSense devices", list(ids.values()))
    aliases = {a["id"]: a for a in (room, gw, act, every)}

    widgets, layout = {}, {}

    def place(fqn: str, wtype: str, config: dict, col, row_, sx, sy):
        wid = str(uuid.uuid4())
        widgets[wid] = {"typeFullFqn": fqn, "type": wtype, "sizeX": sx, "sizeY": sy, "row": row_, "col": col,
                        "id": wid, "config": config}
        layout[wid] = {"sizeX": sx, "sizeY": sy, "row": row_, "col": col}

    def clone(fqn: str) -> dict:
        return copy.deepcopy(by_type[fqn]["config"])

    markdown_default = widget_default("cards.markdown_card", "markdown")

    def markdown(title: str, fn: str, sources: list, col, row_, sx, sy, show_title=True):
        c = copy.deepcopy(markdown_default)
        c.update(title=title, showTitle=show_title, datasources=sources, enableFullscreen=False)
        c["settings"].update(useMarkdownTextFunction=True, markdownTextFunction=fn, applyDefaultMarkdownStyle=False)
        if not show_title:
            c.update(backgroundColor="rgba(0,0,0,0)", dropShadow=False, padding="0px")
        else:
            c["padding"] = "8px 14px"
        place("system.cards.markdown_card", "latest", c, col, row_, sx, sy)

    # ---- header
    markdown("SilverSense", HEADER_FN, [source(gw, [key("virtual_time", "Clock")])], 0, 0, 24, 2, show_title=False)

    # ---- value cards
    cards = [
        (room, "temperature", "Temperature", "°C", 1, "thermostat", "#e65100"),
        (room, "humidity", "Humidity", "%", 0, "water_drop", "#1565c0"),
        (room, "light", "Light level", "%", 0, "light_mode", "#f9a825"),
        (room, "distance_cm", "Bathroom sensor", "cm", 0, "straighten", "#00897b"),
        (gw, "activity_level", "Movements / hour", "", 0, "directions_walk", "#6a1b9a"),
        (gw, "anomaly_score", "AI anomaly score", "", 1, "psychology", "#c62828"),
    ]
    for i, (alias, k, label, units, dec, icon, color) in enumerate(cards):
        c = clone("system.cards.value_card")
        c["datasources"] = [source(alias, [key(k, label, color=color)])]
        c.update(title=label, units=units, decimals=dec)
        c["settings"].update(icon=icon)
        c["settings"]["iconColor"]["color"] = color
        place("system.cards.value_card", "latest", c, i * 4, 2, 4, 3)

    # ---- charts
    chart_tpl = by_type["system.time_series_chart"]["config"]
    tpl_key = chart_tpl["datasources"][0]["dataKeys"][0]

    def chart_key(name, label, color, units, dec):
        k = copy.deepcopy(tpl_key)
        k.update(name=name, label=label, color=color, units=units, decimals=dec)
        return k

    c = clone("system.time_series_chart")
    c["datasources"] = [source(room, [chart_key("temperature", "Temperature", "#e65100", "°C", 1),
                                      chart_key("humidity", "Humidity", "#1565c0", "%", 0)])]
    c["title"] = "Temperature & humidity (last hour)"
    c["showTitle"] = True
    place("system.time_series_chart", "timeseries", c, 0, 5, 12, 6)

    c = clone("system.time_series_chart")
    c["datasources"] = [source(room, [chart_key("light", "Light level", "#f9a825", "%", 0),
                                      chart_key("bedside_fan", "Bedside fan", "#00897b", "%", 0)])]
    c["title"] = "Light level & bedside fan (last hour)"
    c["showTitle"] = True
    place("system.time_series_chart", "timeseries", c, 12, 5, 12, 6)

    # ---- home status + AI insight
    markdown("🏠 Home status", STATUS_FN, [
        source(room, [key("active", "Online", "attribute"), key("motion", "Motion"),
                      key("bathroom_occupied", "Bathroom"), key("distance_cm", "Distance"),
                      key("bedside_fan", "Bedside fan"), key("current_fw_version", "Firmware")]),
        source(act, [key("ceiling_fan", "Ceiling fan"), key("night_light", "Night light")]),
        source(gw, [key("active", "Online", "attribute")]),
    ], 0, 11, 8, 8)
    markdown("🧠 Daily insight (AI on the gateway)", INSIGHT_FN, [
        source(gw, [key("anomaly_type", "AI verdict"), key("anomaly_score", "AI score"),
                    key("anomaly_info", "AI reason"), key("wakeup_time", "Wake-up"),
                    key("activity_level", "Activity"), key("bathroom_duration_s", "Bathroom time"),
                    key("pill_dose", "Missed dose"), key("daily_summary", "Summary")]),
    ], 8, 11, 9, 8)

    # ---- controls (remote control for the family, T11)
    c = clone("system.slider")
    c["title"] = "🌬️ Bedside fan (mini fan, %)"
    c["targetDevice"] = {"type": "entity", "entityAliasId": room["id"]}
    place("system.slider", "rpc", c, 17, 11, 7, 3)
    for label, k, method, icon, row_ in (("Ceiling fan · relay 1", "ceiling_fan", "setCeilingFan", "mdi:ceiling-fan", 14),
                                         ("Night light · relay 2", "night_light", "setNightLight", "mdi:lightbulb-night", 15)):
        c = clone("system.single_switch")
        s = c["settings"]
        s["initialState"]["getTimeSeries"]["key"] = k
        s["onUpdateState"]["executeRpc"]["method"] = method
        s["offUpdateState"]["executeRpc"]["method"] = method
        s.update(label=label, showIcon=True, icon=icon, showOnLabel=True, showOffLabel=True)
        c["title"] = label
        c["targetDevice"] = {"type": "entity", "entityAliasId": act["id"]}
        place("system.single_switch", "rpc", c, 17, row_, 7, 1)

    rpc_default = widget_default("control_widgets.rpcbutton", "rpc button")
    for text, method, params, row_ in (("💊 Dispense pill now", "dispensePill", {}, 16),
                                        ("💬 Send a hello to the LCD", "showMessage",
                                         {"l1": "Hi Grandma!", "l2": "Love, family <3"}, 17),
                                        ("🟢 Status light: all good", "setStatus", {"color": "green"}, 18)):
        c = copy.deepcopy(rpc_default)
        c["settings"].update(buttonText=text, methodName=method, methodParams=json.dumps(params),
                             oneWayElseTwoWay=False, requestTimeout=8000,
                             styleButton={"isRaised": True, "isPrimary": True})
        c.update(title=text, backgroundColor="#ffffff", targetDevice={"type": "entity", "entityAliasId": room["id"]},
                 targetDeviceAliasIds=[room["id"]])
        place("system.control_widgets.rpcbutton", "rpc", c, 17, row_, 7, 1)

    # ---- alarms of every device + activity bar chart
    c = clone("system.alarm_widgets.alarms_table")
    c["alarmSource"]["entityAliasId"] = every["id"]
    c["title"] = "🔔 Alarms (room, gateway, relays)"
    c["settings"]["alarmsTitle"] = "Alarms (room, gateway, relays)"
    place("system.alarm_widgets.alarms_table", "alarm", c, 0, 19, 16, 7)

    bar = widget_default("bar_chart", "bar chart")
    bar["datasources"] = [source(gw, [chart_key("activity_level", "Movements per virtual hour", "#6a1b9a", "", 0)])]
    for k in bar["datasources"][0]["dataKeys"]:
        k["settings"]["type"] = "bar"
    bar.update(title="🚶 Activity per virtual hour", showTitle=True, useDashboardTimewindow=True)
    place("system.bar_chart", "timeseries", bar, 16, 19, 8, 7)

    # ---- save into the existing dashboard (same id, so links stay valid)
    found = call("GET", "/api/tenant/dashboards", params={"pageSize": 100, "page": 0, "textSearch": TITLE})["data"]
    dash = call("GET", f"/api/dashboard/{next(d for d in found if d['title'] == TITLE)['id']['id']}")
    cfg = dash["configuration"]
    cfg["entityAliases"] = aliases
    cfg["widgets"] = widgets
    state = cfg["states"]["default"]
    state["name"] = "SilverSense - Family"
    state["layouts"]["main"]["widgets"] = layout
    state["layouts"]["main"]["gridSettings"].update(backgroundColor="#eef1f6", margin=10)
    cfg["timewindow"] = {"selectedTab": 0, "realtime": {"realtimeType": 0, "timewindowMs": 3600000, "interval": 60000},
                         "aggregation": {"type": "NONE", "limit": 50000}}
    saved = call("POST", "/api/dashboard", json=dash)
    print(f"saved dashboard '{saved['title']}' with {len(widgets)} widgets")

    if "--public" in sys.argv:
        for name, did in ids.items():
            call("POST", f"/api/customer/public/device/{did}")
            print("public device:", name)
        public = call("POST", f"/api/customer/public/dashboard/{saved['id']['id']}")
        pub_id = next(c["customerId"]["id"] for c in public["assignedCustomers"] if c.get("public"))
        print(f"PUBLIC LINK: {BASE}/dashboard/{saved['id']['id']}?publicId={pub_id}")


if __name__ == "__main__":
    main()
