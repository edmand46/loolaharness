"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    """Parse a dollar price such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    match = _PRICE_RE.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid price: {text!r}")
    dollars = int(match.group(1))
    fraction = (match.group(2) or "").ljust(2, "0")
    cents = dollars * 100
    if dollars < 0:
        return cents - int(fraction)
    return cents + int(fraction)


def multiply_money(cents, factor):
    """Multiply cents by a factor, rounding half up to integer cents."""
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as a dollar amount."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"${sign}{absolute // 100}.{absolute % 100:02d}"
