"""SKU and name validation (SPEC §4)."""
import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN_NAME_CHARS = ("<", ">", "&")


def validate_sku(sku):
    """Return the normalised (uppercase) SKU or raise ValueError."""
    if not isinstance(sku, str):
        raise ValueError("invalid sku: %r" % (sku,))
    normalised = sku.upper()
    if not _SKU_RE.match(normalised):
        raise ValueError("invalid sku: %r" % (sku,))
    return normalised


def validate_name(name):
    """Strip and validate a display name or raise ValueError."""
    if not isinstance(name, str):
        raise ValueError("invalid name: %r" % (name,))
    stripped = name.strip()
    if len(stripped) < 3 or len(stripped) > 40:
        raise ValueError("invalid name length: %r" % (name,))
    if any(char in stripped for char in _FORBIDDEN_NAME_CHARS):
        raise ValueError("invalid name characters: %r" % (name,))
    return stripped
