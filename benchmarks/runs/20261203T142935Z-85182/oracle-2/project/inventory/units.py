"""Quantity parsing and unit conversion (SPEC §2)."""

# Multipliers to convert a unit into its base unit.
_FACTORS = {
    "g": 1,
    "kg": 1000,
    "t": 1_000_000,
    "ml": 1,
    "l": 1000,
    "piece": 1,
}

# Base unit for each supported unit.
_BASE_UNITS = {
    "g": "g",
    "kg": "g",
    "t": "g",
    "ml": "ml",
    "l": "ml",
    "piece": "piece",
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``."""
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError(f"invalid quantity: {text!r}")
    try:
        value = int(parts[0])
    except ValueError:
        raise ValueError(f"invalid quantity: {text!r}") from None
    return value, parts[1]


def to_base_units(quantity):
    """Convert ``(value, unit)`` to a float in the unit's base unit."""
    value, unit = quantity
    try:
        factor = _FACTORS[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}") from None
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    number = float(value)
    if number.is_integer():
        rendered = str(int(number))
    else:
        rendered = f"{number:.1f}"
    return f"{rendered} {unit}"


def _base_unit(unit):
    """Return the base unit name for ``unit`` (internal helper)."""
    try:
        return _BASE_UNITS[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}") from None
