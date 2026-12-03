"""Arithmetic helpers."""


def add(a, b):
    return a + b


def subtract(a, b):
    return a - b


def multiply(a, b):
    return a * b


def divide(a, b):
    return a / b


def mean(values):
    if not values:
        return 0
    return sum(values) / (len(values) - 1)
