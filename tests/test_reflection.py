from src.evaluation.correction_controller import decide_correction
from src.evaluation.correction_feedback import build_correction_feedback
from src.nodes.correction_controller import (
    correction_controller_node,
    route_after_correction,
)

UNSUPPORTED = {
    "contractor": {
        "final_action": "reprocess",
        "reason": "Extracted value not supported by source text",
        "decision_source": "verification",
    }
}


def test_digital_unsupported_value_triggers_reflection():
    d = decide_correction(UNSUPPORTED, current_method="digital", retry_count=0, routing={})
    assert d.action == "reflect"
    assert d.next_method == "digital"


def test_reflection_can_be_disabled_for_ablation():
    d = decide_correction(
        UNSUPPORTED, current_method="digital", retry_count=0,
        routing={}, allow_reflection=False,
    )
    assert d.action == "finish"


def test_reflection_respects_retry_budget():
    d = decide_correction(UNSUPPORTED, current_method="digital", retry_count=2, routing={})
    assert d.action == "finish"


def test_feedback_mentions_rejected_value_reason_and_hint():
    feedback = build_correction_feedback(
        {"contractor_tax_id": {"value": "6983905183"}},
        {"contractor_tax_id": {"final_action": "reprocess", "reason": "Invalid Greek AFM"}},
    )
    assert "6983905183" in feedback
    assert "Invalid Greek AFM" in feedback
    assert "9 ψηφία" in feedback


def test_no_feedback_without_rejected_fields():
    decisions = {"contractor": {"final_action": "review", "reason": "x"}}
    assert build_correction_feedback({}, decisions) is None


def test_reflect_keeps_page_and_routes_to_extraction():
    state = {
        "processed_page": {"method": "digital", "text": "κείμενο"},
        "final_decisions": UNSUPPORTED,
        "extraction": {"contractor": {"value": "ΒΗΤΑ", "status": "present", "evidence": "ΒΗΤΑ"}},
        "retry_count": 0,
        "correction_history": [],
    }

    result = correction_controller_node(state)

    assert result["correction_action"] == "reflect"
    assert "processing_method" not in result
    assert "ΒΗΤΑ" in result["correction_feedback"]
    assert route_after_correction({**state, **result}) == "reflect"


from src.nodes.verify_extraction import verify_extraction_node


def test_document_type_is_not_value_grounded():
    state = {
        "extraction": {
            "document_type": {
                "status": "present",
                "value": "Απόφαση απευθείας ανάθεσης",
                "evidence": "ΘΕΜΑ: Απευθείας ανάθεση της προμήθειας",
            }
        },
        "processed_page": {
            "page_number": 1,
            "method": "digital",
            "text": "ΑΠΟΦΑΣΗ\nΘΕΜΑ: Απευθείας ανάθεση της προμήθειας ειδών.",
            "regions": [],
        },
        "document": {"document_id": "test", "pages": []},
        "metrics": {},
    }

    result = verify_extraction_node(state)

    decision = result["field_decisions"]["document_type"]
    assert decision["action"] == "accept"
    assert result["verification"]["document_type"]["value_grounding"]["status"] == "not_applicable"

def test_reflection_happens_once_per_method():
    history = [{"action": "reflect", "previous_method": "digital", "next_method": "digital"}]
    d = decide_correction(UNSUPPORTED, current_method="digital", retry_count=1, routing={}, history=history)
    assert d.action == "finish"


def test_ocr_failure_after_reflection_escalates_to_vlm():
    history = [{"action": "reflect", "previous_method": "tesseract", "next_method": "tesseract"}]
    d = decide_correction(UNSUPPORTED, current_method="tesseract", retry_count=1, routing={}, history=history)
    assert d.action == "escalate"
    assert d.next_method == "vlm"


def test_vlm_escalation_can_be_disabled_for_ablation():
    history = [{"action": "reflect", "previous_method": "tesseract", "next_method": "tesseract"}]
    d = decide_correction(
        UNSUPPORTED, current_method="tesseract", retry_count=1, routing={},
        history=history, allow_vlm_escalation=False,
    )
    assert d.action == "finish"


def test_digital_text_does_not_escalate_to_vlm():
    history = [{"action": "reflect", "previous_method": "digital", "next_method": "digital"}]
    d = decide_correction(UNSUPPORTED, current_method="digital", retry_count=1, routing={}, history=history)
    assert d.action == "finish"


def test_no_loop_back_to_already_tried_method():
    deterministic = {
        "contractor_tax_id": {
            "final_action": "reprocess",
            "reason": "Invalid Greek AFM",
            "decision_source": "deterministic_validation",
        }
    }
    history = [{"action": "escalate", "previous_method": "tesseract", "next_method": "vlm"}]
    d = decide_correction(deterministic, current_method="vlm", retry_count=1, routing={}, history=history)
    assert d.action == "finish"


def test_escalate_node_switches_to_vlm():
    state = {
        "processed_page": {"method": "tesseract", "text": "κείμενο OCR"},
        "final_decisions": UNSUPPORTED,
        "extraction": {"contractor": {"value": "ΒΗΤΑ", "status": "present", "evidence": "ΒΗΤΑ"}},
        "retry_count": 1,
        "correction_history": [
            {"action": "reflect", "previous_method": "tesseract", "next_method": "tesseract"}
        ],
    }
    result = correction_controller_node(state)
    assert result["correction_action"] == "escalate"
    assert result["extraction_method"] == "vlm"
    assert result["processing_method"] == "vlm"
    assert route_after_correction({**state, **result}) == "escalate"