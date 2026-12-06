from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import require_roles
from app.core.database import get_db
from app.models.core import User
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
