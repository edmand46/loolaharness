"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = "<>&"


def validate_sku(sku):
    """Return the uppercase SKU if valid, otherwise raise ``ValueError``."""
    if not isinstance(sku, str):
        raise ValueError("SKU must be a string")
    normalised = sku.upper()
    if _SKU_RE.match(normalised) is None:
        raise ValueError("invalid SKU: %r" % (sku,))
    return normalised


def validate_name(name):
    """Return the stripped name if valid, otherwise raise ``ValueError``."""
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    stripped = name.strip()
    if len(stripped) < 3 or len(stripped) > 40:
        raise ValueError("name must be between 3 and 40 characters")
    if any(char in stripped for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError("name contains a forbidden character")
    return stripped
