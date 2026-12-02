from src.evaluation.field_validation import afm_context, afm_decision


def test_labeled_variants():
    assert afm_context("094178127", "Αττική, ΑΦΜ  094178127, ΔΟΥ") == "labeled"
    assert afm_context("11286057", "ΧΟΡΕΝ », ΑΦΜ11286057, Λ.") == "labeled"
    assert afm_context("800920297", "Α.Φ.Μ.:EL800920297") == "labeled"
    assert afm_context("094402885", "ΑΦΜ \n094402885") == "labeled"


def test_unlabeled_and_embedded():
    assert afm_context("800473978", "MEDIPOWER    (800473978)") == "unlabeled"
    assert afm_context("017080230", "ΑΔΑΜ 25PROC017080230") == "embedded"
    assert afm_context("999999999", "ΑΦΜ 094178127") == "not_found"


def test_decisions():
    assert afm_decision("094178127", "ΑΦΜ 094178127") == "accept"
    # Mistyped AFM in the document itself: review, never silent rejection.
    assert afm_decision("11286057", "ΑΦΜ11286057") == "review"
    # A valid-checksum number without any AFM label (e.g. a material code).
    assert afm_decision("800473978", "κωδ. 800473978 τεμ. 2") == "review"
    assert afm_decision("017080230", "25PROC017080230") == "reject"

from src.evaluation.absence_check import check_absence


def test_absence_ignores_unlabeled_codes_but_sees_labeled_afm():
    assert check_absence("contractor_tax_id", "Κωδ. υλικού 752896540 τεμ. 2")["status"] == "supported"
    assert check_absence("contractor_tax_id", "συνεργείο, ΑΦΜ11286057, Λ.")["status"] == "cues_found"

from src.evaluation.verification_decision import decide_field_action


def test_unlabeled_valid_afm_goes_to_review_not_accept():
    decision = decide_field_action({
        "deterministic_validation": {"status": "needs_review", "reason": "no label"},
        "value_grounding": {"status": "supported"},
        "evidence_matching": {"status": "supported"},
    })
    assert decision.action == "review"
    assert decision.decision_source == "deterministic_validation"
