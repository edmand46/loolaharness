"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-[0-9]{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    """Return the normalised (uppercase) SKU or raise ``ValueError``."""
    if not isinstance(sku, str):
        raise ValueError(f"invalid sku: {sku!r}")
    normalised = sku.upper()
    if not _SKU_RE.fullmatch(normalised):
        raise ValueError(f"invalid sku: {sku!r}")
    return normalised


def validate_name(name):
    """Return the stripped, validated name or raise ``ValueError``."""
    if not isinstance(name, str):
        raise ValueError(f"invalid name: {name!r}")
    stripped = name.strip()
    if len(stripped) < 3 or len(stripped) > 40:
        raise ValueError(f"invalid name length: {name!r}")
    if any(char in stripped for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError(f"invalid character in name: {name!r}")
    return stripped
