PRAGMA foreign_keys = ON;

CREATE TABLE customers (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (trim(name) <> ''),
    email TEXT NOT NULL UNIQUE CHECK (trim(email) <> ''),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now'))
);

CREATE TABLE recipients (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL REFERENCES customers(id) ON DELETE CASCADE,
    name TEXT NOT NULL CHECK (trim(name) <> ''),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    UNIQUE (customer_id, id)
);

CREATE TABLE transfers (
    id INTEGER PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    recipient_id INTEGER NOT NULL,
    amount_cents INTEGER NOT NULL
        CHECK (amount_cents BETWEEN 1000 AND 100000),
    fee_cents INTEGER GENERATED ALWAYS AS (
        max((amount_cents * 3 + 50) / 100, 200)
    ) STORED,
    total_cents INTEGER GENERATED ALWAYS AS (
        amount_cents + max((amount_cents * 3 + 50) / 100, 200)
    ) STORED,
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'PAID', 'FAILED', 'CANCELLED')),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ', 'now')),
    FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE RESTRICT,
    FOREIGN KEY (customer_id, recipient_id)
        REFERENCES recipients(customer_id, id) ON DELETE RESTRICT
);
