from datetime import date
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.core import User
from app.models.enums import ItemType, UserRole
from app.services.exports import export_tabular_response
from app.services.reports import (
    report_gst_gstr1,
    report_gst_gstr3b,
    report_outstanding_ageing,
    report_payments,
    report_product_margins,
    report_production,
    report_purchase_register,
    report_sales_by_customer,
    report_sales_by_product,
    report_sales_register,
    report_stock_ledger,
    report_stock_summary,
)

router = APIRouter(prefix="/reports", tags=["reports"])

REPORT_ROLES = (UserRole.ADMIN, UserRole.ACCOUNTANT, UserRole.OWNER)


def _render(
    fmt: str,
    filename_base: str,
    title: str,
    payload: dict[str, Any],
    headers: list[str],
    keys: list[str],
) -> Any:
    rows = [[row.get(k) for k in keys] for row in payload["rows"]]
    try:
        return export_tabular_response(
            fmt=fmt,
            filename_base=filename_base,
            title=title,
            headers=headers,
            rows=rows,
            json_payload=payload,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/sales-register")
def get_sales_register(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_sales_register(db, date_from, date_to)
    return _render(
        fmt,
        "sales_register",
        "Sales Register",
        data,
        ["Invoice No", "Date", "Customer", "GSTIN", "Place of Supply", "Type", "Taxable", "CGST", "SGST", "IGST", "Total"],
        ["invoice_number", "invoice_date", "customer_name", "customer_gstin", "place_of_supply", "supply_type", "taxable_total", "cgst_total", "sgst_total", "igst_total", "grand_total"],
    )


@router.get("/sales-by-customer")
def get_sales_by_customer(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_sales_by_customer(db, date_from, date_to)
    return _render(
        fmt,
        "sales_by_customer",
        "Customer-wise Sales",
        data,
        ["Customer ID", "Customer", "Invoices", "Taxable", "Tax", "Total"],
        ["customer_id", "customer_name", "invoice_count", "taxable_total", "tax_total", "grand_total"],
    )


@router.get("/sales-by-product")
def get_sales_by_product(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_sales_by_product(db, date_from, date_to)
    return _render(
        fmt,
        "sales_by_product",
        "Product-wise Sales",
        data,
        ["Item ID", "Product", "HSN", "Qty", "Taxable", "Total"],
        ["item_id", "item_name", "hsn_code", "qty", "taxable_total", "grand_total"],
    )


@router.get("/gst-gstr1")
def get_gst_gstr1(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_gst_gstr1(db, date_from, date_to)
    return _render(
        fmt,
        "gstr1_outward_supplies",
        "GSTR-1 Outward Supplies Summary",
        data,
        ["Segment", "Supply Type", "GST %", "Taxable Value", "CGST", "SGST", "IGST", "Invoice Value"],
        ["segment", "supply_type", "gst_percent", "taxable_value", "cgst", "sgst", "igst", "invoice_value"],
    )


@router.get("/gst-gstr3b")
def get_gst_gstr3b(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_gst_gstr3b(db, date_from, date_to)
    return _render(
        fmt,
        "gstr3b_summary",
        "GSTR-3B Outward Supplies & Tax Summary",
        data,
        ["Section", "Taxable Value", "IGST", "CGST", "SGST", "Total Tax"],
        ["section", "taxable_value", "igst", "cgst", "sgst", "total_tax"],
    )


@router.get("/purchase-register")
def get_purchase_register(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_purchase_register(db, date_from, date_to)
    return _render(
        fmt,
        "purchase_register",
        "Purchase Register",
        data,
        ["Purchase No", "Date", "Supplier", "GSTIN", "Invoice Ref", "Lines", "Total Amount"],
        ["purchase_number", "purchase_date", "supplier_name", "supplier_gstin", "invoice_ref", "line_count", "total_amount"],
    )


@router.get("/stock-summary")
def get_stock_summary_report(
    item_type: Optional[ItemType] = Query(default=None),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_stock_summary(db, item_type=item_type)
    return _render(
        fmt,
        "stock_summary",
        "Stock Summary",
        data,
        ["SKU", "Item", "Type", "Unit", "Opening", "Receipts", "Issues", "Adjustments", "Closing", "Avg Rate", "Value"],
        ["sku", "name", "item_type", "base_unit", "opening", "receipts", "issues", "adjustments", "closing", "avg_rate", "stock_value"],
    )


@router.get("/stock-ledger")
def get_stock_ledger_report(
    item_type: Optional[ItemType] = Query(default=None),
    item_id: Optional[int] = Query(default=None),
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_stock_ledger(db, item_type=item_type, item_id=item_id, date_from=date_from, date_to=date_to)
    return _render(
        fmt,
        "stock_ledger",
        "Stock Ledger",
        data,
        ["ID", "SKU", "Item", "Type", "Date", "Source", "Src ID", "In", "Out", "Rate", "Avg Rate", "Balance"],
        ["id", "sku", "item_name", "item_type", "tx_date", "source_type", "source_id", "qty_in", "qty_out", "rate", "avg_rate_after", "running_balance"],
    )


@router.get("/production")
def get_production_report(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_production(db, date_from, date_to)
    return _render(
        fmt,
        "production_report",
        "Production & Variance Report",
        data,
        ["Run No", "Date", "Product", "Batches", "Expected", "Actual", "Damaged Pouches", "Yield Var %", "Yield Flagged", "Flagged Inputs"],
        ["run_number", "run_date", "product_name", "batches", "expected_output", "actual_output", "damaged_pouches", "yield_variance_pct", "yield_flagged", "flagged_inputs"],
    )


@router.get("/payments")
def get_payments_report(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_payments(db, date_from, date_to)
    return _render(
        fmt,
        "payments_collections",
        "Payments & Collections",
        data,
        ["Payment No", "Date", "Customer", "Mode", "Reference", "Amount", "Allocated"],
        ["payment_number", "payment_date", "customer_name", "mode", "reference", "amount", "allocated_amount"],
    )


@router.get("/outstanding-ageing")
def get_outstanding_ageing_report(
    as_of: Optional[date] = Query(default=None),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_outstanding_ageing(db, as_of=as_of)
    return _render(
        fmt,
        "outstanding_ageing",
        "Customer Outstanding & Ageing",
        data,
        ["Customer ID", "Customer", "Invoiced", "Paid", "Outstanding", "0-30d", "31-60d", "61-90d", "90+d"],
        ["customer_id", "customer_name", "total_invoiced", "total_paid", "outstanding", "bucket_0_30", "bucket_31_60", "bucket_61_90", "bucket_90_plus"],
    )


@router.get("/product-margins")
def get_product_margins_report(
    date_from: Optional[date] = Query(default=None, alias="from"),
    date_to: Optional[date] = Query(default=None, alias="to"),
    fmt: str = Query(default="json", alias="format"),
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*REPORT_ROLES)),
) -> Any:
    data = report_product_margins(db, date_from, date_to)
    return _render(
        fmt,
        "product_margins",
        "Product Cost & Margin Report",
        data,
        ["SKU", "Product", "Latest Run", "Selling Price", "Cost/Packet", "Margin", "Margin %"],
        ["sku", "product_name", "latest_run_number", "selling_price", "cost_per_packet", "margin_per_packet", "margin_pct"],
    )
