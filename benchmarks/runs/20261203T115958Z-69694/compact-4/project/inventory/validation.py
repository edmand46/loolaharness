"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    normalised = sku.upper()
    if not _SKU_RE.fullmatch(normalised):
        raise ValueError(f"invalid sku: {sku!r}")
    return normalised


def validate_name(name):
    stripped = name.strip()
    if not 3 <= len(stripped) <= 40:
        raise ValueError(f"invalid name: {name!r}")
    if any(char in stripped for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError(f"invalid name: {name!r}")
    return stripped
