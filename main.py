import os
import sqlite3
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import Generator, Literal, Optional

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from calculatefee import calculate_fee


TransferStatus = Literal["PENDING", "PAID", "FAILED", "CANCELLED"]
DEFAULT_DATABASE_PATH = Path(
    os.environ.get("WIREMIT_DB_PATH", Path(__file__).with_name("wiremit.db"))
)


class TransferRequest(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra="forbid")

    customer_id: int = Field(alias="customerId", gt=0)
    recipient_id: int = Field(alias="recipientId", gt=0)
    amount: Decimal = Field(
        ge=Decimal("10.00"),
        le=Decimal("1000.00"),
        max_digits=6,
        decimal_places=2,
    )


class TransferResponse(BaseModel):
    id: int
    customerId: int
    recipientId: int
    customerName: str
    recipientName: str
    amount: float
    fee: float
    total: float
    status: TransferStatus
    createdAt: str


class RecipientSummary(BaseModel):
    id: int
    name: str


class CustomerSummary(BaseModel):
    id: int
    name: str
    email: str
    recipients: list[RecipientSummary]


@contextmanager
def database_connection(
    database_path: Path,
) -> Generator[sqlite3.Connection, None, None]:
    connection = sqlite3.connect(database_path, timeout=5.0)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def serialize_transfer(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "customerId": row["customer_id"],
        "recipientId": row["recipient_id"],
        "customerName": row["customer_name"],
        "recipientName": row["recipient_name"],
        "amount": row["amount_cents"] / 100,
        "fee": row["fee_cents"] / 100,
        "total": row["total_cents"] / 100,
        "status": row["status"],
        "createdAt": row["created_at"],
    }


TRANSFER_DETAILS_QUERY = """
    SELECT t.*, c.name AS customer_name, r.name AS recipient_name
    FROM transfers AS t
    JOIN customers AS c ON c.id = t.customer_id
    JOIN recipients AS r
        ON r.id = t.recipient_id
       AND r.customer_id = t.customer_id
    """


def create_app(database_path: Optional[Path] = None) -> FastAPI:
    app = FastAPI(title="Wiremit Transfer Service")
    app.state.database_path = Path(database_path or DEFAULT_DATABASE_PATH)

    @app.exception_handler(RequestValidationError)
    async def invalid_request_handler(
        request: Request, error: RequestValidationError
    ) -> JSONResponse:
        details = "; ".join(
            "{}: {}".format(".".join(str(part) for part in item["loc"]), item["msg"])
            for item in error.errors()
        )
        return JSONResponse(
            status_code=400,
            content={"detail": "Invalid request for {}: {}".format(request.url.path, details)},
        )

    @app.get("/health")
    def health() -> dict:
        try:
            if not app.state.database_path.is_file():
                raise sqlite3.OperationalError("database file does not exist")
            with database_connection(app.state.database_path) as connection:
                connection.execute("SELECT id FROM customers LIMIT 0")
        except (OSError, sqlite3.Error):
            raise HTTPException(
                status_code=503,
                detail={"status": "error", "message": "Database unavailable"},
            ) from None
        return {"status": "ok"}

    @app.post("/transfers", response_model=TransferResponse, status_code=201)
    def create_transfer(payload: TransferRequest) -> dict:
        amount_cents = int(payload.amount * 100)
        fee_cents = int(calculate_fee(payload.amount) * 100)

        with database_connection(app.state.database_path) as connection:
            customer = connection.execute(
                """
                SELECT c.id, r.id AS recipient_id
                FROM customers AS c
                LEFT JOIN recipients AS r
                    ON r.id = ? AND r.customer_id = c.id
                WHERE c.id = ?
                """,
                (payload.recipient_id, payload.customer_id),
            ).fetchone()
            if customer is None:
                raise HTTPException(
                    status_code=400,
                    detail="customerId does not identify an existing customer",
                )

            if customer["recipient_id"] is None:
                raise HTTPException(
                    status_code=400,
                    detail="recipientId does not belong to customerId",
                )

            cursor = connection.execute(
                """
                INSERT INTO transfers (customer_id, recipient_id, amount_cents, status)
                VALUES (?, ?, ?, 'PENDING')
                """,
                (payload.customer_id, payload.recipient_id, amount_cents),
            )
            row = connection.execute(
                TRANSFER_DETAILS_QUERY + "WHERE t.id = ?",
                (cursor.lastrowid,),
            ).fetchone()

            if row["fee_cents"] != fee_cents:
                raise HTTPException(
                    status_code=500,
                    detail="Stored transfer fee does not match calculated fee",
                )
            return serialize_transfer(row)

    @app.get("/transfers/{transfer_id}", response_model=TransferResponse)
    def get_transfer(transfer_id: int) -> dict:
        with database_connection(app.state.database_path) as connection:
            row = connection.execute(
                TRANSFER_DETAILS_QUERY + "WHERE t.id = ?",
                (transfer_id,),
            ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Transfer not found")
        return serialize_transfer(row)

    @app.patch(
        "/transfers/{transfer_id}/cancel",
        response_model=TransferResponse,
    )
    def cancel_transfer(transfer_id: int) -> dict:
        with database_connection(app.state.database_path) as connection:
            cursor = connection.execute(
                """
                UPDATE transfers
                SET status = 'CANCELLED'
                WHERE id = ? AND status = 'PENDING'
                """,
                (transfer_id,),
            )
            if cursor.rowcount == 0:
                row = connection.execute(
                    "SELECT status FROM transfers WHERE id = ?",
                    (transfer_id,),
                ).fetchone()
                if row is None:
                    raise HTTPException(status_code=404, detail="Transfer not found")
                raise HTTPException(
                    status_code=409,
                    detail="Only PENDING transfers can be canceled",
                )

            row = connection.execute(
                TRANSFER_DETAILS_QUERY + "WHERE t.id = ?",
                (transfer_id,),
            ).fetchone()
            return serialize_transfer(row)

    @app.patch(
        "/transfers/{transfer_id}/approve",
        response_model=TransferResponse,
    )
    def approve_transfer(transfer_id: int) -> dict:
        with database_connection(app.state.database_path) as connection:
            cursor = connection.execute(
                """
                UPDATE transfers
                SET status = 'PAID'
                WHERE id = ? AND status = 'PENDING'
                """,
                (transfer_id,),
            )
            if cursor.rowcount == 0:
                row = connection.execute(
                    "SELECT status FROM transfers WHERE id = ?",
                    (transfer_id,),
                ).fetchone()
                if row is None:
                    raise HTTPException(status_code=404, detail="Transfer not found")
                raise HTTPException(
                    status_code=409,
                    detail="Only PENDING transfers can be approved",
                )

            row = connection.execute(
                TRANSFER_DETAILS_QUERY + "WHERE t.id = ?",
                (transfer_id,),
            ).fetchone()
            return serialize_transfer(row)

    @app.get("/customers", response_model=list[CustomerSummary])
    def list_customers() -> list[dict]:
        with database_connection(app.state.database_path) as connection:
            rows = connection.execute(
                """
                SELECT
                    c.id AS customer_id,
                    c.name AS customer_name,
                    c.email AS customer_email,
                    r.id AS recipient_id,
                    r.name AS recipient_name
                FROM customers AS c
                LEFT JOIN recipients AS r ON r.customer_id = c.id
                ORDER BY c.name, c.id, r.name, r.id
                """
            ).fetchall()

        customers = {}
        for row in rows:
            customer = customers.setdefault(
                row["customer_id"],
                {
                    "id": row["customer_id"],
                    "name": row["customer_name"],
                    "email": row["customer_email"],
                    "recipients": [],
                },
            )
            if row["recipient_id"] is not None:
                customer["recipients"].append(
                    {"id": row["recipient_id"], "name": row["recipient_name"]}
                )
        return list(customers.values())

    @app.get(
        "/customers/{customer_id}/transfers",
        response_model=list[TransferResponse],
    )
    def list_customer_transfers(
        customer_id: int,
        status: Optional[TransferStatus] = Query(default=None),
    ) -> list[dict]:
        with database_connection(app.state.database_path) as connection:
            customer = connection.execute(
                "SELECT id FROM customers WHERE id = ?",
                (customer_id,),
            ).fetchone()
            if customer is None:
                raise HTTPException(status_code=404, detail="Customer not found")

            if status is None:
                rows = connection.execute(
                    TRANSFER_DETAILS_QUERY
                    + """
                    WHERE t.customer_id = ?
                    ORDER BY t.created_at DESC, t.id DESC
                    """,
                    (customer_id,),
                ).fetchall()
            else:
                rows = connection.execute(
                    TRANSFER_DETAILS_QUERY
                    + """
                    WHERE t.customer_id = ? AND t.status = ?
                    ORDER BY t.created_at DESC, t.id DESC
                    """,
                    (customer_id, status),
                ).fetchall()
        return [serialize_transfer(row) for row in rows]

    return app


app = create_app()
