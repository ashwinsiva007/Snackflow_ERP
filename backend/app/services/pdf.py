from io import BytesIO
from typing import Sequence

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.models.core import AppSettings
from app.models.sales import Invoice


def generate_invoice_pdf(invoice: Invoice, settings: AppSettings | None) -> bytes:
    """Render a GST Tax Invoice PDF using ReportLab."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=14 * mm,
        rightMargin=14 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm,
    )
    styles = getSampleStyleSheet()
    elements = []

    company_name = settings.company_name if settings else "SnackFlow Foods Pvt Ltd"
    elements.append(Paragraph(f"<b>TAX INVOICE</b> — {company_name}", styles["Title"]))
    elements.append(
        Paragraph(
            f"GSTIN: {invoice.company_gstin} | State: {invoice.company_state} ({invoice.company_state_code})",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 6))

    meta_data = [
        ["Invoice No:", invoice.invoice_number, "Invoice Date:", str(invoice.invoice_date)],
        ["Financial Year:", invoice.financial_year, "Status:", invoice.status.value],
        ["Bill To:", invoice.customer_name, "Customer GSTIN:", invoice.customer_gstin or "Unregistered (B2C)"],
        ["Place of Supply:", invoice.place_of_supply, "Supply Type:", invoice.supply_type.value],
    ]
    meta_table = Table(meta_data, colWidths=[30 * mm, 60 * mm, 32 * mm, 58 * mm])
    meta_table.setStyle(
        TableStyle(
            [
                ("FONTNAME", (0, 0), (-1, -1), "Helvetica"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(meta_table)
    elements.append(Spacer(1, 10))

    line_rows: list[list[str]] = [
        [
            "Item",
            "HSN",
            "Qty",
            "Rate",
            "Taxable",
            "GST%",
            "CGST",
            "SGST",
            "IGST",
            "Total",
        ]
    ]
    for ln in invoice.lines:
        line_rows.append(
            [
                ln.item_name,
                ln.hsn_code or "-",
                str(ln.qty),
                str(ln.rate),
                str(ln.taxable_value),
                str(ln.gst_percent),
                str(ln.cgst_amount),
                str(ln.sgst_amount),
                str(ln.igst_amount),
                str(ln.line_total),
            ]
        )

    line_rows.append(
        [
            "Total",
            "",
            "",
            "",
            str(invoice.taxable_total),
            "",
            str(invoice.cgst_total),
            str(invoice.sgst_total),
            str(invoice.igst_total),
            str(invoice.grand_total),
        ]
    )

    items_table = Table(
        line_rows,
        colWidths=[34 * mm, 16 * mm, 14 * mm, 15 * mm, 19 * mm, 12 * mm, 16 * mm, 16 * mm, 16 * mm, 22 * mm],
    )
    items_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTNAME", (0, -1), (-1, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("ALIGN", (2, 1), (-1, -1), "RIGHT"),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("PADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    elements.append(items_table)
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(f"<b>Amount in Words:</b> {invoice.amount_in_words}", styles["Normal"])
    )

    doc.build(elements)
    return buffer.getvalue()


def generate_table_report_pdf(
    title: str,
    headers: Sequence[str],
    rows: Sequence[Sequence[str]],
) -> bytes:
    """Render a generic tabular report PDF for export endpoints."""
    buffer = BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=10 * mm,
        rightMargin=10 * mm,
        topMargin=12 * mm,
        bottomMargin=12 * mm,
    )
    styles = getSampleStyleSheet()
    elements = [Paragraph(f"<b>{title}</b>", styles["Heading2"]), Spacer(1, 6)]

    table_data = [list(headers)] + [[str(c) for c in r] for r in rows]
    if len(table_data) == 1:
        table_data.append(["No data"] + [""] * (len(headers) - 1))

    table = Table(table_data, repeatRows=1)
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1F2937")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 7),
                ("BOX", (0, 0), (-1, -1), 0.5, colors.grey),
                ("INNERGRID", (0, 0), (-1, -1), 0.25, colors.lightgrey),
                ("PADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    elements.append(table)
    doc.build(elements)
    return buffer.getvalue()
