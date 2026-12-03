"""SKU and name validation (SPEC §4)."""

import re

_SKU_RE = re.compile(r"^[A-Z]{3}-\d{4}$")
_FORBIDDEN = ("<", ">", "&")


def validate_sku(sku):
    if not isinstance(sku, str):
        raise ValueError("sku must be a string")
    normalised = sku.upper()
    if _SKU_RE.match(normalised) is None:
        raise ValueError("invalid sku: {!r}".format(sku))
    return normalised


def validate_name(name):
    if not isinstance(name, str):
        raise ValueError("name must be a string")
    stripped = name.strip()
    if len(stripped) < 3 or len(stripped) > 40:
        raise ValueError("name must be 3-40 characters: {!r}".format(name))
    if any(char in stripped for char in _FORBIDDEN):
        raise ValueError("name contains forbidden characters: {!r}".format(name))
    return stripped
