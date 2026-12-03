"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

_CENT = Decimal("1")


def parse_price(text):
    """Parse ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    text = text.strip()
    if not text.startswith("$"):
        raise ValueError("price must start with '$'")
    try:
        amount = Decimal(text[1:])
    except InvalidOperation:
        raise ValueError("invalid price") from None
    if not amount.is_finite():
        raise ValueError("invalid price")
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError("price has sub-cent precision")
    return int(cents)


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(int(cents)) * Decimal(str(factor))
    return int(product.quantize(_CENT, rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"`` (negative: ``"$-1.00"``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"${sign}{absolute // 100}.{absolute % 100:02d}"
