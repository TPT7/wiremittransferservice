INSERT INTO customers (id, name, email) VALUES
    (1, 'Tanatswa Chimoto', 'tanatswa@example.com'),
    (2, 'Jonasi Jeke', 'jonasi@example.com'),
    (3, 'Chiedza Chimodho', 'chiedza@example.com'),
    (4, 'Tafara Hombe', 'tafara@example.com');

INSERT INTO recipients (id, customer_id, name) VALUES
    (1, 1, 'Tinotenda Chimoto'),
    (2, 2, 'Janice Jeke'),
    (3, 3, 'Chengetai Chimodho'),
    (4, 1, 'Tanaka Chimoto');

INSERT INTO transfers (id, customer_id, recipient_id, amount_cents, status, created_at)
VALUES
    (1, 1, 1, 10000, 'PENDING', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-3 hours')),
    (2, 1, 4,  1000, 'PAID', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-2 days')),
    (3, 1, 1, 25000, 'FAILED', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-5 days')),
    (4, 2, 2,  5000, 'PENDING', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-30 minutes')),
    (5, 2, 2, 50000, 'PAID', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-1 day')),
    (6, 2, 2,  7500, 'CANCELED', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-8 days')),
    (7, 3, 3,  2000, 'PAID', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-4 hours')),
    (8, 3, 3, 100000, 'PENDING', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-2 hours')),
    (9, 3, 3,  4000, 'FAILED', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-12 days')),
    (10, 1, 4, 8000, 'CANCELED', strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-20 days'));
