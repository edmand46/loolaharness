"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = frozenset("<>&")


def validate_sku(sku):
    """Return the normalised (uppercase) SKU or raise ``ValueError``."""
    if not isinstance(sku, str):
        raise ValueError("sku must be a string")
    normalised = sku.upper()
    if _SKU_RE.fullmatch(normalised) is None:
        raise ValueError(f"invalid sku: {sku!r}")
    return normalised


def validate_name(name):
    """Validate and return a stripped item name."""
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    stripped = name.strip()
    if not 3 <= len(stripped) <= 40:
        raise ValueError(f"invalid name length: {name!r}")
    if any(char in _FORBIDDEN_NAME_CHARS for char in stripped):
        raise ValueError(f"invalid character in name: {name!r}")
    return stripped
