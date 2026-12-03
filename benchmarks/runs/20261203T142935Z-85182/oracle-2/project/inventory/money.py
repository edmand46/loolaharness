"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, ROUND_HALF_UP


def parse_price(text):
    """Parse a ``$``-prefixed price string into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    remainder = text[1:]
    if not remainder:
        raise ValueError(f"invalid price: {text!r}")
    try:
        amount = Decimal(remainder)
    except Exception:
        raise ValueError(f"invalid price: {text!r}") from None
    if not amount.is_finite():
        raise ValueError(f"invalid price: {text!r}")
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"invalid price: {text!r}")
    return int(cents)


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(cents) * Decimal(factor)
    return int(product.quantize(Decimal(1), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``$D.CC`` (sign before the digits)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    magnitude = abs(cents)
    return f"${sign}{magnitude // 100}.{magnitude % 100:02d}"
