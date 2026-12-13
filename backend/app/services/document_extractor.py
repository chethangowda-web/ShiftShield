"""Receipt and earnings screenshot extraction service (Phase 8).

Uses Vision LLM when GEMINI_API_KEY or OPENAI_API_KEY is configured, or deterministic
text parsing for pasted/OCR text. Never fabricates figures from unreadable binary images.
"""

import base64
from datetime import datetime, timezone
from decimal import Decimal
import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.tables import Earning, Expense, IncomeSource
from app.schemas.common import ExpenseType
from app.schemas.copilot import ProposedEarningEntry, ProposedExpenseEntry
from app.schemas.extraction import (
    DocumentExtractionResponse,
    ExtractedTransactionPreview,
)
from app.services.financial_engine import quantize_money
from app.services.llm_adapter import call_llm_json


class ExtractionConfigError(RuntimeError):
    """Raised when image OCR is requested without a configured Vision provider."""


def _parse_date_from_text(text: str) -> tuple[datetime, bool]:
    m = re.search(r"\b(\d{4}-\d{2}-\d{2})\b", text)
    if m:
        return datetime.strptime(m.group(1), "%Y-%m-%d").replace(tzinfo=timezone.utc), True
    m2 = re.search(r"\b(\d{2}[/-]\d{2}[/-]\d{4})\b", text)
    if m2:
        raw = m2.group(1).replace("/", "-")
        return datetime.strptime(raw, "%d-%m-%Y").replace(tzinfo=timezone.utc), True
    return datetime.now(timezone.utc), False


def _check_duplicate_earning(
    db: Session, worker_id: uuid.UUID, earned_date, gross: Decimal
) -> tuple[bool, str | None]:
    existing = db.scalars(select(Earning).where(Earning.worker_id == worker_id)).all()
    for e in existing:
        if e.earned_at.date() == earned_date and quantize_money(e.gross_amount) == quantize_money(gross):
            return (
                True,
                f"Matches existing earning of ₹{quantize_money(gross)} on {earned_date.isoformat()}",
            )
    return False, None


def _check_duplicate_expense(
    db: Session, worker_id: uuid.UUID, spent_date, amount: Decimal
) -> tuple[bool, str | None]:
    existing = db.scalars(select(Expense).where(Expense.worker_id == worker_id)).all()
    for x in existing:
        if x.spent_at.date() == spent_date and quantize_money(x.amount) == quantize_money(amount):
            return (
                True,
                f"Matches existing expense ({x.category}) of ₹{quantize_money(amount)} on {spent_date.isoformat()}",
            )
    return False, None


def _extract_from_text_deterministically(
    db: Session,
    *,
    worker_id: uuid.UUID,
    text: str,
    document_type: str,
) -> DocumentExtractionResponse:
    sources = db.scalars(select(IncomeSource).where(IncomeSource.worker_id == worker_id)).all()
    dt, date_explicit = _parse_date_from_text(text)
    lowered = text.lower()

    is_earnings = document_type == "earnings_screenshot" or any(
        k in lowered for k in ("payout", "gross", "incentive", "bonus", "earnings", "tip", "trip earnings")
    )

    items: list[ExtractedTransactionPreview] = []
    proposed_earnings: list[ProposedEarningEntry] = []
    proposed_expenses: list[ProposedExpenseEntry] = []
    warnings: list[str] = []

    if is_earnings:
        gross_m = re.search(
            r"(?:gross|payout|earnings|total\s*earned)\D{0,15}(\d+(?:,\d{3})*(?:\.\d{1,2})?)",
            lowered,
        )
        inc_m = re.search(
            r"(?:incentive|bonus|surge)\D{0,12}(\d+(?:,\d{3})*(?:\.\d{1,2})?)",
            lowered,
        )
        tip_m = re.search(r"(?:tips?)\D{0,12}(\d+(?:,\d{3})*(?:\.\d{1,2})?)", lowered)
        fee_m = re.search(
            r"(?:deduction|platform\s*fee|commission|fee)\D{0,12}(\d+(?:,\d{3})*(?:\.\d{1,2})?)",
            lowered,
        )

        if not gross_m:
            any_amt = re.findall(r"(?:₹|rs\.?|inr)\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", lowered)
            gross_val = quantize_money(Decimal(any_amt[0].replace(",", ""))) if any_amt else Decimal("0.00")
        else:
            gross_val = quantize_money(Decimal(gross_m.group(1).replace(",", "")))

        if gross_val <= Decimal("0.00"):
            warnings.append("Could not detect a valid earning amount from the provided text.")
            return DocumentExtractionResponse(
                document_type=document_type,
                extraction_provider="deterministic_text_parser",
                raw_extracted_text=text,
                warnings=warnings,
                worker_id=worker_id,
            )

        inc_val = quantize_money(Decimal(inc_m.group(1).replace(",", ""))) if inc_m else Decimal("0.00")
        tip_val = quantize_money(Decimal(tip_m.group(1).replace(",", ""))) if tip_m else Decimal("0.00")
        fee_val = quantize_money(Decimal(fee_m.group(1).replace(",", ""))) if fee_m else Decimal("0.00")

        matched_src = next(
            (s for s in sources if s.source_name.lower() in lowered or s.work_category.lower() in lowered),
            None,
        )
        src_name = matched_src.source_name if matched_src else "Extracted Platform Payout"

        confidence = 0.55
        reasons: list[str] = []
        if gross_m:
            confidence += 0.20
            reasons.append("Gross payout keyword matched")
        if matched_src:
            confidence += 0.15
            reasons.append(f"Matched existing source '{matched_src.source_name}'")
        if date_explicit:
            confidence += 0.10
            reasons.append("Explicit date found")
        else:
            reasons.append("Date defaulted to today; verify before saving")
        confidence = round(min(0.98, confidence), 2)

        dup, dup_reason = _check_duplicate_earning(db, worker_id, dt.date(), gross_val)
        entry = ProposedEarningEntry(
            source_id=matched_src.id if matched_src else None,
            source_name=src_name,
            gross_amount=gross_val,
            incentive_amount=inc_val,
            tip_amount=tip_val,
            deduction_amount=fee_val,
            earned_at=dt,
            notes="Extracted from earnings screenshot/text (review required)",
            is_ambiguous=matched_src is None or not date_explicit,
            ambiguity_reason=(
                "Confirm source and date before saving." if (matched_src is None or not date_explicit) else None
            ),
        )
        proposed_earnings.append(entry)
        items.append(
            ExtractedTransactionPreview(
                item_kind="earning",
                confidence_score=confidence,
                confidence_reasons=reasons,
                potential_duplicate=dup,
                duplicate_reason=dup_reason,
                earning=entry,
            )
        )
        total = gross_val + inc_val + tip_val
    else:
        # Remove explicit date strings before scanning numeric amount candidates
        text_no_dates = re.sub(r"\b\d{4}-\d{2}-\d{2}\b|\b\d{2}[/-]\d{2}[/-]\d{4}\b", " ", lowered)
        amt_matches = re.findall(r"(?:₹|rs\.?|inr|total\s*[:=]?)?\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)", text_no_dates)
        candidates = [
            Decimal(a.replace(",", ""))
            for a in amt_matches
            if Decimal(a.replace(",", "")) > Decimal("0.00")
            and (len(a.replace(",", "").split(".")[0]) != 4 or "." in a)
        ]
        # Prioritize explicit currency or total keyword
        explicit = re.findall(
            r"(?:total|amount|paid|₹|rs\.?|inr)\s*[:=]?\s*(\d+(?:,\d{3})*(?:\.\d{1,2})?)",
            text_no_dates,
        )
        if explicit:
            amount_val = quantize_money(Decimal(explicit[-1].replace(",", "")))
        elif candidates:
            amount_val = quantize_money(candidates[-1])
        else:
            amount_val = Decimal("0.00")

        if amount_val <= Decimal("0.00"):
            warnings.append("Could not detect a valid expense amount from the provided receipt text.")
            return DocumentExtractionResponse(
                document_type=document_type,
                extraction_provider="deterministic_text_parser",
                raw_extracted_text=text,
                warnings=warnings,
                worker_id=worker_id,
            )

        if any(k in lowered for k in ("petrol", "fuel", "diesel", "hpcl", "bpcl", "iocl", "shell", "cng")):
            cat, exp_type, cat_conf = "Fuel", ExpenseType.WORK_RELATED, 0.92
        elif any(k in lowered for k in ("garage", "tyre", "brake", "service", "repair", "oil", "spare")):
            cat, exp_type, cat_conf = "Vehicle maintenance", ExpenseType.WORK_RELATED, 0.88
        elif any(k in lowered for k in ("airtel", "jio", "vi ", "recharge", "broadband", "data")):
            cat, exp_type, cat_conf = "Mobile data", ExpenseType.WORK_RELATED, 0.85
        elif any(k in lowered for k in ("grocery", "supermarket", "mart", "rice", "milk", "restaurant", "tiffin")):
            cat, exp_type, cat_conf = "Food / Groceries", ExpenseType.HOUSEHOLD, 0.82
        else:
            cat, exp_type, cat_conf = "Other Expense", ExpenseType.OTHER, 0.58

        confidence = round(min(0.97, cat_conf + (0.05 if date_explicit else -0.08)), 2)
        reasons = [
            f"Suggested category '{cat}' ({exp_type.value})",
            "Explicit date matched" if date_explicit else "Date defaulted to today; verify receipt date",
        ]
        dup, dup_reason = _check_duplicate_expense(db, worker_id, dt.date(), amount_val)
        exp_entry = ProposedExpenseEntry(
            category=cat,
            amount=amount_val,
            expense_type=exp_type,
            spent_at=dt,
            description=f"Extracted from receipt: {text.strip()[:120]}",
            is_ambiguous=confidence < 0.75,
            ambiguity_reason="Verify category (work vs household) and date." if confidence < 0.75 else None,
        )
        proposed_expenses.append(exp_entry)
        items.append(
            ExtractedTransactionPreview(
                item_kind="expense",
                confidence_score=confidence,
                confidence_reasons=reasons,
                potential_duplicate=dup,
                duplicate_reason=dup_reason,
                expense=exp_entry,
            )
        )
        total = amount_val

    return DocumentExtractionResponse(
        document_type=document_type,
        extraction_provider="deterministic_text_parser",
        requires_review=True,
        raw_extracted_text=text,
        items=items,
        proposed_earnings=proposed_earnings,
        proposed_expenses=proposed_expenses,
        warnings=warnings,
        worker_id=worker_id,
        estimated_total_amount=quantize_money(total),
    )


def extract_document_transactions(
    db: Session,
    *,
    worker_id: uuid.UUID,
    document_type: str,
    document_text: str | None = None,
    image_bytes: bytes | None = None,
    image_mime_type: str | None = None,
) -> DocumentExtractionResponse:
    """Extract structured earnings/expenses with confidence scores from text or image."""
    if image_bytes:
        b64 = base64.b64encode(image_bytes).decode("ascii")
        system_prompt = (
            "Extract gig-worker financial transaction fields from this receipt or earnings screenshot as JSON: "
            "{item_kind: 'earning'|'expense', raw_text: string, source_or_merchant: string, "
            "gross_amount: number, incentive_amount: number, tip_amount: number, deduction_amount: number, "
            "expense_category: string, expense_type: 'work_related'|'household'|'other', date_iso: 'YYYY-MM-DD', "
            "confidence_score: number}."
        )
        llm_data, provider = call_llm_json(
            system_prompt=system_prompt,
            user_prompt=f"Document type hint: {document_type}",
            image_base64=b64,
            image_mime_type=image_mime_type or "image/jpeg",
        )
        if llm_data is None:
            if document_text and document_text.strip():
                return _extract_from_text_deterministically(
                    db,
                    worker_id=worker_id,
                    text=document_text.strip(),
                    document_type=document_type,
                )
            raise ExtractionConfigError(
                "Vision OCR for raw image files requires GEMINI_API_KEY or OPENAI_API_KEY. "
                "Configure a key or paste the receipt/payout text to extract transactions."
            )

        raw_txt = str(llm_data.get("raw_text") or llm_data.get("source_or_merchant") or "Vision OCR extract")
        dt, _ = _parse_date_from_text(str(llm_data.get("date_iso") or ""))
        conf = float(llm_data.get("confidence_score") or 0.85)
        conf = max(0.0, min(1.0, conf))

        if llm_data.get("item_kind") == "earning":
            gross = quantize_money(Decimal(str(llm_data.get("gross_amount") or "0")))
            inc = quantize_money(Decimal(str(llm_data.get("incentive_amount") or "0")))
            tip = quantize_money(Decimal(str(llm_data.get("tip_amount") or "0")))
            ded = quantize_money(Decimal(str(llm_data.get("deduction_amount") or "0")))
            src_name = str(llm_data.get("source_or_merchant") or "Extracted Platform")
            dup, dup_reason = _check_duplicate_earning(db, worker_id, dt.date(), gross)
            entry = ProposedEarningEntry(
                source_name=src_name,
                gross_amount=gross,
                incentive_amount=inc,
                tip_amount=tip,
                deduction_amount=ded,
                earned_at=dt,
                notes=f"Vision OCR ({provider})",
                is_ambiguous=conf < 0.8,
            )
            return DocumentExtractionResponse(
                document_type=document_type,
                extraction_provider=provider,
                raw_extracted_text=raw_txt,
                items=[
                    ExtractedTransactionPreview(
                        item_kind="earning",
                        confidence_score=round(conf, 2),
                        confidence_reasons=[f"Extracted via {provider} vision model"],
                        potential_duplicate=dup,
                        duplicate_reason=dup_reason,
                        earning=entry,
                    )
                ],
                proposed_earnings=[entry],
                worker_id=worker_id,
                estimated_total_amount=quantize_money(gross + inc + tip),
            )

        amt = quantize_money(Decimal(str(llm_data.get("gross_amount") or "0")))
        cat = str(llm_data.get("expense_category") or "Other")
        exp_t_str = str(llm_data.get("expense_type") or "other")
        exp_t = (
            ExpenseType(exp_t_str)
            if exp_t_str in {"work_related", "household", "financial_obligation", "other"}
            else ExpenseType.OTHER
        )
        dup, dup_reason = _check_duplicate_expense(db, worker_id, dt.date(), amt)
        exp_entry = ProposedExpenseEntry(
            category=cat,
            amount=amt,
            expense_type=exp_t,
            spent_at=dt,
            description=f"Vision OCR ({provider}): {raw_txt[:100]}",
            is_ambiguous=conf < 0.8,
        )
        return DocumentExtractionResponse(
            document_type=document_type,
            extraction_provider=provider,
            raw_extracted_text=raw_txt,
            items=[
                ExtractedTransactionPreview(
                    item_kind="expense",
                    confidence_score=round(conf, 2),
                    confidence_reasons=[f"Extracted via {provider} vision model"],
                    potential_duplicate=dup,
                    duplicate_reason=dup_reason,
                    expense=exp_entry,
                )
            ],
            proposed_expenses=[exp_entry],
            worker_id=worker_id,
            estimated_total_amount=amt,
        )

    if not document_text or not document_text.strip():
        raise ValueError("Provide either an uploaded image file or receipt/payout text.")

    return _extract_from_text_deterministically(
        db,
        worker_id=worker_id,
        text=document_text.strip(),
        document_type=document_type,
    )
