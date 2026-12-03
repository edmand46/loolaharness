"""Text helpers."""

import csv
import re


def slugify(text):
    cleaned = re.sub(r"[^a-zA-Z0-9]+", " ", text).strip().lower()
    return cleaned.replace(" ", "-")


def parse_csv(text):
    if not text.strip():
        return []
    return [part.strip() for part in next(csv.reader([text]))]


def word_count(text):
    return len(text.split())
