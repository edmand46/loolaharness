from calculator import add, divide, mean, multiply, subtract


def test_add():
    assert add(2, 3) == 5


def test_subtract_and_multiply():
    assert subtract(5, 3) == 2
    assert multiply(4, 3) == 12


def test_divide():
    assert divide(6, 3) == 2


def test_divide_by_zero_returns_none():
    assert divide(1, 0) is None


def test_mean():
    assert mean([1, 2, 3]) == 2
    assert mean([10]) == 10
    assert mean([]) == 0
