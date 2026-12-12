from solution import unique


def test_order():
    assert unique([3, 1, 3]) == [3, 1]


def test_empty():
    assert unique([]) == []
