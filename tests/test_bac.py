from datetime import datetime, timedelta, timezone

import pytest

from bac import ZERO_LIMIT_CATEGORIES, assess, estimate_bac, legal_limit


START = datetime(2026, 12, 29, 20, 0, tzinfo=timezone.utc)


def after(hours):
    return START + timedelta(hours=hours)


def bac(doses, hours, weight=70, gender="Maschio"):
    """Tasso dopo `hours` ore; le dosi sono (ore dall'inizio, grammi)."""
    return estimate_bac([(after(h), g) for h, g in doses], weight, gender, after(hours))


@pytest.mark.parametrize("gender, expected", [("Maschio", 0.8403), ("Femmina", 1.0390)])
def test_widmark(gender, expected):
    # 40 g su 70 kg, nessuna ora trascorsa
    assert bac([(0, 40)], 0, gender=gender) == pytest.approx(expected, abs=1e-4)


def test_elimination():
    assert bac([(0, 40)], 2) == pytest.approx(0.8403 - 0.30, abs=1e-4)


def test_never_negative():
    assert bac([(0, 10)], 12) == 0


def test_no_drinks():
    assert bac([], 5) == 0


def test_pause_at_zero_does_not_lower_the_next_drink():
    # 10 g si smaltiscono in circa 1,4 ore: dopo 8 ore conta solo il secondo drink.
    # Contando le ore dal primo drink il risultato sarebbe zero.
    assert bac([(0, 10), (8, 20)], 8) == pytest.approx(bac([(8, 20)], 8))
    assert bac([(0, 10), (8, 20)], 8) > 0.4


def test_close_drinks_add_up():
    assert bac([(0, 40), (1, 40)], 3) == pytest.approx(2 * 0.8403 - 0.45, abs=1e-3)


def test_order_does_not_matter_and_future_drinks_do_not_count():
    assert bac([(8, 20), (0, 10)], 9) == bac([(0, 10), (8, 20)], 9)
    assert bac([(0, 40), (5, 40)], 2) == bac([(0, 40)], 2)


@pytest.mark.parametrize("weight, grams", [(0, 10), (70, -1)])
def test_invalid_input(weight, grams):
    with pytest.raises(ValueError):
        bac([(0, grams)], 1, weight=weight)


def test_limits():
    assert legal_limit([]) == 0.5
    for category in ZERO_LIMIT_CATEGORIES:
        assert legal_limit([category]) == 0


@pytest.mark.parametrize(
    "bac, has_drunk, limit, expected",
    [
        (0, False, 0.5, "no_alcohol"),
        (0, False, 0, "no_alcohol"),
        (0.5, True, 0.5, "under"),  # l'illecito scatta sopra 0,5, non a 0,5
        (0.51, True, 0.5, "over"),
        (0, True, 0.5, "estimated_zero"),
        (0.2, True, 0, "zero_limit"),
        (0, True, 0, "zero_limit"),  # stima zero ma ha bevuto
    ],
)
def test_assess(bac, has_drunk, limit, expected):
    assert assess(bac, has_drunk, limit) == expected
