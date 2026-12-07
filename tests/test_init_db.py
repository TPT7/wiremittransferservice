import sqlite3
import tempfile
import unittest
from pathlib import Path

from database.init_db import initialize_database


class DatabaseInitializationTests(unittest.TestCase):
    def test_adds_indexes_to_a_new_database(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "wiremitdb.db"
            sample_data_path = Path(temporary_directory) / "empty_sample_data.sql"
            sample_data_path.write_text("", encoding="utf-8")

            initialize_database(database_path, sample_data_path=sample_data_path)

            connection = sqlite3.connect(database_path)
            try:
                indexes = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'index'"
                    )
                }
            finally:
                connection.close()

            self.assertTrue(
                {
                    "idx_transfers_customer_created",
                    "idx_transfers_customer_status_created",
                    "idx_transfers_status_created",
                }.issubset(indexes)
            )

    def test_adds_indexes_to_an_existing_database(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "wiremitdb.db"
            connection = sqlite3.connect(database_path)
            try:
                connection.executescript(
                    """
                    CREATE TABLE customers (id INTEGER PRIMARY KEY);
                    CREATE TABLE recipients (id INTEGER PRIMARY KEY);
                    CREATE TABLE transfers (
                        id INTEGER PRIMARY KEY,
                        customer_id INTEGER,
                        status TEXT,
                        created_at TEXT
                    );
                    """
                )
            finally:
                connection.close()

            initialize_database(database_path)

            connection = sqlite3.connect(database_path)
            try:
                indexes = {
                    row[0]
                    for row in connection.execute(
                        "SELECT name FROM sqlite_master WHERE type = 'index'"
                    )
                }
            finally:
                connection.close()

            self.assertTrue(
                {
                    "idx_transfers_customer_created",
                    "idx_transfers_customer_status_created",
                    "idx_transfers_status_created",
                }.issubset(indexes)
            )

    def test_initializes_schema_and_sample_data_once(self):
        with tempfile.TemporaryDirectory() as temporary_directory:
            database_path = Path(temporary_directory) / "wiremitdb.db"

            initialize_database(database_path)
            initialize_database(database_path)

            connection = sqlite3.connect(database_path)
            try:
                customers = connection.execute(
                    "SELECT name FROM customers ORDER BY id"
                ).fetchall()
                counts = {
                    table: connection.execute(
                        "SELECT COUNT(*) FROM {}".format(table)
                    ).fetchone()[0]
                    for table in ("customers", "recipients", "transfers")
                }
                violations = connection.execute(
                    "PRAGMA foreign_key_check"
                ).fetchall()
            finally:
                connection.close()

            self.assertEqual(customers[-1][0], "Chiedza Chimodho")
            self.assertEqual(
                counts,
                {"customers": 3, "recipients": 4, "transfers": 10},
            )
            self.assertEqual(violations, [])


if __name__ == "__main__":
    unittest.main()
