"""Quantity parsing and unit conversion (SPEC §2)."""

# Mass and volume convert to a shared base unit; piece is its own base.
_UNIT_FACTORS = {
    "g": ("g", 1.0),
    "kg": ("g", 1000.0),
    "t": ("g", 1_000_000.0),
    "ml": ("ml", 1.0),
    "l": ("ml", 1000.0),
    "piece": ("piece", 1.0),
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``.

    The separator must be exactly one space.
    """
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("quantity must be '<int> <unit>'")
    try:
        value = int(parts[0])
    except ValueError:
        raise ValueError("quantity must be '<int> <unit>'") from None
    return value, parts[1]


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the base unit as a ``float``."""
    value, unit = quantity
    try:
        _base, factor = _UNIT_FACTORS[unit]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,)) from None
    return float(value) * factor


def base_unit(unit):
    """Return the base unit name for *unit* (internal helper)."""
    try:
        return _UNIT_FACTORS[unit][0]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,)) from None


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    number = float(value)
    if number.is_integer():
        rendered = str(int(number))
    else:
        rendered = "%.1f" % number
    return "%s %s" % (rendered, unit)
