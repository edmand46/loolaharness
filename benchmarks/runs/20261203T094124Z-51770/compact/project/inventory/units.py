"""Quantity parsing and unit conversion (SPEC §2)."""

# unit -> (factor to base unit, base unit name)
_UNIT_TABLE = {
    "g": (1, "g"),
    "kg": (1000, "g"),
    "t": (1_000_000, "g"),
    "ml": (1, "ml"),
    "l": (1000, "ml"),
    "piece": (1, "piece"),
}


def parse_quantity(text):
    parts = text.split(" ")
    if len(parts) != 2:
        raise ValueError("quantity must be '<int> <unit>'")
    value_text, unit = parts
    try:
        value = int(value_text)
    except ValueError:
        raise ValueError("quantity value must be an integer")
    if unit not in _UNIT_TABLE:
        raise ValueError("unknown unit: %s" % unit)
    return value, unit


def to_base_units(quantity):
    value, unit = quantity
    try:
        factor, _base = _UNIT_TABLE[unit]
    except KeyError:
        raise ValueError("unknown unit: %s" % unit)
    return float(value * factor)


def _base_unit(unit):
    try:
        return _UNIT_TABLE[unit][1]
    except KeyError:
        raise ValueError("unknown unit: %s" % unit)


def format_quantity(quantity):
    value, unit = quantity
    number = float(value)
    if number.is_integer():
        return "%d %s" % (int(number), unit)
    return "%.1f %s" % (number, unit)
