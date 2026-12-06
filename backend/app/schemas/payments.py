from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import PaymentMode


class PaymentAllocationInput(BaseModel):
    invoice_id: int
    amount: Decimal = Field(..., gt=Decimal("0"))


class PaymentCreate(BaseModel):
    customer_id: int
    amount: Decimal = Field(..., gt=Decimal("0"))
    payment_date: Optional[date] = None
    mode: PaymentMode
    reference: Optional[str] = Field(default=None, max_length=100)
    notes: Optional[str] = None
    allocations: Optional[list[PaymentAllocationInput]] = None
    invoice_id: Optional[int] = Field(
        default=None,
        description="Convenience shorthand to allocate up to full amount to a single invoice",
    )


class PaymentAllocationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    invoice_id: int
    allocated_amount: Decimal


class PaymentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    payment_number: str
    customer_id: int
    amount: Decimal
    payment_date: date
    mode: PaymentMode
    reference: Optional[str] = None
    notes: Optional[str] = None
    created_by: int
    created_at: datetime
    allocations: list[PaymentAllocationRead]


class InvoiceOutstandingItem(BaseModel):
    invoice_id: int
    invoice_number: str
    invoice_date: date
    customer_id: int
    customer_name: str
    grand_total: Decimal
    paid_amount: Decimal
    outstanding_amount: Decimal
    age_days: int
    ageing_bucket: str


class AgeingBuckets(BaseModel):
    bucket_0_30: Decimal
    bucket_31_60: Decimal
    bucket_61_90: Decimal
    bucket_90_plus: Decimal


class CustomerOutstandingItem(BaseModel):
    customer_id: int
    customer_name: str
    total_invoiced: Decimal
    total_allocated_paid: Decimal
    total_payments_received: Decimal
    unallocated_credit: Decimal
    outstanding_amount: Decimal
    ageing: AgeingBuckets


class OutstandingSummaryResponse(BaseModel):
    as_of_date: date
    total_outstanding: Decimal
    invoices: list[InvoiceOutstandingItem]
    customers: list[CustomerOutstandingItem]
