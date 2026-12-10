"""Quantity parsing and unit conversion (SPEC §2)."""

# unit -> (base unit, factor to base)
_UNITS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("quantity must be '<int> <unit>' with exactly one space")
    try:
        value = int(parts[0])
    except ValueError:
        raise ValueError("quantity value must be an integer")
    return value, parts[1]


def to_base_units(quantity):
    value, unit = quantity
    if unit not in _UNITS:
        raise ValueError("unknown unit: %r" % (unit,))
    _base, factor = _UNITS[unit]
    return float(value) * factor


def format_quantity(quantity):
    value, unit = quantity
    as_float = float(value)
    if as_float.is_integer():
        return "%d %s" % (int(as_float), unit)
    return "%.1f %s" % (as_float, unit)
