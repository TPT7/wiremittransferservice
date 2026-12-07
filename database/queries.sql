-- (a) List of PENDING transfers older than 1 hour with customer and recipient names.
SELECT
    t.id AS transfer_id,
    c.name AS customer_name,
    r.name AS recipient_name,
    t.amount_cents / 100.0 AS amount_usd,
    t.fee_cents / 100.0 AS fee_usd,
    t.total_cents / 100.0 AS total_usd,
    t.created_at
FROM transfers AS t
JOIN customers AS c ON c.id = t.customer_id
JOIN recipients AS r
    ON r.id = t.recipient_id
   AND r.customer_id = t.customer_id
WHERE t.status = 'PENDING'
  AND t.created_at < strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-1 hour')
ORDER BY t.created_at ASC;

-- (b) The total amount and total fees per customer for this month.
SELECT
    c.id AS customer_id,
    c.name AS customer_name,
    COALESCE(SUM(t.amount_cents), 0) / 100.0 AS total_amount_usd,
    COALESCE(SUM(t.fee_cents), 0) / 100.0 AS total_fees_usd
FROM customers AS c
LEFT JOIN transfers AS t
    ON t.customer_id = c.id
   AND date(t.created_at) >= date('now', 'start of month')
   AND date(t.created_at) < date('now', 'start of month', '+1 month')
GROUP BY c.id, c.name
ORDER BY total_amount_usd DESC, total_fees_usd DESC, c.id;

-- (c) Customers who have never sent a transfer.
SELECT c.id AS customer_id, c.name AS customer_name, c.email
FROM customers AS c
WHERE NOT EXISTS (
    SELECT 1
    FROM transfers AS t
    WHERE t.customer_id = c.id
)
ORDER BY c.id;
