from typing import Any, TypedDict


class WorkflowState(TypedDict, total=False):
    # Input
    pdf_path: str
    page_number: int
    processing_method: str

    # Intermediate results
    document: dict[str, Any]
    processed_page: dict[str, Any]
    extraction: dict[str, Any]

    # Verification
    verification: dict[str, Any]

    # Observability
    metrics: dict[str, float]
    errors: list[str]
    status: str

    routing: dict[str, Any]

    field_decisions: dict[str, Any]

    semantic_verification: dict[str, Any]

    final_decisions: dict[str, Any]

    evidence_repairs: dict[str, Any]

    retry_count: int
    correction_history: list[dict[str, Any]]
    correction_action: str

    extraction_method: str

    correction_feedback: str | None
    reflection_enabled: bool
    vlm_escalation_enabled: bool

    cross_modal_enabled: bool
    cross_modal: dict[str, Any]
    cross_modal_extraction: dict[str, Any]