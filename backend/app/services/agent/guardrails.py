"""Simple guardrails for agent responses."""
from __future__ import annotations

import re
from typing import Tuple

DOSE_PATTERNS = [
    r"\b\d+\s*(ml|l|litre|liter|g|kg|gm|gram|mg|oz|pump|spray)\b",
    r"\b(dose|dosage|mix\s+\d+|apply\s+\d+)\b",
]
CONFIRMED_PATTERNS = [
    r"\b(confirmed\s+(late|early)?\s*blight|definitely\s+blight|is\s+blight|has\s+blight)\b",
]


def check_guardrails(text: str) -> Tuple[bool, str]:
    """Return (ok, reason_if_blocked)."""
    lower = text.lower()
    for pat in CONFIRMED_PATTERNS:
        if re.search(pat, lower):
            return False, "Response may contain a confirmed diagnosis."
    for pat in DOSE_PATTERNS:
        if re.search(pat, lower):
            return False, "Response may contain a pesticide dose."
    return True, ""
