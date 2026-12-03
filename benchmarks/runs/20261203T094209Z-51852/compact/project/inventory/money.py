"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, ROUND_HALF_UP


def parse_price(text):
    """Parse ``"$12.50"`` into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    body = text[1:]
    if not body:
        raise ValueError(f"invalid price: {text!r}")
    try:
        amount = Decimal(body)
    except Exception:
        raise ValueError(f"invalid price: {text!r}") from None
    if not amount.is_finite():
        raise ValueError(f"invalid price: {text!r}")
    return int((amount * 100).to_integral_value(rounding=ROUND_HALF_UP))


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"``."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"${sign}{absolute // 100}.{absolute % 100:02d}"
