"""Cross-modal agreement between a text-based and an image-based extraction."""
import re

from src.evaluation.evidence_verifier import _fold_tokens, morphological_match
from src.evaluation.field_validation import validate_greek_afm

# document_type is excluded: category wording legitimately differs.
COMPARED_FIELDS = ("issuing_authority", "recipient", "contractor", "contractor_tax_id")


def values_agree(a: str | None, b: str | None) -> bool:
    """Agreement ignoring accents, case, punctuation and inflection."""
    if not a or not b:
        return False

    if "".join(_fold_tokens(a)) == "".join(_fold_tokens(b)):
        return True

    return morphological_match(a, b) or morphological_match(b, a)


def compare_field(field: str, primary: dict, secondary: dict) -> dict:
    p_status, s_status = primary.get("status"), secondary.get("status")
    p_value, s_value = primary.get("value"), secondary.get("value")

    result = {
        "primary_value": p_value,
        "secondary_value": s_value,
        "agree": True,
        "ignored": False,
        "reason": "",
    }

    # A secondary AFM that fails the checksum is known to be wrong.
    if (
        field == "contractor_tax_id"
        and s_status == "present"
        and not validate_greek_afm(re.sub(r"\D", "", s_value or ""))
    ):
        result.update(ignored=True, reason="Secondary AFM invalid; ignored")
        return result

    if p_status != "present" and s_status != "present":
        result["reason"] = "Both modalities report no value"
        return result

    if p_status == "present" and s_status == "present":
        if values_agree(p_value, s_value):
            result["reason"] = "Values agree across modalities"
        else:
            result.update(agree=False, reason="Cross-modal value disagreement")
        return result

    result.update(agree=False, reason="Cross-modal presence disagreement")
    return result


def compare_extractions(primary: dict, secondary: dict) -> dict:
    return {
        field: compare_field(field, primary.get(field, {}), secondary.get(field, {}))
        for field in COMPARED_FIELDS
    }