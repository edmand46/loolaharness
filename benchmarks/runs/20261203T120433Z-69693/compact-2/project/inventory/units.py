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
    parts = text.split(" ")
    if len(parts) != 2 or parts[0] == "" or parts[1] == "":
        raise ValueError("quantity must be '<int> <unit>'")
    try:
        value = int(parts[0])
    except (TypeError, ValueError):
        raise ValueError("quantity value must be an integer")
    return (value, parts[1])


def base_unit(unit):
    try:
        return _UNITS[unit][0]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,))


def to_base_units(quantity):
    value, unit = quantity
    if unit not in _UNITS:
        raise ValueError("unknown unit: %r" % (unit,))
    _base, factor = _UNITS[unit]
    return float(value) * factor


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        rendered = str(int(value))
    else:
        rendered = f"{value:.1f}"
    return f"{rendered} {unit}"
