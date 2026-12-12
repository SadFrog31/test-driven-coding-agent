from solution import clamp


def test_low():
    assert clamp(-2, 0, 4) == 0


def test_high():
    assert clamp(6, 0, 4) == 4
