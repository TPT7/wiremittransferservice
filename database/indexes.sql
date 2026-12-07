CREATE INDEX IF NOT EXISTS idx_transfers_customer_created
    ON transfers (customer_id, created_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_transfers_customer_status_created
    ON transfers (customer_id, status, created_at DESC, id DESC);

CREATE INDEX IF NOT EXISTS idx_transfers_status_created
    ON transfers (status, created_at);
