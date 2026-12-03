"""Text helpers."""

import csv
import re


def slugify(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def parse_csv(text):
    reader = csv.reader([text])
    return [field.strip() for field in next(reader)]


def word_count(text):
    return len(re.findall(r"\w+", text))
