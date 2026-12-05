from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.models.core import AuditLog
from app.models.enums import LedgerSourceType
from app.models.masters import Item, Unit, UnitConversion
from app.models.transactions import StockLedger
from app.schemas.stock import StockAdjustmentCreate
from app.services.ledger import (
    InsufficientStockError,
    get_balance,
    get_current_avg_rate,
    get_ledger,
    post_in,
    post_out,
)
from app.services.stock import create_stock_adjustment
from app.services.units import UnitConversionError, convert_between_units, convert_to_base_unit


def test_unit_conversions(db: Session) -> None:
    kg = db.scalar(select(Unit).where(Unit.code == "kg"))
    g = db.scalar(select(Unit).where(Unit.code == "g"))
    litre = db.scalar(select(Unit).where(Unit.code == "L"))
    ml = db.scalar(select(Unit).where(Unit.code == "ml"))
    carton = db.scalar(select(Unit).where(Unit.code == "carton"))
    packet = db.scalar(select(Unit).where(Unit.code == "packet"))
    flour = db.scalar(select(Item).where(Item.sku == "RAW-FLOUR"))
    assert all([kg, g, litre, ml, carton, packet, flour])

    assert convert_between_units(db, Decimal("1.5"), kg.id, g.id) == Decimal("1500.000")
    assert convert_between_units(db, Decimal("500"), g.id, kg.id) == Decimal("0.500")
    assert convert_between_units(db, Decimal("2.5"), litre.id, ml.id) == Decimal("2500.000")
    assert convert_between_units(db, Decimal("250"), ml.id, litre.id) == Decimal("0.250")
    assert convert_between_units(db, Decimal("1"), carton.id, packet.id) == Decimal("20.000")
    assert convert_between_units(db, Decimal("40"), packet.id, carton.id) == Decimal("2.000")

    converted, _ = convert_to_base_unit(db, flour, Decimal("500"), unit_ref="g")
    assert converted == Decimal("0.500")

    with pytest.raises(UnitConversionError):
        convert_between_units(db, Decimal("1"), kg.id, litre.id)


def test_ledger_balance_derivation_and_date_filter(db: Session) -> None:
    flour = db.scalar(select(Item).where(Item.sku == "RAW-FLOUR"))
    assert flour is not None
    assert get_balance(db, flour.id) == Decimal("100.000")

    t1 = datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc)
    t2 = datetime(2026, 2, 5, 10, 0, tzinfo=timezone.utc)
    post_in(
        db,
        item_id=flour.id,
        qty=Decimal("60"),
        rate=Decimal("45"),
        source_type=LedgerSourceType.PURCHASE,
        source_id=101,
        tx_date=t1,
    )
    post_out(
        db,
        item_id=flour.id,
        qty=Decimal("40"),
        source_type=LedgerSourceType.PRODUCTION_ISSUE,
        source_id=201,
        tx_date=t2,
    )
    db.commit()

    assert get_balance(db, flour.id) == Decimal("120.000")

    # Filtering by date range preserves true historical running balance
    filtered = get_ledger(
        db,
        item_id=flour.id,
        date_from=t1 - timedelta(hours=1),
        date_to=t2 + timedelta(hours=1),
    )
    assert len(filtered) == 2
    assert filtered[0].running_balance == Decimal("160.000")
    assert filtered[1].running_balance == Decimal("120.000")


def test_weighted_average_valuation(db: Session) -> None:
    flour = db.scalar(select(Item).where(Item.sku == "RAW-FLOUR"))
    assert flour is not None
    assert get_balance(db, flour.id) == Decimal("100.000")
    assert get_current_avg_rate(db, flour.id) == Decimal("42.0000")

    # 100 @ 42 + 60 @ 45 = 6900 / 160 = 43.125
    post_in(
        db,
        item_id=flour.id,
        qty=Decimal("60"),
        rate=Decimal("45"),
        source_type=LedgerSourceType.PURCHASE,
        source_id=1,
    )
    db.commit()

    assert get_balance(db, flour.id) == Decimal("160.000")
    assert get_current_avg_rate(db, flour.id) == Decimal("43.1250")


def test_negative_stock_rejected_except_adjustment(db: Session) -> None:
    spice = db.scalar(select(Item).where(Item.sku == "RAW-SPICE"))
    assert spice is not None
    assert get_balance(db, spice.id) == Decimal("5.000")

    with pytest.raises(InsufficientStockError):
        post_out(
            db,
            item_id=spice.id,
            qty=Decimal("6.000"),
            source_type=LedgerSourceType.PRODUCTION_ISSUE,
            source_id=999,
        )
    db.rollback()
    assert get_balance(db, spice.id) == Decimal("5.000")

    # ADJUSTMENT is allowed to take stock negative with mandatory reason and audit log
    adj = create_stock_adjustment(
        db,
        StockAdjustmentCreate(
            item_id=spice.id,
            qty_delta=Decimal("-6.000"),
            reason="Physical stock write-off after spillage audit",
        ),
        user_id=1,
    )
    assert adj.id > 0
    assert get_balance(db, spice.id) == Decimal("-1.000")

    audit = db.scalar(
        select(AuditLog).where(
            AuditLog.entity == "stock_adjustment", AuditLog.entity_id == adj.id
        )
    )
    assert audit is not None
    assert audit.after_json["reason"] == "Physical stock write-off after spillage audit"


def test_append_only_triggers_block_update_and_delete(db: Session) -> None:
    row = db.scalar(select(StockLedger).limit(1))
    assert row is not None

    with pytest.raises(DBAPIError):
        db.execute(
            text("UPDATE stock_ledger SET qty_in = 999 WHERE id = :id"),
            {"id": row.id},
        )
        db.flush()
    db.rollback()

    with pytest.raises(DBAPIError):
        db.execute(
            text("DELETE FROM stock_ledger WHERE id = :id"),
            {"id": row.id},
        )
        db.flush()
    db.rollback()
