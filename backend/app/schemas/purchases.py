from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class PurchaseLineCreate(BaseModel):
    item_id: int
    qty: Decimal = Field(..., gt=Decimal("0"))
    unit: Optional[str] = Field(
        default=None, description="Unit code (defaults to item base unit)"
    )
    rate: Decimal = Field(..., ge=Decimal("0"), description="Rate per input unit")


class PurchaseCreate(BaseModel):
    supplier_id: int
    purchase_date: Optional[date] = None
    purchase_number: Optional[str] = Field(default=None, max_length=48)
    invoice_ref: Optional[str] = Field(default=None, max_length=64)
    notes: Optional[str] = None
    lines: list[PurchaseLineCreate] = Field(..., min_length=1)


class PurchaseLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    input_qty: Decimal
    input_unit_id: int
    base_qty: Decimal
    rate: Decimal
    line_total: Decimal


class PurchaseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    purchase_number: str
    supplier_id: int
    purchase_date: date
    invoice_ref: Optional[str] = None
    notes: Optional[str] = None
    total_amount: Decimal
    created_by: int
    created_at: datetime
    lines: list[PurchaseLineRead]
