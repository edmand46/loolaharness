"""SKU and name validation (SPEC §4)."""
import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    """Normalise and validate a SKU, returning it in uppercase."""
    if not isinstance(sku, str):
        raise ValueError("sku must be a string")
    normalised = sku.upper()
    if _SKU_RE.fullmatch(normalised) is None:
        raise ValueError("invalid sku: %r" % (sku,))
    return normalised


def validate_name(name):
    """Validate an item name, returning it stripped."""
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    stripped = name.strip()
    if not 3 <= len(stripped) <= 40:
        raise ValueError("name must be 3-40 characters: %r" % (name,))
    if any(char in stripped for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError("name contains forbidden characters: %r" % (name,))
    return stripped
