from datetime import datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.models.enums import ItemType


class StockSummaryItem(BaseModel):
    item_id: int
    sku: str
    name: str
    item_type: ItemType
    base_unit: str
    opening: Decimal
    receipts: Decimal
    issues: Decimal
    adjustments: Decimal
    closing: Decimal
    avg_rate: Decimal
    stock_value: Decimal
    below_reorder_level: bool


class StockSummaryResponse(BaseModel):
    items: list[StockSummaryItem]
    by_type: dict[str, list[StockSummaryItem]]


class StockLedgerRow(BaseModel):
    id: int
    item_id: int
    tx_date: datetime
    source_type: str
    source_id: int
    qty_in: Decimal
    qty_out: Decimal
    rate: Decimal
    avg_rate_after: Decimal
    running_balance: Decimal
    notes: Optional[str] = None


class StockAdjustmentCreate(BaseModel):
    item_id: int
    qty_delta: Decimal = Field(..., description="Positive for addition, negative for deduction")
    unit: Optional[str] = None
    rate: Optional[Decimal] = Field(
        default=None,
        ge=Decimal("0"),
        description="Optional unit rate per input unit; defaults to current avg rate",
    )
    reason: str = Field(..., min_length=3, max_length=500)

    @field_validator("qty_delta")
    @classmethod
    def qty_delta_nonzero(cls, v: Decimal) -> Decimal:
        if v == Decimal("0"):
            raise ValueError("qty_delta cannot be zero")
        return v

    @field_validator("reason")
    @classmethod
    def reason_nonblank(cls, v: str) -> str:
        stripped = v.strip()
        if len(stripped) < 3:
            raise ValueError("reason is mandatory and must be at least 3 characters")
        return stripped


class StockAdjustmentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    adjustment_number: str
    item_id: int
    qty_delta: Decimal
    rate: Decimal
    reason: str
    user_id: int
    created_at: datetime
