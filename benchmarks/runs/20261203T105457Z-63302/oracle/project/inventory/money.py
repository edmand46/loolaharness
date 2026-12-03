"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price(text):
    """Parse ``"$12.50"`` into integer cents, rounding half up."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    try:
        amount = Decimal(text[1:])
    except InvalidOperation:
        raise ValueError(f"invalid price: {text!r}")
    if not amount.is_finite():
        raise ValueError(f"invalid price: {text!r}")
    cents = (amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"`` (negative becomes ``"$-1.00"``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    whole, remainder = divmod(abs(cents), 100)
    return f"${sign}{whole}.{remainder:02d}"
