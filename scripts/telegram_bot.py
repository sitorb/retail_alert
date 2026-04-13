"""
telegram_bot.py — continuous order monitor
Polls RetailCRM every 60 seconds, sends a Telegram alert for any new order
whose totalSumm exceeds ALERT_THRESHOLD (default 50 000 KZT).

Run:  python telegram_bot.py
Stop: Ctrl+C

State file (last_seen_id.txt) persists the highest CRM order id between
restarts so we never double-alert or miss an order.
"""

import json
import os
import sys
import time
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
import requests

# ── Config ────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[2]   # my-dashboard/
load_dotenv(ROOT / ".env")

RETAILCRM_URL     = os.getenv("RETAILCRM_URL", "").rstrip("/")
RETAILCRM_API_KEY = os.getenv("RETAILCRM_API_KEY", "")
BOT_TOKEN         = os.getenv("TELEGRAM_BOT_TOKEN", "")
CHAT_ID           = os.getenv("TELEGRAM_CHAT_ID", "")

for name, val in [
    ("RETAILCRM_URL",        RETAILCRM_URL),
    ("RETAILCRM_API_KEY",    RETAILCRM_API_KEY),
    ("TELEGRAM_BOT_TOKEN",   BOT_TOKEN),
    ("TELEGRAM_CHAT_ID",     CHAT_ID),
]:
    if not val:
        sys.exit(f"[ERROR] {name} not set in .env")

ALERT_THRESHOLD = 50_000        # KZT
POLL_INTERVAL   = 60            # seconds
STATE_FILE      = Path(__file__).parent / "last_seen_id.txt"
TG_URL          = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

# ── State helpers ─────────────────────────────────────────────────────────────

def load_last_id() -> int:
    """Load the highest order id we've already processed."""
    if STATE_FILE.exists():
        try:
            return int(STATE_FILE.read_text().strip())
        except ValueError:
            pass
    return 0


def save_last_id(order_id: int) -> None:
    STATE_FILE.write_text(str(order_id))

# ── RetailCRM ─────────────────────────────────────────────────────────────────

def get_order_total(order: dict) -> float:
    """
    Return the real order total.
    Priority: totalSumm (set by CRM) → summ → sum of items.
    Bug root cause: manual orders in CRM have items=[] but totalSumm is set.
    """
    if order.get("totalSumm") not in (None, 0, ""):
        return float(order["totalSumm"])
    if order.get("summ") not in (None, 0, ""):
        return float(order["summ"])
    # Fallback: calculate from items (works for API-created orders)
    items = order.get("items") or []
    return float(sum(
        (i.get("initialPrice") or i.get("purchasePrice") or 0)
        * (i.get("quantity") or 1)
        for i in items
    ))


def fetch_new_orders(since_id: int) -> list[dict]:
    """
    Fetch all orders with id > since_id from RetailCRM.
    Returns list sorted ascending by id.
    """
    url     = f"{RETAILCRM_URL}/api/v5/orders"
    params  = {"apiKey": RETAILCRM_API_KEY, "limit": 100, "page": 1}
    try:
        resp = requests.get(url, params=params, timeout=15)
        resp.raise_for_status()
        orders = resp.json().get("orders", [])
    except Exception as e:
        print(f"[{now()}] CRM fetch error: {e}")
        return []

    new = [o for o in orders if (o.get("id") or 0) > since_id]
    new.sort(key=lambda o: o.get("id", 0))
    return new

# ── Telegram ──────────────────────────────────────────────────────────────────

def send_alert(order: dict, total: float) -> None:
    oid    = order.get("id", "?")
    number = order.get("number", "?")
    fname  = order.get("firstName", "")
    lname  = order.get("lastName", "")
    name   = f"{fname} {lname}".strip() or "—"
    phone  = order.get("phone", "—")
    status = order.get("status", "—")
    total_fmt = f"{int(total):,}".replace(",", " ") + " KZT"

    delivery = order.get("delivery") or {}
    city     = (delivery.get("address") or {}).get("city", "—")

    custom  = order.get("customFields") or {}
    src     = custom.get("utm_source", "—")

    text = (
        f"*Крупный заказ!*  {total_fmt}\n"
        f"#{oid} / {number}\n"
        f"Клиент: {name}\n"
        f"Телефон: {phone}\n"
        f"Город: {city}\n"
        f"Статус: {status}\n"
        f"Источник: {src}"
    )

    payload = {"chat_id": CHAT_ID, "text": text, "parse_mode": "Markdown"}
    try:
        r = requests.post(TG_URL, json=payload, timeout=10)
        if r.status_code == 200:
            print(f"[{now()}] Alert sent — order #{oid} {total_fmt}")
        else:
            print(f"[{now()}] Telegram error {r.status_code}: {r.text[:200]}")
    except Exception as e:
        print(f"[{now()}] Telegram send error: {e}")

# ── Utils ─────────────────────────────────────────────────────────────────────

def now() -> str:
    return datetime.now().strftime("%H:%M:%S")

# ── Main loop ─────────────────────────────────────────────────────────────────

def main():
    last_id = load_last_id()

    # On first run with no state: set baseline to current max id (don't alert history)
    if last_id == 0:
        print(f"[{now()}] First run — scanning to set baseline ...")
        orders = fetch_new_orders(0)
        if orders:
            last_id = max(o.get("id", 0) for o in orders)
            save_last_id(last_id)
            print(f"[{now()}] Baseline set: last_id={last_id}. Monitoring for NEW orders above this.")
        else:
            print(f"[{now()}] No orders found. Will watch from id=0.")

    print(f"[{now()}] Monitor started. Threshold={ALERT_THRESHOLD:,} KZT. Interval={POLL_INTERVAL}s.")
    print(f"[{now()}] Last seen id={last_id}. Press Ctrl+C to stop.\n")

    while True:
        try:
            new_orders = fetch_new_orders(last_id)

            if new_orders:
                print(f"[{now()}] {len(new_orders)} new order(s) detected.")
                for order in new_orders:
                    oid   = order.get("id", 0)
                    total = get_order_total(order)
                    number = order.get("number", "?")
                    print(f"  Order #{oid} ({number}) — total={total:,.0f} KZT")

                    if total > ALERT_THRESHOLD:
                        send_alert(order, total)
                    else:
                        print(f"  [skip] Below threshold ({total:,.0f} < {ALERT_THRESHOLD:,})")

                    if oid > last_id:
                        last_id = oid
                        save_last_id(last_id)
            else:
                print(f"[{now()}] No new orders. last_id={last_id}")

        except KeyboardInterrupt:
            print(f"\n[{now()}] Monitor stopped by user.")
            sys.exit(0)
        except Exception as e:
            print(f"[{now()}] Unexpected error: {e}")

        time.sleep(POLL_INTERVAL)


if __name__ == "__main__":
    main()
