"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")

MIN_NAME_LENGTH = 3
MAX_NAME_LENGTH = 40


def validate_sku(sku):
    """Return the uppercased SKU if it matches ``^[A-Z]{3}-\\d{4}$``."""
    if not isinstance(sku, str):
        raise ValueError(f"invalid sku: {sku!r}")
    normalised = sku.upper()
    if not _SKU_RE.fullmatch(normalised):
        raise ValueError(f"invalid sku: {sku!r}")
    return normalised


def validate_name(name):
    """Return the stripped name if it is 3-40 chars and has no ``<>&``."""
    if not isinstance(name, str):
        raise ValueError(f"invalid name: {name!r}")
    stripped = name.strip()
    if not (MIN_NAME_LENGTH <= len(stripped) <= MAX_NAME_LENGTH):
        raise ValueError(f"invalid name length: {name!r}")
    if any(char in stripped for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError(f"invalid name: {name!r}")
    return stripped
