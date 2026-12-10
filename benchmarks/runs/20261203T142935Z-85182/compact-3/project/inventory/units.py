"""Quantity parsing and unit conversion (SPEC §2)."""

_MASS = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME = {"ml": 1, "l": 1000}
_PIECE = {"piece": 1}

_FACTORS = {}
_FACTORS.update(_MASS)
_FACTORS.update(_VOLUME)
_FACTORS.update(_PIECE)

_BASE = {}
_BASE.update({unit: "g" for unit in _MASS})
_BASE.update({unit: "ml" for unit in _VOLUME})
_BASE.update({unit: "piece" for unit in _PIECE})


def parse_quantity(text):
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("quantity must be '<int> <unit>'")
    try:
        value = int(parts[0])
    except (TypeError, ValueError):
        raise ValueError("quantity must be an integer")
    return (value, parts[1])


def base_unit(unit):
    try:
        return _BASE[unit]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,))


def to_base_units(quantity):
    value, unit = quantity
    try:
        factor = _FACTORS[unit]
    except KeyError:
        raise ValueError("unknown unit: %r" % (unit,))
    return float(value * factor)


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        text = str(int(value))
    else:
        text = f"{value:.1f}"
    return f"{text} {unit}"
