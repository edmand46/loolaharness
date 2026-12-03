"""Text helpers."""

import csv
import io
import re


def slugify(text):
    cleaned = re.sub(r"[^a-zA-Z0-9 ]", "", text)
    return cleaned.strip().lower().replace(" ", "-")


def parse_csv(text):
    return [part.strip() for part in next(csv.reader(io.StringIO(text)))]


def word_count(text):
    return len(re.findall(r"\w+", text))
