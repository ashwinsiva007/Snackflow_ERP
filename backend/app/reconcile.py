"""Ledger and invoice reconciliation service + CLI (`python -m app.reconcile`)."""

from decimal import Decimal
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.core.database import SessionLocal
from app.core.decimal_utils import quantize_money, quantize_qty, to_decimal
from app.models.sales import Invoice


def run_reconciliation(db: Session) -> dict[str, Any]:
    """
    1. Recompute every item's balance directly from stock_ledger and compare with stock_balances view.
    2. Recompute every invoice's header totals from invoice_lines and compare.
    """
    stock_rows = db.execute(
        text(
            """
            SELECT
                sb.item_id,
                sb.name,
                sb.balance AS view_balance,
                COALESCE(SUM(sl.qty_in) - SUM(sl.qty_out), 0) AS ledger_balance
            FROM stock_balances sb
            LEFT JOIN stock_ledger sl ON sl.item_id = sb.item_id
            GROUP BY sb.item_id, sb.name, sb.balance
            ORDER BY sb.item_id
            """
        )
    ).mappings().all()

    stock_differences = []
    for r in stock_rows:
        view_bal = quantize_qty(to_decimal(r["view_balance"]))
        ledger_bal = quantize_qty(to_decimal(r["ledger_balance"]))
        if view_bal != ledger_bal:
            stock_differences.append(
                {
                    "item_id": int(r["item_id"]),
                    "name": r["name"],
                    "view_balance": str(view_bal),
                    "ledger_balance": str(ledger_bal),
                }
            )

    invoices = list(
        db.scalars(select(Invoice).options(selectinload(Invoice.lines)).order_by(Invoice.id))
    )
    invoice_differences = []
    for inv in invoices:
        sum_taxable = quantize_money(
            sum((to_decimal(l.taxable_value) for l in inv.lines), Decimal("0.00"))
        )
        sum_cgst = quantize_money(
            sum((to_decimal(l.cgst_amount) for l in inv.lines), Decimal("0.00"))
        )
        sum_sgst = quantize_money(
            sum((to_decimal(l.sgst_amount) for l in inv.lines), Decimal("0.00"))
        )
        sum_igst = quantize_money(
            sum((to_decimal(l.igst_amount) for l in inv.lines), Decimal("0.00"))
        )
        sum_grand = quantize_money(
            sum((to_decimal(l.line_total) for l in inv.lines), Decimal("0.00"))
        )

        if (
            quantize_money(to_decimal(inv.taxable_total)) != sum_taxable
            or quantize_money(to_decimal(inv.cgst_total)) != sum_cgst
            or quantize_money(to_decimal(inv.sgst_total)) != sum_sgst
            or quantize_money(to_decimal(inv.igst_total)) != sum_igst
            or quantize_money(to_decimal(inv.grand_total)) != sum_grand
        ):
            invoice_differences.append(
                {
                    "invoice_id": inv.id,
                    "invoice_number": inv.invoice_number,
                    "header_grand_total": str(inv.grand_total),
                    "lines_grand_total": str(sum_grand),
                }
            )

    diff_count = len(stock_differences) + len(invoice_differences)
    return {
        "status": "ok" if diff_count == 0 else "mismatch",
        "items_checked": len(stock_rows),
        "invoices_checked": len(invoices),
        "difference_count": diff_count,
        "stock_differences": stock_differences,
        "invoice_differences": invoice_differences,
    }


def main() -> None:
    db = SessionLocal()
    try:
        result = run_reconciliation(db)
        print(result)
        if result["difference_count"] > 0:
            raise SystemExit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
