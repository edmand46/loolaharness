"""Quantity parsing and unit conversion (SPEC §2)."""

_BASE_FACTORS = {
    "g": (1.0, "g"),
    "kg": (1000.0, "g"),
    "t": (1_000_000.0, "g"),
    "ml": (1.0, "ml"),
    "l": (1000.0, "ml"),
    "piece": (1.0, "piece"),
}

_BASE_UNITS = {unit: base for unit, (_, base) in _BASE_FACTORS.items()}


def parse_quantity(text):
    parts = text.split(" ") if isinstance(text, str) else []
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("invalid quantity: expected '<int> <unit>'")
    value_text, unit = parts
    try:
        value = int(value_text)
    except ValueError:
        raise ValueError("invalid quantity: value must be an integer") from None
    return value, unit


def to_base_units(quantity):
    value, unit = quantity
    try:
        factor, _base = _BASE_FACTORS[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit}") from None
    return float(value) * factor


def format_quantity(quantity):
    value, unit = quantity
    if float(value).is_integer():
        return f"{int(value)} {unit}"
    return f"{float(value):.1f} {unit}"
