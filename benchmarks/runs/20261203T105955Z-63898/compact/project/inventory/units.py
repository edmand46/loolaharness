"""Quantity parsing and unit conversion (SPEC §2)."""

# unit -> (base unit, factor)
_UNITS = {
    "g": ("g", 1),
    "kg": ("g", 1000),
    "t": ("g", 1_000_000),
    "ml": ("ml", 1),
    "l": ("ml", 1000),
    "piece": ("piece", 1),
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2 or not parts[1]:
        raise ValueError(f"invalid quantity: {text!r}")
    try:
        value = int(parts[0])
    except ValueError:
        raise ValueError(f"invalid quantity: {text!r}")
    return (value, parts[1])


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the unit's base unit as a float."""
    value, unit = quantity
    try:
        _base, factor = _UNITS[unit]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}")
    return float(value * factor)


def base_unit(unit):
    """Return the base unit name for ``unit`` (internal helper)."""
    try:
        return _UNITS[unit][0]
    except KeyError:
        raise ValueError(f"unknown unit: {unit!r}")


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    if float(value).is_integer():
        return f"{int(value)} {unit}"
    return f"{value:.1f} {unit}"
