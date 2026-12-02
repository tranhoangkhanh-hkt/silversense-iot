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
        pills[dose] = ("đã uống lúc " + state[6:] if state and state.startswith("taken") else
                       "QUÊN UỐNG" if state == "missed" else "đang chờ uống" if state == "due" else "chưa tới giờ")
    room = room or {}
    ai = status.get("ai") or {}
    return {
        "now": status["virtual_time"] + (f" (giờ ảo, demo ×{status['scale']:g})" if status["demo_mode"] else ""),
        "wakeup": today["wakeup"] or ("CHƯA DẬY, đã quá giờ dậy thường lệ" if today["late_wakeup"] else "chưa dậy"),
        "pills": pills,
        "bathroom_visits": [f"{v['at']} ({v['minutes']} phút)" for v in today["bathroom_visits"]],
        "in_bathroom_now_min": status.get("in_bathroom_min"),
        "room": {k: room[k] for k in ("temperature", "humidity", "light") if k in room},
        "ai_routine": ai.get("info") or "chưa đánh giá",
        "ai_abnormal": bool(ai.get("type") and ai["type"] != "none"),
        "active_alarms": alarms or [],
    }


def concerns(f: dict) -> list[str]:
    """What the family must hear first. Computed in code, not left to the LLM to notice."""
    out = [f"liều {dose} chưa uống (quá giờ)" for dose, state in f["pills"].items() if state == "QUÊN UỐNG"]
    if f["wakeup"].startswith("CHƯA DẬY"):
        out.append("đã quá giờ dậy thường lệ mà chưa thấy cử động")
    if f["in_bathroom_now_min"] is not None and f["in_bathroom_now_min"] > 20:
        out.append(f"đang ở trong nhà tắm {f['in_bathroom_now_min']} phút")
    if f["ai_abnormal"]:
        out.append("AI: " + f["ai_routine"])
    out += [f"cảnh báo đang mở: {a}" for a in f["active_alarms"]]
    return out


def as_text(f: dict) -> str:
    worries = concerns(f)
    lines = ["CẦN CHÚ Ý: " + ("; ".join(worries) if worries else "không có"),
             f"Bây giờ: {f['now']}", f"Giờ dậy: {f['wakeup']}",
             "Thuốc: " + "; ".join(f"{dose} {state}" for dose, state in f["pills"].items()),
             "Nhà tắm hôm nay: " + (", ".join(f["bathroom_visits"]) or "chưa vào lần nào")]
    if f["in_bathroom_now_min"] is not None:
        lines.append(f"ĐANG Ở TRONG NHÀ TẮM được {f['in_bathroom_now_min']} phút")
    if f["room"]:
        r = f["room"]
        lines.append("Phòng: " + ", ".join(
            x for x in [f"{r['temperature']} °C" if "temperature" in r else "",
                        f"độ ẩm {r['humidity']} %" if "humidity" in r else "",
                        f"ánh sáng {r['light']} %" if "light" in r else ""] if x))
    lines.append(("AI thói quen (BẤT THƯỜNG): " if f["ai_abnormal"] else "AI thói quen: ") + f["ai_routine"])
    lines.append("Cảnh báo đang mở: " + (", ".join(f["active_alarms"]) or "không có"))
    return "\n".join(lines)


def template(f: dict) -> str:
    """Answer without an LLM: same facts, fixed sentences."""
    worries = concerns(f)
    head = "⚠️ Cần chú ý: " + "; ".join(worries) + "." if worries else "✅ Hôm nay bà ổn."
    return head + "\n" + "\n".join("• " + line for line in as_text(f).splitlines()[1:])   # [1:]: CẦN CHÚ Ý is the head
