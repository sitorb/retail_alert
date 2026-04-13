"""
load_orders.py
Reads mock_orders.json and creates orders in RetailCRM via API v5.
Reads credentials from ../.env (project root) or environment.
"""

import json
import os
import sys
import time
from pathlib import Path
from dotenv import load_dotenv
import requests

# ── Load .env from project root (my-dashboard/.env) ────────────────────────
ROOT = Path(__file__).resolve().parents[2]   # my-dashboard/
load_dotenv(ROOT / ".env")

RETAILCRM_URL = os.getenv("RETAILCRM_URL", "").rstrip("/")
RETAILCRM_API_KEY = os.getenv("RETAILCRM_API_KEY", "")

if not RETAILCRM_URL or not RETAILCRM_API_KEY:
    sys.exit("[ERROR] RETAILCRM_URL or RETAILCRM_API_KEY not set in .env")

MOCK_FILE = ROOT / "mock_orders.json"
API_ORDERS = f"{RETAILCRM_URL}/api/v5/orders/create"


def build_payload(order: dict) -> dict:
    """Convert mock order dict → RetailCRM v5 order payload."""
    items = [
        {
            "offer": {"name": item["productName"]},
            "quantity": item["quantity"],
            "initialPrice": item["initialPrice"],
        }
        for item in order.get("items", [])
    ]

    payload = {
        "firstName": order.get("firstName", ""),
        "lastName": order.get("lastName", ""),
        "phone": order.get("phone", ""),
        "email": order.get("email", ""),
        "orderType": order.get("orderType", "eshop-individual"),
        "orderMethod": order.get("orderMethod", "shopping-cart"),
        "status": order.get("status", "new"),
        "items": items,
    }

    delivery = order.get("delivery", {})
    address = delivery.get("address", {})
    if address:
        payload["delivery"] = {
            "address": {
                "city": address.get("city", ""),
                "text": address.get("text", ""),
            }
        }

    custom = order.get("customFields", {})
    if custom:
        payload["customFields"] = custom

    return payload


def create_order(order: dict, index: int) -> dict | None:
    payload = build_payload(order)
    data = {
        "apiKey": RETAILCRM_API_KEY,
        "order": json.dumps(payload, ensure_ascii=False),
        "site": RETAILCRM_URL.split("//")[1].split(".")[0],  # subdomain as site code
    }

    try:
        resp = requests.post(API_ORDERS, data=data, timeout=15)
        result = resp.json()
    except requests.RequestException as e:
        print(f"  [#{index}] Network error: {e}")
        return None
    except json.JSONDecodeError:
        print(f"  [#{index}] Bad JSON response: {resp.text[:200]}")
        return None

    if resp.status_code == 201 and result.get("success"):
        crm_id = result.get("id")
        print(f"  [#{index}] OK — CRM id={crm_id}  {order['firstName']} {order['lastName']}")
        return {"crm_id": crm_id, "order": order}
    else:
        errors = result.get("errors") or result.get("errorMsg") or result
        print(f"  [#{index}] FAIL — {errors}")
        return None


def main():
    if not MOCK_FILE.exists():
        sys.exit(f"[ERROR] {MOCK_FILE} not found")

    with open(MOCK_FILE, encoding="utf-8") as f:
        orders = json.load(f)

    print(f"Loaded {len(orders)} orders from {MOCK_FILE.name}")
    print(f"Target: {RETAILCRM_URL}\n")

    success, failed = 0, 0
    created_ids = []

    for i, order in enumerate(orders, start=1):
        result = create_order(order, i)
        if result:
            success += 1
            if result["crm_id"]:
                created_ids.append(result["crm_id"])
        else:
            failed += 1
        time.sleep(0.3)   # be polite to the API

    print(f"\nDone: {success} created, {failed} failed")
    if created_ids:
        ids_file = ROOT / "order-dashboard" / "crm_ids.json"
        with open(ids_file, "w", encoding="utf-8") as f:
            json.dump(created_ids, f)
        print(f"CRM IDs saved → {ids_file}")


if __name__ == "__main__":
    main()
