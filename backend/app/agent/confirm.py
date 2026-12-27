"""Strict whole-message confirmation matcher (English + Hinglish)."""

import re

EXPLICIT_YES_PHRASES: frozenset[str] = frozenset(
    {
        "yes",
        "y",
        "confirm",
        "place it",
        "order it",
        "haan",
        "ha",
        "ha kar do",
        "haan kar do",
        "pakka",
    }
)

_WHITESPACE_RE = re.compile(r"\s+")
_TRAILING_PUNCT_CHARS = ".!।, "


def is_explicit_yes(text: str) -> bool:
    """Return True ONLY when the entire message is an unambiguous confirmation phrase.

    WHY: Phrases like 'yes but add naan' or 'yes make it three' modify intent and must
    never trigger place_order directly.
    """
    if not text:
        return False
    cleaned = _WHITESPACE_RE.sub(" ", text.strip().lower()).rstrip(_TRAILING_PUNCT_CHARS)
    return cleaned in EXPLICIT_YES_PHRASES
