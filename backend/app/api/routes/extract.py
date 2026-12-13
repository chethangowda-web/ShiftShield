"""Document extraction API endpoint for receipts and earnings screenshots."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_worker
from app.core.database import get_db
from app.models.tables import Worker
from app.schemas.extraction import DocumentExtractionResponse
from app.services.audit import record_audit_event
from app.services.document_extractor import (
    ExtractionConfigError,
    extract_document_transactions,
)

router = APIRouter(prefix="/extract", tags=["document-extraction"])

MAX_IMAGE_BYTES = 4 * 1024 * 1024
ALLOWED_IMAGE_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}


@router.post("/document", response_model=DocumentExtractionResponse)
async def extract_from_document(
    document_type: str = Form(default="receipt"),
    document_text: str | None = Form(default=None),
    file: UploadFile | None = File(default=None),
    current_worker: Worker = Depends(get_current_worker),
    db: Session = Depends(get_db),
) -> DocumentExtractionResponse:
    """Extract proposed transactions with confidence scores from receipt/screenshot text or image."""
    image_bytes: bytes | None = None
    image_mime: str | None = None

    if file is not None:
        content_type = (file.content_type or "").lower()
        filename = (file.filename or "").lower()
        if content_type not in ALLOWED_IMAGE_TYPES and not filename.endswith(
            (".png", ".jpg", ".jpeg", ".webp")
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Only PNG, JPG, JPEG, or WEBP images are accepted",
            )
        image_bytes = await file.read(MAX_IMAGE_BYTES + 1)
        if len(image_bytes) > MAX_IMAGE_BYTES:
            raise HTTPException(
                status_code=status.HTTP_413_CONTENT_TOO_LARGE,
                detail="Uploaded image exceeds 4 MB size limit",
            )
        image_mime = content_type or "image/jpeg"

    try:
        result = extract_document_transactions(
            db,
            worker_id=current_worker.id,
            document_type=document_type,
            document_text=document_text,
            image_bytes=image_bytes,
            image_mime_type=image_mime,
        )
    except ExtractionConfigError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=str(exc),
        ) from exc

    record_audit_event(
        db,
        worker_id=current_worker.id,
        actor_type="worker",
        event_type="document_extracted_for_review",
        resource_type="extraction",
        event_metadata={
            "document_type": document_type,
            "provider": result.extraction_provider,
            "item_count": len(result.items),
        },
    )
    db.commit()
    return result
