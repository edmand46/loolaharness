"""Money in integer cents (SPEC §3)."""

import re
from decimal import ROUND_HALF_UP, Decimal

_PRICE_RE = re.compile(r"^\$(-?)(\d+)(?:\.(\d{1,2}))?$")


def parse_price(text):
    """Parse a ``$``-prefixed price string into integer cents."""
    if not isinstance(text, str):
        raise ValueError(f"invalid price: {text!r}")
    match = _PRICE_RE.fullmatch(text)
    if match is None:
        raise ValueError(f"invalid price: {text!r}")
    sign, whole, fraction = match.group(1), match.group(2), match.group(3) or ""
    fraction = (fraction + "00")[:2]
    cents = int(whole) * 100 + int(fraction)
    return -cents if sign else cents


def multiply_money(cents, factor):
    """Multiply cents by a factor, rounding half up."""
    product = Decimal(str(cents)) * Decimal(str(factor))
    return int(product.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``$<dollars>.<cents>``."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"${sign}{cents // 100}.{cents % 100:02d}"
