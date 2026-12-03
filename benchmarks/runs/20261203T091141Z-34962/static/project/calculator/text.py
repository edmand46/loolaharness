"""Text helpers."""

import csv
import io
import re


def slugify(text):
    """Turn text into a lowercase, hyphen-separated slug."""
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return cleaned.strip("-")


def parse_csv(text):
    """Split a single CSV line into fields, honouring quoted fields."""
    if text == "":
        return []
    rows = list(csv.reader(io.StringIO(text)))
    if not rows:
        return []
    return [field.strip() for field in rows[0]]


def word_count(text):
    """Count words, treating runs of letters/digits as one word."""
    return len(re.findall(r"[A-Za-z0-9]+(?:['\u2019-][A-Za-z0-9]+)*", text))
