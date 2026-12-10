"""Money in integer cents (SPEC §3)."""

from decimal import Decimal, ROUND_HALF_UP

_CENT = Decimal("1")


def parse_price(text):
    """Parse a dollar price like ``"$12.50"`` into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError(f"invalid price: {text!r}")
    try:
        dollars = Decimal(text[1:])
    except Exception:
        raise ValueError(f"invalid price: {text!r}")
    cents = (dollars * 100).quantize(_CENT, rounding=ROUND_HALF_UP)
    return int(cents)


def multiply_money(cents, factor):
    """Multiply integer cents by a factor, rounding half up."""
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.quantize(_CENT, rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"``."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return f"${sign}{absolute // 100}.{absolute % 100:02d}"
