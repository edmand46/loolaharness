"""Quantity parsing and unit conversion (SPEC §2)."""

# Multipliers to convert a quantity in the given unit to base units.
_BASE_MULTIPLIERS = {
    # mass -> grams
    "g": (1, "g"),
    "kg": (1000, "g"),
    "t": (1_000_000, "g"),
    # volume -> millilitres
    "ml": (1, "ml"),
    "l": (1000, "ml"),
    # count
    "piece": (1, "piece"),
}


def parse_quantity(text):
    """Parse ``"<integer> <unit>"`` (exactly one space) into a tuple."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2:
        raise ValueError("quantity must be '<integer> <unit>'")
    value_text, unit = parts
    return int(value_text), unit


def to_base_units(quantity):
    """Convert ``(value, unit)`` to a ``float`` in the base unit."""
    value, unit = quantity
    if unit not in _BASE_MULTIPLIERS:
        raise ValueError("unknown unit: {!r}".format(unit))
    multiplier, _base_unit = _BASE_MULTIPLIERS[unit]
    return float(value * multiplier)


def format_quantity(quantity):
    """Format ``(value, unit)``; whole values have no decimal part."""
    value, unit = quantity
    numeric = float(value)
    if numeric.is_integer():
        value_text = str(int(numeric))
    else:
        value_text = "{:.1f}".format(numeric)
    return "{} {}".format(value_text, unit)
