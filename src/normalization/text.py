"""Persian/English text normalization.

Deliberately isolated from scoring code (see docs/decisions.md) so every
consumer — discovery relevance, skill matching, extraction — normalizes
text identically. Handles:

- Arabic vs. Persian character variants (ي/ی, ك/ک, ة/ه, ...)
- Persian/Arabic-indic digits -> ASCII digits
- ZWNJ (zero-width non-joiner, U+200C) and "half-space" -> plain space
- diacritics (tashdid/harakat) removal
- punctuation -> space (so "scikit-learn", "scikit_learn", "scikit/learn"
  and "scikit learn" all normalize identically)
- whitespace collapsing
- case folding for Latin script
"""
from __future__ import annotations

import re
import unicodedata

_ARABIC_TO_PERSIAN = {
    "ي": "ی",  # ARABIC YEH -> PERSIAN YEH (ي -> ی)
    "ك": "ک",  # ARABIC KAF -> PERSIAN KEHEH (ك -> ک)
    "ة": "ه",  # TEH MARBUTA -> HEH (ة -> ه)
    "ؤ": "و",  # WAW WITH HAMZA -> WAW (ؤ -> و)
    "ئ": "ی",  # YEH WITH HAMZA -> YEH (ئ -> ی)
    "أ": "ا",  # ALEF WITH HAMZA ABOVE -> ALEF (أ -> ا)
    "إ": "ا",  # ALEF WITH HAMZA BELOW -> ALEF (إ -> ا)
    "آ": "ا",  # ALEF MADDA -> ALEF (آ -> ا)
}

_PERSIAN_DIGITS = "۰۱۲۳۴۵۶۷۸۹"
_ARABIC_INDIC_DIGITS = "٠١٢٣٤٥٦٧٨٩"
_ASCII_DIGITS = "0123456789"
_DIGIT_MAP = {ord(p): d for p, d in zip(_PERSIAN_DIGITS, _ASCII_DIGITS)}
_DIGIT_MAP.update({ord(a): d for a, d in zip(_ARABIC_INDIC_DIGITS, _ASCII_DIGITS)})

_ZWNJ = "‌"
_ZW_SPACE = "​"
_HALF_SPACE_VARIANTS = [_ZWNJ, _ZW_SPACE, "‍", "⁠"]

# Diacritics (Arabic harakat/tashdid range) stripped entirely.
_DIACRITICS_RE = re.compile(r"[ً-ْٰۖ-ۭ]")

# Anything that is not a Unicode letter/number becomes a space. This is
# intentionally aggressive: technology names should still collide after
# normalization ("Power BI" == "Power-BI" == "power_bi" == "PowerBI"... the
# last one is handled separately by alias lists since it has no separator).
_NON_ALNUM_RE = re.compile(r"[^\w]+", re.UNICODE)
_WHITESPACE_RE = re.compile(r"\s+")


def normalize_text(text: str | None) -> str:
    """Normalize Persian/English mixed text for comparison and matching.

    Returns a lowercase, whitespace-collapsed string with unified Persian
    characters, ASCII digits, and punctuation replaced by spaces. This is
    a *comparison* form, not meant for display.
    """
    if not text:
        return ""

    s = unicodedata.normalize("NFKC", text)

    for variant in _HALF_SPACE_VARIANTS:
        s = s.replace(variant, " ")

    for arabic, persian in _ARABIC_TO_PERSIAN.items():
        s = s.replace(arabic, persian)

    s = s.translate(_DIGIT_MAP)
    s = _DIACRITICS_RE.sub("", s)
    s = s.lower()
    s = _NON_ALNUM_RE.sub(" ", s)
    s = _WHITESPACE_RE.sub(" ", s).strip()
    return s


def normalize_compact(text: str | None) -> str:
    """Normalized form with spaces removed too — for matching aliases that
    are sometimes written solid (e.g. "PowerBI", "پاوربی‌آی").
    """
    return normalize_text(text).replace(" ", "")
