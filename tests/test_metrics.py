import json

from src.evaluation.metrics import (
    bootstrap_ci,
    field_outcome,
    lenient_aliases,
    load_annotations,
    mcnemar_exact,
    score,
    summarize,
    values_match,
)


def gold(status, value=None, notes=""):
    return {"status": status, "value": value, "evidence": [], "notes": notes}


def pred(status, value=None, action="accept"):
    return {"status": status, "value": value, "action": action}


def test_outcomes():
    assert field_outcome("contractor", gold("present", "ΠΙΤΣΑ ΦΩΤΕΙΝΗ"), pred("present", "Πίτσα Φωτεινή")) == "tp"
    assert field_outcome("contractor", gold("present", "Α"), pred("present", "Β")) == "wrong"
    assert field_outcome("contractor", gold("not_present"), pred("present", "Χ")) == "fp"
    assert field_outcome("contractor", gold("present", "Α"), pred("not_present")) == "fn"
    assert field_outcome("contractor", gold("present", "Α"), None) == "fn"
    assert field_outcome("contractor", gold("not_present"), pred("not_present")) == "tn"
    assert field_outcome("contractor", gold("not_present"), pred("uncertain")) == "abstain"
    assert field_outcome("contractor", gold("uncertain"), pred("present", "Χ")) == "excluded"
    # present without a value is treated as uncertain
    assert field_outcome("contractor", gold("present", "Α"), pred("present", "")) == "fn"


def test_tax_id_matches_digits_only_and_keeps_typos():
    assert values_match("contractor_tax_id", "EL800920297", "800920297")
    assert values_match("contractor_tax_id", "094 178 127", "094178127")
    # the document says 11286057; "fixing" it is not a match
    assert not values_match("contractor_tax_id", "011286057", "11286057")


def test_document_type_and_homoglyphs():
    assert values_match("document_type", "invitation", "tender_notice")
    assert values_match("issuing_authority", "ΟΡΓΑΝΙΣΜΟΣ ΣΥΓΚΟΙΝΩΝΙΑΚΟΥ", "OΡΓΑΝΙΣΜΟΣ ΣΥΓΚΟΙΝΩΝΙΑΚΟΥ")


def test_lenient_aliases_and_subset():
    notes = "Μονομελές όργανο. Lenient: ΔΙΕΥΘΥΝΣΗ ΑΣΤΥΝΟΜΙΑΣ ΚΥΚΛΑΔΩΝ. Distractors: ΥΠΟΥΡΓΕΙΟ"
    assert lenient_aliases(notes) == ["ΔΙΕΥΘΥΝΣΗ ΑΣΤΥΝΟΜΙΑΣ ΚΥΚΛΑΔΩΝ"]
    assert lenient_aliases("Lenient: Π.Ε. Πέλλας / Περιφέρεια Κεντρικής Μακεδονίας") == [
        "Π.Ε. Πέλλας", "Περιφέρεια Κεντρικής Μακεδονίας"]
    gold_value = "ΔΙΕΥΘΥΝΤΗΣ Δ.Α. ΚΥΚΛΑΔΩΝ"
    assert not values_match("issuing_authority", "Διεύθυνση Αστυνομίας Κυκλάδων", gold_value, notes, "strict")
    assert values_match("issuing_authority", "Διεύθυνση Αστυνομίας Κυκλάδων", gold_value, notes, "lenient")
    assert values_match("issuing_authority", "ΔΗΜΟΣ ΛΗΜΝΟΥ", "Δήμος Λήμνου Λέσβου", mode="lenient")
    assert not values_match("issuing_authority", "ΔΗΜΟΣ", "Δήμος Λήμνου Νομού Λέσβου", mode="lenient")


def test_summary_precision_recall_far():
    g = {"D1": {"contractor": gold("present", "Α"), "recipient": gold("not_present"),
                "contractor_tax_id": gold("present", "094178127")}}
    p = {"D1": {"contractor": pred("present", "Α", "accept"),
                "recipient": pred("present", "Χ", "accept"),
                "contractor_tax_id": pred("not_present", action="review")}}
    s = summarize(score(g, p))
    assert (s["tp"], s["fp"], s["fn"]) == (1, 1, 1)
    assert s["precision"] == 0.5 and s["recall"] == 0.5
    assert s["coverage"] == 2 / 3
    assert s["false_acceptance_rate"] == 0.5


def test_missing_document_counts_as_misses():
    g = {"D1": {"contractor": gold("present", "Α")}}
    records = score(g, {})
    assert records[0]["outcome"] == "fn" and records[0]["missing_document"]


def test_mcnemar_and_bootstrap():
    a = [{"document_id": f"D{i}", "field": "x", "correct": True} for i in range(10)]
    b = [{"document_id": f"D{i}", "field": "x", "correct": i < 2} for i in range(10)]
    result = mcnemar_exact(a, b)
    assert result["a_only_correct"] == 8 and result["b_only_correct"] == 0
    assert result["p_value"] < 0.01
    g = {f"D{i}": {"contractor": gold("present", "Α")} for i in range(5)}
    p = {f"D{i}": {"contractor": pred("present", "Α")} for i in range(5)}
    assert bootstrap_ci(score(g, p), "f1") == (1.0, 1.0)


def test_load_only_verified(tmp_path):
    for doc_id, status in (("A", "verified"), ("B", "pending")):
        (tmp_path / f"{doc_id}.json").write_text(json.dumps({
            "document": {"document_id": doc_id}, "fields": {}, "review": {"status": status}}))
    assert list(load_annotations(tmp_path)) == ["A"]
