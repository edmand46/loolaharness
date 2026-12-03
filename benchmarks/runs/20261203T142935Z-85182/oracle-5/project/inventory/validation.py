"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    """Return the uppercased SKU if valid, else raise ``ValueError``."""
    if not isinstance(sku, str):
        raise ValueError(f"invalid sku: {sku!r}")
    normalised = sku.upper()
    if _SKU_RE.match(normalised) is None:
        raise ValueError(f"invalid sku: {sku!r}")
    return normalised


def validate_name(name):
    """Return the stripped name if valid, else raise ``ValueError``."""
    if not isinstance(name, str):
        raise ValueError(f"invalid name: {name!r}")
    clean = name.strip()
    if not 3 <= len(clean) <= 40:
        raise ValueError(f"invalid name length: {name!r}")
    if any(char in clean for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError(f"invalid name: {name!r}")
    return clean
