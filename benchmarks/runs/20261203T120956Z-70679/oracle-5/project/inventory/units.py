"""Quantity parsing and unit conversion (SPEC §2)."""
import re

_QUANTITY_RE = re.compile(r"^(\d+) (\S+)$")

# Conversion factors to the base unit of each measurement family.
_MASS_FACTORS = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME_FACTORS = {"ml": 1, "l": 1000}
_FACTORS = {**_MASS_FACTORS, **_VOLUME_FACTORS, "piece": 1}

_BASE_UNITS = {**{unit: "g" for unit in _MASS_FACTORS},
               **{unit: "ml" for unit in _VOLUME_FACTORS},
               "piece": "piece"}


def parse_quantity(text):
    """Parse an ``<int> <unit>`` string into ``(value, unit)``."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.fullmatch(text)
    if match is None:
        raise ValueError("invalid quantity: %r" % (text,))
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    """Convert a ``(value, unit)`` pair to its base unit as a float."""
    value, unit = quantity
    try:
        factor = _FACTORS[unit]
    except (KeyError, TypeError):
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value * factor)


def _base_unit(unit):
    """Return the base unit for ``unit`` or raise ``ValueError``."""
    try:
        return _BASE_UNITS[unit]
    except (KeyError, TypeError):
        raise ValueError("unknown unit: %r" % (unit,))


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    numeric = float(value)
    if numeric.is_integer():
        rendered = str(int(numeric))
    else:
        rendered = "%.1f" % numeric
    return "%s %s" % (rendered, unit)
