from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.core import User
from app.models.enums import UserRole
from app.models.transactions import Purchase
from app.schemas.purchases import PurchaseCreate, PurchaseRead
from app.services.purchases import create_purchase
from app.services.units import UnitConversionError

router = APIRouter(prefix="/purchases", tags=["purchases"])


@router.get("", response_model=list[PurchaseRead])
def list_purchases(
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN, UserRole.PRODUCTION, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> list[Purchase]:
    return list(
        db.scalars(
            select(Purchase)
            .options(selectinload(Purchase.lines))
            .order_by(Purchase.id.desc())
        )
    )


@router.get("/{purchase_id}", response_model=PurchaseRead)
def get_purchase(
    purchase_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN, UserRole.PRODUCTION, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> Purchase:
    purchase = db.scalar(
        select(Purchase)
        .options(selectinload(Purchase.lines))
        .where(Purchase.id == purchase_id)
    )
    if purchase is None:
        raise HTTPException(status_code=404, detail="Purchase not found")
    return purchase


@router.post("", response_model=PurchaseRead, status_code=status.HTTP_201_CREATED)
def post_purchase(
    payload: PurchaseCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.PRODUCTION)),
) -> Purchase:
    try:
        return create_purchase(db, payload, user_id=current_user.id)
    except (ValueError, UnitConversionError) as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Purchase number already exists"
        ) from exc
