from datetime import date, datetime, timezone
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.decimal_utils import quantize_money, quantize_qty, quantize_rate, to_decimal
from app.models.enums import LedgerSourceType
from app.models.masters import Item, Supplier
from app.models.transactions import Purchase, PurchaseLine
from app.schemas.purchases import PurchaseCreate
from app.services.audit import write_audit_log
from app.services.ledger import post_in
from app.services.units import convert_to_base_unit


def create_purchase(db: Session, payload: PurchaseCreate, user_id: int) -> Purchase:
    """Create a purchase and post PURCHASE stock_ledger IN rows in one transaction."""
    supplier = db.get(Supplier, payload.supplier_id)
    if supplier is None:
        raise ValueError(f"Supplier {payload.supplier_id} not found")

    pur_date = payload.purchase_date or date.today()
    temp_number = payload.purchase_number or f"TMP-{uuid4().hex[:12]}"

    purchase = Purchase(
        purchase_number=temp_number,
        supplier_id=payload.supplier_id,
        purchase_date=pur_date,
        invoice_ref=payload.invoice_ref,
        notes=payload.notes,
        total_amount=Decimal("0.00"),
        created_by=user_id,
    )
    db.add(purchase)
    db.flush()

    if not payload.purchase_number:
        purchase.purchase_number = f"PUR-{purchase.id:05d}"

    total_amount = Decimal("0.00")
    tx_dt = datetime.combine(pur_date, datetime.min.time(), tzinfo=timezone.utc)

    for line_in in payload.lines:
        item = db.get(Item, line_in.item_id)
        if item is None:
            raise ValueError(f"Item {line_in.item_id} not found")

        input_qty = quantize_qty(to_decimal(line_in.qty))
        input_rate = to_decimal(line_in.rate)
        base_qty, input_unit = convert_to_base_unit(
            db, item, input_qty, unit_ref=line_in.unit
        )
        if base_qty <= Decimal("0"):
            raise ValueError(f"Converted base_qty must be > 0 for item {item.id}")

        line_total = quantize_money(input_qty * input_rate)
        rate_per_base = quantize_rate((input_qty * input_rate) / base_qty)

        p_line = PurchaseLine(
            purchase_id=purchase.id,
            item_id=item.id,
            input_qty=input_qty,
            input_unit_id=input_unit.id,
            base_qty=base_qty,
            rate=rate_per_base,
            line_total=line_total,
        )
        db.add(p_line)
        total_amount = quantize_money(total_amount + line_total)

        post_in(
            db,
            item_id=item.id,
            qty=base_qty,
            rate=rate_per_base,
            source_type=LedgerSourceType.PURCHASE,
            source_id=purchase.id,
            tx_date=tx_dt,
            notes=f"Purchase {purchase.purchase_number}",
        )

    purchase.total_amount = total_amount
    db.flush()

    write_audit_log(
        db,
        user_id=user_id,
        entity="purchase",
        entity_id=purchase.id,
        action="CREATE",
        before=None,
        after={
            "purchase_number": purchase.purchase_number,
            "supplier_id": purchase.supplier_id,
            "purchase_date": purchase.purchase_date,
            "total_amount": purchase.total_amount,
            "line_count": len(payload.lines),
        },
    )

    db.commit()
    return db.scalar(
        select(Purchase)
        .options(selectinload(Purchase.lines))
        .where(Purchase.id == purchase.id)
    )  # type: ignore[return-value]
