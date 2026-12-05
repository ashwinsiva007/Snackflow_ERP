from datetime import date, datetime, time, timezone
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.core import User
from app.models.enums import ItemType, UserRole
from app.models.masters import Item
from app.schemas.stock import (
    StockAdjustmentCreate,
    StockAdjustmentRead,
    StockLedgerRow,
    StockSummaryResponse,
)
from app.services.ledger import get_ledger
from app.services.stock import create_stock_adjustment, get_stock_summary
from app.services.units import UnitConversionError

router = APIRouter(prefix="/stock", tags=["stock"])


def _parse_bound(raw: Optional[str], is_end: bool) -> Optional[datetime]:
    if raw is None or raw == "":
        return None
    try:
        if len(raw) == 10 and raw[4] == "-" and raw[7] == "-":
            d = date.fromisoformat(raw)
            t = time.max if is_end else time.min
            return datetime.combine(d, t, tzinfo=timezone.utc)
        dt = datetime.fromisoformat(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail=f"Invalid date/datetime format: '{raw}'"
        ) from exc


@router.get("/summary", response_model=StockSummaryResponse)
def read_stock_summary(
    item_type: Optional[ItemType] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN, UserRole.PRODUCTION, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> StockSummaryResponse:
    return get_stock_summary(db, item_type=item_type)


@router.get("/ledger", response_model=list[StockLedgerRow])
def read_stock_ledger(
    item: int = Query(..., description="Item ID"),
    date_from: Optional[str] = Query(default=None, alias="from"),
    date_to: Optional[str] = Query(default=None, alias="to"),
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN, UserRole.PRODUCTION, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> list[StockLedgerRow]:
    if db.get(Item, item) is None:
        raise HTTPException(status_code=404, detail=f"Item {item} not found")
    dt_from = _parse_bound(date_from, is_end=False)
    dt_to = _parse_bound(date_to, is_end=True)
    rows = get_ledger(db, item_id=item, date_from=dt_from, date_to=dt_to)
    return [
        StockLedgerRow(
            id=r.id,
            item_id=r.item_id,
            tx_date=r.tx_date,
            source_type=r.source_type,
            source_id=r.source_id,
            qty_in=r.qty_in,
            qty_out=r.qty_out,
            rate=r.rate,
            avg_rate_after=r.avg_rate_after,
            running_balance=r.running_balance,
            notes=r.notes,
        )
        for r in rows
    ]


@router.post(
    "/adjustments",
    response_model=StockAdjustmentRead,
    status_code=status.HTTP_201_CREATED,
)
def post_stock_adjustment(
    payload: StockAdjustmentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> StockAdjustmentRead:
    try:
        return create_stock_adjustment(db, payload, user_id=current_user.id)
    except (ValueError, UnitConversionError) as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
