"""Text helpers."""

import csv
import io
import re


def slugify(text):
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return cleaned.strip("-")


def parse_csv(text):
    reader = csv.reader(io.StringIO(text))
    return [field.strip() for field in next(reader)]


def word_count(text):
    return len(text.split())
