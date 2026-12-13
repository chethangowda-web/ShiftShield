"""Multi-source earning ledger and CSV import endpoints."""

from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import ensure_worker_access, get_current_worker
from app.core.database import get_db
from app.models.tables import Earning, IncomeSource, Worker
from app.schemas.csv_import import (
    CsvImportCommitRequest,
    CsvImportCommitResponse,
    CsvImportPreviewRequest,
    CsvImportPreviewResponse,
)
from app.schemas.earning import EarningCreate, EarningOut
from app.services.audit import record_audit_event
from app.services.csv_import import CsvImportError, commit_csv_import, preview_csv_import

MAX_CSV_UPLOAD_BYTES = 1_048_576  # 1 MB limit per Section 15 file validation rules

router = APIRouter(prefix="/earnings", tags=["earnings"])


@router.get("", response_model=list[EarningOut])
def list_earnings(
    source_id: uuid.UUID | None = Query(default=None),
    start_date: datetime | None = Query(default=None),
    end_date: datetime | None = Query(default=None),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> list[EarningOut]:
    """List earning records for the authenticated worker with optional filters."""
    stmt = select(Earning).where(Earning.worker_id == current_worker.id)
    if source_id is not None:
        stmt = stmt.where(Earning.source_id == source_id)
    if start_date is not None:
        stmt = stmt.where(Earning.earned_at >= start_date)
    if end_date is not None:
        stmt = stmt.where(Earning.earned_at <= end_date)
    stmt = stmt.order_by(Earning.earned_at.desc())

    rows = db.scalars(stmt).all()
    return [EarningOut.model_validate(r) for r in rows]


@router.post("", response_model=EarningOut, status_code=status.HTTP_201_CREATED)
def create_earning(
    payload: EarningCreate,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> EarningOut:
    """Record a new earning entry linked to an owned income source."""
    source = db.get(IncomeSource, payload.source_id)
    if source is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Income source not found",
        )
    ensure_worker_access(source.worker_id, current_worker)

    if payload.reference_id:
        duplicate = db.scalar(
            select(Earning).where(
                Earning.worker_id == current_worker.id,
                Earning.source_id == payload.source_id,
                Earning.reference_id == payload.reference_id,
            )
        )
        if duplicate is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Duplicate earning reference_id for this income source",
            )

    earning = Earning(
        worker_id=current_worker.id,
        source_id=payload.source_id,
        gross_amount=payload.gross_amount,
        incentive_amount=payload.incentive_amount,
        tip_amount=payload.tip_amount,
        deduction_amount=payload.deduction_amount,
        currency=payload.currency,
        earned_at=payload.earned_at,
        payout_at=payload.payout_at,
        reference_id=payload.reference_id,
        verification_status=payload.verification_status.value,
        data_provenance=payload.data_provenance.value,
        notes=payload.notes,
    )
    db.add(earning)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Duplicate earning record detected",
        ) from exc

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="earning_recorded",
        resource_type="earning",
        resource_id=str(earning.id),
        event_metadata={
            "source_id": str(earning.source_id),
            "data_provenance": earning.data_provenance,
            "verification_status": earning.verification_status,
        },
    )
    db.commit()
    db.refresh(earning)
    return EarningOut.model_validate(earning)


def _get_owned_source(db: Session, source_id: uuid.UUID, current_worker: Worker) -> IncomeSource:
    source = db.get(IncomeSource, source_id)
    if source is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Income source not found")
    ensure_worker_access(source.worker_id, current_worker)
    return source


@router.post("/import/preview", response_model=CsvImportPreviewResponse)
def preview_csv_earnings_import(
    payload: CsvImportPreviewRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CsvImportPreviewResponse:
    """Parse and preview CSV earnings records with duplicate and validation checks."""
    source = _get_owned_source(db, payload.source_id, current_worker)
    try:
        return preview_csv_import(
            db,
            worker_id=current_worker.id,
            source=source,
            csv_content=payload.csv_content,
            default_currency=payload.default_currency,
        )
    except CsvImportError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/import/upload-preview", response_model=CsvImportPreviewResponse)
async def upload_csv_earnings_preview(
    source_id: uuid.UUID = Form(...),
    default_currency: str = Form(default="INR"),
    file: UploadFile = File(...),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CsvImportPreviewResponse:
    """Validate an uploaded .csv file (type + size) and return a deduplicated preview."""
    source = _get_owned_source(db, source_id, current_worker)

    filename = (file.filename or "").lower()
    if not filename.endswith(".csv"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only .csv files are accepted",
        )

    raw_bytes = await file.read(MAX_CSV_UPLOAD_BYTES + 1)
    if len(raw_bytes) > MAX_CSV_UPLOAD_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="CSV file exceeds maximum 1 MB size limit",
        )

    try:
        csv_text = raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="CSV file must be UTF-8 encoded text",
        ) from exc

    try:
        return preview_csv_import(
            db,
            worker_id=current_worker.id,
            source=source,
            csv_content=csv_text,
            default_currency=default_currency,
        )
    except CsvImportError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.post("/import/commit", response_model=CsvImportCommitResponse, status_code=status.HTTP_201_CREATED)
def commit_csv_earnings_import(
    payload: CsvImportCommitRequest,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> CsvImportCommitResponse:
    """Confirm and persist validated non-duplicate CSV earning records."""
    source = _get_owned_source(db, payload.source_id, current_worker)
    try:
        return commit_csv_import(
            db,
            worker_id=current_worker.id,
            source=source,
            csv_content=payload.csv_content,
            default_currency=payload.default_currency,
            confirmed=payload.confirmed,
        )
    except CsvImportError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc


@router.get("/{earning_id}", response_model=EarningOut)
def get_earning(
    earning_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> EarningOut:
    """Fetch a single earning record owned by the authenticated worker."""
    earning = db.get(Earning, earning_id)
    if earning is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Earning record not found")
    ensure_worker_access(earning.worker_id, current_worker)
    return EarningOut.model_validate(earning)


@router.delete("/{earning_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_earning(
    earning_id: uuid.UUID,
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> None:
    """Delete an earning record owned by the authenticated worker."""
    earning = db.get(Earning, earning_id)
    if earning is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Earning record not found")
    ensure_worker_access(earning.worker_id, current_worker)

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="earning_deleted",
        resource_type="earning",
        resource_id=str(earning.id),
    )
    db.delete(earning)
    db.commit()
