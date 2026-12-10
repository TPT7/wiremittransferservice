import sqlite3
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from main import create_app


class TransferApiTests(unittest.TestCase):
    def setUp(self):
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.database_path = Path(self.temporary_directory.name) / "wiremit-test.db"
        connection = sqlite3.connect(self.database_path)
        try:
            connection.executescript(
                (
                    Path(__file__).resolve().parents[1]
                    / "database"
                    / "schema.sql"
                ).read_text(encoding="utf-8")
            )
            connection.executemany(
                "INSERT INTO customers (id, name, email) VALUES (?, ?, ?)",
                (
                    (1, "Customer One", "one@example.com"),
                    (2, "Customer Two", "two@example.com"),
                ),
            )
            connection.executemany(
                "INSERT INTO recipients (id, customer_id, name) VALUES (?, ?, ?)",
                (
                    (1, 1, "Recipient One"),
                    (2, 2, "Recipient Two"),
                ),
            )
            connection.execute(
                """
                INSERT INTO transfers (id, customer_id, recipient_id, amount_cents, status)
                VALUES (1, 1, 1, 10000, 'PENDING')
                """
            )
            connection.execute(
                """
                INSERT INTO transfers (id, customer_id, recipient_id, amount_cents, status)
                VALUES (2, 1, 1, 5000, 'PAID')
                """
            )
            connection.commit()
        finally:
            connection.close()

        self.client = TestClient(create_app(self.database_path))

    def tearDown(self):
        self.client.close()
        self.temporary_directory.cleanup()

    def test_health_reports_database_available(self):
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_health_reports_database_unavailable(self):
        missing_database = self.database_path.parent / "missing.db"
        client = TestClient(create_app(missing_database))
        try:
            response = client.get("/health")
        finally:
            client.close()

        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["status"], "error")

    def test_create_transfer_calculates_fee_and_returns_pending(self):
        response = self.client.post(
            "/transfers",
            json={"customerId": 1, "recipientId": 1, "amount": 100.00},
        )
        self.assertEqual(response.status_code, 201)
        result = response.json()
        self.assertEqual(result["id"], 3)
        self.assertEqual(result["customerId"], 1)
        self.assertEqual(result["recipientId"], 1)
        self.assertEqual(result["customerName"], "Customer One")
        self.assertEqual(result["recipientName"], "Recipient One")
        self.assertEqual(result["amount"], 100.0)
        self.assertEqual(result["fee"], 3.0)
        self.assertEqual(result["total"], 103.0)
        self.assertEqual(result["status"], "PENDING")
        self.assertIsInstance(result["createdAt"], str)

    def test_create_transfer_rejects_amount_outside_limits(self):
        response = self.client.post(
            "/transfers",
            json={"customerId": 1, "recipientId": 1, "amount": 9.99},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("amount", response.json()["detail"])

    def test_create_transfer_rejects_missing_customer(self):
        response = self.client.post(
            "/transfers",
            json={"customerId": 999, "recipientId": 1, "amount": 100},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("customerId", response.json()["detail"])

    def test_create_transfer_rejects_recipient_from_another_customer(self):
        response = self.client.post(
            "/transfers",
            json={"customerId": 1, "recipientId": 2, "amount": 100},
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("does not belong", response.json()["detail"])

    def test_get_transfer_returns_404_for_missing_transfer(self):
        response = self.client.get("/transfers/999")
        self.assertEqual(response.status_code, 404)

    def test_get_transfer_returns_existing_transfer(self):
        response = self.client.get("/transfers/1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["customerId"], 1)
        self.assertEqual(response.json()["customerName"], "Customer One")
        self.assertEqual(response.json()["recipientName"], "Recipient One")
        self.assertEqual(response.json()["status"], "PENDING")

    def test_list_customers_includes_names_and_saved_recipients(self):
        response = self.client.get("/customers")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            [
                {
                    "id": 1,
                    "name": "Customer One",
                    "email": "one@example.com",
                    "recipients": [{"id": 1, "name": "Recipient One"}],
                },
                {
                    "id": 2,
                    "name": "Customer Two",
                    "email": "two@example.com",
                    "recipients": [{"id": 2, "name": "Recipient Two"}],
                },
            ],
        )

    def test_cancel_pending_transfer_and_conflict_for_paid_transfer(self):
        canceled = self.client.patch("/transfers/1/cancel")
        self.assertEqual(canceled.status_code, 200)
        self.assertEqual(canceled.json()["status"], "CANCELLED")

        conflict = self.client.patch("/transfers/2/cancel")
        self.assertEqual(conflict.status_code, 409)

    def test_approve_pending_transfer_and_conflict_for_paid_transfer(self):
        approved = self.client.patch("/transfers/1/approve")
        self.assertEqual(approved.status_code, 200)
        self.assertEqual(approved.json()["status"], "PAID")

        conflict = self.client.patch("/transfers/2/approve")
        self.assertEqual(conflict.status_code, 409)

    def test_list_customer_transfers_newest_first_and_filter_by_status(self):
        newest = self.client.post(
            "/transfers",
            json={"customerId": 1, "recipientId": 1, "amount": 50},
        )
        self.assertEqual(newest.status_code, 201)

        all_transfers = self.client.get("/customers/1/transfers")
        self.assertEqual(all_transfers.status_code, 200)
        self.assertEqual(
            [transfer["id"] for transfer in all_transfers.json()],
            [3, 2, 1],
        )

        pending = self.client.get(
            "/customers/1/transfers",
            params={"status": "PENDING"},
        )
        self.assertEqual(
            [transfer["id"] for transfer in pending.json()],
            [3, 1],
        )


if __name__ == "__main__":
    unittest.main()
