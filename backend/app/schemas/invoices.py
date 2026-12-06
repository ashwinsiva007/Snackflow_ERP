from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import InvoiceStatus, SupplyType


class InvoiceCreateFromOrder(BaseModel):
    order_id: int
    invoice_date: Optional[date] = None


class InvoiceLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    item_name: str
    hsn_code: Optional[str] = None
    qty: Decimal
    rate: Decimal
    taxable_value: Decimal
    gst_percent: Decimal
    cgst_amount: Decimal
    sgst_amount: Decimal
    igst_amount: Decimal
    line_total: Decimal


class CreditNoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    credit_note_number: str
    financial_year: str
    invoice_id: int
    customer_id: int
    credit_note_date: date
    reason: str
    taxable_total: Decimal
    cgst_total: Decimal
    sgst_total: Decimal
    igst_total: Decimal
    grand_total: Decimal
    created_by: int
    created_at: datetime


class DispatchLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_line_id: int
    item_id: int
    qty: Decimal


class DispatchRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    dispatch_number: str
    invoice_id: int
    order_id: Optional[int] = None
    dispatched_by: int
    dispatch_date: date
    notes: Optional[str] = None
    created_at: datetime
    lines: list[DispatchLineRead]


class DispatchRequest(BaseModel):
    dispatch_date: Optional[date] = None
    notes: Optional[str] = None


class CancelInvoiceRequest(BaseModel):
    reason: str = Field(default="Invoice cancelled", min_length=3, max_length=500)
    credit_note_date: Optional[date] = None


class InvoiceRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_number: str
    financial_year: str
    order_id: Optional[int] = None
    customer_id: int
    invoice_date: date
    status: InvoiceStatus
    company_state: str
    company_state_code: str
    company_gstin: str
    customer_name: str
    customer_gstin: Optional[str] = None
    place_of_supply: str
    supply_type: SupplyType
    taxable_total: Decimal
    cgst_total: Decimal
    sgst_total: Decimal
    igst_total: Decimal
    tax_total: Decimal
    grand_total: Decimal
    amount_in_words: str
    created_by: int
    created_at: datetime
    lines: list[InvoiceLineRead]
    credit_note: Optional[CreditNoteRead] = None


class InvoiceShareLinks(BaseModel):
    invoice_id: int
    invoice_number: str
    pdf_url: str
    whatsapp_link: str
    mailto_link: str
