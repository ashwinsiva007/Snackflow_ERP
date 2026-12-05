from collections import defaultdict
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.decimal_utils import (
    quantize_money,
    quantize_qty,
    quantize_rate,
    to_decimal,
)
from app.models.enums import ItemType, LedgerSourceType
from app.models.masters import Item
from app.models.transactions import StockAdjustment
from app.schemas.stock import StockAdjustmentCreate, StockSummaryItem, StockSummaryResponse
from app.services.audit import write_audit_log
from app.services.ledger import get_balance, get_current_avg_rate, post_in, post_out
from app.services.units import convert_to_base_unit


def get_stock_summary(
    db: Session, item_type: Optional[ItemType] = None
) -> StockSummaryResponse:
    """Compute stock summary from stock_balances view and stock_ledger movement buckets."""
    sql = """
        SELECT
            sb.item_id,
            sb.sku,
            sb.name,
            sb.item_type,
            sb.base_unit,
            i.reorder_level,
            COALESCE(SUM(CASE WHEN sl.source_type = 'OPENING'
                              THEN sl.qty_in - sl.qty_out ELSE 0 END), 0) AS opening,
            COALESCE(SUM(CASE WHEN sl.source_type IN ('PURCHASE', 'PRODUCTION_OUTPUT', 'CREDIT_NOTE')
                              THEN sl.qty_in ELSE 0 END), 0) AS receipts,
            COALESCE(SUM(CASE WHEN sl.source_type IN ('PRODUCTION_ISSUE', 'PRODUCTION_WASTE', 'DISPATCH')
                              THEN sl.qty_out ELSE 0 END), 0) AS issues,
            COALESCE(SUM(CASE WHEN sl.source_type = 'ADJUSTMENT'
                              THEN sl.qty_in - sl.qty_out ELSE 0 END), 0) AS adjustments,
            sb.balance AS closing,
            COALESCE((
                SELECT sl2.avg_rate_after
                FROM stock_ledger sl2
                WHERE sl2.item_id = sb.item_id
                ORDER BY sl2.id DESC
                LIMIT 1
            ), 0) AS avg_rate
        FROM stock_balances sb
        JOIN items i ON i.id = sb.item_id
        LEFT JOIN stock_ledger sl ON sl.item_id = sb.item_id
        WHERE 1=1
    """
    params: dict[str, object] = {}
    if item_type is not None:
        sql += " AND sb.item_type = :item_type"
        params["item_type"] = item_type.value
    sql += " GROUP BY sb.item_id, sb.sku, sb.name, sb.item_type, sb.base_unit, i.reorder_level, sb.balance ORDER BY sb.item_id"

    rows = db.execute(text(sql), params).mappings().all()
    items: list[StockSummaryItem] = []
    by_type: dict[str, list[StockSummaryItem]] = defaultdict(list)

    for r in rows:
        closing = quantize_qty(to_decimal(r["closing"]))
        avg_rate = quantize_rate(to_decimal(r["avg_rate"]))
        reorder = quantize_qty(to_decimal(r["reorder_level"]))
        entry = StockSummaryItem(
            item_id=int(r["item_id"]),
            sku=str(r["sku"]),
            name=str(r["name"]),
            item_type=ItemType(r["item_type"]),
            base_unit=str(r["base_unit"]),
            opening=quantize_qty(to_decimal(r["opening"])),
            receipts=quantize_qty(to_decimal(r["receipts"])),
            issues=quantize_qty(to_decimal(r["issues"])),
            adjustments=quantize_qty(to_decimal(r["adjustments"])),
            closing=closing,
            avg_rate=avg_rate,
            stock_value=quantize_money(closing * avg_rate),
            below_reorder_level=closing <= reorder and reorder > Decimal("0"),
        )
        items.append(entry)
        by_type[entry.item_type.value].append(entry)

    return StockSummaryResponse(items=items, by_type=dict(by_type))


def create_stock_adjustment(
    db: Session, payload: StockAdjustmentCreate, user_id: int
) -> StockAdjustment:
    """Record a stock adjustment document, post ADJUSTMENT ledger row, and audit log."""
    item = db.get(Item, payload.item_id)
    if item is None:
        raise ValueError(f"Item {payload.item_id} not found")

    raw_delta = to_decimal(payload.qty_delta)
    abs_delta_base, _ = convert_to_base_unit(
        db, item, abs(raw_delta), unit_ref=payload.unit
    )
    if abs_delta_base <= Decimal("0"):
        raise ValueError("Converted adjustment quantity must be non-zero")

    signed_base_delta = abs_delta_base if raw_delta > Decimal("0") else -abs_delta_base
    before_balance = get_balance(db, item.id)

    if payload.rate is not None:
        rate_per_base = quantize_rate(
            (abs(raw_delta) * to_decimal(payload.rate)) / abs_delta_base
        )
    else:
        rate_per_base = get_current_avg_rate(db, item.id)

    adj = StockAdjustment(
        adjustment_number=f"TMP-{uuid4().hex[:12]}",
        item_id=item.id,
        qty_delta=signed_base_delta,
        rate=rate_per_base,
        reason=payload.reason,
        user_id=user_id,
    )
    db.add(adj)
    db.flush()
    adj.adjustment_number = f"ADJ-{adj.id:05d}"

    if signed_base_delta > Decimal("0"):
        post_in(
            db,
            item_id=item.id,
            qty=abs_delta_base,
            rate=rate_per_base,
            source_type=LedgerSourceType.ADJUSTMENT,
            source_id=adj.id,
            notes=payload.reason,
        )
    else:
        post_out(
            db,
            item_id=item.id,
            qty=abs_delta_base,
            source_type=LedgerSourceType.ADJUSTMENT,
            source_id=adj.id,
            rate=rate_per_base,
            notes=payload.reason,
        )

    after_balance = get_balance(db, item.id)

    write_audit_log(
        db,
        user_id=user_id,
        entity="stock_adjustment",
        entity_id=adj.id,
        action="CREATE",
        before={"item_id": item.id, "balance": before_balance},
        after={
            "adjustment_number": adj.adjustment_number,
            "item_id": item.id,
            "qty_delta": signed_base_delta,
            "rate": rate_per_base,
            "reason": payload.reason,
            "balance": after_balance,
        },
    )

    db.commit()
    db.refresh(adj)
    return adj
