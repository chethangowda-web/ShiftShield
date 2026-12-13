"""Schemas for receipt and earnings screenshot extraction with confidence scores."""

from decimal import Decimal
import uuid

from pydantic import BaseModel, Field

from app.schemas.copilot import ProposedEarningEntry, ProposedExpenseEntry


class ExtractedTransactionPreview(BaseModel):
    item_kind: str  # earning, expense
    confidence_score: float = Field(ge=0.0, le=1.0)
    confidence_reasons: list[str] = Field(default_factory=list)
    potential_duplicate: bool = False
    duplicate_reason: str | None = None
    earning: ProposedEarningEntry | None = None
    expense: ProposedExpenseEntry | None = None


class DocumentExtractionResponse(BaseModel):
    document_type: str  # receipt, earnings_screenshot
    extraction_provider: str  # gemini, openai, deterministic_text_parser
    requires_review: bool = True
    raw_extracted_text: str
    items: list[ExtractedTransactionPreview] = Field(default_factory=list)
    proposed_earnings: list[ProposedEarningEntry] = Field(default_factory=list)
    proposed_expenses: list[ProposedExpenseEntry] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    worker_id: uuid.UUID
    estimated_total_amount: Decimal = Decimal("0.00")
