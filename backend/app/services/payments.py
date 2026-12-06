from collections import defaultdict
from datetime import date
from decimal import Decimal
from typing import Optional
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.decimal_utils import quantize_money, to_decimal
from app.models.core import User
from app.models.enums import InvoiceStatus
from app.models.masters import Customer
from app.models.sales import Invoice, Payment, PaymentAllocation
from app.schemas.payments import (
    AgeingBuckets,
    CustomerOutstandingItem,
    InvoiceOutstandingItem,
    OutstandingSummaryResponse,
    PaymentCreate,
)
from app.services.audit import write_audit_log


def _invoice_paid_map(db: Session, invoice_ids: list[int]) -> dict[int, Decimal]:
    if not invoice_ids:
        return {}
    rows = db.execute(
        select(
            PaymentAllocation.invoice_id,
            func.coalesce(func.sum(PaymentAllocation.allocated_amount), 0).label("paid"),
        )
        .where(PaymentAllocation.invoice_id.in_(invoice_ids))
        .group_by(PaymentAllocation.invoice_id)
    ).all()
    return {int(r[0]): quantize_money(to_decimal(r[1])) for r in rows}


def _ageing_bucket_name(age_days: int) -> str:
    if age_days <= 30:
        return "0-30"
    if age_days <= 60:
        return "31-60"
    if age_days <= 90:
        return "61-90"
    return "90+"


def create_payment(db: Session, payload: PaymentCreate, user: User) -> Payment:
    """Record a customer payment and allocate against non-cancelled invoices."""
    customer = db.get(Customer, payload.customer_id)
    if customer is None:
        raise ValueError(f"Customer {payload.customer_id} not found")

    amount = quantize_money(to_decimal(payload.amount))
    p_date = payload.payment_date or date.today()

    alloc_requests: list[tuple[int, Decimal]] = []
    if payload.allocations:
        for a in payload.allocations:
            alloc_requests.append((a.invoice_id, quantize_money(to_decimal(a.amount))))
    elif payload.invoice_id is not None:
        alloc_requests.append((payload.invoice_id, amount))

    total_alloc = quantize_money(sum((amt for _, amt in alloc_requests), Decimal("0.00")))
    if total_alloc > amount:
        raise ValueError(
            f"Allocated sum ({total_alloc}) exceeds payment amount ({amount})"
        )

    payment = Payment(
        payment_number=f"TMP-{uuid4().hex[:12]}",
        customer_id=customer.id,
        amount=amount,
        payment_date=p_date,
        mode=payload.mode,
        reference=payload.reference,
        notes=payload.notes,
        created_by=user.id,
    )
    db.add(payment)
    db.flush()
    payment.payment_number = f"PAY-{payment.id:05d}"

    if alloc_requests:
        inv_ids = [inv_id for inv_id, _ in alloc_requests]
        paid_map = _invoice_paid_map(db, inv_ids)
        seen_inv: set[int] = set()
        for inv_id, alloc_amt in alloc_requests:
            if inv_id in seen_inv:
                raise ValueError(f"Duplicate invoice_id {inv_id} in allocations")
            seen_inv.add(inv_id)

            inv = db.get(Invoice, inv_id)
            if inv is None or inv.customer_id != customer.id:
                raise ValueError(
                    f"Invoice {inv_id} not found for customer {customer.id}"
                )
            if inv.status == InvoiceStatus.CANCELLED:
                raise ValueError(f"Cannot allocate payment to CANCELLED invoice {inv.invoice_number}")

            already_paid = paid_map.get(inv.id, Decimal("0.00"))
            outstanding = quantize_money(to_decimal(inv.grand_total) - already_paid)
            if alloc_amt > outstanding:
                raise ValueError(
                    f"Allocation {alloc_amt} exceeds invoice {inv.invoice_number} outstanding {outstanding}"
                )

            payment.allocations.append(
                PaymentAllocation(invoice_id=inv.id, allocated_amount=alloc_amt)
            )

    db.flush()

    write_audit_log(
        db,
        user_id=user.id,
        entity="payment",
        entity_id=payment.id,
        action="CREATE",
        before=None,
        after={
            "payment_number": payment.payment_number,
            "customer_id": payment.customer_id,
            "amount": payment.amount,
            "mode": payment.mode.value,
            "reference": payment.reference,
            "allocations": [
                {"invoice_id": a.invoice_id, "amount": a.allocated_amount}
                for a in payment.allocations
            ],
        },
    )

    db.commit()
    return db.scalar(
        select(Payment)
        .options(selectinload(Payment.allocations))
        .where(Payment.id == payment.id)
    )  # type: ignore[return-value]


def get_outstanding_summary(
    db: Session,
    as_of_date: Optional[date] = None,
    customer_id: Optional[int] = None,
) -> OutstandingSummaryResponse:
    """Compute outstanding balances per invoice and per customer with 0-30/31-60/61-90/90+ ageing."""
    ref_date = as_of_date or date.today()

    inv_stmt = (
        select(Invoice)
        .options(selectinload(Invoice.customer))
        .where(Invoice.status != InvoiceStatus.CANCELLED)
        .order_by(Invoice.invoice_date.asc(), Invoice.id.asc())
    )
    if customer_id is not None:
        inv_stmt = inv_stmt.where(Invoice.customer_id == customer_id)

    invoices = list(db.scalars(inv_stmt))
    paid_map = _invoice_paid_map(db, [i.id for i in invoices])

    pay_stmt = select(
        Payment.customer_id,
        func.coalesce(func.sum(Payment.amount), 0).label("total_paid"),
    ).group_by(Payment.customer_id)
    if customer_id is not None:
        pay_stmt = pay_stmt.where(Payment.customer_id == customer_id)
    payments_by_cust = {
        int(r[0]): quantize_money(to_decimal(r[1])) for r in db.execute(pay_stmt).all()
    }

    invoice_items: list[InvoiceOutstandingItem] = []
    cust_acc: dict[int, dict] = defaultdict(
        lambda: {
            "name": "",
            "invoiced": Decimal("0.00"),
            "allocated": Decimal("0.00"),
            "b0": Decimal("0.00"),
            "b31": Decimal("0.00"),
            "b61": Decimal("0.00"),
            "b90": Decimal("0.00"),
        }
    )

    for inv in invoices:
        grand = quantize_money(to_decimal(inv.grand_total))
        paid = paid_map.get(inv.id, Decimal("0.00"))
        out = quantize_money(grand - paid)
        age = max(0, (ref_date - inv.invoice_date).days)
        bucket = _ageing_bucket_name(age)

        invoice_items.append(
            InvoiceOutstandingItem(
                invoice_id=inv.id,
                invoice_number=inv.invoice_number,
                invoice_date=inv.invoice_date,
                customer_id=inv.customer_id,
                customer_name=inv.customer_name,
                grand_total=grand,
                paid_amount=paid,
                outstanding_amount=out,
                age_days=age,
                ageing_bucket=bucket,
            )
        )

        acc = cust_acc[inv.customer_id]
        acc["name"] = inv.customer_name
        acc["invoiced"] = quantize_money(acc["invoiced"] + grand)
        acc["allocated"] = quantize_money(acc["allocated"] + paid)
        if out > Decimal("0.00"):
            if bucket == "0-30":
                acc["b0"] = quantize_money(acc["b0"] + out)
            elif bucket == "31-60":
                acc["b31"] = quantize_money(acc["b31"] + out)
            elif bucket == "61-90":
                acc["b61"] = quantize_money(acc["b61"] + out)
            else:
                acc["b90"] = quantize_money(acc["b90"] + out)

    customer_items: list[CustomerOutstandingItem] = []
    total_outstanding = Decimal("0.00")

    for cid, acc in sorted(cust_acc.items()):
        total_recv = payments_by_cust.get(cid, Decimal("0.00"))
        unalloc = quantize_money(max(Decimal("0.00"), total_recv - acc["allocated"]))
        cust_out = quantize_money(acc["invoiced"] - acc["allocated"])
        total_outstanding = quantize_money(total_outstanding + cust_out)

        customer_items.append(
            CustomerOutstandingItem(
                customer_id=cid,
                customer_name=acc["name"],
                total_invoiced=acc["invoiced"],
                total_allocated_paid=acc["allocated"],
                total_payments_received=total_recv,
                unallocated_credit=unalloc,
                outstanding_amount=cust_out,
                ageing=AgeingBuckets(
                    bucket_0_30=acc["b0"],
                    bucket_31_60=acc["b31"],
                    bucket_61_90=acc["b61"],
                    bucket_90_plus=acc["b90"],
                ),
            )
        )

    return OutstandingSummaryResponse(
        as_of_date=ref_date,
        total_outstanding=total_outstanding,
        invoices=invoice_items,
        customers=customer_items,
    )
