from datetime import date, datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.decimal_utils import quantize_money, quantize_qty, to_decimal
from app.models.core import AppSettings, User
from app.models.enums import InvoiceStatus, LedgerSourceType, OrderStatus, SupplyType
from app.models.masters import Customer, Item
from app.models.sales import (
    CreditNote,
    Dispatch,
    DispatchLine,
    Invoice,
    InvoiceLine,
    Order,
    PaymentAllocation,
)
from app.services.audit import write_audit_log
from app.services.gst import (
    amount_in_words_inr,
    calculate_gst_line,
    get_financial_year,
    next_fy_sequence,
)
from app.services.ledger import get_current_avg_rate, post_in, post_out


def create_invoice_from_order(
    db: Session,
    order: Order,
    user: User,
    invoice_date: Optional[date] = None,
) -> Invoice:
    """
    Generate an immutable GST tax invoice for an APPROVED order.
    Uses FY-based gap-free sequential invoice numbering and line-level ROUND_HALF_UP GST.
    """
    if order.status != OrderStatus.APPROVED:
        raise ValueError(
            f"Order {order.order_number} must be APPROVED to raise invoice (current: {order.status.value})"
        )

    existing = db.scalar(select(Invoice).where(Invoice.order_id == order.id))
    if existing is not None:
        raise ValueError(f"Order {order.order_number} already has invoice {existing.invoice_number}")

    cfg = db.scalar(select(AppSettings).limit(1))
    if cfg is None:
        raise ValueError("AppSettings not initialized")

    customer = db.get(Customer, order.customer_id)
    if customer is None:
        raise ValueError(f"Customer {order.customer_id} not found")

    inv_date = invoice_date or date.today()
    fy = get_financial_year(inv_date)
    seq = next_fy_sequence(db, "INVOICE", fy)
    invoice_number = f"{fy}/{seq:04d}"

    is_intra = (
        customer.state_code.strip() == cfg.company_state_code.strip()
        or customer.state.strip().lower() == cfg.company_state.strip().lower()
    )
    supply_type = SupplyType.INTRA_STATE if is_intra else SupplyType.INTER_STATE
    place_of_supply = f"{customer.state_code}-{customer.state}"

    invoice = Invoice(
        invoice_number=invoice_number,
        financial_year=fy,
        order_id=order.id,
        customer_id=customer.id,
        invoice_date=inv_date,
        status=InvoiceStatus.POSTED,
        company_state=cfg.company_state,
        company_state_code=cfg.company_state_code,
        company_gstin=cfg.company_gstin,
        customer_name=customer.name,
        customer_gstin=customer.gstin,
        place_of_supply=place_of_supply,
        supply_type=supply_type,
        taxable_total=Decimal("0.00"),
        cgst_total=Decimal("0.00"),
        sgst_total=Decimal("0.00"),
        igst_total=Decimal("0.00"),
        tax_total=Decimal("0.00"),
        grand_total=Decimal("0.00"),
        amount_in_words="Rupees Zero Only",
        created_by=user.id,
    )

    taxable_total = Decimal("0.00")
    cgst_total = Decimal("0.00")
    sgst_total = Decimal("0.00")
    igst_total = Decimal("0.00")

    for o_line in order.lines:
        item = db.get(Item, o_line.item_id)
        if item is None:
            raise ValueError(f"Item {o_line.item_id} not found")

        qty = quantize_qty(to_decimal(o_line.qty_packets))
        rate = quantize_money(to_decimal(o_line.unit_price))
        gst_pct = quantize_money(to_decimal(item.gst_percent))

        gst_calc = calculate_gst_line(qty, rate, gst_pct, is_intra_state=is_intra)

        invoice.lines.append(
            InvoiceLine(
                item_id=item.id,
                item_name=item.name,
                hsn_code=item.hsn_code,
                qty=qty,
                rate=rate,
                taxable_value=gst_calc.taxable_value,
                gst_percent=gst_pct,
                cgst_amount=gst_calc.cgst_amount,
                sgst_amount=gst_calc.sgst_amount,
                igst_amount=gst_calc.igst_amount,
                line_total=gst_calc.line_total,
            )
        )

        taxable_total = quantize_money(taxable_total + gst_calc.taxable_value)
        cgst_total = quantize_money(cgst_total + gst_calc.cgst_amount)
        sgst_total = quantize_money(sgst_total + gst_calc.sgst_amount)
        igst_total = quantize_money(igst_total + gst_calc.igst_amount)

    tax_total = quantize_money(cgst_total + sgst_total + igst_total)
    grand_total = quantize_money(taxable_total + tax_total)

    invoice.taxable_total = taxable_total
    invoice.cgst_total = cgst_total
    invoice.sgst_total = sgst_total
    invoice.igst_total = igst_total
    invoice.tax_total = tax_total
    invoice.grand_total = grand_total
    invoice.amount_in_words = amount_in_words_inr(grand_total)

    db.add(invoice)
    order.status = OrderStatus.INVOICED
    db.flush()

    write_audit_log(
        db,
        user_id=user.id,
        entity="invoice",
        entity_id=invoice.id,
        action="CREATE",
        before=None,
        after={
            "invoice_number": invoice.invoice_number,
            "order_id": order.id,
            "customer_id": customer.id,
            "supply_type": invoice.supply_type.value,
            "taxable_total": invoice.taxable_total,
            "cgst_total": invoice.cgst_total,
            "sgst_total": invoice.sgst_total,
            "igst_total": invoice.igst_total,
            "grand_total": invoice.grand_total,
        },
    )

    db.commit()
    return get_invoice(db, invoice.id)  # type: ignore[return-value]


def get_invoice(db: Session, invoice_id: int) -> Invoice | None:
    return db.scalar(
        select(Invoice)
        .options(
            selectinload(Invoice.lines),
            selectinload(Invoice.dispatches).selectinload(Dispatch.lines),
            selectinload(Invoice.credit_note),
        )
        .where(Invoice.id == invoice_id)
    )


def dispatch_invoice(
    db: Session,
    invoice: Invoice,
    user: User,
    dispatch_date: Optional[date] = None,
    notes: Optional[str] = None,
) -> Dispatch:
    """
    Dispatch all lines of a POSTED invoice and write DISPATCH rows to stock_ledger.
    Rejects (rolls back) if finished-goods stock is insufficient.
    """
    if invoice.status == InvoiceStatus.CANCELLED:
        raise ValueError(f"Invoice {invoice.invoice_number} is CANCELLED")
    if invoice.status == InvoiceStatus.DISPATCHED:
        raise ValueError(f"Invoice {invoice.invoice_number} is already DISPATCHED")

    d_date = dispatch_date or date.today()
    tx_dt = datetime.combine(d_date, datetime.min.time(), tzinfo=timezone.utc)

    dispatch = Dispatch(
        dispatch_number=f"TMP-{uuid4().hex[:12]}",
        invoice_id=invoice.id,
        order_id=invoice.order_id,
        dispatched_by=user.id,
        dispatch_date=d_date,
        notes=notes,
    )
    db.add(dispatch)
    db.flush()
    dispatch.dispatch_number = f"DSP-{dispatch.id:05d}"

    for inv_line in invoice.lines:
        qty = quantize_qty(to_decimal(inv_line.qty))
        dispatch.lines.append(
            DispatchLine(
                invoice_line_id=inv_line.id,
                item_id=inv_line.item_id,
                qty=qty,
            )
        )
        post_out(
            db,
            item_id=inv_line.item_id,
            qty=qty,
            source_type=LedgerSourceType.DISPATCH,
            source_id=dispatch.id,
            tx_date=tx_dt,
            notes=f"Dispatch {dispatch.dispatch_number} for {invoice.invoice_number}",
        )

    invoice.status = InvoiceStatus.DISPATCHED
    if invoice.order_id is not None:
        order = db.get(Order, invoice.order_id)
        if order is not None:
            order.status = OrderStatus.DISPATCHED

    db.flush()

    write_audit_log(
        db,
        user_id=user.id,
        entity="invoice",
        entity_id=invoice.id,
        action="DISPATCH",
        before={"status": InvoiceStatus.POSTED.value},
        after={
            "status": InvoiceStatus.DISPATCHED.value,
            "dispatch_id": dispatch.id,
            "dispatch_number": dispatch.dispatch_number,
        },
    )

    db.commit()
    return db.scalar(
        select(Dispatch)
        .options(selectinload(Dispatch.lines))
        .where(Dispatch.id == dispatch.id)
    )  # type: ignore[return-value]


def cancel_invoice(
    db: Session,
    invoice: Invoice,
    user: User,
    reason: str,
    credit_note_date: Optional[date] = None,
) -> CreditNote:
    """
    Cancel an invoice by creating an FY-numbered CreditNote, reversing stock_ledger
    with CREDIT_NOTE rows if already dispatched, and marking status CANCELLED.
    """
    if invoice.status == InvoiceStatus.CANCELLED:
        raise ValueError(f"Invoice {invoice.invoice_number} is already CANCELLED")

    allocated = db.scalar(
        select(func.coalesce(func.sum(PaymentAllocation.allocated_amount), 0)).where(
            PaymentAllocation.invoice_id == invoice.id
        )
    )
    if to_decimal(allocated or 0) > Decimal("0"):
        raise ValueError(
            f"Cannot cancel invoice {invoice.invoice_number}: payments already allocated"
        )

    was_dispatched = invoice.status == InvoiceStatus.DISPATCHED or len(invoice.dispatches) > 0
    cn_date = credit_note_date or date.today()
    fy = get_financial_year(cn_date)
    seq = next_fy_sequence(db, "CREDIT_NOTE", fy)
    cn_number = f"CN/{fy}/{seq:04d}"

    credit_note = CreditNote(
        credit_note_number=cn_number,
        financial_year=fy,
        invoice_id=invoice.id,
        customer_id=invoice.customer_id,
        credit_note_date=cn_date,
        reason=reason,
        taxable_total=invoice.taxable_total,
        cgst_total=invoice.cgst_total,
        sgst_total=invoice.sgst_total,
        igst_total=invoice.igst_total,
        grand_total=invoice.grand_total,
        created_by=user.id,
    )
    db.add(credit_note)
    db.flush()

    if was_dispatched:
        tx_dt = datetime.combine(cn_date, datetime.min.time(), tzinfo=timezone.utc)
        for line in invoice.lines:
            qty = quantize_qty(to_decimal(line.qty))
            rate = get_current_avg_rate(db, line.item_id)
            post_in(
                db,
                item_id=line.item_id,
                qty=qty,
                rate=rate,
                source_type=LedgerSourceType.CREDIT_NOTE,
                source_id=credit_note.id,
                tx_date=tx_dt,
                notes=f"Reversal {cn_number} for cancelled {invoice.invoice_number}",
            )

    prev_status = invoice.status.value
    invoice.status = InvoiceStatus.CANCELLED
    if invoice.order_id is not None:
        order = db.get(Order, invoice.order_id)
        if order is not None:
            order.status = OrderStatus.CANCELLED

    db.flush()

    write_audit_log(
        db,
        user_id=user.id,
        entity="invoice",
        entity_id=invoice.id,
        action="CANCEL",
        before={"status": prev_status},
        after={
            "status": InvoiceStatus.CANCELLED.value,
            "credit_note_number": cn_number,
            "reversed_stock": was_dispatched,
            "reason": reason,
        },
    )
    write_audit_log(
        db,
        user_id=user.id,
        entity="credit_note",
        entity_id=credit_note.id,
        action="CREATE",
        before=None,
        after={
            "credit_note_number": cn_number,
            "invoice_id": invoice.id,
            "grand_total": credit_note.grand_total,
            "reason": reason,
        },
    )

    db.commit()
    db.refresh(credit_note)
    return credit_note
