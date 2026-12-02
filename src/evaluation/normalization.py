"""Shared value normalization for the pipeline and evaluation scripts.

Conservative: removes accents, case and extra whitespace, and folds
Greek/Latin look-alike letters inside Greek words.
It does NOT perform identity resolution (e.g. abbreviations).
"""
import re
import unicodedata

from src.evaluation.text_normalization import fold_confusables


CANONICAL_DOCUMENT_TYPES = {
    "award_decision",
    "tender_notice",
    "contract",
    "administrative_decision",
}

# Labels used before the four-type scheme (dev v1 pilot annotations, old outputs).
LEGACY_DOCUMENT_TYPES = {
    "invitation": "tender_notice",
    "contract_summary": "contract",
    "commitment_decision": "administrative_decision",
    "administrative_order": "administrative_decision",
}


def normalized(value):
    """Confusables/accents/case/whitespace normalization."""
    if value is None:
        return None
    s = unicodedata.normalize("NFKC", str(value))
    s = fold_confusables(s)
    s = "".join(
        c for c in unicodedata.normalize("NFD", s)
        if unicodedata.category(c) != "Mn"
    )
    s = s.casefold()
    return " ".join(s.split())


def normalize_document_type(value):
    """Map labels and free-text descriptions to the four canonical types.

    Safety net only: extractors are instructed to answer with a canonical type.
    Order matters (amendments before awards, awards before contracts).
    Unknown descriptions are intentionally NOT forced into a category.
    """
    s = normalized(value)
    if not s:
        return s

    s_code = s.replace(" ", "_")
    if s_code in CANONICAL_DOCUMENT_TYPES:
        return s_code
    if s_code in LEGACY_DOCUMENT_TYPES:
        return LEGACY_DOCUMENT_TYPES[s_code]

    if "αναληψη" in s and "υποχρεωσ" in s:
        return "administrative_decision"
    if "τροποποιησ" in s or "amend" in s:
        return "administrative_decision"
    if any(k in s for k in ("προσκλησ", "διακηρυξ", "προκηρυξ", "tender", "invitation")):
        return "tender_notice"
    if any(k in s for k in ("κατακυρωσ", "αναθεσ", "αναθετ", "εντολη αγορασ", "award")):
        return "award_decision"
    if any(k in s for k in ("συμβασ", "συμφωνητικ", "contract")):
        return "contract"
    if any(k in s for k in ("διαταγη", "συγκροτησ", "συστασ", "διαπιστων")):
        return "administrative_decision"
    return s


def normalized_value(field, value):
    """Field-aware normalization used for comparisons."""
    if field == "contractor_tax_id" and value is not None:
        return re.sub(r"\s|[-.]", "", str(value))
    if field == "document_type":
        return normalize_document_type(value)
    return normalized(value)