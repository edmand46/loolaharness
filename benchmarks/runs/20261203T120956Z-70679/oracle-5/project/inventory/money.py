"""Money in integer cents (SPEC §3)."""
import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^-?\d+(?:\.\d{1,2})?$")


def parse_price(text):
    """Parse a ``$``-prefixed price string into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("price must start with '$': %r" % (text,))
    digits = text[1:]
    if _PRICE_RE.fullmatch(digits) is None:
        raise ValueError("invalid price: %r" % (text,))
    cents = Decimal(digits) * 100
    return int(cents.to_integral_value(rounding=ROUND_HALF_UP))


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``$`` dollars with exactly two decimals."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    absolute = abs(cents)
    return "$%s%d.%02d" % (sign, absolute // 100, absolute % 100)
