"""
sync_to_supabase.py
Pulls orders from RetailCRM and upserts them into Supabase.

Existing Supabase table schema (orders):
  id, number, status, total_sum, currency,
  customer_name, customer_phone, created_at, synced_at

For the full schema (with city, items, utm_source etc.) run
supabase/migrate.sql in the Supabase SQL Editor first.
"""

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from dotenv import load_dotenv
import requests
from supabase import create_client, Client

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")

RETAILCRM_URL     = os.getenv("RETAILCRM_URL", "").rstrip("/")
RETAILCRM_API_KEY = os.getenv("RETAILCRM_API_KEY", "")
SUPABASE_URL      = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_KEY      = os.getenv("SUPABASE_SERVICE_ROLE_KEY", "")

for name, val in [
    ("RETAILCRM_URL",             RETAILCRM_URL),
    ("RETAILCRM_API_KEY",         RETAILCRM_API_KEY),
    ("SUPABASE_URL",              SUPABASE_URL),
    ("SUPABASE_SERVICE_ROLE_KEY", SUPABASE_KEY),
]:
    if not val:
        sys.exit(f"[ERROR] {name} not set in .env")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# Detect which columns actually exist on first run
_EXTENDED_COLS = None

def has_extended_schema() -> bool:
    """Return True if the table has been migrated with full columns."""
    global _EXTENDED_COLS
    if _EXTENDED_COLS is None:
        try:
            r = supabase.table("orders").select("crm_id").limit(1).execute()
            _EXTENDED_COLS = True
        except Exception:
            _EXTENDED_COLS = False
    return _EXTENDED_COLS


def fetch_crm_orders(page: int = 1, limit: int = 100) -> list[dict]:
    url    = f"{RETAILCRM_URL}/api/v5/orders"
    params = {"apiKey": RETAILCRM_API_KEY, "limit": limit, "page": page}
    resp   = requests.get(url, params=params, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    if not data.get("success"):
        print(f"  CRM API error: {data}")
        return []
    return data.get("orders", [])


def crm_order_to_row(o: dict, extended: bool) -> dict:
    """Map a RetailCRM order to a Supabase row (base or extended schema)."""
    delivery = o.get("delivery") or {}
    address  = delivery.get("address") or {}
    items = o.get("items") or []
    # totalSumm is the authoritative field (set by CRM, works for manual orders too)
    # Fallback to summ, then calculate from items (API-created orders without totalSumm)
    if o.get("totalSumm") not in (None, 0, ""):
        total = float(o["totalSumm"])
    elif o.get("summ") not in (None, 0, ""):
        total = float(o["summ"])
    else:
        total = sum(
            (i.get("initialPrice") or i.get("purchasePrice") or 0)
            * (i.get("quantity") or 1)
            for i in items
        )
    custom   = o.get("customFields") or {}
    now      = datetime.now(timezone.utc).isoformat()

    if extended:
        return {
            "crm_id":       o.get("id"),
            "first_name":   o.get("firstName", ""),
            "last_name":    o.get("lastName", ""),
            "phone":        o.get("phone", ""),
            "email":        o.get("email", ""),
            "status":       o.get("status", ""),
            "order_type":   o.get("orderType", ""),
            "order_method": o.get("orderMethod", ""),
            "city":         address.get("city", ""),
            "address":      address.get("text", ""),
            "total_sum":    total,
            "utm_source":   custom.get("utm_source", ""),
            "items":        json.dumps(items, ensure_ascii=False),
            "synced_at":    now,
        }
    else:
        # Base schema: id, number, status, total_sum, currency,
        # customer_name, customer_phone, created_at, synced_at
        # id = CRM order id (no SERIAL default in this table)
        return {
            "id":              o.get("id"),
            "number":          str(o.get("id", "")),
            "status":          o.get("status", ""),
            "total_sum":       total,
            "currency":        "KZT",
            "customer_name":   f"{o.get('firstName','')} {o.get('lastName','')}".strip(),
            "customer_phone":  o.get("phone", ""),
            "synced_at":       now,
        }


def insert_batch(rows: list[dict]) -> None:
    resp = supabase.table("orders").insert(rows).execute()
    print(f"  Inserted {len(rows)} rows")


def main():
    extended = has_extended_schema()

    print(f"Schema mode: {'EXTENDED (crm_id)' if extended else 'BASE (run supabase/migrate.sql for full schema)'}")
    print("Fetching orders from RetailCRM ...")

    all_orders: list[dict] = []
    page = 1
    while True:
        batch = fetch_crm_orders(page=page)
        if not batch:
            break
        all_orders.extend(batch)
        print(f"  Page {page}: {len(batch)} orders")
        if len(batch) < 100:
            break
        page += 1

    print(f"Total fetched: {len(all_orders)}")
    if not all_orders:
        print("Nothing to sync.")
        return

    # Clear existing rows then re-insert (idempotent sync)
    existing = supabase.table("orders").select("id", count="exact").execute()
    if existing.count and existing.count > 0:
        print(f"  Clearing {existing.count} existing rows ...")
        # Delete in batches using id ranges isn't straightforward;
        # delete all rows by filtering on a condition that's always true
        supabase.table("orders").delete().neq("id", 0).execute()

    rows = [crm_order_to_row(o, extended) for o in all_orders]

    for i in range(0, len(rows), 50):
        insert_batch(rows[i : i + 50])

    print(f"\nSync complete — {len(rows)} orders in Supabase.")


if __name__ == "__main__":
    main()
