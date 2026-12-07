import os
import sqlite3
from pathlib import Path
from typing import Optional


DATABASE_PATH = Path(
    os.environ.get(
        "WIREMIT_DB_PATH",
        Path(__file__).resolve().parents[1] / "wiremit.db",
    )
)
TABLES = {"customers", "recipients", "transfers"}


def initialize_database(
    database_path: Optional[Path] = None,
    schema_path: Optional[Path] = None,
    sample_data_path: Optional[Path] = None,
) -> None:
    database_path = Path(database_path or DATABASE_PATH)
    schema_path = Path(schema_path or Path(__file__).with_name("schema.sql"))
    sample_data_path = Path(
        sample_data_path or Path(__file__).with_name("sample_data.sql")
    )
    indexes_path = Path(__file__).with_name("indexes.sql")
    database_path.parent.mkdir(parents=True, exist_ok=True)

    connection = sqlite3.connect(database_path)
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        existing_tables = {
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "AND name NOT LIKE 'sqlite_%'"
            )
        }
        if existing_tables:
            if existing_tables != TABLES:
                raise RuntimeError(
                    "Database has an incomplete or unexpected schema; refusing to seed it"
                )
            _execute_script_in_transaction(
                connection, indexes_path.read_text(encoding="utf-8")
            )
            return

        schema = schema_path.read_text(encoding="utf-8")
        sample_data = sample_data_path.read_text(encoding="utf-8")
        indexes = indexes_path.read_text(encoding="utf-8")
        _execute_script_in_transaction(
            connection, "\n".join((schema, sample_data, indexes))
        )

        violations = connection.execute("PRAGMA foreign_key_check").fetchall()
        if violations:
            raise RuntimeError("Seed data contains foreign-key violations")
    finally:
        connection.close()


def _execute_script_in_transaction(
    connection: sqlite3.Connection, script: str
) -> None:
    try:
        connection.executescript("BEGIN IMMEDIATE;\n" + script + "\nCOMMIT;")
    except sqlite3.Error:
        connection.rollback()
        raise


if __name__ == "__main__":
    initialize_database()
    print("SQLite database initialized at {}".format(DATABASE_PATH))
