"""Money in integer cents (SPEC §3)."""
import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^-?\d+(?:\.\d{1,2})?$")


def parse_price(text):
    """Parse a dollar price such as '$12.50' into integer cents."""
    if not isinstance(text, str) or not text.startswith("$"):
        raise ValueError("invalid price: %r" % (text,))
    amount = text[1:]
    if not _PRICE_RE.match(amount):
        raise ValueError("invalid price: %r" % (text,))
    cents = Decimal(amount) * 100
    return int(cents)


def multiply_money(cents, factor):
    """Multiply integer cents by factor, rounding half up to whole cents."""
    try:
        product = Decimal(str(cents)) * Decimal(str(factor))
    except Exception:
        raise ValueError("invalid money operands: %r, %r" % (cents, factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as '$D.CC', with a leading sign for negatives."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return "$%s%d.%02d" % (sign, cents // 100, cents % 100)
