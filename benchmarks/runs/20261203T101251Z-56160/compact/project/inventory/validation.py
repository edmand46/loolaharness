"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    """Return the uppercase SKU if valid, otherwise raise ``ValueError``."""
    if not isinstance(sku, str):
        raise ValueError("sku must be a string")
    normalised = sku.upper()
    if not _SKU_RE.fullmatch(normalised):
        raise ValueError(f"invalid sku: {sku!r}")
    return normalised


def validate_name(name):
    """Strip and validate an item name, returning the stripped name."""
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    stripped = name.strip()
    if len(stripped) < 3 or len(stripped) > 40:
        raise ValueError("name must be 3 to 40 characters long")
    if any(char in stripped for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError("name contains a forbidden character")
    return stripped
