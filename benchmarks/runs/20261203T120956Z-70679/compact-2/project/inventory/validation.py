"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")


def validate_sku(sku):
    normalized = sku.upper()
    if not _SKU_RE.fullmatch(normalized):
        raise ValueError(f"invalid sku: {sku!r}")
    return normalized


def validate_name(name):
    stripped = name.strip()
    if not 3 <= len(stripped) <= 40:
        raise ValueError(f"invalid name length: {name!r}")
    if any(char in stripped for char in "<>&"):
        raise ValueError(f"invalid character in name: {name!r}")
    return stripped
