"""K5 setup: check the Telegram bot, find your chat id, send a test message,
and store token + chat id on CoreIOT as *server attributes* of ss-room-node
(so the RuleChain can use them without the token ever appearing in exported JSON).

Before running: put TELEGRAM_BOT_TOKEN in gateway/.env and send "/start" to your bot.
Run:  python gateway/telegram_setup.py
"""
import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

load_dotenv(Path(__file__).with_name(".env"))
BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
TG = f"https://api.telegram.org/bot{BOT_TOKEN}"
COREIOT = f"https://{os.environ['COREIOT_HOST']}"


def tg(method: str, **params) -> dict:
    """Call one Telegram Bot API method and return its 'result' (exit with a clear message on error)."""
    r = requests.post(f"{TG}/{method}", json=params, timeout=10).json()
    if not r.get("ok"):
        sys.exit(f"Telegram {method} failed: {r.get('description')} (wrong TELEGRAM_BOT_TOKEN?)")
    return r["result"]


def find_chat_id() -> int:
    """Look at the latest messages sent to the bot and take the chat id of the newest one."""
    updates = tg("getUpdates")
    chats = [u["message"]["chat"] for u in updates if "message" in u]
    if not chats:
        sys.exit('No message found. Open Telegram, send "/start" to your bot, then run this script again.')
    return chats[-1]["id"]


def push_server_attributes(chat_id: int):
    """Save token + chat id as SERVER_SCOPE attributes of ss-room-node (visible only on the server)."""
    login = requests.post(f"{COREIOT}/api/auth/login", timeout=10, json={
        "username": os.environ["COREIOT_USERNAME"], "password": os.environ["COREIOT_PASSWORD"]})
    login.raise_for_status()
    headers = {"X-Authorization": f"Bearer {login.json()['token']}"}
    url = f"{COREIOT}/api/plugins/telemetry/DEVICE/{os.environ['ROOM_NODE_DEVICE_ID']}/attributes/SERVER_SCOPE"
    r = requests.post(url, headers=headers, timeout=10,
                      json={"telegram_token": BOT_TOKEN, "telegram_chat_id": str(chat_id)})
    r.raise_for_status()


if __name__ == "__main__":
    bot = tg("getMe")
    print(f"bot      : @{bot['username']} OK")

    chat_id = find_chat_id()
    print(f"chat id  : {chat_id}   <- copy this into TELEGRAM_CHAT_ID in gateway/.env")

    tg("sendMessage", chat_id=chat_id, text="✅ SilverSense: Telegram connected")
    print("telegram : test message sent, check your phone")

    push_server_attributes(chat_id)
    print("coreiot  : server attributes telegram_token + telegram_chat_id saved on ss-room-node")
