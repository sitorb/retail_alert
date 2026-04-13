"""
telegram_bot.py
Sends a daily summary of new orders to a Telegram chat.
Can also be triggered manually: python telegram_bot.py
"""

import json
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import requests

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID   = os.getenv("TELEGRAM_CHAT_ID", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

for name, val in [
    ("TELEGRAM_BOT_TOKEN", BOT_TOKEN),
    ("TELEGRAM_CHAT_ID",   CHAT_ID),
    ("SUPABASE_URL",       SUPABASE_URL),
    ("SUPABASE_SERVICE_ROLE_KEY", SUPABASE_KEY),
]:
    if not val:
        sys.exit(f"[ERROR] {name} not set in .env")

TG_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
SB_HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
}


def fetch_new_orders() -> list[dict]:
    url    = f"{SUPABASE_URL}/rest/v1/orders"
    params = {
        "status": "eq.new",
        "select": "crm_id,first_name,last_name,phone,city,total_sum,utm_source",
        "order":  "created_at.desc",
        "limit":  "20",
    }
    resp = requests.get(url, headers=SB_HEADERS, params=params, timeout=10)
    resp.raise_for_status()
    return resp.json()


def format_message(orders: list[dict]) -> str:
    if not orders:
        return "Нет новых заказов."

    lines = [f"*Новые заказы ({len(orders)})*\n"]
    for o in orders:
        total = f"{o.get('total_sum', 0):,.0f} ₸"
        name  = f"{o.get('first_name','')} {o.get('last_name','')}".strip()
        city  = o.get("city", "—")
        src   = o.get("utm_source", "—")
        crm   = o.get("crm_id", "")
        lines.append(
            f"▸ #{crm} {name} | {city} | {total} | 📣 {src}"
        )
    return "\n".join(lines)


def send_message(text: str) -> None:
    payload = {
        "chat_id":    CHAT_ID,
        "text":       text,
        "parse_mode": "Markdown",
    }
    resp = requests.post(TG_URL, json=payload, timeout=10)
    if resp.status_code == 200:
        print("Message sent to Telegram.")
    else:
        print(f"Telegram error {resp.status_code}: {resp.text}")


def main():
    print("Fetching new orders from Supabase …")
    orders  = fetch_new_orders()
    message = format_message(orders)
    print(message)
    send_message(message)


if __name__ == "__main__":
    main()
