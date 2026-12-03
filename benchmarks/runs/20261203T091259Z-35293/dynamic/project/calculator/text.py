"""Text helpers."""

import re


def slugify(text):
    cleaned = re.sub(r"[^a-zA-Z ]", "", text)
    return cleaned.strip().replace(" ", "-")


def parse_csv(text):
    return [part.strip() for part in text.split(",")]


def word_count(text):
    return len(text)
