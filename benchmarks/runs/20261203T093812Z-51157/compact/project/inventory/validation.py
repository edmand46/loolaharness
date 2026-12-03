"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    """Return the uppercase SKU if valid, otherwise raise ValueError."""
    if not isinstance(sku, str):
        raise ValueError("SKU must be a string")
    normalised = sku.upper()
    if _SKU_RE.fullmatch(normalised) is None:
        raise ValueError(f"invalid SKU: {sku!r}")
    return normalised


def validate_name(name):
    """Return the stripped name if valid, otherwise raise ValueError."""
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    stripped = name.strip()
    if not 3 <= len(stripped) <= 40:
        raise ValueError("name must be between 3 and 40 characters")
    if any(char in stripped for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError("name contains a forbidden character")
    return stripped
