"""LLM answer for the family's question (K10, N01): Google Gemini via the google-genai SDK.

The LLM never sees raw sensor streams or names, only today's facts (daily_summary.as_text) + the question.
- LLM_MODEL may list several models ("a,b,c"): if one is overloaded (503), out of free quota (429)
  or retired (404), the next one is tried.
- It remembers the last few questions for 30 min, so a follow-up like "and the evening pills?" makes sense.
- If every model fails, or there is no key, we answer with the fixed template: the family always gets an answer.
"""
import logging
import time

from daily_summary import as_text, template

log = logging.getLogger("llm")

DEFAULT_MODELS = "gemini-3.5-flash-lite,gemini-3.5-flash,gemini-3.1-flash-lite"
HISTORY_TURNS = 3                # remember the last 3 question/answer pairs ...
HISTORY_MAX_AGE = 30 * 60        # ... asked within the last 30 minutes

SYSTEM = """You are the SilverSense assistant. You help a family living far away know how an elderly person
who lives alone is doing today.
Rules:
- Use ONLY the TODAY'S FACTS in the newest message (they are the latest data). Never invent anything.
  If something is missing, say the system has not recorded it yet.
- Call the elderly person the way the asker does (Grandma, Mom, Dad, bà, mẹ, ông...). If the asker gives no name,
  say "Grandma" in English or "bà" in Vietnamese.
- Answer in the language of the question: English question -> English only; Vietnamese question -> Vietnamese
  (call yourself "mình" and the asker "bạn"). The facts are written in English; that does not decide the language.
- Answer exactly what was asked, short and warm, at most 5 sentences. For a general question ("how is she?")
  summarise the most important points, do not read the whole list. Do not introduce yourself or greet every time.
- The ATTENTION line is computed by the system. If it is not "none", ALWAYS mention those points, even when the
  question is about something else, and suggest calling her or asking someone nearby to check on her.
  General question: say the attention points first; specific question: answer it first, then mention them.
  Never say "no alerts" when the ATTENTION line has content.
  Speak naturally: do not copy the label "ATTENTION:" or field names.
- Never diagnose or recommend medicine. Only when asked about illness, symptoms or how to take medicine, say that
  SilverSense is not a medical device and suggest asking a doctor ("has she taken her pills?" does not need this).
- Times in the facts may be the virtual clock of the demo mode; use them as real times."""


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
                         f"TODAY'S FACTS (latest):\n{as_text(facts)}\n\nFAMILY QUESTION: {question}"}]})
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
        return template(facts) + "\n(the AI assistant cannot answer right now; this is the automatic summary)"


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
                    "ai": {"type": "none", "info": "Normal routine compared with her usual days"}}, {"temperature": 27.5}, [])
    bot = Assistant(os.getenv("LLM_API_KEY"), os.getenv("LLM_MODEL") or DEFAULT_MODELS)
    print(f"models: {bot.models} | key: {'yes' if bot.client else 'NO (template)'}\n")
    for question in sys.argv[1:] or ["Hôm nay bà thế nào?", "Còn thuốc tối thì sao?"]:
        print(f"> {question}\n{bot.answer(question, sample)}\n")
