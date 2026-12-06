from collections import defaultdict
from datetime import date, datetime, time, timezone
from decimal import Decimal
from typing import Any, Optional

from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.core.decimal_utils import quantize_money, quantize_qty, quantize_rate, to_decimal
from app.models.enums import InvoiceStatus, ItemType, SupplyType
from app.models.masters import Item
from app.models.sales import Invoice, InvoiceLine, Payment
from app.models.transactions import ProductionConsumption, ProductionRun, Purchase
from app.services.payments import get_outstanding_summary
from app.services.production import get_cost_summary
from app.services.stock import get_stock_summary


def _date_bounds(
    date_from: Optional[date], date_to: Optional[date]
) -> tuple[Optional[datetime], Optional[datetime]]:
    dt_from = (
        datetime.combine(date_from, time.min, tzinfo=timezone.utc)
        if date_from
        else None
    )
    dt_to = (
        datetime.combine(date_to, time.max, tzinfo=timezone.utc) if date_to else None
    )
    return dt_from, dt_to


def report_sales_register(
    db: Session, date_from: Optional[date] = None, date_to: Optional[date] = None
) -> dict[str, Any]:
    stmt = (
        select(Invoice)
        .where(Invoice.status != InvoiceStatus.CANCELLED)
        .order_by(Invoice.invoice_date.asc(), Invoice.id.asc())
    )
    if date_from:
        stmt = stmt.where(Invoice.invoice_date >= date_from)
    if date_to:
        stmt = stmt.where(Invoice.invoice_date <= date_to)
    invoices = list(db.scalars(stmt))

    rows = [
        {
            "invoice_number": inv.invoice_number,
            "invoice_date": inv.invoice_date.isoformat(),
            "customer_name": inv.customer_name,
            "customer_gstin": inv.customer_gstin,
            "place_of_supply": inv.place_of_supply,
            "supply_type": inv.supply_type.value,
            "status": inv.status.value,
            "taxable_total": str(inv.taxable_total),
            "cgst_total": str(inv.cgst_total),
            "sgst_total": str(inv.sgst_total),
            "igst_total": str(inv.igst_total),
            "grand_total": str(inv.grand_total),
        }
        for inv in invoices
    ]
    return {
        "rows": rows,
        "totals": {
            "count": len(rows),
            "taxable_total": str(
                quantize_money(sum((to_decimal(i.taxable_total) for i in invoices), Decimal("0.00")))
            ),
            "grand_total": str(
                quantize_money(sum((to_decimal(i.grand_total) for i in invoices), Decimal("0.00")))
            ),
        },
    }


def report_sales_by_customer(
    db: Session, date_from: Optional[date] = None, date_to: Optional[date] = None
) -> dict[str, Any]:
    stmt = select(Invoice).where(Invoice.status != InvoiceStatus.CANCELLED)
    if date_from:
        stmt = stmt.where(Invoice.invoice_date >= date_from)
    if date_to:
        stmt = stmt.where(Invoice.invoice_date <= date_to)
    invoices = list(db.scalars(stmt))

    acc: dict[int, dict[str, Any]] = {}
    for inv in invoices:
        bucket = acc.setdefault(
            inv.customer_id,
            {
                "customer_id": inv.customer_id,
                "customer_name": inv.customer_name,
                "invoice_count": 0,
                "taxable_total": Decimal("0.00"),
                "tax_total": Decimal("0.00"),
                "grand_total": Decimal("0.00"),
            },
        )
        bucket["invoice_count"] += 1
        bucket["taxable_total"] = quantize_money(
            bucket["taxable_total"] + to_decimal(inv.taxable_total)
        )
        bucket["tax_total"] = quantize_money(
            bucket["tax_total"] + to_decimal(inv.tax_total)
        )
        bucket["grand_total"] = quantize_money(
            bucket["grand_total"] + to_decimal(inv.grand_total)
        )

    rows = [
        {
            **v,
            "taxable_total": str(v["taxable_total"]),
            "tax_total": str(v["tax_total"]),
            "grand_total": str(v["grand_total"]),
        }
        for v in sorted(acc.values(), key=lambda x: x["customer_id"])
    ]
    return {"rows": rows}


def report_sales_by_product(
    db: Session, date_from: Optional[date] = None, date_to: Optional[date] = None
) -> dict[str, Any]:
    stmt = (
        select(InvoiceLine)
        .join(Invoice, Invoice.id == InvoiceLine.invoice_id)
        .where(Invoice.status != InvoiceStatus.CANCELLED)
    )
    if date_from:
        stmt = stmt.where(Invoice.invoice_date >= date_from)
    if date_to:
        stmt = stmt.where(Invoice.invoice_date <= date_to)
    lines = list(db.scalars(stmt))

    acc: dict[int, dict[str, Any]] = {}
    for ln in lines:
        bucket = acc.setdefault(
            ln.item_id,
            {
                "item_id": ln.item_id,
                "item_name": ln.item_name,
                "hsn_code": ln.hsn_code,
                "qty": Decimal("0.000"),
                "taxable_total": Decimal("0.00"),
                "grand_total": Decimal("0.00"),
            },
        )
        bucket["qty"] = quantize_qty(bucket["qty"] + to_decimal(ln.qty))
        bucket["taxable_total"] = quantize_money(
            bucket["taxable_total"] + to_decimal(ln.taxable_value)
        )
        bucket["grand_total"] = quantize_money(
            bucket["grand_total"] + to_decimal(ln.line_total)
        )

    rows = [
        {
            **v,
            "qty": str(v["qty"]),
            "taxable_total": str(v["taxable_total"]),
            "grand_total": str(v["grand_total"]),
        }
        for v in sorted(acc.values(), key=lambda x: x["item_id"])
    ]
    return {"rows": rows}


def report_gst_gstr1(
    db: Session, date_from: Optional[date] = None, date_to: Optional[date] = None
) -> dict[str, Any]:
    stmt = (
        select(Invoice)
        .options(selectinload(Invoice.lines))
        .where(Invoice.status != InvoiceStatus.CANCELLED)
        .order_by(Invoice.invoice_date.asc(), Invoice.id.asc())
    )
    if date_from:
        stmt = stmt.where(Invoice.invoice_date >= date_from)
    if date_to:
        stmt = stmt.where(Invoice.invoice_date <= date_to)
    invoices = list(db.scalars(stmt))

    grouped: dict[tuple[str, str, str], dict[str, Any]] = {}
    for inv in invoices:
        segment = "B2B" if inv.customer_gstin else "B2C"
        for ln in inv.lines:
            key = (segment, inv.supply_type.value, str(ln.gst_percent))
            bucket = grouped.setdefault(
                key,
                {
                    "segment": segment,
                    "supply_type": inv.supply_type.value,
                    "gst_percent": str(ln.gst_percent),
                    "taxable_value": Decimal("0.00"),
                    "cgst": Decimal("0.00"),
                    "sgst": Decimal("0.00"),
                    "igst": Decimal("0.00"),
                    "invoice_value": Decimal("0.00"),
                },
            )
            bucket["taxable_value"] = quantize_money(
                bucket["taxable_value"] + to_decimal(ln.taxable_value)
            )
            bucket["cgst"] = quantize_money(bucket["cgst"] + to_decimal(ln.cgst_amount))
            bucket["sgst"] = quantize_money(bucket["sgst"] + to_decimal(ln.sgst_amount))
            bucket["igst"] = quantize_money(bucket["igst"] + to_decimal(ln.igst_amount))
            bucket["invoice_value"] = quantize_money(
                bucket["invoice_value"] + to_decimal(ln.line_total)
            )

    rows = [
        {
            "segment": v["segment"],
            "supply_type": v["supply_type"],
            "gst_percent": v["gst_percent"],
            "taxable_value": str(v["taxable_value"]),
            "cgst": str(v["cgst"]),
            "sgst": str(v["sgst"]),
            "igst": str(v["igst"]),
            "invoice_value": str(v["invoice_value"]),
        }
        for _, v in sorted(grouped.items())
    ]
    return {"rows": rows}


def report_gst_gstr3b(
    db: Session, date_from: Optional[date] = None, date_to: Optional[date] = None
) -> dict[str, Any]:
    stmt = select(Invoice).where(Invoice.status != InvoiceStatus.CANCELLED)
    if date_from:
        stmt = stmt.where(Invoice.invoice_date >= date_from)
    if date_to:
        stmt = stmt.where(Invoice.invoice_date <= date_to)
    invoices = list(db.scalars(stmt))

    taxable = quantize_money(sum((to_decimal(i.taxable_total) for i in invoices), Decimal("0.00")))
    cgst = quantize_money(sum((to_decimal(i.cgst_total) for i in invoices), Decimal("0.00")))
    sgst = quantize_money(sum((to_decimal(i.sgst_total) for i in invoices), Decimal("0.00")))
    igst = quantize_money(sum((to_decimal(i.igst_total) for i in invoices), Decimal("0.00")))
    total_tax = quantize_money(cgst + sgst + igst)

    rows = [
        {
            "section": "3.1(a) Outward taxable supplies",
            "taxable_value": str(taxable),
            "igst": str(igst),
            "cgst": str(cgst),
            "sgst": str(sgst),
            "total_tax": str(total_tax),
        }
    ]
    return {"rows": rows}


def report_purchase_register(
    db: Session, date_from: Optional[date] = None, date_to: Optional[date] = None
) -> dict[str, Any]:
    stmt = (
        select(Purchase)
        .options(selectinload(Purchase.supplier), selectinload(Purchase.lines))
        .order_by(Purchase.purchase_date.asc(), Purchase.id.asc())
    )
    if date_from:
        stmt = stmt.where(Purchase.purchase_date >= date_from)
    if date_to:
        stmt = stmt.where(Purchase.purchase_date <= date_to)
    purchases = list(db.scalars(stmt))

    rows = [
        {
            "purchase_number": p.purchase_number,
            "purchase_date": p.purchase_date.isoformat(),
            "supplier_name": p.supplier.name,
            "supplier_gstin": p.supplier.gstin,
            "invoice_ref": p.invoice_ref,
            "line_count": len(p.lines),
            "total_amount": str(p.total_amount),
        }
        for p in purchases
    ]
    return {"rows": rows}


def report_stock_summary(
    db: Session, item_type: Optional[ItemType] = None
) -> dict[str, Any]:
    summary = get_stock_summary(db, item_type=item_type)
    rows = [
        {
            "item_id": i.item_id,
            "sku": i.sku,
            "name": i.name,
            "item_type": i.item_type.value,
            "base_unit": i.base_unit,
            "opening": str(i.opening),
            "receipts": str(i.receipts),
            "issues": str(i.issues),
            "adjustments": str(i.adjustments),
            "closing": str(i.closing),
            "avg_rate": str(i.avg_rate),
            "stock_value": str(i.stock_value),
        }
        for i in summary.items
    ]
    return {"rows": rows}


def report_stock_ledger(
    db: Session,
    item_type: Optional[ItemType] = None,
    item_id: Optional[int] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
) -> dict[str, Any]:
    dt_from, dt_to = _date_bounds(date_from, date_to)
    sql = """
        WITH running AS (
            SELECT
                sl.id,
                sl.item_id,
                i.sku,
                i.name AS item_name,
                i.item_type,
                sl.tx_date,
                sl.source_type,
                sl.source_id,
                sl.qty_in,
                sl.qty_out,
                sl.rate,
                sl.avg_rate_after,
                SUM(sl.qty_in - sl.qty_out) OVER (
                    PARTITION BY sl.item_id
                    ORDER BY sl.tx_date ASC, sl.id ASC
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) AS running_balance
            FROM stock_ledger sl
            JOIN items i ON i.id = sl.item_id
        )
        SELECT * FROM running WHERE 1=1
    """
    params: dict[str, Any] = {}
    if item_type is not None:
        sql += " AND item_type = :item_type"
        params["item_type"] = item_type.value
    if item_id is not None:
        sql += " AND item_id = :item_id"
        params["item_id"] = item_id
    if dt_from is not None:
        sql += " AND tx_date >= :dt_from"
        params["dt_from"] = dt_from
    if dt_to is not None:
        sql += " AND tx_date <= :dt_to"
        params["dt_to"] = dt_to
    sql += " ORDER BY tx_date ASC, id ASC"

    res = db.execute(text(sql), params).mappings().all()
    rows = [
        {
            "id": int(r["id"]),
            "item_id": int(r["item_id"]),
            "sku": r["sku"],
            "item_name": r["item_name"],
            "item_type": r["item_type"],
            "tx_date": r["tx_date"].isoformat(),
            "source_type": r["source_type"],
            "source_id": int(r["source_id"]),
            "qty_in": str(quantize_qty(to_decimal(r["qty_in"]))),
            "qty_out": str(quantize_qty(to_decimal(r["qty_out"]))),
            "rate": str(quantize_rate(to_decimal(r["rate"]))),
            "avg_rate_after": str(quantize_rate(to_decimal(r["avg_rate_after"]))),
            "running_balance": str(quantize_qty(to_decimal(r["running_balance"]))),
        }
        for r in res
    ]
    return {"rows": rows}


def report_production(
    db: Session, date_from: Optional[date] = None, date_to: Optional[date] = None
) -> dict[str, Any]:
    stmt = (
        select(ProductionRun)
        .options(
            selectinload(ProductionRun.product),
            selectinload(ProductionRun.consumptions).selectinload(
                ProductionConsumption.item
            ),
        )
        .order_by(ProductionRun.run_date.asc(), ProductionRun.id.asc())
    )
    if date_from:
        stmt = stmt.where(ProductionRun.run_date >= date_from)
    if date_to:
        stmt = stmt.where(ProductionRun.run_date <= date_to)
    runs = list(db.scalars(stmt))

    rows = []
    for run in runs:
        flagged_items = [c.item.name for c in run.consumptions if c.flagged]
        rows.append(
            {
                "run_number": run.run_number,
                "run_date": run.run_date.isoformat(),
                "product_name": run.product.name,
                "batches": str(run.batches),
                "expected_output": str(run.expected_output),
                "actual_output": str(run.actual_output),
                "damaged_pouches": str(run.damaged_pouches),
                "yield_variance_pct": str(run.yield_variance_pct),
                "yield_flagged": run.yield_flagged,
                "flagged_inputs": ", ".join(flagged_items),
            }
        )
    return {"rows": rows}


def report_payments(
    db: Session, date_from: Optional[date] = None, date_to: Optional[date] = None
) -> dict[str, Any]:
    stmt = (
        select(Payment)
        .options(selectinload(Payment.customer), selectinload(Payment.allocations))
        .order_by(Payment.payment_date.asc(), Payment.id.asc())
    )
    if date_from:
        stmt = stmt.where(Payment.payment_date >= date_from)
    if date_to:
        stmt = stmt.where(Payment.payment_date <= date_to)
    payments = list(db.scalars(stmt))

    rows = [
        {
            "payment_number": p.payment_number,
            "payment_date": p.payment_date.isoformat(),
            "customer_name": p.customer.name,
            "mode": p.mode.value,
            "reference": p.reference,
            "amount": str(p.amount),
            "allocated_amount": str(
                quantize_money(
                    sum((to_decimal(a.allocated_amount) for a in p.allocations), Decimal("0.00"))
                )
            ),
        }
        for p in payments
    ]
    return {"rows": rows}


def report_outstanding_ageing(
    db: Session, as_of: Optional[date] = None
) -> dict[str, Any]:
    summary = get_outstanding_summary(db, as_of_date=as_of)
    rows = [
        {
            "customer_id": c.customer_id,
            "customer_name": c.customer_name,
            "total_invoiced": str(c.total_invoiced),
            "total_paid": str(c.total_allocated_paid),
            "outstanding": str(c.outstanding_amount),
            "bucket_0_30": str(c.ageing.bucket_0_30),
            "bucket_31_60": str(c.ageing.bucket_31_60),
            "bucket_61_90": str(c.ageing.bucket_61_90),
            "bucket_90_plus": str(c.ageing.bucket_90_plus),
        }
        for c in summary.customers
    ]
    return {"as_of_date": summary.as_of_date.isoformat(), "total_outstanding": str(summary.total_outstanding), "rows": rows}


def report_product_margins(
    db: Session, date_from: Optional[date] = None, date_to: Optional[date] = None
) -> dict[str, Any]:
    """Compute latest cost per packet and margin against selling price per finished product."""
    finished_items = list(
        db.scalars(
            select(Item)
            .where(Item.item_type == ItemType.FINISHED, Item.is_active.is_(True))
            .order_by(Item.id)
        )
    )

    rows = []
    for item in finished_items:
        run_stmt = (
            select(ProductionRun)
            .where(ProductionRun.product_id == item.id)
            .order_by(ProductionRun.run_date.desc(), ProductionRun.id.desc())
            .limit(1)
        )
        if date_from:
            run_stmt = run_stmt.where(ProductionRun.run_date >= date_from)
        if date_to:
            run_stmt = run_stmt.where(ProductionRun.run_date <= date_to)
        latest_run = db.scalar(run_stmt)

        selling_price = (
            quantize_money(to_decimal(item.selling_price))
            if item.selling_price is not None
            else Decimal("0.00")
        )
        if latest_run is not None:
            cs = get_cost_summary(db, latest_run.id)
            cost_per_pkt = cs.cost_per_good_packet
            margin = quantize_money(selling_price - cost_per_pkt)
            margin_pct = (
                quantize_money((margin / selling_price) * Decimal("100"))
                if selling_price > Decimal("0")
                else Decimal("0.00")
            )
            run_num = latest_run.run_number
        else:
            cost_per_pkt = Decimal("0.00")
            margin = selling_price
            margin_pct = Decimal("0.00")
            run_num = None

        rows.append(
            {
                "item_id": item.id,
                "sku": item.sku,
                "product_name": item.name,
                "latest_run_number": run_num,
                "selling_price": str(selling_price),
                "cost_per_packet": str(cost_per_pkt),
                "margin_per_packet": str(margin),
                "margin_pct": str(margin_pct),
            }
        )
    return {"rows": rows}
