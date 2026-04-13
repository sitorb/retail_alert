-- Orders table mirroring RetailCRM structure
CREATE TABLE IF NOT EXISTS orders (
    id            BIGSERIAL PRIMARY KEY,
    crm_id        INTEGER UNIQUE,          -- RetailCRM order id
    first_name    TEXT,
    last_name     TEXT,
    phone         TEXT,
    email         TEXT,
    status        TEXT,
    order_type    TEXT,
    order_method  TEXT,
    city          TEXT,
    address       TEXT,
    total_sum     NUMERIC(12, 2),
    utm_source    TEXT,
    items         JSONB,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    synced_at     TIMESTAMPTZ DEFAULT NOW()
);

-- Index for fast status filtering
CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at DESC);
