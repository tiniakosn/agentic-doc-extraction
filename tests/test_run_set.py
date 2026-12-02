import pytest

from scripts.run_set import (
    assert_frozen,
    baseline_predictions,
    is_rate_limit,
    s3_predictions,
)


def test_s3_predictions_conversion():
    result = {
        "document_extraction": {"fields": {
            "contractor": {"status": "present", "value": "ΠΙΤΣΑ ΦΩΤΕΙΝΗ"},
            "recipient": {"status": "not_present", "value": None},
        }},
        "document_decisions": {
            "contractor": {"final_action": "accept_with_evidence"},
            "recipient": {"final_action": "accept"},
        },
    }
    predictions = s3_predictions(result)
    assert predictions["contractor"] == {
        "status": "present", "value": "ΠΙΤΣΑ ΦΩΤΕΙΝΗ", "action": "accept_with_evidence"}
    assert predictions["recipient"]["status"] == "not_present"
    assert predictions["contractor_tax_id"] == {"status": None, "value": None, "action": None}


def test_baselines_accept_everything_they_decide():
    predictions = baseline_predictions({
        "contractor": {"status": "present", "value": "Α"},
        "recipient": {"status": "not_present", "value": None},
        "contractor_tax_id": {"status": "uncertain", "value": None},
    })
    assert predictions["contractor"]["action"] == "accept"
    assert predictions["recipient"]["action"] == "accept"
    assert predictions["contractor_tax_id"]["action"] == "review"
    assert predictions["document_type"]["action"] == "review"


def test_rate_limit_detection():
    assert is_rate_limit(Exception("Error code: 429 - rate_limit_exceeded"))
    assert not is_rate_limit(ValueError("Cannot extract from empty text"))


def test_test_split_requires_frozen_clean_code():
    with pytest.raises(SystemExit):
        assert_frozen({"dirty": True, "tags": ["eval-freeze-v1"]})
    with pytest.raises(SystemExit):
        assert_frozen({"dirty": False, "tags": []})
    assert_frozen({"dirty": False, "tags": ["eval-freeze-v1"]})
