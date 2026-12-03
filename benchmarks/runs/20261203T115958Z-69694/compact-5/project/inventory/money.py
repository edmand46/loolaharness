"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def parse_price(text):
    """Parse a dollar price such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    try:
        amount = Decimal(text[1:])
    except (InvalidOperation, ValueError):
        raise ValueError(f"invalid price: {text!r}")
    cents = (amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    return int(cents)


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    result = Decimal(str(cents)) * Decimal(str(factor))
    return int(result.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as a dollar string."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"${sign}{absolute // 100}.{absolute % 100:02d}"
