from solution import mean


def test_empty():
    assert mean([]) == 0


def test_fraction():
    assert mean([1, 2]) == 1.5


def test_integer():
    assert mean([4]) == 4
