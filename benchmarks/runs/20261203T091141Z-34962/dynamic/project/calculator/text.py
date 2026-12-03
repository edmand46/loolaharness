"""Text helpers."""

import csv
import io
import re


def slugify(text):
    cleaned = re.sub(r"[^a-zA-Z0-9 ]", "", text)
    cleaned = re.sub(r"\s+", " ", cleaned).strip().lower()
    return cleaned.replace(" ", "-")


def parse_csv(text):
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    return [field.strip() for field in rows[0]] if rows else []


def word_count(text):
    return len(text.split())
