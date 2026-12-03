"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"[A-Z]{3}-\d{4}")


def validate_sku(sku):
    if not isinstance(sku, str):
        raise ValueError(f"invalid sku: {sku!r}")
    normalised = sku.upper()
    if not _SKU_RE.fullmatch(normalised):
        raise ValueError(f"invalid sku: {sku!r}")
    return normalised


def validate_name(name):
    if not isinstance(name, str):
        raise ValueError(f"invalid name: {name!r}")
    stripped = name.strip()
    if not 3 <= len(stripped) <= 40:
        raise ValueError(f"invalid name: {name!r}")
    if any(char in stripped for char in "<>&"):
        raise ValueError(f"invalid name: {name!r}")
    return stripped
