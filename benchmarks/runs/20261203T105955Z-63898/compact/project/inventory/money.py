"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price(text):
    """Parse a ``"$12.50"`` price string into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    try:
        amount = Decimal(text[1:])
    except (InvalidOperation, ValueError):
        raise ValueError(f"invalid price: {text!r}")
    cents = (amount * 100).to_integral_value(rounding=ROUND_HALF_UP)
    return int(cents)


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(repr(cents * factor))
    return int(product.to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"`` (sign before the digits)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    magnitude = abs(cents)
    return f"${sign}{magnitude // 100}.{magnitude % 100:02d}"
