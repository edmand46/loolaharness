"""Money as integer cents (SPEC §3)."""
import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$(-?)(\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    """Parse a dollar string into integer cents."""
    match = _PRICE_RE.match(text) if isinstance(text, str) else None
    if not match:
        raise ValueError("invalid price: %r" % (text,))
    sign, whole, fraction = match.groups()
    fraction = fraction or ""
    fraction = (fraction + "00")[:2]
    cents = int(whole) * 100 + int(fraction)
    return -cents if sign else cents


def multiply_money(cents, factor):
    """Multiply integer cents by *factor*, rounding half up."""
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``$D.CC`` (sign after the dollar sign)."""
    sign = "-" if cents < 0 else ""
    amount = abs(int(cents))
    return "$%s%d.%02d" % (sign, amount // 100, amount % 100)
