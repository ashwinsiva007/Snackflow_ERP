from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.core.decimal_utils import quantize_money, to_decimal
from app.models.sales import FyCounter

_ONES = [
    "",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
]
_TENS = [
    "",
    "",
    "Twenty",
    "Thirty",
    "Forty",
    "Fifty",
    "Sixty",
    "Seventy",
    "Eighty",
    "Ninety",
]


def _two_digits(n: int) -> str:
    if n < 20:
        return _ONES[n]
    return (_TENS[n // 10] + (" " + _ONES[n % 10] if n % 10 else "")).strip()


def _three_digits(n: int) -> str:
    parts: list[str] = []
    if n >= 100:
        parts.append(f"{_ONES[n // 100]} Hundred")
        n %= 100
    if n > 0:
        parts.append(_two_digits(n))
    return " ".join(parts).strip()


def _indian_integer_words(n: int) -> str:
    if n == 0:
        return "Zero"
    parts: list[str] = []
    crores = n // 10_000_000
    n %= 10_000_000
    lakhs = n // 100_000
    n %= 100_000
    thousands = n // 1_000
    remainder = n % 1_000

    if crores:
        parts.append(f"{_indian_integer_words(crores)} Crore")
    if lakhs:
        parts.append(f"{_two_digits(lakhs)} Lakh")
    if thousands:
        parts.append(f"{_two_digits(thousands)} Thousand")
    if remainder:
        parts.append(_three_digits(remainder))
    return " ".join(parts).strip()


def amount_in_words_inr(amount: Decimal) -> str:
    """Convert INR Decimal amount into Indian Rupees & Paise words."""
    amt = quantize_money(to_decimal(amount))
    rupees = int(amt)
    paise = int((amt - Decimal(rupees)) * 100)
    rupee_words = _indian_integer_words(rupees)
    if paise > 0:
        paise_words = _two_digits(paise)
        return f"Rupees {rupee_words} and {paise_words} Paise Only"
    return f"Rupees {rupee_words} Only"


def get_financial_year(doc_date: date) -> str:
    """Return Indian financial year (April-March) string like '2026-27'."""
    if doc_date.month >= 4:
        start_year = doc_date.year
    else:
        start_year = doc_date.year - 1
    end_year_short = (start_year + 1) % 100
    return f"{start_year}-{end_year_short:02d}"


def next_fy_sequence(db: Session, doc_type: str, financial_year: str) -> int:
    """
    Concurrency-safe, gap-free per-FY sequence number using row-level lock on fy_counters.
    If the enclosing transaction rolls back, the sequence increment rolls back too.
    """
    db.execute(
        text(
            """
            INSERT INTO fy_counters (doc_type, financial_year, last_seq)
            VALUES (:doc_type, :fy, 0)
            ON CONFLICT (doc_type, financial_year) DO NOTHING
            """
        ),
        {"doc_type": doc_type, "fy": financial_year},
    )
    counter = db.scalar(
        select(FyCounter)
        .where(
            FyCounter.doc_type == doc_type,
            FyCounter.financial_year == financial_year,
        )
        .with_for_update()
    )
    assert counter is not None
    counter.last_seq += 1
    db.flush()
    return counter.last_seq


@dataclass(frozen=True)
class GstLineBreakdown:
    taxable_value: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    line_total: Decimal


def calculate_gst_line(
    qty: Decimal,
    rate: Decimal,
    gst_percent: Decimal,
    is_intra_state: bool,
) -> GstLineBreakdown:
    """
    Calculate GST at invoice-line level using ROUND_HALF_UP:
    - Intra-state (customer state == company state): CGST = SGST = half of GST%.
    - Inter-state: IGST = full GST%.
    """
    taxable = quantize_money(to_decimal(qty) * to_decimal(rate))
    gst_pct = to_decimal(gst_percent)

    if is_intra_state:
        half_pct = gst_pct / Decimal("2")
        cgst = quantize_money((taxable * half_pct) / Decimal("100"))
        sgst = quantize_money((taxable * half_pct) / Decimal("100"))
        igst = Decimal("0.00")
    else:
        cgst = Decimal("0.00")
        sgst = Decimal("0.00")
        igst = quantize_money((taxable * gst_pct) / Decimal("100"))

    line_total = quantize_money(taxable + cgst + sgst + igst)
    return GstLineBreakdown(
        taxable_value=taxable,
        cgst_amount=cgst,
        sgst_amount=sgst,
        igst_amount=igst,
        line_total=line_total,
    )
