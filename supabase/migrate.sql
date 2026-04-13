-- migrate.sql
-- Run this once in the Supabase SQL Editor to extend the orders table
-- with all fields needed by the dashboard.

ALTER TABLE orders
  ADD COLUMN IF NOT EXISTS crm_id      INTEGER UNIQUE,
  ADD COLUMN IF NOT EXISTS first_name  TEXT,
  ADD COLUMN IF NOT EXISTS last_name   TEXT,
  ADD COLUMN IF NOT EXISTS phone       TEXT,
  ADD COLUMN IF NOT EXISTS email       TEXT,
  ADD COLUMN IF NOT EXISTS order_type  TEXT,
  ADD COLUMN IF NOT EXISTS order_method TEXT,
  ADD COLUMN IF NOT EXISTS city        TEXT,
  ADD COLUMN IF NOT EXISTS address     TEXT,
  ADD COLUMN IF NOT EXISTS utm_source  TEXT,
  ADD COLUMN IF NOT EXISTS items       JSONB;

-- Index for dashboard filtering
CREATE INDEX IF NOT EXISTS idx_orders_crm_id    ON orders(crm_id);
CREATE INDEX IF NOT EXISTS idx_orders_status    ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_city      ON orders(city);
CREATE INDEX IF NOT EXISTS idx_orders_synced_at ON orders(synced_at DESC);
