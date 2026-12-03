"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_NAME_FORBIDDEN = ("<", ">", "&")


def validate_sku(sku):
    """Return the normalised (uppercase) SKU or raise ``ValueError``."""
    if not isinstance(sku, str):
        raise ValueError("sku must be a string")
    normalised = sku.upper()
    if _SKU_RE.match(normalised) is None:
        raise ValueError("invalid sku: {!r}".format(sku))
    return normalised


def validate_name(name):
    """Return the stripped name or raise ``ValueError`` for bad names."""
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    stripped = name.strip()
    if not (3 <= len(stripped) <= 40):
        raise ValueError("name must be between 3 and 40 characters")
    if any(char in stripped for char in _NAME_FORBIDDEN):
        raise ValueError("name contains a forbidden character")
    return stripped
