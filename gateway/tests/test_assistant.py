"""K10 Telegram assistant: today's facts, the fixed template, the bot's routing (no Telegram, no Gemini)."""
import daily_summary
from assistant import Assistant
from telegram_bot import HELP, TelegramBot


def status(**today):
    base = {"pills": {"07:00": "taken 07:04", "12:00": "missed"}, "wakeup": "06:31", "late_wakeup": False,
            "bathroom_visits": [{"at": "06:50", "minutes": 14}]}
    base.update(today)
    return {"virtual_time": "13:10", "scale": 1.0, "demo_mode": False, "in_bathroom_min": None, "pill_due": None,
            "settings": {"pill_schedule": ["07:00", "12:00", "19:00"], "pill_window_min": 30,
                         "bathroom_limit_min": 20, "wakeup_limit": "08:00"},
            "today": base, "ai": {"score": 1.2, "type": "none", "info": "Sinh hoạt bình thường so với thói quen"}}


def test_facts_explain_each_dose():
    f = daily_summary.facts(status(), {"temperature": 27.5, "motion": True}, [])
    assert f["pills"] == {"07:00": "đã uống lúc 07:04", "12:00": "QUÊN UỐNG", "19:00": "chưa tới giờ"}
    assert f["room"] == {"temperature": 27.5}                  # only what the family needs, nothing else
    assert f["bathroom_visits"] == ["06:50 (14 phút)"]


def test_template_warns_first_when_something_is_wrong():
    worried = daily_summary.template(daily_summary.facts(status(), {}, ["SOS (CRITICAL)"]))
    assert worried.startswith("⚠️") and "SOS (CRITICAL)" in worried
    calm = daily_summary.template(daily_summary.facts(status(pills={"07:00": "taken 07:02"}), {}, []))
    assert calm.startswith("✅")


def test_late_wakeup_and_demo_time_are_stated():
    s = status(wakeup=None, late_wakeup=True)
    s["demo_mode"], s["scale"] = True, 120.0
    f = daily_summary.facts(s)
    assert "CHƯA DẬY" in f["wakeup"] and "demo ×120" in f["now"]


def test_assistant_without_key_uses_template():
    f = daily_summary.facts(status())
    assert Assistant(None, "any-model").answer("How is Mom today?", f) == daily_summary.template(f)
    assert Assistant("PASTE_LLM_API_KEY", "any-model").client is None


class FakeAssistant:
    def __init__(self):
        self.questions = []

    def answer(self, question, facts):
        self.questions.append(question)
        return "LLM says hi"


def make_bot():
    assistant = FakeAssistant()
    bot = TelegramBot("123:ABC", "42", lambda: daily_summary.facts(status()), assistant)
    bot.sent = []
    bot.send = bot.sent.append                                   # no network in tests
    return bot, assistant


def test_bot_routes_commands_and_questions():
    bot, assistant = make_bot()
    assert bot.reply("/start") == HELP
    assert bot.reply("/today@SilverSenseBot").startswith("⚠️")  # 12:00 dose missed
    assert bot.reply("How is Mom today?") == "LLM says hi" and assistant.questions == ["How is Mom today?"]


def test_bot_ignores_strangers():
    bot, assistant = make_bot()
    bot.handle({"message": {"chat": {"id": 999}, "text": "how is she?"}})
    assert bot.sent == [] and assistant.questions == []
    bot.handle({"message": {"chat": {"id": 42}, "text": "how is she?"}})
    assert bot.sent == ["LLM says hi"]


class FakeModels:
    """Stands in for client.models: the first model is overloaded, the second answers."""
    def __init__(self):
        self.calls = []

    def generate_content(self, model, contents, config):
        from google.genai import errors
        self.calls.append((model, contents))
        if model == "busy-model":
            raise errors.ServerError(503, {"error": {"code": 503, "status": "UNAVAILABLE", "message": "busy"}})
        return type("Response", (), {"text": f"answer {len(self.calls)}"})()


def make_llm():
    assistant = Assistant(None, "busy-model,good-model")
    assistant.client = type("Client", (), {"models": FakeModels()})()
    return assistant


def test_next_model_is_tried_when_one_is_overloaded():
    assistant = make_llm()
    assert assistant.answer("Hôm nay bà thế nào?", daily_summary.facts(status())) == "answer 2"
    assert [m for m, _ in assistant.client.models.calls] == ["busy-model", "good-model"]


def test_follow_up_question_sees_the_previous_one():
    assistant = make_llm()
    f = daily_summary.facts(status())
    assistant.answer("Hôm nay bà thế nào?", f)
    assistant.answer("Còn thuốc tối thì sao?", f)
    _, contents = assistant.client.models.calls[-1]
    assert [c["role"] for c in contents] == ["user", "model", "user"]
    assert contents[0]["parts"][0]["text"] == "Hôm nay bà thế nào?"         # old question, without old facts
    assert "SỰ KIỆN HÔM NAY" in contents[-1]["parts"][0]["text"]           # fresh facts only on the newest


def test_all_models_failing_falls_back_to_template():
    assistant = Assistant(None, "busy-model")
    assistant.client = type("Client", (), {"models": FakeModels()})()
    assert "tạm không trả lời được" in assistant.answer("?", daily_summary.facts(status()))


def test_concerns_line_is_computed_for_the_llm():
    f = daily_summary.facts(status(), {}, ["SOS (CRITICAL)"])
    assert daily_summary.concerns(f) == ["liều 12:00 chưa uống (quá giờ)", "cảnh báo đang mở: SOS (CRITICAL)"]
    assert daily_summary.as_text(f).splitlines()[0].startswith("CẦN CHÚ Ý: liều 12:00")
    ok = daily_summary.facts(status(pills={"07:00": "taken 07:02"}))
    assert daily_summary.as_text(ok).splitlines()[0] == "CẦN CHÚ Ý: không có"
