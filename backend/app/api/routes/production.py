from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.core import User
from app.models.enums import UserRole
from app.models.transactions import ProductionRun
from app.schemas.production import (
    CostEntryCreate,
    CostEntryRead,
    ProductionCostSummary,
    ProductionPreviewResponse,
    ProductionRunCreate,
    ProductionRunRead,
)
from app.services.ledger import InsufficientStockError
from app.services.production import (
    add_cost_entry,
    create_production_run,
    get_cost_summary,
    get_production_run,
    preview_production_run,
)
from app.services.units import UnitConversionError

router = APIRouter(prefix="/production-runs", tags=["production"])


@router.get("", response_model=list[ProductionRunRead])
def list_production_runs(
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN, UserRole.PRODUCTION, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> list[ProductionRun]:
    return list(
        db.scalars(
            select(ProductionRun)
            .options(
                selectinload(ProductionRun.consumptions),
                selectinload(ProductionRun.cost_entries),
            )
            .order_by(ProductionRun.id.desc())
        )
    )


@router.get("/{run_id}", response_model=ProductionRunRead)
def read_production_run(
    run_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN, UserRole.PRODUCTION, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> ProductionRun:
    run = get_production_run(db, run_id)
    if run is None:
        raise HTTPException(status_code=404, detail="Production run not found")
    return run


@router.post("/preview", response_model=ProductionPreviewResponse)
def post_preview_production_run(
    payload: ProductionRunCreate,
    db: Session = Depends(get_db),
    _: User = Depends(require_roles(UserRole.ADMIN, UserRole.PRODUCTION)),
) -> ProductionPreviewResponse:
    try:
        return preview_production_run(db, payload)
    except (ValueError, UnitConversionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("", response_model=ProductionRunRead, status_code=status.HTTP_201_CREATED)
def post_production_run(
    payload: ProductionRunCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.PRODUCTION)),
) -> ProductionRun:
    try:
        return create_production_run(db, payload, user_id=current_user.id)
    except InsufficientStockError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except (ValueError, UnitConversionError) as exc:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=409, detail="Run number already exists"
        ) from exc


@router.post(
    "/{run_id}/costs",
    response_model=CostEntryRead,
    status_code=status.HTTP_201_CREATED,
)
def post_production_cost(
    run_id: int,
    payload: CostEntryCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(UserRole.ADMIN, UserRole.PRODUCTION)),
) -> CostEntryRead:
    try:
        return add_cost_entry(db, run_id, payload, user_id=current_user.id)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{run_id}/cost-summary", response_model=ProductionCostSummary)
def read_cost_summary(
    run_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(
            UserRole.ADMIN, UserRole.PRODUCTION, UserRole.ACCOUNTANT, UserRole.OWNER
        )
    ),
) -> ProductionCostSummary:
    try:
        return get_cost_summary(db, run_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
