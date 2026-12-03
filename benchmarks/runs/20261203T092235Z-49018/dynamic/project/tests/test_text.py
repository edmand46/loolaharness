from calculator import parse_csv, slugify, word_count


def test_slugify():
    assert slugify("Hello World 42") == "hello-world-42"


def test_parse_csv_with_quoted_fields():
    assert parse_csv('a,"b,c",d') == ["a", "b,c", "d"]


def test_word_count():
    assert word_count("Hello, world!") == 2
