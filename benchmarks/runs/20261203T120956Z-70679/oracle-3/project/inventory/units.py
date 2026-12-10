"""Quantity parsing and unit conversion (SPEC §2)."""


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``.

    The two parts must be separated by exactly one space.
    """
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("quantity must be '<int> <unit>'")
    try:
        value = int(parts[0])
    except ValueError:
        raise ValueError("quantity must start with an integer")
    return value, parts[1]


_BASE_FACTORS = {
    # mass: base unit is grams
    "g": 1,
    "kg": 1000,
    "t": 1_000_000,
    # volume: base unit is millilitres
    "ml": 1,
    "l": 1000,
    # pieces
    "piece": 1,
}


def to_base_units(quantity):
    """Convert ``(value, unit)`` to a float in the unit's base unit."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair")
    try:
        factor = _BASE_FACTORS[unit]
    except (KeyError, TypeError):
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` without unit conversion."""
    value, unit = quantity
    numeric = float(value)
    if numeric.is_integer():
        rendered = str(int(numeric))
    else:
        rendered = f"{numeric:.1f}"
    return f"{rendered} {unit}"
