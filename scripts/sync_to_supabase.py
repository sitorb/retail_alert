"""
sync_to_supabase.py
Pulls orders from RetailCRM API and upserts them into Supabase.
"""

import json
import os
import sys
from pathlib import Path
from dotenv import load_dotenv
import requests

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

RETAILCRM_URL     = os.getenv("RETAILCRM_URL", "").rstrip("/")
RETAILCRM_API_KEY = os.getenv("RETAILCRM_API_KEY", "")
SUPABASE_URL      = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY      = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

for name, val in [
    ("RETAILCRM_URL", RETAILCRM_URL),
    ("RETAILCRM_API_KEY", RETAILCRM_API_KEY),
    ("SUPABASE_URL", SUPABASE_URL),
    ("SUPABASE_SERVICE_ROLE_KEY", SUPABASE_KEY),
]:
    if not val:
        sys.exit(f"[ERROR] {name} not set in .env")

SB_HEADERS = {
    "apikey": SUPABASE_KEY,
    "Authorization": f"Bearer {SUPABASE_KEY}",
    "Content-Type": "application/json",
    "Prefer": "resolution=merge-duplicates",
}


def fetch_crm_orders(page: int = 1, limit: int = 100) -> list[dict]:
    """Fetch one page of orders from RetailCRM."""
    url = f"{RETAILCRM_URL}/api/v5/orders"
    params = {
        "apiKey": RETAILCRM_API_KEY,
        "filter[status]": "new",
        "limit": limit,
        "page": page,
    }
    resp = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    return data.get("orders", [])


def crm_order_to_row(o: dict) -> dict:
    """Flatten a RetailCRM order object into a Supabase row."""
    delivery = o.get("delivery") or {}
    address  = delivery.get("address") or {}
    items    = o.get("items") or []
    total    = sum(
        (i.get("initialPrice") or 0) * (i.get("quantity") or 1) for i in items
    )
    custom   = o.get("customFields") or {}

    return {
        "crm_id":     o.get("id"),
        "first_name": o.get("firstName", ""),
        "last_name":  o.get("lastName", ""),
        "phone":      o.get("phone", ""),
        "email":      o.get("email", ""),
        "status":     o.get("status", ""),
        "order_type": o.get("orderType", ""),
        "order_method": o.get("orderMethod", ""),
        "city":       address.get("city", ""),
        "address":    address.get("text", ""),
        "total_sum":  total,
        "utm_source": custom.get("utm_source", ""),
        "items":      json.dumps(items, ensure_ascii=False),
    }


def upsert_to_supabase(rows: list[dict]) -> None:
    url  = f"{SUPABASE_URL}/rest/v1/orders"
    resp = requests.post(url, headers=SB_HEADERS, json=rows, timeout=15)
    if resp.status_code in (200, 201):
        print(f"  Upserted {len(rows)} rows into Supabase")
    else:
        print(f"  Supabase error {resp.status_code}: {resp.text[:300]}")


def main():
    print("Fetching orders from RetailCRM …")
    all_orders = []
    page = 1
    while True:
        batch = fetch_crm_orders(page=page)
        if not batch:
            break
        all_orders.extend(batch)
        if len(batch) < 100:
            break
        page += 1

    print(f"Fetched {len(all_orders)} orders total")
    if not all_orders:
        print("Nothing to sync.")
        return

    rows = [crm_order_to_row(o) for o in all_orders]
    upsert_to_supabase(rows)
    print("Sync complete.")


if __name__ == "__main__":
    main()
