"""Text helpers."""

import csv
import re


def slugify(text):
    cleaned = re.sub(r"[^a-zA-Z0-9 ]", "", text).lower()
    return re.sub(r"\s+", "-", cleaned.strip())


def parse_csv(text):
    return [part.strip() for part in next(csv.reader([text]))]


def word_count(text):
    return len(re.findall(r"\b\w+\b", text))
