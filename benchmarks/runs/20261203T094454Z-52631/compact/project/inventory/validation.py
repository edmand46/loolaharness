"""SKU and name validation (SPEC §4)."""
import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")


def validate_sku(sku):
    """Return the uppercase SKU if valid, else raise ``ValueError``."""
    if not isinstance(sku, str):
        raise ValueError("invalid sku: %r" % (sku,))
    normalised = sku.upper()
    if not _SKU_RE.match(normalised):
        raise ValueError("invalid sku: %r" % (sku,))
    return normalised


def validate_name(name):
    """Strip and validate a product name (3-40 chars, no ``<>&``)."""
    if not isinstance(name, str):
        raise ValueError("invalid name: %r" % (name,))
    stripped = name.strip()
    if not 3 <= len(stripped) <= 40:
        raise ValueError("invalid name length: %r" % (name,))
    if any(ch in stripped for ch in "<>&"):
        raise ValueError("invalid name characters: %r" % (name,))
    return stripped
