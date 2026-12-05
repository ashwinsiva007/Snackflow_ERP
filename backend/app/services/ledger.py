from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.decimal_utils import quantize_qty, quantize_rate, to_decimal
from app.models.enums import LedgerSourceType
from app.models.masters import Item
from app.models.transactions import StockLedger


class InsufficientStockError(ValueError):
    """Raised when an OUT movement would push item balance below zero."""


@dataclass(frozen=True)
class LedgerEntryView:
    id: int
    item_id: int
    tx_date: datetime
    source_type: str
    source_id: int
    qty_in: Decimal
    qty_out: Decimal
    rate: Decimal
    avg_rate_after: Decimal
    running_balance: Decimal
    notes: Optional[str]


def _lock_item(db: Session, item_id: int) -> Item:
    """Lock the item row FOR UPDATE to serialize concurrent stock ledger updates."""
    item = db.scalar(select(Item).where(Item.id == item_id).with_for_update())
    if item is None:
        raise ValueError(f"Item {item_id} not found")
    return item


def get_balance(db: Session, item_id: int) -> Decimal:
    """Return current stock balance for an item from the stock_balances SQL view."""
    val = db.scalar(
        text("SELECT balance FROM stock_balances WHERE item_id = :item_id"),
        {"item_id": item_id},
    )
    if val is None:
        return Decimal("0.000")
    return quantize_qty(to_decimal(val))


def get_current_avg_rate(db: Session, item_id: int) -> Decimal:
    """Return the latest running weighted-average rate for an item."""
    latest = db.scalar(
        select(StockLedger.avg_rate_after)
        .where(StockLedger.item_id == item_id)
        .order_by(StockLedger.id.desc())
        .limit(1)
    )
    if latest is None:
        return Decimal("0.0000")
    return quantize_rate(to_decimal(latest))


def post_in(
    db: Session,
    *,
    item_id: int,
    qty: Decimal,
    rate: Decimal,
    source_type: LedgerSourceType,
    source_id: int,
    tx_date: Optional[datetime] = None,
    notes: Optional[str] = None,
) -> StockLedger:
    """Append an IN movement to stock_ledger and update running weighted-average rate."""
    qty_dec = quantize_qty(to_decimal(qty))
    rate_dec = quantize_rate(to_decimal(rate))
    if qty_dec <= Decimal("0"):
        raise ValueError("qty for post_in must be strictly positive")
    if rate_dec < Decimal("0"):
        raise ValueError("rate for post_in cannot be negative")

    _lock_item(db, item_id)
    cur_bal = get_balance(db, item_id)
    cur_avg = get_current_avg_rate(db, item_id)

    if cur_bal <= Decimal("0"):
        new_avg = rate_dec
    else:
        total_value = (cur_bal * cur_avg) + (qty_dec * rate_dec)
        new_avg = quantize_rate(total_value / (cur_bal + qty_dec))

    row = StockLedger(
        item_id=item_id,
        tx_date=tx_date or datetime.now(timezone.utc),
        source_type=source_type,
        source_id=source_id,
        qty_in=qty_dec,
        qty_out=Decimal("0.000"),
        rate=rate_dec,
        avg_rate_after=new_avg,
        notes=notes,
    )
    db.add(row)
    db.flush()
    return row


def post_out(
    db: Session,
    *,
    item_id: int,
    qty: Decimal,
    source_type: LedgerSourceType,
    source_id: int,
    rate: Optional[Decimal] = None,
    tx_date: Optional[datetime] = None,
    notes: Optional[str] = None,
) -> StockLedger:
    """Append an OUT movement to stock_ledger; reject negative stock unless ADJUSTMENT."""
    qty_dec = quantize_qty(to_decimal(qty))
    if qty_dec <= Decimal("0"):
        raise ValueError("qty for post_out must be strictly positive")

    _lock_item(db, item_id)
    cur_bal = get_balance(db, item_id)
    cur_avg = get_current_avg_rate(db, item_id)

    if cur_bal - qty_dec < Decimal("0") and source_type != LedgerSourceType.ADJUSTMENT:
        raise InsufficientStockError(
            f"Insufficient stock for item {item_id}: available {cur_bal}, requested {qty_dec}"
        )

    tx_rate = quantize_rate(to_decimal(rate)) if rate is not None else cur_avg

    row = StockLedger(
        item_id=item_id,
        tx_date=tx_date or datetime.now(timezone.utc),
        source_type=source_type,
        source_id=source_id,
        qty_in=Decimal("0.000"),
        qty_out=qty_dec,
        rate=tx_rate,
        avg_rate_after=cur_avg,
        notes=notes,
    )
    db.add(row)
    db.flush()
    return row


def get_ledger(
    db: Session,
    *,
    item_id: int,
    date_from: Optional[datetime] = None,
    date_to: Optional[datetime] = None,
) -> list[LedgerEntryView]:
    """Return item ledger rows with true historical running balance via SQL window function."""
    sql = """
        WITH running AS (
            SELECT
                id,
                item_id,
                tx_date,
                source_type,
                source_id,
                qty_in,
                qty_out,
                rate,
                avg_rate_after,
                notes,
                SUM(qty_in - qty_out) OVER (
                    PARTITION BY item_id
                    ORDER BY tx_date ASC, id ASC
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) AS running_balance
            FROM stock_ledger
            WHERE item_id = :item_id
        )
        SELECT
            id,
            item_id,
            tx_date,
            source_type,
            source_id,
            qty_in,
            qty_out,
            rate,
            avg_rate_after,
            running_balance,
            notes
        FROM running
        WHERE 1=1
    """
    params: dict[str, object] = {"item_id": item_id}
    if date_from is not None:
        sql += " AND tx_date >= :date_from"
        params["date_from"] = date_from
    if date_to is not None:
        sql += " AND tx_date <= :date_to"
        params["date_to"] = date_to
    sql += " ORDER BY tx_date ASC, id ASC"

    rows = db.execute(text(sql), params).mappings().all()
    return [
        LedgerEntryView(
            id=int(r["id"]),
            item_id=int(r["item_id"]),
            tx_date=r["tx_date"],
            source_type=str(r["source_type"]),
            source_id=int(r["source_id"]),
            qty_in=quantize_qty(to_decimal(r["qty_in"])),
            qty_out=quantize_qty(to_decimal(r["qty_out"])),
            rate=quantize_rate(to_decimal(r["rate"])),
            avg_rate_after=quantize_rate(to_decimal(r["avg_rate_after"])),
            running_balance=quantize_qty(to_decimal(r["running_balance"])),
            notes=r["notes"],
        )
        for r in rows
    ]
