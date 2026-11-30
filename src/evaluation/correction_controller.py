from dataclasses import dataclass
from typing import Any, Literal


CorrectionAction = Literal["finish", "retry", "reflect", "escalate"]


@dataclass(frozen=True)
class CorrectionDecision:
    action: CorrectionAction
    next_method: str | None
    reason: str


MAX_RETRIES = 2

TEXT_METHODS = {"digital", "tesseract", "paddleocr"}
OCR_METHODS = {"tesseract", "paddleocr"}


def _finish(reason: str) -> CorrectionDecision:
    return CorrectionDecision(action="finish", next_method=None, reason=reason)


def decide_correction(
    final_decisions: dict[str, Any],
    *,
    current_method: str,
    retry_count: int,
    routing: dict[str, Any] | None = None,
    allow_reflection: bool = True,
    allow_vlm_escalation: bool = True,
    history: list[dict[str, Any]] | None = None,
) -> CorrectionDecision:
    """Bounded cost-aware correction policy.

    Order: change a failed modality -> reflect on the same text ->
    escalate OCR to VLM. Each method is tried at most once.
    """

    if retry_count >= MAX_RETRIES:
        return _finish("Retry budget exhausted")

    unresolved = [
        name
        for name, decision in final_decisions.items()
        if decision["final_action"] == "reprocess"
    ]

    if not unresolved:
        return _finish("No reprocessing required")

    routing = routing or {}
    quality = routing.get("quality", {})
    history = history or []

    tried = {current_method}
    for entry in history:
        tried.update({entry.get("previous_method"), entry.get("next_method")})

    reflected_here = any(
        entry.get("action") == "reflect"
        and entry.get("previous_method") == current_method
        for entry in history
    )

    # 1. Invalid VLM extraction -> OCR + text LLM.
    if (
        current_method == "vlm"
        and "tesseract" not in tried
        and any(
            final_decisions[name].get("decision_source")
            == "deterministic_validation"
            for name in unresolved
        )
    ):
        return CorrectionDecision(
            action="retry",
            next_method="tesseract",
            reason="Deterministic validation failed for VLM extraction",
        )

    # 2. Digital text suspiciously limited relative to visible content -> OCR.
    if (
        current_method == "digital"
        and "tesseract" not in tried
        and quality.get("visual_ink_ratio", 0) >= 0.05
        and quality.get("text_chars", 0) < 500
    ):
        return CorrectionDecision(
            action="retry",
            next_method="tesseract",
            reason="Unresolved fields with insufficient digital text",
        )

    # 3. Usable text, but the model's answer failed verification -> reflect once.
    if allow_reflection and current_method in TEXT_METHODS and not reflected_here:
        return CorrectionDecision(
            action="reflect",
            next_method=current_method,
            reason="Re-extract from the same text with verification feedback",
        )

    # 4. OCR-based extraction still fails -> escalate to the vision-language model.
    if allow_vlm_escalation and current_method in OCR_METHODS and "vlm" not in tried:
        return CorrectionDecision(
            action="escalate",
            next_method="vlm",
            reason="OCR-based extraction still fails verification; escalate to VLM",
        )

    return _finish("No justified alternative processing method")