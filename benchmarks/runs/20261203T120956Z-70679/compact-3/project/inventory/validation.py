"""SKU and name validation (SPEC §4)."""
import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = set("<>")


def validate_sku(sku):
    if not isinstance(sku, str):
        raise ValueError("sku must be a string")
    normalised = sku.upper()
    if _SKU_RE.match(normalised) is None:
        raise ValueError("invalid sku: %r" % (sku,))
    return normalised


def validate_name(name):
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    stripped = name.strip()
    if not 3 <= len(stripped) <= 40:
        raise ValueError("name must be between 3 and 40 characters")
    if any(ch in _FORBIDDEN_NAME_CHARS or ch == "&" for ch in stripped):
        raise ValueError("name contains forbidden characters")
    return stripped
