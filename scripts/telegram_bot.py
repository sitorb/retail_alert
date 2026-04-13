"""
telegram_bot.py
Sends a summary of the latest orders to a Telegram chat.
Works with both base and extended Supabase schema.
Run manually: python telegram_bot.py
"""

import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import requests
from supabase import create_client

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

BOT_TOKEN    = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID      = os.getenv("TELEGRAM_CHAT_ID", "")
SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

for name, val in [
    ("TELEGRAM_BOT_TOKEN",        BOT_TOKEN),
    ("TELEGRAM_CHAT_ID",          CHAT_ID),
    ("SUPABASE_URL",              SUPABASE_URL),
    ("SUPABASE_SERVICE_ROLE_KEY", SUPABASE_KEY),
]:
    if not val:
        sys.exit(f"[ERROR] {name} not set in .env")

TG_URL = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
client = create_client(SUPABASE_URL, SUPABASE_KEY)


def detect_extended() -> bool:
    try:
        client.table("orders").select("crm_id").limit(1).execute()
        return True
    except Exception:
        return False


def fetch_orders(extended: bool) -> list[dict]:
    if extended:
        r = (
            client.table("orders")
            .select("crm_id,first_name,last_name,city,total_sum,status,utm_source")
            .order("synced_at", desc=True)
            .limit(20)
            .execute()
        )
    else:
        r = (
            client.table("orders")
            .select("id,number,customer_name,customer_phone,status,total_sum,currency")
            .order("id", desc=True)
            .limit(20)
            .execute()
        )
    return r.data or []


def format_message(orders: list[dict], extended: bool) -> str:
    total_rows = client.table("orders").select("id", count="exact").execute()
    total_count = total_rows.count or len(orders)

    lines = [f"*Сводка заказов*  (всего в базе: {total_count})\n"]

    for o in orders:
        if extended:
            name   = f"{o.get('first_name','')} {o.get('last_name','')}".strip() or "—"
            city   = o.get("city") or "—"
            total  = o.get("total_sum") or 0
            src    = o.get("utm_source") or "—"
            cid    = o.get("crm_id") or "?"
            status = o.get("status") or "—"
        else:
            name   = o.get("customer_name") or "—"
            city   = "—"
            total  = o.get("total_sum") or 0
            src    = "—"
            cid    = o.get("id") or o.get("number") or "?"
            status = o.get("status") or "—"

        total_str = f"{int(total):,}".replace(",", " ") + " KZT"
        lines.append(f"#{cid} {name} | {city} | {total_str} | {status} | {src}")

    return "\n".join(lines)


def send_message(text: str) -> None:
    payload = {"chat_id": CHAT_ID, "text": text, "parse_mode": "Markdown"}
    resp = requests.post(TG_URL, json=payload, timeout=10)
    if resp.status_code == 200:
        print("Message sent to Telegram.")
    else:
        print(f"Telegram error {resp.status_code}: {resp.text}")


def main():
    extended = detect_extended()
    print(f"Schema: {'extended' if extended else 'base'}")
    print("Fetching orders from Supabase ...")
    orders  = fetch_orders(extended)
    message = format_message(orders, extended)
    print(message)
    send_message(message)


if __name__ == "__main__":
    main()
