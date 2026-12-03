"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    if not isinstance(sku, str):
        raise ValueError("invalid sku")
    normalised = sku.upper()
    if not _SKU_RE.match(normalised):
        raise ValueError(f"invalid sku: {sku!r}")
    return normalised


def validate_name(name):
    if not isinstance(name, str):
        raise ValueError("invalid name")
    stripped = name.strip()
    if len(stripped) < 3 or len(stripped) > 40:
        raise ValueError(f"invalid name length: {name!r}")
    if any(ch in stripped for ch in _FORBIDDEN_NAME_CHARS):
        raise ValueError(f"invalid name characters: {name!r}")
    return stripped
