from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class OrderLineCreate(BaseModel):
    item_id: int
    qty: Decimal = Field(..., gt=Decimal("0"))
    unit: Optional[str] = Field(
        default=None, description="Unit code (defaults to item base unit)"
    )


class OrderCreate(BaseModel):
    customer_id: int
    client_uuid: Optional[str] = Field(default=None, max_length=64)
    order_date: Optional[date] = None
    notes: Optional[str] = None
    lines: list[OrderLineCreate] = Field(..., min_length=1)


class OrderLineEdit(BaseModel):
    item_id: int
    qty: Decimal = Field(..., gt=Decimal("0"))
    unit: Optional[str] = None
    unit_price: Optional[Decimal] = Field(default=None, ge=Decimal("0"))


class OrderUpdate(BaseModel):
    notes: Optional[str] = None
    lines: Optional[list[OrderLineEdit]] = Field(default=None, min_length=1)


class OrderActionReason(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


class OrderApproveRequest(BaseModel):
    generate_invoice: bool = False
    invoice_date: Optional[date] = None


class OrderLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    input_qty: Decimal
    input_unit_id: int
    qty_packets: Decimal
    unit_price: Decimal
    line_total: Decimal


class OrderRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    order_number: str
    client_uuid: str
    salesman_id: int
    customer_id: int
    order_date: date
    status: str
    notes: Optional[str] = None
    rejection_reason: Optional[str] = None
    total_amount: Decimal
    approved_by: Optional[int] = None
    approved_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime
    lines: list[OrderLineRead]


class OrderStockCheckLine(BaseModel):
    item_id: int
    item_name: str
    required_qty: Decimal
    available_qty: Decimal
    shortage_qty: Decimal
    sufficient: bool
    message: str


class OrderStockCheckResponse(BaseModel):
    order_id: int
    order_number: str
    status: str
    all_sufficient: bool
    lines: list[OrderStockCheckLine]


class SalesmanCustomerSummary(BaseModel):
    customer_id: int
    customer_name: str
    order_count: int
    total_qty_packets: Decimal
    total_amount: Decimal
