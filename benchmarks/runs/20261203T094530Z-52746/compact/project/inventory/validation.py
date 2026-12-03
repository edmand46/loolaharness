"""SKU and name validation (SPEC §4)."""
import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    """Return the uppercase SKU if valid, otherwise raise ``ValueError``."""
    if not isinstance(sku, str):
        raise ValueError("sku must be a string")
    normalised = sku.strip().upper()
    if _SKU_RE.match(normalised) is None:
        raise ValueError("invalid sku: %r" % (sku,))
    return normalised


def validate_name(name):
    """Return the stripped name if valid, otherwise raise ``ValueError``."""
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    stripped = name.strip()
    if not 3 <= len(stripped) <= 40:
        raise ValueError("name must be 3 to 40 characters")
    for char in _FORBIDDEN_NAME_CHARS:
        if char in stripped:
            raise ValueError("name contains forbidden character: %r" % (char,))
    return stripped
