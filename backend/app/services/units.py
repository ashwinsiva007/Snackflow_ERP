from decimal import Decimal
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.decimal_utils import quantize_qty, to_decimal
from app.models.masters import Item, Unit, UnitConversion


class UnitConversionError(ValueError):
    """Raised when a unit or unit conversion factor cannot be resolved."""


def resolve_unit(db: Session, unit_ref: int | str) -> Unit:
    """Look up a Unit by primary key id or unit code."""
    if isinstance(unit_ref, int):
        unit = db.get(Unit, unit_ref)
    else:
        stmt = select(Unit).where(Unit.code == unit_ref)
        unit = db.scalar(stmt)
    if unit is None:
        raise UnitConversionError(f"Unknown unit: {unit_ref}")
    return unit


def _find_factor(
    db: Session,
    from_unit_id: int,
    to_unit_id: int,
    item_id: Optional[int] = None,
) -> Optional[Decimal]:
    """Find conversion factor from `from_unit_id` to `to_unit_id` (item-specific first, then global)."""
    if item_id is not None:
        item_conv = db.scalar(
            select(UnitConversion.factor).where(
                UnitConversion.from_unit_id == from_unit_id,
                UnitConversion.to_unit_id == to_unit_id,
                UnitConversion.item_id == item_id,
            )
        )
        if item_conv is not None:
            return to_decimal(item_conv)

    global_conv = db.scalar(
        select(UnitConversion.factor).where(
            UnitConversion.from_unit_id == from_unit_id,
            UnitConversion.to_unit_id == to_unit_id,
            UnitConversion.item_id.is_(None),
        )
    )
    if global_conv is not None:
        return to_decimal(global_conv)

    return None


def convert_between_units(
    db: Session,
    qty: Decimal,
    from_unit_id: int,
    to_unit_id: int,
    item_id: Optional[int] = None,
) -> Decimal:
    """Convert `qty` from `from_unit_id` to `to_unit_id` using unit_conversions."""
    qty_dec = to_decimal(qty)
    if from_unit_id == to_unit_id:
        return quantize_qty(qty_dec)

    direct_factor = _find_factor(db, from_unit_id, to_unit_id, item_id=item_id)
    if direct_factor is not None:
        return quantize_qty(qty_dec * direct_factor)

    reverse_factor = _find_factor(db, to_unit_id, from_unit_id, item_id=item_id)
    if reverse_factor is not None:
        return quantize_qty(qty_dec / reverse_factor)

    from_u = db.get(Unit, from_unit_id)
    to_u = db.get(Unit, to_unit_id)
    from_label = from_u.code if from_u else str(from_unit_id)
    to_label = to_u.code if to_u else str(to_unit_id)
    raise UnitConversionError(
        f"No unit conversion defined from '{from_label}' to '{to_label}'"
    )


def convert_to_base_unit(
    db: Session,
    item: Item,
    qty: Decimal,
    unit_ref: Optional[int | str] = None,
) -> tuple[Decimal, Unit]:
    """Convert input qty in `unit_ref` (defaults to item's base unit) into item's base unit."""
    if unit_ref is None:
        base_unit = db.get(Unit, item.base_unit_id)
        if base_unit is None:
            raise UnitConversionError(f"Base unit missing for item {item.id}")
        return quantize_qty(to_decimal(qty)), base_unit

    from_unit = resolve_unit(db, unit_ref)
    base_qty = convert_between_units(
        db=db,
        qty=qty,
        from_unit_id=from_unit.id,
        to_unit_id=item.base_unit_id,
        item_id=item.id,
    )
    return base_qty, from_unit
