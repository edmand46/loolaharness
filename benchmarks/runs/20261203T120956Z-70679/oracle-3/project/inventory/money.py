"""Money in integer cents (SPEC §3)."""
import re
from decimal import Decimal, ROUND_HALF_UP

_PRICE_RE = re.compile(r"^\$-?\d+(?:\.\d{1,2})?$")


def parse_price(text):
    """Parse a dollar price such as ``"$12.50"`` into integer cents."""
    if not isinstance(text, str) or not _PRICE_RE.match(text):
        raise ValueError("price must look like '$12.50'")
    return int((Decimal(text[1:]) * 100).to_integral_value())


def multiply_money(cents, factor):
    """Multiply integer cents by ``factor``, rounding half up."""
    product = Decimal(cents) * Decimal(str(factor))
    return int(product.to_integral_value(rounding=ROUND_HALF_UP))


def format_money(cents):
    """Format integer cents as ``"$12.50"`` (negative: ``"$-1.00"``)."""
    cents = int(cents)
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return f"${sign}{dollars}.{remainder:02d}"
