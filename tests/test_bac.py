import pytest

from bac import ZERO_LIMIT_CATEGORIES, assess, estimate_bac, legal_limit


@pytest.mark.parametrize("gender, expected", [("Maschio", 0.8403), ("Femmina", 1.0390)])
def test_widmark(gender, expected):
    # 40 g su 70 kg, nessuna ora trascorsa
    assert estimate_bac(40, 70, gender, 0) == pytest.approx(expected, abs=1e-4)


def test_elimination():
    assert estimate_bac(40, 70, "Maschio", 2) == pytest.approx(0.8403 - 0.30, abs=1e-4)


def test_never_negative():
    assert estimate_bac(10, 70, "Maschio", 12) == 0


@pytest.mark.parametrize("args", [(10, 0, "Maschio", 1), (-1, 70, "Maschio", 1), (10, 70, "Maschio", -1)])
def test_invalid_input(args):
    with pytest.raises(ValueError):
        estimate_bac(*args)


def test_limits():
    assert legal_limit([]) == 0.5
    for category in ZERO_LIMIT_CATEGORIES:
        assert legal_limit([category]) == 0


@pytest.mark.parametrize(
    "bac, alcohol_g, limit, expected",
    [
        (0, 0, 0.5, "no_alcohol"),
        (0, 0, 0, "no_alcohol"),
        (0.5, 30, 0.5, "under"),  # l'illecito scatta sopra 0,5, non a 0,5
        (0.51, 30, 0.5, "over"),
        (0, 10, 0.5, "estimated_zero"),
        (0.2, 10, 0, "zero_limit"),
        (0, 10, 0, "zero_limit"),  # stima zero ma ha bevuto
    ],
)
def test_assess(bac, alcohol_g, limit, expected):
    assert assess(bac, alcohol_g, limit) == expected
