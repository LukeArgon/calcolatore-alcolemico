from datetime import datetime, time, timezone
from zoneinfo import ZoneInfo

import pytest

from drinks import Drink, day_label, resolve_time, user_timezone

ROME = ZoneInfo("Europe/Rome")


def rome(day, hour, minute=0, month=12, fold=0):
    return datetime(2026, month, day, hour, minute, tzinfo=ROME, fold=fold).astimezone(timezone.utc)


@pytest.mark.parametrize(
    "now, reference, clock, expected",
    [
        # Drink appena aggiunto, bevuto un'ora fa
        (rome(29, 22), rome(29, 22), time(21), rome(29, 21)),
        # Dopo mezzanotte: le 23:30 sono di ieri
        (rome(30, 1), rome(30, 1), time(23, 30), rome(29, 23, 30)),
        # ...e un drink di ieri si può spostare dopo mezzanotte
        (rome(30, 1), rome(29, 23, 30), time(0, 15), rome(30, 0, 15)),
        # Registrato la mattina dopo
        (rome(30, 10), rome(30, 10), time(20), rome(29, 20)),
        # Corretto il giorno dopo: resta la sera di ieri
        (rome(30, 23), rome(29, 22), time(21, 30), rome(29, 21, 30)),
        (rome(30, 20), rome(29, 23), time(23, 30), rome(29, 23, 30)),
        # Minuto attuale
        (rome(29, 22), rome(29, 21), time(22), rome(29, 22)),
        # Ora futura: errore, non "ieri"
        (rome(29, 23), rome(29, 23), time(23, 30), None),
        (rome(29, 23), rome(29, 23), time(0, 30), None),
    ],
)
def test_resolve_time(now, reference, clock, expected):
    assert resolve_time(clock, reference, now, ROME) == expected


def test_repeated_hour_when_dst_ends():
    # 25 ottobre 2026: le 02:30 esistono due volte, vale la più vicina
    now = rome(25, 2, 40, month=10, fold=1)
    assert resolve_time(time(2, 30), now, now, ROME) == rome(25, 2, 30, month=10, fold=1)


def test_day_label_uses_the_user_timezone():
    now = rome(30, 0, 30)  # in UTC è ancora il 29
    assert day_label(rome(30, 0, 10), now, ROME) == "oggi"
    assert day_label(rome(29, 23, 50), now, ROME) == "ieri"
    assert day_label(rome(28, 23), now, ROME) == "28/12"


@pytest.mark.parametrize("name", [None, "", "Non/Esiste", "../etc"])
def test_unknown_timezone_falls_back_to_italy(name):
    assert user_timezone(name) == ROME


def test_drink_with_only_missing_quantities_counts_as_alcohol():
    now = rome(29, 22)
    assert Drink("Champagne", 0, now, ("Champagne",)).has_alcohol
    assert not Drink("Analcolico", 0, now).has_alcohol
