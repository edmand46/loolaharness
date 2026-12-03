"""Quantity parsing and unit conversion (SPEC §2)."""

# Conversion factors to the base unit for each supported unit.
_BASE_UNITS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(value, unit)``.

    Exactly one space is required between the integer and the unit.
    """
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("quantity must be '<int> <unit>'")
    try:
        value = int(parts[0])
    except ValueError:
        raise ValueError("quantity value must be an integer")
    return value, parts[1]


def _base_unit(unit):
    """Return the base unit name for ``unit`` or raise ``ValueError``."""
    try:
        return _BASE_UNITS[unit][0]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,))


def to_base_units(quantity):
    """Convert ``(value, unit)`` to ``(value_in_base, base_unit)``-style float."""
    value, unit = quantity
    try:
        _base, factor = _BASE_UNITS[unit]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting; integers have no decimals."""
    value, unit = quantity
    numeric = float(value)
    if numeric.is_integer():
        return "%d %s" % (int(numeric), unit)
    return "%.1f %s" % (numeric, unit)
