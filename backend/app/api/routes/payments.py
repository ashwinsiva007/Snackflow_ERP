from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.core import User
from app.models.enums import UserRole
from app.models.sales import Payment
from app.schemas.payments import (
    OutstandingSummaryResponse,
    PaymentCreate,
    PaymentRead,
)
from app.services.payments import create_payment, get_outstanding_summary

router = APIRouter(prefix="/payments", tags=["payments"])


@router.get("", response_model=list[PaymentRead])
def list_payments(
    customer_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.ACCOUNTANT, UserRole.OWNER)
    ),
) -> list[Payment]:
    stmt = (
        select(Payment)
        .options(selectinload(Payment.allocations))
        .order_by(Payment.payment_date.desc(), Payment.id.desc())
    )
    if customer_id is not None:
        stmt = stmt.where(Payment.customer_id == customer_id)
    return list(db.scalars(stmt))


@router.post("", response_model=PaymentRead, status_code=status.HTTP_201_CREATED)
def post_payment(
    payload: PaymentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> Payment:
    try:
        return create_payment(db, payload, current_user)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/outstanding", response_model=OutstandingSummaryResponse)
def read_outstanding(
    as_of: Optional[date] = Query(default=None),
    customer_id: Optional[int] = Query(default=None),
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.ACCOUNTANT, UserRole.OWNER)
    ),
) -> OutstandingSummaryResponse:
    return get_outstanding_summary(db, as_of_date=as_of, customer_id=customer_id)
