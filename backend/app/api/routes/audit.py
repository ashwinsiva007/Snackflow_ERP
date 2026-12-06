from typing import Any, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.core import AuditLog, User
from app.models.enums import UserRole
from app.reconcile import run_reconciliation

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/reconcile")
def reconcile_ledger_and_invoices(
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.ACCOUNTANT, UserRole.OWNER)
    ),
) -> dict[str, Any]:
    """Recompute all ledger balances and invoice line sums and report any differences."""
    return run_reconciliation(db)


@router.get("/logs")
def list_audit_logs(
    entity: Optional[str] = Query(default=None),
    entity_id: Optional[int] = Query(default=None),
    action: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.ACCOUNTANT, UserRole.OWNER)
    ),
) -> list[dict[str, Any]]:
    """Read-only audit log viewer with optional entity/action filters."""
    stmt = (
        select(AuditLog, User.username)
        .outerjoin(User, User.id == AuditLog.user_id)
        .order_by(AuditLog.id.desc())
        .limit(limit)
    )
    if entity:
        stmt = stmt.where(AuditLog.entity == entity)
    if entity_id is not None:
        stmt = stmt.where(AuditLog.entity_id == entity_id)
    if action:
        stmt = stmt.where(AuditLog.action == action)

    rows = db.execute(stmt).all()
    return [
        {
            "id": log.id,
            "user_id": log.user_id,
            "username": username or "system",
            "timestamp": log.timestamp.isoformat(),
            "entity": log.entity,
            "entity_id": log.entity_id,
            "action": log.action,
            "before_json": log.before_json,
            "after_json": log.after_json,
        }
        for log, username in rows
    ]
