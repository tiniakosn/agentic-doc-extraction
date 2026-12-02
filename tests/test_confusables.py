from src.evaluation.evidence_verifier import morphological_match, verify_evidence
from src.evaluation.normalization import normalized
from src.evaluation.text_normalization import fold_confusables


def test_latin_letters_inside_greek_word_are_folded():
    assert fold_confusables("ΑΝΑΤIΘETAI") == "ΑΝΑΤΙΘΕΤΑΙ"
    assert fold_confusables("ETAIΡEIA") == "ΕΤΑΙΡΕΙΑ"
    assert fold_confusables("OΡΓΑΝΙΣΜΟΣ") == "ΟΡΓΑΝΙΣΜΟΣ"


def test_fully_latin_words_are_untouched():
    assert fold_confusables("DELIA TRAVEL") == "DELIA TRAVEL"
    assert fold_confusables("EL800920297") == "EL800920297"
    assert fold_confusables("Kοιν.: TECHNICOMER AE") == "Κοιν.: TECHNICOMER AE"


def test_mixed_company_suffix_and_increment_sign():
    assert fold_confusables("COSMOS BUSINESS SYSTEMS AEΒΕ") == "COSMOS BUSINESS SYSTEMS ΑΕΒΕ"
    assert fold_confusables("Α∆Α: Ψ4Ε1465274-3∆2") == "ΑΔΑ: Ψ4Ε1465274-3Δ2"


def test_grounding_succeeds_despite_homoglyphs():
    result = verify_evidence("ΑΝΑΤΙΘΕΤΑΙ", "ΤΗΣ ΑΝΑΤIΘETAI Η ΜΕΤΑΦΟΡΑ")
    assert result.status == "supported"
    assert morphological_match("ΑΝΑΤΙΘΕΤΑΙ", "ΤΗΣ ΑΝΑΤIΘETAI Η")
    assert normalized("OΡΓΑΝΙΣΜΟΣ") == normalized("ΟΡΓΑΝΙΣΜΟΣ")