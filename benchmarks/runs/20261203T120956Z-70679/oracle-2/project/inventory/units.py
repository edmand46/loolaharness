"""Quantity parsing and unit conversion (SPEC §2)."""

import re

# Unit -> (base unit, multiplier).
_UNIT_TABLE = {
    # mass (base: g)
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    # volume (base: ml)
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    # count (base: piece)
    "piece": ("piece", 1),
}

_QUANTITY_RE = re.compile(r"^(-?\d+) (\S+)$")


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``.

    Exactly one space is required between the integer and the unit.
    """
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    match = _QUANTITY_RE.match(text)
    if match is None:
        raise ValueError("invalid quantity: {!r}".format(text))
    return int(match.group(1)), match.group(2)


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the unit's base and return a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    if not isinstance(unit, str) or unit not in _UNIT_TABLE:
        raise ValueError("unknown unit: {!r}".format(unit))
    _base, multiplier = _UNIT_TABLE[unit]
    return float(value * multiplier)


def base_unit(unit):
    """Return the base unit name for ``unit`` (helper for the store)."""
    if not isinstance(unit, str) or unit not in _UNIT_TABLE:
        raise ValueError("unknown unit: {!r}".format(unit))
    return _UNIT_TABLE[unit][0]


def format_quantity(quantity):
    """Format ``(value, unit)`` without unit conversion."""
    value, unit = quantity
    numeric = float(value)
    if numeric.is_integer():
        rendered = str(int(numeric))
    else:
        rendered = "{:.1f}".format(numeric)
    return "{} {}".format(rendered, unit)
