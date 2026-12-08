"""Today's facts about Grandma, in one small dict (K10, N01, F13).

Used three ways:
  - facts()      -> what the LLM is allowed to know (nothing else: data minimisation)
  - as_text()    -> the same facts as plain lines, pasted into the LLM prompt
  - template()   -> a fixed-sentence answer: the bot's reply when there is no LLM key / the LLM fails,
                    and the `daily_summary` telemetry on ss-gateway
Pure functions: inputs are the snapshots the gateway already has (scheduler status, room values, alarms).
"""


def facts(status: dict, room: dict | None = None, alarms: list[str] | None = None) -> dict:
    """status = SchedulerService.status(); room = latest room-node values; alarms = active alarm names."""
    today, settings = status["today"], status["settings"]
    pills = {}
    for dose in settings["pill_schedule"]:
        state = today["pills"].get(dose)
        pills[dose] = ("taken at " + state[6:] if state and state.startswith("taken") else
                       "MISSED" if state == "missed" else "due now" if state == "due" else "not yet due")
    room = room or {}
    ai = status.get("ai") or {}
    return {
        "now": status["virtual_time"] + ("" if not status["demo_mode"] else " (virtual clock, demo paused)"
                                         if status["scale"] == 0 else f" (virtual clock, demo ×{status['scale']:g})"),
        "wakeup": today["wakeup"] or ("NOT UP YET, later than her usual time" if today["late_wakeup"] else "not up yet"),
        "pills": pills,
        "bathroom_visits": [f"{v['at']} ({v['minutes']} min)" for v in today["bathroom_visits"]],
        "in_bathroom_now_min": status.get("in_bathroom_min"),
        "room": {k: room[k] for k in ("temperature", "humidity", "light") if k in room},
        "ai_routine": ai.get("info") or "not checked yet",
        "ai_abnormal": bool(ai.get("type") and ai["type"] != "none"),
        "active_alarms": alarms or [],
    }


def concerns(f: dict) -> list[str]:
    """What the family must hear first. Computed in code, not left to the LLM to notice."""
    out = [f"{dose} pills not taken (overdue)" for dose, state in f["pills"].items() if state == "MISSED"]
    if f["wakeup"].startswith("NOT UP YET"):
        out.append("past her usual wake-up time and no movement yet")
    if f["in_bathroom_now_min"] is not None and f["in_bathroom_now_min"] > 20:
        out.append(f"in the bathroom for {f['in_bathroom_now_min']} min")
    if f["ai_abnormal"]:
        out.append("AI: " + f["ai_routine"])
    out += [f"open alarm: {a}" for a in f["active_alarms"]]
    return out


def as_text(f: dict) -> str:
    worries = concerns(f)
    lines = ["ATTENTION: " + ("; ".join(worries) if worries else "none"),
             f"Now: {f['now']}", f"Woke up: {f['wakeup']}",
             "Pills: " + "; ".join(f"{dose} {state}" for dose, state in f["pills"].items()),
             "Bathroom today: " + (", ".join(f["bathroom_visits"]) or "no visit yet")]
    if f["in_bathroom_now_min"] is not None:
        lines.append(f"IN THE BATHROOM NOW for {f['in_bathroom_now_min']} min")
    if f["room"]:
        r = f["room"]
        lines.append("Room: " + ", ".join(
            x for x in [f"{r['temperature']} °C" if "temperature" in r else "",
                        f"humidity {r['humidity']} %" if "humidity" in r else "",
                        f"light {r['light']} %" if "light" in r else ""] if x))
    lines.append(("AI routine check (UNUSUAL): " if f["ai_abnormal"] else "AI routine check: ") + f["ai_routine"])
    lines.append("Open alarms: " + (", ".join(f["active_alarms"]) or "none"))
    return "\n".join(lines)


def template(f: dict) -> str:
    """Answer without an LLM: same facts, fixed sentences."""
    worries = concerns(f)
    head = "⚠️ Needs attention: " + "; ".join(worries) + "." if worries else "✅ Grandma is doing fine today."
    return head + "\n" + "\n".join("• " + line for line in as_text(f).splitlines()[1:])   # [1:]: ATTENTION is the head
