from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Union


Amount = Union[Decimal, int, float, str]
CENT = Decimal("0.01")
MIN_AMOUNT = Decimal("10.00")
MAX_AMOUNT = Decimal("1000.00")
MIN_FEE = Decimal("2.00")
FEE_RATE = Decimal("0.03")


def calculate_fee(amount: Amount) -> Decimal:
    if isinstance(amount, bool):
        raise ValueError("amount must be a USD amount between 10.00 and 1000.00")

    try:
        amount_usd = Decimal(str(amount))
    except (InvalidOperation, ValueError):
        raise ValueError("amount must be a valid USD amount") from None

    if not amount_usd.is_finite() or not MIN_AMOUNT <= amount_usd <= MAX_AMOUNT:
        raise ValueError("amount must be a USD amount between 10.00 and 1000.00")
    if amount_usd != amount_usd.quantize(CENT):
        raise ValueError("amount must have no more than two decimal places")

    fee = (amount_usd * FEE_RATE).quantize(CENT, rounding=ROUND_HALF_UP)
    return max(fee, MIN_FEE)
