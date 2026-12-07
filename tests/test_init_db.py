import sqlite3
import tempfile
import unittest
from pathlib import Path

from database.init_db import initialize_database


class DatabaseInitializationTests(unittest.TestCase):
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

            self.assertEqual(customers[-1][0], "Tafara Hombe")
            self.assertEqual(
                counts,
                {"customers": 4, "recipients": 4, "transfers": 10},
            )
            self.assertEqual(violations, [])


if __name__ == "__main__":
    unittest.main()
