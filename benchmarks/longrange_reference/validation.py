"""SKU and name validation (SPEC §4)."""

import re

_SKU = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN = ("<", ">", "&")


def validate_sku(sku):
    sku = str(sku).upper()
    if not _SKU.match(sku):
        raise ValueError(f"invalid sku: {sku!r}")
    return sku


def validate_name(name):
    name = str(name).strip()
    if not 3 <= len(name) <= 40:
        raise ValueError("name must be 3..40 characters")
    if any(ch in name for ch in _FORBIDDEN):
        raise ValueError("name contains a forbidden character")
    return name
