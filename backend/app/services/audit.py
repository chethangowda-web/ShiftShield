"""Audit event logging helper for ShiftShield ledger mutations."""

import uuid
from sqlalchemy.orm import Session

from app.models.tables import AuditEvent


def record_audit_event(
    db: Session,
    *,
    worker_id: uuid.UUID,
    actor_type: str,
    event_type: str,
    resource_type: str,
    resource_id: str | None = None,
    event_metadata: dict | None = None,
) -> AuditEvent:
    """Append an audit event to the current database transaction."""
    event = AuditEvent(
        worker_id=worker_id,
        actor_type=actor_type,
        event_type=event_type,
        resource_type=resource_type,
        resource_id=resource_id,
        event_metadata=event_metadata or {},
    )
    db.add(event)
    return event
