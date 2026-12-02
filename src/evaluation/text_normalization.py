"""Greek/Latin confusable folding (homoglyph normalization).

Greek public-sector PDFs often contain Latin letters that look identical to
Greek ones inside Greek words (e.g. "ΑΝΑΤIΘETAI", "ETAIΡEIA"), and the
mathematical increment sign U+2206 instead of Greek Delta.

Rule (conservative): a Latin look-alike letter is converted to Greek ONLY
inside a word that already contains at least one Greek letter. Fully Latin
words (company names like "DELIA TRAVEL", "EL" VAT prefixes) are untouched.
"""
import re

_GREEK = re.compile(r"[\u0370-\u03FF\u1F00-\u1FFF]")
_LETTERS = re.compile(r"[^\W\d_]+")

_LATIN_TO_GREEK = str.maketrans({
    "A": "Α", "B": "Β", "E": "Ε", "Z": "Ζ", "H": "Η", "I": "Ι", "K": "Κ",
    "M": "Μ", "N": "Ν", "O": "Ο", "P": "Ρ", "T": "Τ", "X": "Χ", "Y": "Υ",
    "a": "α", "i": "ι", "k": "κ", "o": "ο", "u": "υ", "v": "ν", "x": "χ",
})

# Symbols that NFKC does not fold but are used in place of Greek letters.
_SYMBOLS = str.maketrans({"\u2206": "Δ", "\u2126": "Ω", "\u00b5": "μ"})


def fold_confusables(text):
    """Map Latin look-alikes to Greek inside Greek words; fix symbol look-alikes."""
    if not text:
        return text
    text = text.translate(_SYMBOLS)

    def _fold(match):
        token = match.group(0)
        if _GREEK.search(token):
            return token.translate(_LATIN_TO_GREEK)
        return token

    return _LETTERS.sub(_fold, text)