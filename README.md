# Order Dashboard

Mini order management system: RetailCRM → Supabase → Static Dashboard + Telegram bot.

## Quick start

```bash
# 1. Install Python deps
pip install -r requirements.txt

# 2. Copy and fill credentials
cp .env.example .env   # edit with real keys

# 3. Load mock orders into RetailCRM
python scripts/load_orders.py

# 4. Sync CRM orders to Supabase
python scripts/sync_to_supabase.py

# 5. Send Telegram summary
python scripts/telegram_bot.py

# 6. Open dashboard locally
open dashboard/index.html
```

## Structure

| Path | Purpose |
|------|---------|
| `scripts/load_orders.py` | POST mock_orders.json → RetailCRM API v5 |
| `scripts/sync_to_supabase.py` | Pull RetailCRM orders → upsert Supabase |
| `scripts/telegram_bot.py` | Send new-order summary to Telegram |
| `dashboard/` | Static HTML/JS/CSS dashboard reading Supabase |
| `supabase/schema.sql` | SQL to create the `orders` table |

## Deploy dashboard to Vercel

```bash
npx vercel --prod
```
