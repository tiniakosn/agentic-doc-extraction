import re

from src.evaluation.normalization import normalized


def validate_greek_afm(value: str | None) -> bool:
    """Validate Greek AFM format and Modulo 11 checksum."""
    if value is None:
        return False

    afm = str(value).strip()

    if not re.fullmatch(r"[0-9]{9}", afm):
        return False

    total = sum(
        int(afm[i]) * (2 ** (8 - i))
        for i in range(8)
    )
    check_digit = total % 11 % 10

    return check_digit == int(afm[-1])


# "ΑΦΜ", "Α.Φ.Μ.", "VAT", "VAT No", "Tax ID" (after casefold/accents removal).
_AFM_LABEL = r"(?:α\s*\.?\s*φ\s*\.?\s*μ\s*\.?|vat(?:\s*(?:no|number))?\.?|tax\s*id)"
_LABEL_NEAR = re.compile(_AFM_LABEL)
_LABEL_ADJACENT = re.compile(_AFM_LABEL + r"\s*[:#]?\s*(?:el)?\s*$")


def afm_context(value: str | None, source_text: str | None, window: int = 30) -> str:
    """Where does this tax-ID value occur in the source, and how is it labelled?

    Returns one of:
      "labeled"   - an AFM/VAT label is adjacent or within `window` chars before it
      "unlabeled" - the number occurs as a standalone number without a label
      "embedded"  - the digits occur only inside a longer code (e.g. ΑΔΑΜ 25PROC017080230)
      "not_found" - the digits do not occur in the source

    The checksum is a signal, not a verdict: this function adds the context
    a human would look at (labels), without rejecting real but mistyped AFMs.
    """
    digits = re.sub(r"\D", "", str(value or ""))
    if len(digits) < 8 or not source_text:
        return "not_found"

    text = normalized(source_text)
    statuses = []

    for match in re.finditer(r"(?<!\d)" + digits + r"(?!\d)", text):
        before = text[max(0, match.start() - window):match.start()]
        if _LABEL_ADJACENT.search(before):
            return "labeled"
        previous = text[match.start() - 1] if match.start() else ""
        if previous.isalpha():
            statuses.append("embedded")
            continue
        statuses.append("labeled" if _LABEL_NEAR.search(before) else "unlabeled")

    for status in ("labeled", "unlabeled", "embedded"):
        if status in statuses:
            return status
    return "not_found"


def afm_decision(value: str | None, source_text: str | None) -> str:
    """Combine checksum and context into accept / review / reject."""
    context = afm_context(value, source_text)
    if context == "embedded":
        return "reject"
    if context == "labeled" and validate_greek_afm(value):
        return "accept"
    if context == "not_found" and not validate_greek_afm(value):
        return "reject"
    return "review"