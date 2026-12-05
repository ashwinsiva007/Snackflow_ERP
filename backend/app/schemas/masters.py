from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field

from app.models.enums import BomLineBasis, CustomerType, ItemType


class UnitCreate(BaseModel):
    code: str = Field(..., min_length=1, max_length=24)
    name: str = Field(..., min_length=1, max_length=64)


class UnitRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    name: str


class UnitConversionCreate(BaseModel):
    from_unit_id: int
    to_unit_id: int
    factor: Decimal = Field(..., gt=Decimal("0"))
    item_id: Optional[int] = None


class UnitConversionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    from_unit_id: int
    to_unit_id: int
    factor: Decimal
    item_id: Optional[int] = None


class ItemCreate(BaseModel):
    sku: str = Field(..., min_length=1, max_length=48)
    name: str = Field(..., min_length=1, max_length=120)
    item_type: ItemType
    base_unit_id: int
    hsn_code: Optional[str] = Field(default=None, max_length=16)
    gst_percent: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0"))
    reorder_level: Decimal = Field(default=Decimal("0.000"), ge=Decimal("0"))
    selling_price: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    product_family: Optional[str] = Field(default=None, max_length=64)
    pack_size_factor: Decimal = Field(default=Decimal("1.000000"), gt=Decimal("0"))


class ItemUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    hsn_code: Optional[str] = Field(default=None, max_length=16)
    gst_percent: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    reorder_level: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    selling_price: Optional[Decimal] = Field(default=None, ge=Decimal("0"))
    product_family: Optional[str] = Field(default=None, max_length=64)
    pack_size_factor: Optional[Decimal] = Field(default=None, gt=Decimal("0"))
    is_active: Optional[bool] = None


class ItemRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sku: str
    name: str
    item_type: ItemType
    base_unit_id: int
    hsn_code: Optional[str] = None
    gst_percent: Decimal
    reorder_level: Decimal
    selling_price: Optional[Decimal] = None
    product_family: Optional[str] = None
    pack_size_factor: Decimal
    is_active: bool
    created_at: datetime


class CustomerCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    gstin: Optional[str] = Field(default=None, max_length=15)
    state: str = Field(..., min_length=1, max_length=64)
    state_code: str = Field(..., min_length=1, max_length=4)
    customer_type: CustomerType
    phone: Optional[str] = Field(default=None, max_length=24)
    address: Optional[str] = None
    salesman_id: Optional[int] = None


class CustomerUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    gstin: Optional[str] = Field(default=None, max_length=15)
    state: Optional[str] = Field(default=None, max_length=64)
    state_code: Optional[str] = Field(default=None, max_length=4)
    customer_type: Optional[CustomerType] = None
    phone: Optional[str] = Field(default=None, max_length=24)
    address: Optional[str] = None
    salesman_id: Optional[int] = None
    is_active: Optional[bool] = None


class CustomerRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    gstin: Optional[str] = None
    state: str
    state_code: str
    customer_type: CustomerType
    phone: Optional[str] = None
    address: Optional[str] = None
    salesman_id: Optional[int] = None
    is_active: bool
    created_at: datetime


class SupplierCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=150)
    gstin: Optional[str] = Field(default=None, max_length=15)
    state: Optional[str] = Field(default=None, max_length=64)
    state_code: Optional[str] = Field(default=None, max_length=4)
    phone: Optional[str] = Field(default=None, max_length=24)
    address: Optional[str] = None


class SupplierUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=150)
    gstin: Optional[str] = Field(default=None, max_length=15)
    state: Optional[str] = Field(default=None, max_length=64)
    state_code: Optional[str] = Field(default=None, max_length=4)
    phone: Optional[str] = Field(default=None, max_length=24)
    address: Optional[str] = None
    is_active: Optional[bool] = None


class SupplierRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    gstin: Optional[str] = None
    state: Optional[str] = None
    state_code: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    is_active: bool
    created_at: datetime


class PriceListCreate(BaseModel):
    item_id: int
    customer_id: Optional[int] = None
    price: Decimal = Field(..., ge=Decimal("0"))
    effective_from: Optional[date] = None


class PriceListRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    customer_id: Optional[int] = None
    price: Decimal
    effective_from: Optional[date] = None
    is_active: bool
    created_at: datetime


class BomLineCreate(BaseModel):
    item_id: int
    qty: Decimal = Field(..., gt=Decimal("0"))
    unit_id: int
    basis: BomLineBasis = BomLineBasis.PER_BATCH


class BomLineRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    item_id: int
    qty: Decimal
    unit_id: int
    basis: BomLineBasis


class BomCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=120)
    product_family: str = Field(..., min_length=1, max_length=64)
    product_id: Optional[int] = None
    batch_yield_packets: Decimal = Field(..., gt=Decimal("0"))
    lines: list[BomLineCreate] = Field(..., min_length=1)


class BomRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    product_family: str
    product_id: Optional[int] = None
    batch_yield_packets: Decimal
    is_active: bool
    created_at: datetime
    lines: list[BomLineRead]


class AppSettingsUpdate(BaseModel):
    company_name: Optional[str] = Field(default=None, max_length=150)
    company_state: Optional[str] = Field(default=None, max_length=64)
    company_state_code: Optional[str] = Field(default=None, max_length=4)
    company_gstin: Optional[str] = Field(default=None, max_length=15)
    variance_tolerance_percent: Optional[Decimal] = Field(default=None, ge=Decimal("0"))


class AppSettingsRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company_name: str
    company_state: str
    company_state_code: str
    company_gstin: str
    variance_tolerance_percent: Decimal
    updated_at: datetime
