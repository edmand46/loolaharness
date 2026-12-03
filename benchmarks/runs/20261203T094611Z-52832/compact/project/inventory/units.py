"""Quantity parsing and unit conversion (SPEC §2)."""

_MASS_TO_GRAMS = {"g": 1, "kg": 1000, "t": 1_000_000}
_VOLUME_TO_ML = {"ml": 1, "l": 1000}

# unit -> (base unit, factor)
_UNIT_TABLE = {}
for _unit, _factor in _MASS_TO_GRAMS.items():
    _UNIT_TABLE[_unit] = ("g", _factor)
for _unit, _factor in _VOLUME_TO_ML.items():
    _UNIT_TABLE[_unit] = ("ml", _factor)
_UNIT_TABLE["piece"] = ("piece", 1)


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` (exactly one space) into ``(int, unit)``."""
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2:
        raise ValueError("quantity must be '<int> <unit>'")
    raw_value, unit = parts
    if not unit:
        raise ValueError("quantity must include a unit")
    try:
        value = int(raw_value)
    except ValueError:
        raise ValueError("quantity must start with an integer") from None
    return value, unit


def to_base_units(quantity):
    """Convert ``(value, unit)`` to its base unit, returned as a float."""
    value, unit = quantity
    if unit not in _UNIT_TABLE:
        raise ValueError(f"unknown unit: {unit!r}")
    _base_unit, factor = _UNIT_TABLE[unit]
    return float(value) * factor


def format_quantity(quantity):
    """Format ``(value, unit)`` without unit conversion."""
    value, unit = quantity
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, int):
        return f"{value} {unit}"
    return f"{float(value):.1f} {unit}"
