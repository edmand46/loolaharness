"""Money in integer cents (SPEC §3)."""
import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?\d+(?:\.\d+)?)$")


def parse_price(text):
    """Parse a dollar price such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str):
        raise ValueError("price must be a string")
    match = _PRICE_RE.match(text.strip())
    if match is None:
        raise ValueError("invalid price: %r" % (text,))
    cents = Decimal(match.group(1)) * 100
    return int(cents.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def multiply_money(cents, factor):
    """Multiply cents by ``factor``, rounding half up to integer cents."""
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"`` (negatives: ``"$-1.00"``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return "$%s%d.%02d" % (sign, dollars, remainder)
