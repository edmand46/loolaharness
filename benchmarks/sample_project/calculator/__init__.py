"""Small calculator package used by the benchmark fixture."""

from .core import add, divide, mean, multiply, subtract
from .text import parse_csv, slugify, word_count

__all__ = [
    "add",
    "subtract",
    "multiply",
    "divide",
    "mean",
    "slugify",
    "parse_csv",
    "word_count",
]
