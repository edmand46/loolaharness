"""Money in integer cents (SPEC §3)."""

import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$-?\d+(?:\.\d+)?$")


def parse_price(text):
    """Parse ``"$12.50"`` style text into integer cents."""
    if not isinstance(text, str) or _PRICE_RE.match(text) is None:
        raise ValueError(f"invalid price: {text!r}")
    amount = Decimal(text[1:])
    return int((amount * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def multiply_money(cents, factor):
    """Multiply an amount by ``factor``, rounding half up to whole cents."""
    result = Decimal(str(cents)) * Decimal(str(factor))
    return int(result.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``$12.50`` / ``$-1.00``."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"${sign}{cents // 100}.{cents % 100:02d}"
