"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"\$(-?\d+(?:\.\d+)?)")


def parse_price(text):
    """Parse a dollar string such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    match = _PRICE_RE.fullmatch(text)
    if match is None:
        raise ValueError("price must look like '$12.50'")
    cents = Decimal(match.group(1)) * 100
    return int(cents.to_integral_value(rounding=ROUND_HALF_UP))


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as a dollar string."""
    amount = int(cents)
    sign = "-" if amount < 0 else ""
    whole, fraction = divmod(abs(amount), 100)
    return f"${sign}{whole}.{fraction:02d}"
