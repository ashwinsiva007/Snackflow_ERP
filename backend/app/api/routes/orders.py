from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.core import User
from app.models.enums import UserRole
from app.schemas.orders import (
    OrderActionReason,
    OrderApproveRequest,
    OrderCreate,
    OrderRead,
    OrderStockCheckResponse,
    OrderUpdate,
    SalesmanCustomerSummary,
)
from app.services.orders import (
    approve_order,
    check_order_stock,
    create_order,
    get_order,
    get_sales_summary_by_customer,
    hold_order_pending_production,
    list_orders,
    reject_order,
    update_order,
)
from app.services.units import UnitConversionError

router = APIRouter(prefix="/orders", tags=["orders"])


def _get_order_with_scope(db: Session, order_id: int, current_user: User):
    order = get_order(db, order_id)
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    if current_user.role == UserRole.SALESMAN and order.salesman_id != current_user.id:
        raise HTTPException(
            status_code=403, detail="Salesman cannot access another salesman's order"
        )
    return order


@router.get("/sales-summary", response_model=list[SalesmanCustomerSummary])
def read_sales_summary(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.SALESMAN, UserRole.ADMIN, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> list[SalesmanCustomerSummary]:
    return get_sales_summary_by_customer(db, current_user)


@router.get("", response_model=list[OrderRead])
def read_orders(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.SALESMAN,
            UserRole.ADMIN,
            UserRole.PRODUCTION,
            UserRole.ACCOUNTANT,
            UserRole.OWNER,
        )
    ),
) -> list[OrderRead]:
    return list_orders(db, current_user)  # type: ignore[return-value]


@router.post("", response_model=OrderRead, status_code=status.HTTP_201_CREATED)
def post_order(
    payload: OrderCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.SALESMAN, UserRole.ADMIN)),
) -> OrderRead:
    try:
        return create_order(db, payload, current_user)  # type: ignore[return-value]
    except PermissionError as exc:
        db.rollback()
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except (ValueError, UnitConversionError) as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/{order_id}", response_model=OrderRead)
def read_order(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.SALESMAN,
            UserRole.ADMIN,
            UserRole.PRODUCTION,
            UserRole.ACCOUNTANT,
            UserRole.OWNER,
        )
    ),
) -> OrderRead:
    return _get_order_with_scope(db, order_id, current_user)


@router.get("/{order_id}/stock-check", response_model=OrderStockCheckResponse)
def read_order_stock_check(
    order_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles(
            UserRole.SALESMAN,
            UserRole.ADMIN,
            UserRole.PRODUCTION,
            UserRole.ACCOUNTANT,
            UserRole.OWNER,
        )
    ),
) -> OrderStockCheckResponse:
    order = _get_order_with_scope(db, order_id, current_user)
    return check_order_stock(db, order)


@router.patch("/{order_id}", response_model=OrderRead)
def patch_order(
    order_id: int,
    payload: OrderUpdate,
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> OrderRead:
    order = _get_order_with_scope(db, order_id, admin_user)
    try:
        return update_order(db, order, payload, admin_user)  # type: ignore[return-value]
    except (ValueError, UnitConversionError) as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{order_id}/approve", response_model=OrderRead)
def post_approve_order(
    order_id: int,
    payload: OrderApproveRequest = OrderApproveRequest(),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> OrderRead:
    order = _get_order_with_scope(db, order_id, admin_user)
    try:
        approved = approve_order(db, order, admin_user)
        if payload.generate_invoice:
            from app.services.invoices import create_invoice_from_order

            create_invoice_from_order(
                db, approved, admin_user, invoice_date=payload.invoice_date
            )
            approved = get_order(db, order_id)  # refresh status -> INVOICED
        return approved  # type: ignore[return-value]
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{order_id}/invoice", status_code=status.HTTP_201_CREATED)
def post_raise_invoice_for_order(
    order_id: int,
    payload: OrderApproveRequest = OrderApproveRequest(),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    from app.schemas.invoices import InvoiceRead
    from app.services.invoices import create_invoice_from_order

    order = _get_order_with_scope(db, order_id, admin_user)
    try:
        inv = create_invoice_from_order(
            db, order, admin_user, invoice_date=payload.invoice_date
        )
        return InvoiceRead.model_validate(inv)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{order_id}/reject", response_model=OrderRead)
def post_reject_order(
    order_id: int,
    payload: OrderActionReason = OrderActionReason(),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> OrderRead:
    order = _get_order_with_scope(db, order_id, admin_user)
    try:
        return reject_order(db, order, payload.reason, admin_user)  # type: ignore[return-value]
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{order_id}/invoice", status_code=status.HTTP_201_CREATED)
def post_raise_invoice_for_order(
    order_id: int,
    payload: OrderApproveRequest = OrderApproveRequest(),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    from app.schemas.invoices import InvoiceRead
    from app.services.invoices import create_invoice_from_order

    order = _get_order_with_scope(db, order_id, admin_user)
    try:
        inv = create_invoice_from_order(
            db, order, admin_user, invoice_date=payload.invoice_date
        )
        return InvoiceRead.model_validate(inv)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{order_id}/hold", response_model=OrderRead)
def post_hold_order(
    order_id: int,
    payload: OrderActionReason = OrderActionReason(),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
) -> OrderRead:
    order = _get_order_with_scope(db, order_id, admin_user)
    try:
        return hold_order_pending_production(db, order, payload.reason, admin_user)  # type: ignore[return-value]
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/{order_id}/invoice", status_code=status.HTTP_201_CREATED)
def post_raise_invoice_for_order(
    order_id: int,
    payload: OrderApproveRequest = OrderApproveRequest(),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_roles(UserRole.ADMIN)),
):
    from app.schemas.invoices import InvoiceRead
    from app.services.invoices import create_invoice_from_order

    order = _get_order_with_scope(db, order_id, admin_user)
    try:
        inv = create_invoice_from_order(
            db, order, admin_user, invoice_date=payload.invoice_date
        )
        return InvoiceRead.model_validate(inv)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
