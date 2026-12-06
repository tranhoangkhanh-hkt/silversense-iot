"""Telegram assistant (K10, N01, F13): the family asks "Hôm nay bà thế nào?" / "How is Grandma today?".

Long polling: the gateway asks Telegram "any new message?" (getUpdates, waits up to 30 s), so it works
behind NAT / campus Wi-Fi without a public URL (no webhook needed).

  /start, /help  -> what the bot can do
  /today         -> fixed summary of today (no LLM)
  anything else  -> question to the LLM, answered from today's facts only

Only TELEGRAM_CHAT_ID (the family chat) is answered; messages from other chats are ignored and logged,
because anyone on Telegram can find a bot and write to it.
"""
import logging
import threading
import time

import requests

log = logging.getLogger("bot")

HELP = ("Hi, I am the SilverSense assistant 👵\n"
        "• Ask naturally: \"How is Grandma today?\", \"Did she take her noon pills?\" (Vietnamese works too)\n"
        "• Follow-ups work: \"And the evening pills?\" (I remember the last few questions for 30 min)\n"
        "• /today : quick summary of today\n"
        "Urgent alerts (SOS, missed pills...) are still sent here automatically.")


class TelegramBot:
    def __init__(self, token: str, chat_id: str, get_facts, assistant):
        self.api = f"https://api.telegram.org/bot{token}"
        self.chat_id = str(chat_id)
        self.get_facts = get_facts            # () -> daily_summary.facts(...)
        self.assistant = assistant            # Assistant: .answer(question, facts) -> str
        self.offset = None                    # id of the next update we have not handled yet

    def reply(self, text: str) -> str:
        """The answer to one message text (pure decision, easy to test)."""
        command = text.strip().split()[0].split("@")[0].lower() if text.strip() else ""
        if command in ("/start", "/help"):
            return HELP
        from daily_summary import template
        if command == "/today":
            return template(self.get_facts())
        return self.assistant.answer(text.strip(), self.get_facts())

    def send(self, text: str):
        requests.post(f"{self.api}/sendMessage", json={"chat_id": self.chat_id, "text": text}, timeout=10)

    def handle(self, update: dict):
        msg = update.get("message") or {}
        text, chat = msg.get("text"), str((msg.get("chat") or {}).get("id"))
        if not text:
            return
        if chat != self.chat_id:
            log.warning("ignored message from unknown chat %s", chat)
            return
        log.info("question: %s", text[:80])
        self.send(self.reply(text))

    def run(self):
        while True:
            try:
                r = requests.get(f"{self.api}/getUpdates", timeout=40,
                                 params={"timeout": 30, "offset": self.offset, "allowed_updates": '["message"]'})
                data = r.json()
                if not data.get("ok"):                 # e.g. 409: another program is polling this bot
                    log.warning("getUpdates: %s", data.get("description"))
                    time.sleep(5)
                    continue
                for update in data["result"]:
                    self.offset = update["update_id"] + 1
                    try:
                        self.handle(update)
                    except Exception as e:             # one bad message must not stop the bot
                        log.warning("could not answer: %r", e)
            except requests.RequestException as e:    # no Internet: wait and retry
                log.warning("Telegram unreachable: %r", e)
                time.sleep(5)

    def start(self):
        threading.Thread(target=self.run, daemon=True, name="telegram").start()
        log.info("Telegram assistant listening (chat %s)", self.chat_id)
