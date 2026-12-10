"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN = ("<", ">", "&")


def validate_sku(sku):
    normalised = sku.upper()
    if not _SKU_RE.match(normalised):
        raise ValueError("invalid sku")
    return normalised


def validate_name(name):
    stripped = name.strip()
    if len(stripped) < 3 or len(stripped) > 40:
        raise ValueError("invalid name length")
    if any(char in stripped for char in _FORBIDDEN):
        raise ValueError("invalid name characters")
    return stripped
