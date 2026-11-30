from src.document_pipeline import select_pages_from_texts, summarize_document
from src.evaluation.document_aggregator import FIELDS, aggregate_document
from src.schemas.page_extraction import PageExtraction


def page_state(contractor=None, action="accept"):
    absent = {"status": "not_present", "value": None, "evidence": None}
    extraction = {field: absent for field in FIELDS}
    extraction["document_type"] = {"status": "present", "value": "Απόφαση", "evidence": "ΑΠΟΦΑΣΗ"}
    if contractor:
        extraction["contractor"] = {"status": "present", "value": contractor, "evidence": contractor}
    return {
        "extraction": extraction,
        "final_decisions": {field: {"final_action": action} for field in FIELDS},
        "status": "completed",
    }


def test_short_document_uses_all_pages():
    assert select_pages_from_texts(["a", "b", "c"], max_pages=6) == [1, 2, 3]


def test_long_document_selects_first_last_and_cue_pages():
    texts = ["κεφαλίδα"] + ["κείμενο"] * 8 + ["υπογραφές"]
    texts[6] = "ΑΠΟΦΑΣΙΖΟΥΜΕ: αναθέτουμε στον ανάδοχο"
    pages = select_pages_from_texts(texts, max_pages=4)
    assert 1 in pages and 10 in pages and 7 in pages
    assert len(pages) == 4


def test_contractor_found_on_second_page_is_accepted():
    states = {1: page_state(), 2: page_state("ΑΛΦΑ")}
    document, decisions = summarize_document("doc", 2, states)
    assert document.fields["contractor"].value == "ΑΛΦΑ"
    assert decisions["contractor"]["final_action"] == "accept"


def test_conflicting_pages_require_review():
    states = {1: page_state("ΑΛΦΑ"), 2: page_state("ΒΗΤΑ")}
    _, decisions = summarize_document("doc", 2, states)
    assert decisions["contractor"]["final_action"] == "review"


def test_absence_needs_acceptance_on_every_processed_page():
    states = {1: page_state(), 2: page_state(action="review")}
    _, decisions = summarize_document("doc", 2, states)
    assert decisions["recipient"]["final_action"] == "review"


def test_partial_aggregation_for_selected_pages():
    extraction = PageExtraction.model_validate(page_state("ΑΛΦΑ")["extraction"])
    document = aggregate_document("doc", 10, {1: extraction, 10: extraction}, require_all_pages=False)
    assert document.fields["contractor"].status == "present"