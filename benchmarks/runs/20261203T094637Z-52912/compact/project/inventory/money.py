"""Money in integer cents (SPEC §3)."""
import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?\d+(?:\.\d{1,2})?)$")


def parse_price(text):
    """Parse a dollar amount such as ``"$12.50"`` into integer cents."""
    match = _PRICE_RE.match(text) if isinstance(text, str) else None
    if not match:
        raise ValueError(f"invalid price: {text!r}")
    return int(Decimal(match.group(1)) * 100)


def multiply_money(cents, factor):
    """Multiply cents by a factor, rounding half up to integer cents."""
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"`` (negative: ``"$-1.00"``)."""
    sign = "-" if cents < 0 else ""
    absolute = abs(int(cents))
    dollars, remainder = divmod(absolute, 100)
    return f"${sign}{dollars}.{remainder:02d}"
