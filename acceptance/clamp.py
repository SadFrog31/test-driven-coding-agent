from solution import clamp


def test_interval():
    assert clamp(-7, -4, -2) == -4
    assert clamp(3, 2, 5) == 3
