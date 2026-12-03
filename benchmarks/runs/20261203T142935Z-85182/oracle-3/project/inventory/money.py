"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price(text):
    """Parse ``"$12.50"`` into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    try:
        amount = Decimal(text[1:])
    except (InvalidOperation, ValueError):
        raise ValueError(f"invalid price: {text!r}") from None
    if not amount.is_finite():
        raise ValueError(f"invalid price: {text!r}")
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"price has sub-cent precision: {text!r}")
    return int(cents)


def multiply_money(cents, factor):
    """Multiply cents by ``factor``, rounding half up."""
    try:
        product = Decimal(int(cents)) * Decimal(str(factor))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError(f"invalid money multiplication: {cents!r} * {factor!r}") from None
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Render integer cents as ``"$12.50"`` (negative: ``"$-1.00"``)."""
    try:
        cents = int(cents)
    except (TypeError, ValueError):
        raise ValueError(f"invalid cents: {cents!r}") from None
    sign = "-" if cents < 0 else ""
    magnitude = abs(cents)
    return f"${sign}{magnitude // 100}.{magnitude % 100:02d}"
