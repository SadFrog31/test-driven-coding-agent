from solution import mean


def test_negative():
    assert mean([-1, -3, -4]) == -8 / 3
