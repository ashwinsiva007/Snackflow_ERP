from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
from enum import Enum
from typing import Any

MONEY_QUANT = Decimal("0.01")
RATE_QUANT = Decimal("0.0001")
QTY_QUANT = Decimal("0.001")


def to_decimal(value: Decimal | int | str) -> Decimal:
    """Convert numeric input to Decimal, strictly rejecting float."""
    if isinstance(value, float):
        raise TypeError("float is forbidden for money and quantities; pass Decimal or str")
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def quantize_money(value: Decimal | int | str) -> Decimal:
    """Quantize monetary value to NUMERIC(14, 2) using ROUND_HALF_UP."""
    return to_decimal(value).quantize(MONEY_QUANT, rounding=ROUND_HALF_UP)


def quantize_rate(value: Decimal | int | str) -> Decimal:
    """Quantize rate value to NUMERIC(14, 4) using ROUND_HALF_UP."""
    return to_decimal(value).quantize(RATE_QUANT, rounding=ROUND_HALF_UP)


def quantize_qty(value: Decimal | int | str) -> Decimal:
    """Quantize quantity value to NUMERIC(14, 3) using ROUND_HALF_UP."""
    return to_decimal(value).quantize(QTY_QUANT, rounding=ROUND_HALF_UP)


def to_json_safe(obj: Any) -> Any:
    """Recursively convert Decimal, date/datetime, and Enum values for JSONB storage."""
    if obj is None:
        return None
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    if isinstance(obj, Enum):
        return obj.value
    if isinstance(obj, dict):
        return {str(k): to_json_safe(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [to_json_safe(v) for v in obj]
    return obj
