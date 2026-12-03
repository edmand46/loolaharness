"""Quantity parsing and unit conversion (SPEC §2)."""

# unit -> (factor to base unit, base unit name)
_UNITS = {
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
    except (TypeError, ValueError):
        raise ValueError("quantity value must be an integer")
    return value, unit


def to_base_units(quantity):
    value, unit = quantity
    try:
        factor, _base = _UNITS[unit]
    except KeyError:
        raise ValueError("unknown unit: {!r}".format(unit))
    return float(value) * factor


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        text = str(int(value))
    else:
        text = "{:.1f}".format(value)
    return "{} {}".format(text, unit)
