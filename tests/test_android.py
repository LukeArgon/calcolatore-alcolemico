"""L'app Android deve dare gli stessi risultati di quella Python."""
import json
import os
import random
import shutil
import subprocess
import sys
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import pytest

from alcohol import grams_of_alcohol
from bac import ZERO_LIMIT_CATEGORIES, assess, estimate_bac, legal_limit
from cocktails import estimate_cocktail
from drinks import day_label, resolve_time
from nomi import cocktail_name, ingredient_names
from ui import number

ROOT = Path(__file__).resolve().parent.parent
GENERATED = ROOT / "android/app/src/main/assets/generati/dati.js"
ZONES = ["Europe/Rome", "America/New_York", "Asia/Kolkata", "Australia/Lord_Howe"]

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="serve Node.js")


@pytest.fixture(scope="module", autouse=True)
def generated():
    subprocess.run([sys.executable, ROOT / "android/genera_dati.py"], check=True)


def android(cases, zone="Europe/Rome"):
    out = subprocess.run(
        ["node", ROOT / "android/prova_calcoli.js"], input=json.dumps(cases), env={**os.environ, "TZ": zone},
        capture_output=True, text=True, check=True,
    )
    return json.loads(out.stdout)


def ms(moment):
    return round(moment.timestamp() * 1000)


def utc(milliseconds):
    return datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(milliseconds=milliseconds)


def test_every_cocktail_matches():
    data = pd.read_csv(ROOT / "data_cocktails.csv")
    shown = json.loads(GENERATED.read_text(encoding="utf-8").removeprefix("var DATI = ").rstrip(";\n"))["cocktail"]
    assert sorted(english for *_, english in shown) == sorted(data["strDrink"].unique())
    for name, grams, missing, english in shown:
        estimate = estimate_cocktail(data[data["strDrink"] == english])
        assert (name, grams, missing) == (cocktail_name(english), estimate.grams, ingredient_names(estimate.missing))
    assert any(missing for _, _, missing, _ in shown)


def test_bac_matches_on_random_evenings():
    rng = random.Random(1)
    start = ms(datetime(2026, 12, 29, 19, tzinfo=timezone.utc))
    cases, expected = [], []
    for _ in range(2000):
        doses = [
            [start + rng.randrange(0, 20 * 3600_000), rng.choice([0, 13.02, rng.uniform(0, 60)])]
            for _ in range(rng.randrange(0, 9))
        ]
        weight, gender = rng.randrange(40, 151), rng.choice(["Maschio", "Femmina"])
        when = start + rng.randrange(0, 30 * 3600_000)
        cases.append(["stimaTasso", doses, weight, gender, when])
        expected.append(estimate_bac([(utc(t), g) for t, g in doses], weight, gender, utc(when)))
    assert android(cases) == pytest.approx(expected, abs=1e-9)
    assert sum(e > 0 for e in expected) > 300


def test_limits_and_outcomes_match():
    cases = [["limiteLegale", c] for c in ([], ZERO_LIMIT_CATEGORIES[:1], ZERO_LIMIT_CATEGORIES)]
    expected = [legal_limit(c[1]) for c in cases]
    for bac in (0, 0.2, 0.5, 0.51, 3):
        for drunk in (True, False):
            for limit in (0, 0.5):
                cases.append(["valuta", bac, drunk, limit])
                expected.append(assess(bac, drunk, limit))
    cases += [
        ["haAlcol", {"grammi": 0, "mancanti": ["Champagne"]}],
        ["haAlcol", {"grammi": 0, "mancanti": []}],
        ["haAlcol", {"grammi": 1, "mancanti": []}],
    ]
    assert android(cases) == expected + [True, False, True]


@pytest.mark.parametrize("zone", ZONES)
def test_times_match_across_midnight_and_clock_changes(zone):
    rng = random.Random(zone)
    tz = ZoneInfo(zone)
    around = [datetime(2026, 12, 29, 23), datetime(2026, 3, 29, 2), datetime(2026, 10, 25, 2),
              datetime(2026, 3, 8, 2), datetime(2026, 11, 1, 1), datetime(2026, 4, 5, 2), datetime(2026, 10, 4, 2)]
    cases, expected = [], []
    for _ in range(3000):
        now = ms(rng.choice(around).replace(tzinfo=tz)) + rng.randrange(-30 * 3600_000, 30 * 3600_000)
        reference = now - rng.choice([0, rng.randrange(0, 40 * 3600_000)])
        clock = time(rng.randrange(24), rng.randrange(60))
        moment = resolve_time(clock, utc(reference), utc(now), tz)
        cases.append(["risolviOra", clock.hour, clock.minute, reference, now])
        expected.append(None if moment is None else ms(moment))
        cases.append(["etichettaGiorno", reference, now])
        expected.append(day_label(utc(reference), utc(now), tz))
        cases.append(["oraLocale", reference])
        expected.append(f"{utc(reference).astimezone(tz):%H:%M}")
    assert android(cases, zone) == expected
    assert None in expected


def test_numbers_and_grams_match():
    rng = random.Random(2)
    values = [i / 16 for i in range(200)] + [i / 200 for i in range(400)] + [rng.uniform(0, 99) for _ in range(2000)]
    cases = [["numero", v, d] for v in values for d in (1, 2)]
    expected = [number(v, d) for v in values for d in (1, 2)]
    assert android(cases) == expected
    drinks = [(ml, abv) for ml in (1, 40, 125, 330, 2000) for abv in (0.1, 4.7, 5.0, 12.0, 40.0, 100.0)]
    assert android([["grammiAlcol", ml, abv / 100] for ml, abv in drinks]) == [
        grams_of_alcohol(ml, abv / 100) for ml, abv in drinks
    ]
