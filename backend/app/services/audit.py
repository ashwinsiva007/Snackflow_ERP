from typing import Any, Optional

from sqlalchemy.orm import Session

from app.core.decimal_utils import to_json_safe
from app.models.core import AuditLog


def write_audit_log(
    db: Session,
    *,
    user_id: Optional[int],
    entity: str,
    entity_id: int,
    action: str,
    before: Optional[dict[str, Any]] = None,
    after: Optional[dict[str, Any]] = None,
) -> AuditLog:
    """Append an immutable audit log entry inside the active transaction."""
    entry = AuditLog(
        user_id=user_id,
        entity=entity,
        entity_id=entity_id,
        action=action,
        before_json=to_json_safe(before),
        after_json=to_json_safe(after),
    )
    db.add(entry)
    db.flush()
    return entry
