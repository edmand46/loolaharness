"""Money in integer cents (SPEC §3)."""
from decimal import Decimal, ROUND_HALF_UP


def parse_price(text):
    """Parse ``"$12.50"`` into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    try:
        amount = Decimal(text[1:])
    except Exception:
        raise ValueError(f"invalid price: {text!r}") from None
    cents = amount * 100
    if cents != cents.to_integral_value():
        raise ValueError(f"invalid price: {text!r}")
    return int(cents)


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(int(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"`` (negative: ``"$-1.00"``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"${sign}{cents // 100}.{cents % 100:02d}"
