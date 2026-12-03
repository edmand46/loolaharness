"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?\d+(?:\.\d+)?)$")


def parse_price(text):
    """Parse a dollar amount such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    match = _PRICE_RE.fullmatch(text)
    if not match:
        raise ValueError(f"invalid price: {text!r}")
    dollars = Decimal(match.group(1))
    cents = (dollars * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def multiply_money(cents, factor):
    """Multiply cents by ``factor`` with half-up rounding."""
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as a dollar amount, e.g. ``"$12.50"``."""
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(int(cents)), 100)
    return f"${sign}{dollars}.{remainder:02d}"
