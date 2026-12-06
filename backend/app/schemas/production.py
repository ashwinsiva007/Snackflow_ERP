from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import CostType, ItemType, ProductionRunStatus


class ProductionInputItem(BaseModel):
    item_id: int
    qty: Decimal = Field(..., ge=Decimal("0"))
    unit: Optional[str] = Field(
        default=None, description="Unit code (defaults to item base unit)"
    )


class ProductionRunCreate(BaseModel):
    product_id: int
    batches: Decimal = Field(..., gt=Decimal("0"))
    inputs: list[ProductionInputItem] = Field(default_factory=list)
    actual_output: Decimal = Field(..., gt=Decimal("0"))
    damaged_pouches: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0"))
    cartons_used: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    cartons_unit: Optional[str] = None
    run_date: Optional[date] = None
    run_number: Optional[str] = Field(default=None, max_length=48)
    notes: Optional[str] = None


class ProductionConsumptionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    planned_qty: Decimal
    actual_qty: Decimal
    variance_pct: Decimal
    flagged: bool
    unit_cost: Decimal


class CostEntryCreate(BaseModel):
    cost_type: CostType
    amount: Decimal = Field(..., gt=Decimal("0"))
    description: Optional[str] = Field(default=None, max_length=255)


class CostEntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    production_run_id: int
    cost_type: CostType
    amount: Decimal
    description: Optional[str] = None
    user_id: int
    created_at: datetime


class ProductionRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    run_number: str
    product_id: int
    bom_id: int
    batches: Decimal
    expected_output: Decimal
    actual_output: Decimal
    damaged_pouches: Decimal
    yield_variance_pct: Decimal
    yield_flagged: bool
    status: ProductionRunStatus
    tolerance_percent: Decimal
    run_date: date
    notes: Optional[str] = None
    user_id: int
    created_at: datetime
    consumptions: list[ProductionConsumptionRead]
    cost_entries: list[CostEntryRead]


class CostBreakdownItem(BaseModel):
    item_id: int
    item_name: str
    item_type: ItemType
    actual_qty: Decimal
    unit_cost: Decimal
    line_cost: Decimal


class ProductionCostSummary(BaseModel):
    production_run_id: int
    run_number: str
    product_id: int
    good_output: Decimal
    raw_material_cost: Decimal
    packaging_cost: Decimal
    overhead_cost: Decimal
    labour_cost: Decimal
    gas_power_cost: Decimal
    other_overhead_cost: Decimal
    total_cost: Decimal
    cost_per_good_packet: Decimal
    items: list[CostBreakdownItem]


class ProductionPreviewLine(BaseModel):
    item_id: int
    item_name: str
    item_type: ItemType
    unit_code: str
    planned_qty: Decimal
    actual_qty: Decimal
    variance_pct: Decimal
    flagged: bool


class ProductionPreviewResponse(BaseModel):
    product_id: int
    product_name: str
    bom_id: int
    batches: Decimal
    tolerance_percent: Decimal
    expected_output: Decimal
    actual_output: Decimal
    damaged_pouches: Decimal
    yield_variance_pct: Decimal
    yield_flagged: bool
    lines: list[ProductionPreviewLine]
