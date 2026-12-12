from solution import unique


def test_repeated():
    assert unique([1, 2, 1, 3, 2]) == [1, 2, 3]
