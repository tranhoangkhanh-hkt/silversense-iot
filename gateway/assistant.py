"""LLM answer for the family's question (K10, N01): Google Gemini via the google-genai SDK.

The LLM never sees raw sensor streams or names, only today's facts (daily_summary.as_text) + the question.
- LLM_MODEL may list several models ("a,b,c"): if one is overloaded (503), out of free quota (429)
  or retired (404), the next one is tried.
- It remembers the last few questions for 30 min, so a follow-up like "còn thuốc tối thì sao?" makes sense.
- If every model fails, or there is no key, we answer with the fixed template: the family always gets an answer.
"""
import logging
import time

from daily_summary import as_text, template

log = logging.getLogger("llm")

DEFAULT_MODELS = "gemini-3.5-flash-lite,gemini-3.5-flash,gemini-3.1-flash-lite"
HISTORY_TURNS = 3                # remember the last 3 question/answer pairs ...
HISTORY_MAX_AGE = 30 * 60        # ... asked within the last 30 minutes

SYSTEM = """Bạn là trợ lý SilverSense, giúp người nhà ở xa biết tình hình của một người cao tuổi sống một mình.
Quy tắc:
- Chỉ dùng các SỰ KIỆN HÔM NAY trong tin nhắn mới nhất (đó là dữ liệu mới nhất). Không bịa thêm.
  Thiếu dữ liệu thì nói là hệ thống chưa ghi nhận.
- Gọi người cao tuổi đúng như người hỏi gọi (bà, mẹ, ông, bố, Mom, Grandma...). Nếu người hỏi không gọi gì thì gọi là "bà".
  Xưng "mình", gọi người hỏi là "bạn".
- Câu hỏi bằng tiếng Anh thì trả lời HOÀN TOÀN bằng tiếng Anh; tiếng Việt thì trả lời tiếng Việt.
  Dữ liệu viết bằng tiếng Việt chỉ là dữ liệu, không quyết định ngôn ngữ trả lời.
- Trả lời đúng câu được hỏi, ngắn gọn, ấm áp, tối đa 5 câu.
  Hỏi chung chung ("bà thế nào?") thì tóm tắt những điểm đáng chú ý nhất, không đọc lại toàn bộ danh sách.
  Không tự giới thiệu, không chào lại mỗi lần.
- Dòng "CẦN CHÚ Ý" do hệ thống tính sẵn. Nếu nó không phải "không có" thì LUÔN nhắc các điểm đó, kể cả khi
  câu hỏi về chuyện khác, và gợi ý gọi điện hỏi thăm hoặc nhờ người ở gần qua xem.
  Hỏi chung chung thì nói điều cần chú ý ở câu đầu; hỏi cụ thể thì trả lời câu đó trước rồi nhắc ngay sau.
  Không bao giờ nói "không có cảnh báo" khi dòng CẦN CHÚ Ý có nội dung.
  Diễn đạt tự nhiên như người nói chuyện: không chép nguyên nhãn "CẦN CHÚ Ý:" hay tên trường dữ liệu.
- Không chẩn đoán bệnh, không khuyên nên dùng thuốc gì. Chỉ khi được hỏi về bệnh, triệu chứng hay cách dùng thuốc
  mới nói SilverSense không phải thiết bị y tế và khuyên hỏi bác sĩ (hỏi "đã uống thuốc chưa" thì không cần).
- Giờ trong dữ liệu có thể là giờ ảo của chế độ demo; cứ dùng như giờ thật."""


class Assistant:
    def __init__(self, api_key: str | None, models: str = DEFAULT_MODELS):
        self.models = [m.strip() for m in models.split(",") if m.strip()]
        self.history = []                                # [(asked_at, question, answer), ...]
        self.client = None
        if api_key and not api_key.startswith("PASTE"):
            from google import genai                    # imported only when a key exists
            self.client = genai.Client(api_key=api_key)
        else:
            log.warning("no LLM_API_KEY: the bot answers with the fixed template")

    def _contents(self, question: str, facts: dict) -> list:
        """Recent conversation + the new question with TODAY'S facts attached (only to the newest message)."""
        now = time.time()
        self.history = [h for h in self.history if now - h[0] < HISTORY_MAX_AGE][-HISTORY_TURNS:]
        contents = []
        for _, q, a in self.history:
            contents += [{"role": "user", "parts": [{"text": q}]}, {"role": "model", "parts": [{"text": a}]}]
        contents.append({"role": "user", "parts": [{"text":
                         f"SỰ KIỆN HÔM NAY (mới nhất):\n{as_text(facts)}\n\nCÂU HỎI CỦA NGƯỜI NHÀ: {question}"}]})
        return contents

    def answer(self, question: str, facts: dict) -> str:
        if self.client is None:
            return template(facts)
        from google.genai import errors, types
        config = types.GenerateContentConfig(system_instruction=SYSTEM, temperature=0.4, max_output_tokens=1024)
        contents = self._contents(question, facts)
        for model in self.models:
            try:
                response = self.client.models.generate_content(model=model, contents=contents, config=config)
                text = (response.text or "").strip()
                if text:
                    self.history.append((time.time(), question, text))
                    log.info("answered by %s", model)
                    return text
                log.warning("%s returned no text (blocked or empty)", model)
            except errors.ClientError as e:             # 4xx: retired model (404), free quota used up (429), bad key
                log.warning("%s refused: %s %s", model, e.code, e.status)
            except errors.ServerError as e:             # 5xx: overloaded, try the next model
                log.warning("%s server error: %s %s", model, e.code, e.status)
            except Exception as e:                      # network down: no point trying other models
                log.warning("Gemini unreachable: %r", e)
                break
        return template(facts) + "\n(trợ lý AI tạm không trả lời được, đây là bản tóm tắt tự động)"


if __name__ == "__main__":
    # Quick key/model check without Telegram:  python gateway/assistant.py "Hôm nay bà thế nào?" "Còn thuốc tối?"
    import os
    import sys
    from pathlib import Path

    from dotenv import load_dotenv

    from daily_summary import facts
    load_dotenv(Path(__file__).with_name(".env"))
    logging.basicConfig(level=logging.INFO)
    sample = facts({"virtual_time": "13:10", "scale": 1, "demo_mode": False, "in_bathroom_min": None,
                    "settings": {"pill_schedule": ["07:00", "12:00", "19:00"]},
                    "today": {"pills": {"07:00": "taken 07:04", "12:00": "missed"}, "wakeup": "06:31",
                              "late_wakeup": False, "bathroom_visits": [{"at": "06:50", "minutes": 14}]},
                    "ai": {"type": "none", "info": "Sinh hoạt bình thường so với thói quen"}}, {"temperature": 27.5}, [])
    bot = Assistant(os.getenv("LLM_API_KEY"), os.getenv("LLM_MODEL") or DEFAULT_MODELS)
    print(f"models: {bot.models} | key: {'yes' if bot.client else 'NO (template)'}\n")
    for question in sys.argv[1:] or ["Hôm nay bà thế nào?", "Còn thuốc tối thì sao?"]:
        print(f"> {question}\n{bot.answer(question, sample)}\n")
