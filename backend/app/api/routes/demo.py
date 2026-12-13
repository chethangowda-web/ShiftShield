"""Synthetic demo profile seeding and switcher endpoints for local evaluation."""

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.security import create_worker_token
from app.models.tables import Worker
from app.schemas.worker import DemoProfileSummary, WorkerOut
from app.services.seed_profiles import seed_synthetic_profiles

router = APIRouter(prefix="/demo", tags=["demo"])


def _to_demo_summaries(db: Session, workers: list[Worker]) -> list[DemoProfileSummary]:
    ids = [w.id for w in workers]
    loaded = db.scalars(
        select(Worker)
        .options(selectinload(Worker.categories))
        .where(Worker.id.in_(ids))
        .order_by(Worker.external_auth_id.asc())
    ).all()
    return [
        DemoProfileSummary(
            worker=WorkerOut.model_validate(w),
            access_token=create_worker_token(w.id),
            note="Synthetic demo profile (data is illustrative, not from live platform APIs)",
        )
        for w in loaded
    ]


@router.post("/profiles/seed", response_model=list[DemoProfileSummary], status_code=status.HTTP_200_OK)
def seed_demo_profiles(db: Session = Depends(get_db)) -> list[DemoProfileSummary]:
    """Idempotently seed the 3 representative synthetic gig-worker profiles."""
    workers = seed_synthetic_profiles(db)
    return _to_demo_summaries(db, workers)


@router.get("/profiles", response_model=list[DemoProfileSummary])
def list_demo_profiles(db: Session = Depends(get_db)) -> list[DemoProfileSummary]:
    """List synthetic demo profiles (seeding them first if absent)."""
    workers = db.scalars(select(Worker).where(Worker.is_synthetic.is_(True))).all()
    if not workers:
        workers = seed_synthetic_profiles(db)
    return _to_demo_summaries(db, list(workers))
