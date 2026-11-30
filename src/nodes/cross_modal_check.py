from time import perf_counter

from src.evaluation.cross_modal import compare_extractions
from src.extraction.vlm_extractor import extract_from_image
from src.schemas.workflow_state import WorkflowState


OCR_METHODS = {"tesseract", "paddleocr"}
ACCEPTING = {"accept", "accept_with_evidence", "repair_evidence"}


def _reusable_vlm_extraction(state: WorkflowState) -> dict | None:
    """Reuse a VLM answer already produced in this run (no extra API call)."""
    if state.get("cross_modal_extraction"):
        return state["cross_modal_extraction"]

    for entry in state.get("correction_history", []):
        if entry.get("previous_method") == "vlm" and entry.get("previous_extraction"):
            return entry["previous_extraction"]

    return None


def cross_modal_check_node(state: WorkflowState) -> dict:
    page = state["processed_page"]

    if not state.get("cross_modal_enabled", True) or page.get("method") not in OCR_METHODS:
        return {}

    start = perf_counter()

    secondary = _reusable_vlm_extraction(state)
    reused = secondary is not None

    if secondary is None:
        secondary = extract_from_image(
            pdf_path=state["pdf_path"],
            page_number=state.get("page_number", 1),
        ).model_dump(mode="json")

    comparison = compare_extractions(state["extraction"], secondary)

    final = {name: dict(d) for name, d in state["final_decisions"].items()}

    for field, result in comparison.items():
        decision = final.get(field)

        if decision and not result["agree"] and decision["final_action"] in ACCEPTING:
            decision["action_before_cross_modal"] = decision["final_action"]
            decision["final_action"] = "review"
            decision["reason"] = result["reason"]
            decision["decision_source"] = "cross_modal"

    metrics = dict(state.get("metrics", {}))
    metrics["cross_modal_duration_sec"] = round(perf_counter() - start, 3)

    return {
        "final_decisions": final,
        "cross_modal": {
            "secondary_method": "vlm",
            "reused": reused,
            "fields": comparison,
        },
        "cross_modal_extraction": secondary,
        "metrics": metrics,
    }