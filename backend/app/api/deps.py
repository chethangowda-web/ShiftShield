"""API dependencies for database sessions and authenticated worker context."""

import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import verify_worker_token
from app.models.tables import Worker


bearer_scheme = HTTPBearer(auto_error=False)


def get_current_worker(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Worker:
    """Authenticate worker via bearer token and return the ORM Worker instance."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )

    try:
        worker_id: uuid.UUID = verify_worker_token(credentials.credentials)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Invalid authentication token: {exc}",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    worker = db.get(Worker, worker_id)
    if worker is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Worker profile not found for token",
        )
    return worker


def ensure_worker_access(target_worker_id: uuid.UUID, current_worker: Worker) -> None:
    """Enforce strict tenant isolation so one worker cannot access another's records."""
    if target_worker_id != current_worker.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied: cannot view or modify another worker's records",
        )
