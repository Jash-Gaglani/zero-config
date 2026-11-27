from __future__ import annotations
import re

AID_RE = re.compile(r"^a\d{7}$")
MAX_AIDS = 200


def parse_aids(raw: str) -> list[str]:
    """Split on [,;\\s]+, lowercase, de-duplicate (order-preserving). Drops invalid-format tokens."""
    if not raw or not raw.strip():
        return []
    tokens = re.split(r"[,;\s]+", raw.strip())
    seen: set = set()
    result: list = []
    for token in tokens:
        t = token.strip().lower()
        if not t:
            continue
        if not AID_RE.match(t):
            continue
        if t not in seen:
            seen.add(t)
            result.append(t)
    if len(result) > MAX_AIDS:
        raise ValueError(f"Too many AIDs: {len(result)} (max {MAX_AIDS})")
    return result
