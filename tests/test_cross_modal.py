from unittest.mock import patch

from src.evaluation.cross_modal import compare_field, values_agree
from src.nodes.cross_modal_check import cross_modal_check_node
from src.schemas.page_extraction import PageExtraction


def make(contractor="ΜΙΤΠΝΙΑΣ ΝΙΚΟΛΑΟΣ"):
    absent = {"status": "not_present", "value": None, "evidence": None}
    return {
        "document_type": {"status": "present", "value": "Απόφαση", "evidence": "ΑΠΟΦΑΣΗ"},
        "issuing_authority": absent,
        "recipient": absent,
        "contractor": {"status": "present", "value": contractor, "evidence": contractor},
        "contractor_tax_id": absent,
    }


def test_ocr_character_error_is_disagreement():
    assert not values_agree("ΜΙΤΠΝΙΑΣ ΝΙΚΟΛΑΟΣ", "ΜΠΙΝΙΑΣ ΝΙΚΟΛΑΟΣ")


def test_punctuation_and_case_are_agreement():
    assert values_agree("ΘΥΜΙΑΝΟΣ Α.Ε.", "Θυμιανός ΑΕ")


def test_inflection_is_agreement():
    assert values_agree("Βιοτεχνικό Επιμελητήριο Θεσσαλονίκης", "Βιοτεχνικού Επιμελητηρίου Θεσσαλονίκης")


def test_invalid_secondary_afm_is_ignored():
    result = compare_field(
        "contractor_tax_id",
        {"status": "present", "value": "801033798"},
        {"status": "present", "value": "6983905183"},
    )
    assert result["agree"] and result["ignored"]


def ocr_state(**extra):
    return {
        "pdf_path": "dummy.pdf",
        "page_number": 1,
        "processed_page": {"method": "tesseract", "text": "..."},
        "extraction": make(),
        "final_decisions": {
            "contractor": {"final_action": "accept", "reason": "ok", "decision_source": "verification"},
        },
        "correction_history": [],
        "metrics": {},
        **extra,
    }


def test_disagreement_downgrades_accepted_field_to_review():
    vlm = PageExtraction.model_validate(make("ΜΠΙΝΙΑΣ ΝΙΚΟΛΑΟΣ"))
    with patch("src.nodes.cross_modal_check.extract_from_image", return_value=vlm):
        result = cross_modal_check_node(ocr_state())

    decision = result["final_decisions"]["contractor"]
    assert decision["final_action"] == "review"
    assert decision["decision_source"] == "cross_modal"
    assert decision["action_before_cross_modal"] == "accept"


def test_digital_pages_are_skipped():
    state = ocr_state()
    state["processed_page"]["method"] = "digital"
    with patch("src.nodes.cross_modal_check.extract_from_image") as mock_vlm:
        assert cross_modal_check_node(state) == {}
    mock_vlm.assert_not_called()


def test_previous_vlm_answer_is_reused_without_api_call():
    history = [{"previous_method": "vlm", "previous_extraction": make("ΜΠΙΝΙΑΣ ΝΙΚΟΛΑΟΣ")}]
    with patch("src.nodes.cross_modal_check.extract_from_image") as mock_vlm:
        result = cross_modal_check_node(ocr_state(correction_history=history))
    mock_vlm.assert_not_called()
    assert result["cross_modal"]["reused"] is True
    assert result["final_decisions"]["contractor"]["final_action"] == "review"


def test_cross_modal_can_be_disabled_for_ablation():
    with patch("src.nodes.cross_modal_check.extract_from_image") as mock_vlm:
        assert cross_modal_check_node(ocr_state(cross_modal_enabled=False)) == {}
    mock_vlm.assert_not_called()