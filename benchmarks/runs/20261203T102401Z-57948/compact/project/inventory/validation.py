"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"[A-Z]{3}-[0-9]{4}")
_SPECIAL_CHARS = ("<", ">", "&")


def validate_sku(sku):
    """Normalise a SKU to uppercase and validate its format."""
    if not isinstance(sku, str):
        raise ValueError("sku must be a string")
    normalised = sku.upper()
    if not _SKU_RE.fullmatch(normalised):
        raise ValueError("invalid sku: {!r}".format(sku))
    return normalised


def validate_name(name):
    """Strip and validate a display name."""
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    cleaned = name.strip()
    if not 3 <= len(cleaned) <= 40:
        raise ValueError("name must be 3-40 characters")
    if any(char in cleaned for char in _SPECIAL_CHARS):
        raise ValueError("name contains invalid characters")
    return cleaned
