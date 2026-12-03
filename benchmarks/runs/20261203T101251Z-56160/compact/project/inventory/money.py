"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price(text):
    """Parse a dollar price such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must start with '$'")
    try:
        amount = Decimal(text[1:])
    except InvalidOperation:
        raise ValueError(f"invalid price: {text!r}") from None
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError("price must have at most two decimal places")
    return int(cents)


def multiply_money(cents, factor):
    """Multiply cents by a factor, rounding half up to integer cents."""
    result = Decimal(cents) * Decimal(str(factor))
    return int(result.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``$D.CC`` (e.g. ``"$12.50"``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"${sign}{absolute // 100}.{absolute % 100:02d}"
