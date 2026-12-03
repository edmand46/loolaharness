"""Text helpers."""

import csv
import io
import re


def slugify(text):
    cleaned = re.sub(r"[^a-z0-9 ]", "", text.lower())
    return "-".join(cleaned.split())


def parse_csv(text):
    if not text:
        return []
    return [part.strip() for part in next(csv.reader(io.StringIO(text)))]


def word_count(text):
    return len(re.findall(r"\w+", text))
