"""Quantity parsing and unit conversion (SPEC §2)."""

# unit -> (base unit, multiplier to base)
_UNIT_TABLE = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
    parts = text.split(" ")
    if len(parts) != 2:
        raise ValueError("quantity must be '<int> <unit>'")
    value_text, unit = parts
    try:
        value = int(value_text)
    except (TypeError, ValueError):
        raise ValueError("quantity value must be an integer")
    return value, unit


def to_base_units(quantity):
    value, unit = quantity
    try:
        _, multiplier = _UNIT_TABLE[unit]
    except KeyError:
        raise ValueError("unknown unit: {!r}".format(unit))
    return float(value) * multiplier


def base_unit(unit):
    """Return the base unit for *unit*, raising ValueError if unknown."""
    try:
        return _UNIT_TABLE[unit][0]
    except KeyError:
        raise ValueError("unknown unit: {!r}".format(unit))


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        rendered = str(int(value))
    else:
        rendered = "{:.1f}".format(value)
    return "{} {}".format(rendered, unit)
