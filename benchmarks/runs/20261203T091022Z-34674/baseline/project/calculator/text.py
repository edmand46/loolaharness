"""Text helpers."""

import csv
import re


def slugify(text):
    cleaned = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return cleaned.strip("-")


def parse_csv(text):
    return [part.strip() for part in next(csv.reader([text]))]


def word_count(text):
    return len(text.split())
