"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    """Normalise a SKU to uppercase and validate its shape."""
    if not isinstance(sku, str):
        raise ValueError(f"invalid sku: {sku!r}")
    normalised = sku.upper()
    if _SKU_RE.match(normalised) is None:
        raise ValueError(f"invalid sku: {sku!r}")
    return normalised


def validate_name(name):
    """Validate a display name and return it stripped."""
    if not isinstance(name, str):
        raise ValueError(f"invalid name: {name!r}")
    stripped = name.strip()
    if not (3 <= len(stripped) <= 40):
        raise ValueError(f"invalid name length: {name!r}")
    if any(char in stripped for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError(f"invalid name: {name!r}")
    return stripped
