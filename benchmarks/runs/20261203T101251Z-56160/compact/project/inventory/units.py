"""Quantity parsing and unit conversion (SPEC §2)."""

# Factors to the base unit for each supported unit.
_BASE_FACTORS = {
    # mass: grams
    "g": 1,
    "kg": 1000,
    "t": 1_000_000,
    # volume: millilitres
    "ml": 1,
    "l": 1000,
    # count
    "piece": 1,
}


def parse_quantity(text):
    """Parse ``"<int> <unit>"`` into ``(int, unit)``.

    Exactly one space is required between the value and the unit.
    """
    if not isinstance(text, str):
        raise ValueError("quantity must be a string")
    parts = text.split(" ")
    if len(parts) != 2 or not parts[0] or not parts[1]:
        raise ValueError("quantity must be '<int> <unit>' with one space")
    try:
        value = int(parts[0])
    except ValueError:
        raise ValueError("quantity must start with an integer") from None
    return value, parts[1]


def to_base_units(quantity):
    """Convert ``(value, unit)`` to the unit's base unit, returning a float."""
    try:
        value, unit = quantity
    except (TypeError, ValueError):
        raise ValueError("quantity must be a (value, unit) pair") from None
    try:
        factor = _BASE_FACTORS[unit]
    except (KeyError, TypeError):
        raise ValueError(f"unknown unit: {unit!r}") from None
    return float(value) * factor


def _base_unit(unit):
    if unit == "piece":
        return "piece"
    if unit in ("g", "kg", "t"):
        return "g"
    if unit in ("ml", "l"):
        return "ml"
    return None


def format_quantity(quantity):
    """Format ``(value, unit)`` without converting units."""
    value, unit = quantity
    if float(value).is_integer():
        rendered = str(int(value))
    else:
        rendered = f"{value:.1f}"
    return f"{rendered} {unit}"
