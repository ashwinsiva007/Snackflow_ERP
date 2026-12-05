from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_roles
from app.core.database import get_db
from app.core.decimal_utils import quantize_money, quantize_qty
from app.models.bom import Bom, BomLine
from app.models.core import AppSettings, User
from app.models.enums import UserRole
from app.models.masters import Customer, Item, PriceList, Supplier, Unit, UnitConversion
from app.schemas.masters import (
    AppSettingsRead,
    AppSettingsUpdate,
    BomCreate,
    BomRead,
    CustomerCreate,
    CustomerRead,
    CustomerUpdate,
    ItemCreate,
    ItemRead,
    ItemUpdate,
    PriceListCreate,
    PriceListRead,
    SupplierCreate,
    SupplierRead,
    SupplierUpdate,
    UnitConversionCreate,
    UnitConversionRead,
    UnitCreate,
    UnitRead,
)

router = APIRouter(prefix="/masters", tags=["masters"])

ALL_AUTHENTICATED = (
    UserRole.ADMIN,
    UserRole.PRODUCTION,
    UserRole.ACCOUNTANT,
    UserRole.OWNER,
    UserRole.SALESMAN,
)
ADMIN_ONLY = (UserRole.ADMIN,)


# --- Units & Conversions ---


@router.get("/units", response_model=list[UnitRead])
def list_units(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ALL_AUTHENTICATED)),
) -> list[Unit]:
    return list(db.scalars(select(Unit).order_by(Unit.id)))


@router.post("/units", response_model=UnitRead, status_code=status.HTTP_201_CREATED)
def create_unit(
    payload: UnitCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> Unit:
    unit = Unit(code=payload.code, name=payload.name)
    db.add(unit)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Unit code already exists") from exc
    db.refresh(unit)
    return unit


@router.get("/unit-conversions", response_model=list[UnitConversionRead])
def list_unit_conversions(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ALL_AUTHENTICATED)),
) -> list[UnitConversion]:
    return list(db.scalars(select(UnitConversion).order_by(UnitConversion.id)))


@router.post(
    "/unit-conversions",
    response_model=UnitConversionRead,
    status_code=status.HTTP_201_CREATED,
)
def create_unit_conversion(
    payload: UnitConversionCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> UnitConversion:
    conv = UnitConversion(
        from_unit_id=payload.from_unit_id,
        to_unit_id=payload.to_unit_id,
        factor=payload.factor,
        item_id=payload.item_id,
    )
    db.add(conv)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Unit conversion already exists or invalid unit/item"
        ) from exc
    db.refresh(conv)
    return conv


# --- Items ---


@router.get("/items", response_model=list[ItemRead])
def list_items(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ALL_AUTHENTICATED)),
) -> list[Item]:
    return list(db.scalars(select(Item).order_by(Item.id)))


@router.get("/items/{item_id}", response_model=ItemRead)
def get_item(
    item_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ALL_AUTHENTICATED)),
) -> Item:
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    return item


@router.post("/items", response_model=ItemRead, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: ItemCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> Item:
    if db.get(Unit, payload.base_unit_id) is None:
        raise HTTPException(status_code=400, detail="Invalid base_unit_id")
    item = Item(
        sku=payload.sku,
        name=payload.name,
        item_type=payload.item_type,
        base_unit_id=payload.base_unit_id,
        hsn_code=payload.hsn_code,
        gst_percent=quantize_money(payload.gst_percent),
        reorder_level=quantize_qty(payload.reorder_level),
        selling_price=(
            quantize_money(payload.selling_price)
            if payload.selling_price is not None
            else None
        ),
        product_family=payload.product_family,
        pack_size_factor=payload.pack_size_factor,
    )
    db.add(item)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Item SKU or name already exists") from exc
    db.refresh(item)
    return item


@router.patch("/items/{item_id}", response_model=ItemRead)
def update_item(
    item_id: int,
    payload: ItemUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> Item:
    item = db.get(Item, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")
    if payload.name is not None:
        item.name = payload.name
    if payload.hsn_code is not None:
        item.hsn_code = payload.hsn_code
    if payload.gst_percent is not None:
        item.gst_percent = quantize_money(payload.gst_percent)
    if payload.reorder_level is not None:
        item.reorder_level = quantize_qty(payload.reorder_level)
    if payload.selling_price is not None:
        item.selling_price = quantize_money(payload.selling_price)
    if payload.product_family is not None:
        item.product_family = payload.product_family
    if payload.pack_size_factor is not None:
        item.pack_size_factor = payload.pack_size_factor
    if payload.is_active is not None:
        item.is_active = payload.is_active
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Duplicate item name") from exc
    db.refresh(item)
    return item


# --- Customers ---


@router.get("/customers", response_model=list[CustomerRead])
def list_customers(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(*ALL_AUTHENTICATED)),
) -> list[Customer]:
    stmt = select(Customer).order_by(Customer.id)
    if current_user.role == UserRole.SALESMAN:
        stmt = stmt.where(Customer.salesman_id == current_user.id)
    return list(db.scalars(stmt))


@router.post("/customers", response_model=CustomerRead, status_code=status.HTTP_201_CREATED)
def create_customer(
    payload: CustomerCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> Customer:
    customer = Customer(
        name=payload.name,
        gstin=payload.gstin,
        state=payload.state,
        state_code=payload.state_code,
        customer_type=payload.customer_type,
        phone=payload.phone,
        address=payload.address,
        salesman_id=payload.salesman_id,
    )
    db.add(customer)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Customer name already exists") from exc
    db.refresh(customer)
    return customer


@router.patch("/customers/{customer_id}", response_model=CustomerRead)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> Customer:
    customer = db.get(Customer, customer_id)
    if customer is None:
        raise HTTPException(status_code=404, detail="Customer not found")
    for field in (
        "name",
        "gstin",
        "state",
        "state_code",
        "customer_type",
        "phone",
        "address",
        "salesman_id",
        "is_active",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(customer, field, val)
    db.commit()
    db.refresh(customer)
    return customer


# --- Suppliers ---


@router.get("/suppliers", response_model=list[SupplierRead])
def list_suppliers(
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN, UserRole.PRODUCTION, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> list[Supplier]:
    return list(db.scalars(select(Supplier).order_by(Supplier.id)))


@router.post("/suppliers", response_model=SupplierRead, status_code=status.HTTP_201_CREATED)
def create_supplier(
    payload: SupplierCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> Supplier:
    supplier = Supplier(
        name=payload.name,
        gstin=payload.gstin,
        state=payload.state,
        state_code=payload.state_code,
        phone=payload.phone,
        address=payload.address,
    )
    db.add(supplier)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="Supplier name already exists") from exc
    db.refresh(supplier)
    return supplier


@router.patch("/suppliers/{supplier_id}", response_model=SupplierRead)
def update_supplier(
    supplier_id: int,
    payload: SupplierUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> Supplier:
    supplier = db.get(Supplier, supplier_id)
    if supplier is None:
        raise HTTPException(status_code=404, detail="Supplier not found")
    for field in ("name", "gstin", "state", "state_code", "phone", "address", "is_active"):
        val = getattr(payload, field)
        if val is not None:
            setattr(supplier, field, val)
    db.commit()
    db.refresh(supplier)
    return supplier


# --- Price List ---


@router.get("/price-list", response_model=list[PriceListRead])
def list_price_list(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ALL_AUTHENTICATED)),
) -> list[PriceList]:
    return list(db.scalars(select(PriceList).order_by(PriceList.id)))


@router.post("/price-list", response_model=PriceListRead, status_code=status.HTTP_201_CREATED)
def create_price_list_entry(
    payload: PriceListCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> PriceList:
    entry = PriceList(
        item_id=payload.item_id,
        customer_id=payload.customer_id,
        price=quantize_money(payload.price),
        effective_from=payload.effective_from,
    )
    db.add(entry)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Price list entry already exists or invalid FK"
        ) from exc
    db.refresh(entry)
    return entry


# --- BOMs ---


@router.get("/boms", response_model=list[BomRead])
def list_boms(
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN, UserRole.PRODUCTION, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> list[Bom]:
    return list(
        db.scalars(select(Bom).options(selectinload(Bom.lines)).order_by(Bom.id))
    )


@router.post("/boms", response_model=BomRead, status_code=status.HTTP_201_CREATED)
def create_bom(
    payload: BomCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> Bom:
    bom = Bom(
        name=payload.name,
        product_family=payload.product_family,
        product_id=payload.product_id,
        batch_yield_packets=quantize_qty(payload.batch_yield_packets),
    )
    for line in payload.lines:
        bom.lines.append(
            BomLine(
                item_id=line.item_id,
                qty=quantize_qty(line.qty),
                unit_id=line.unit_id,
                basis=line.basis,
            )
        )
    db.add(bom)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="BOM name/family already exists or invalid line FK"
        ) from exc
    db.refresh(bom)
    return db.scalar(select(Bom).options(selectinload(Bom.lines)).where(Bom.id == bom.id))  # type: ignore[return-value]


# --- App Settings ---


@router.get("/settings", response_model=AppSettingsRead)
def get_settings(
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ALL_AUTHENTICATED)),
) -> AppSettings:
    cfg = db.scalar(select(AppSettings).limit(1))
    if cfg is None:
        raise HTTPException(status_code=404, detail="App settings not initialized")
    return cfg


@router.patch("/settings", response_model=AppSettingsRead)
def update_settings(
    payload: AppSettingsUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(*ADMIN_ONLY)),
) -> AppSettings:
    cfg = db.scalar(select(AppSettings).limit(1))
    if cfg is None:
        raise HTTPException(status_code=404, detail="App settings not initialized")
    for field in (
        "company_name",
        "company_state",
        "company_state_code",
        "company_gstin",
        "variance_tolerance_percent",
    ):
        val = getattr(payload, field)
        if val is not None:
            setattr(cfg, field, val)
    db.commit()
    db.refresh(cfg)
    return cfg
