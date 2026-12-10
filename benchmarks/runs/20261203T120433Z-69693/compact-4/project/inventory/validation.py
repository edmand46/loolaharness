"""SKU and display-name validation (SPEC section 4)."""

import re


_SKU_RE = re.compile(r"[A-Z]{3}-\d{4}")


def validate_sku(sku):
    """Normalise a SKU to upper case and validate its format."""
    if not isinstance(sku, str):
        raise ValueError("sku must be a string")

    normalized = sku.upper()
    if _SKU_RE.fullmatch(normalized) is None:
        raise ValueError("invalid sku")
    return normalized


def validate_name(name):
    """Strip and validate a display name."""
    if not isinstance(name, str):
        raise ValueError("name must be a string")

    stripped = name.strip()
    if len(stripped) < 3 or len(stripped) > 40:
        raise ValueError("invalid name length")
    if any(character in stripped for character in "<>&"):
        raise ValueError("invalid character in name")
    return stripped
