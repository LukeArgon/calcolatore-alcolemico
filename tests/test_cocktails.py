from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from alcohol import grams_of_alcohol
from cocktails import ABV_BY_TYPE, estimate_cocktail

ROOT = Path(__file__).resolve().parent.parent
DATA = pd.read_csv(ROOT / "data_cocktails.csv")


def estimate(name):
    rows = DATA[DATA["strDrink"] == name]
    assert not rows.empty
    return estimate_cocktail(rows)


def ingredients(*rows):
    return pd.DataFrame(rows, columns=["strIngredients", "Alc_type", "Value_ml"])


def test_formula():
    assert grams_of_alcohol(100, 0.40) == pytest.approx(31.56)


@pytest.mark.parametrize("name, grams", [("Screwdriver", 19), ("Mojito", 24)])
def test_known_cocktails(name, grams):
    result = estimate(name)
    assert result.grams == pytest.approx(grams, abs=0.5)
    assert result.is_complete


def test_non_alcoholic_ingredients_do_not_count():
    result = estimate_cocktail(ingredients(("Orange Juice", None, 200), ("Soda Water", None, None)))
    assert result.grams == 0
    assert result.is_complete


def test_missing_volume_is_reported_and_the_rest_still_counts():
    result = estimate_cocktail(ingredients(("Gin", "Gin", 50), ("Champagne", "Champagne", None)))
    assert result.grams == pytest.approx(50 * 0.40 * 0.789)
    assert result.missing == ["Champagne"]


def test_unknown_type_is_reported():
    assert estimate_cocktail(ingredients(("Sake", "Sake", 50))).missing == ["Sake"]


def test_every_type_in_the_data_has_an_abv():
    assert set(DATA["Alc_type"].dropna()) == set(ABV_BY_TYPE)


@pytest.fixture
def app(monkeypatch):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    assert not at.exception
    return at


def incomplete_warnings(app):
    """Avvisi sulle quantità mancanti, senza quello fisso sulla guida."""
    return [w.value for w in app.warning if "mancanti" in w.value or "incompleta" in w.value]


def select_cocktail(app, name):
    next(s for s in app.selectbox if "Cocktail" in s.label).select(name).run()


def add_cocktail(app, name):
    select_cocktail(app, name)
    next(b for b in app.button if "Aggiungi cocktail" in b.label).click().run()
    assert not app.exception


def test_app_adds_complete_cocktail_without_warning(app):
    add_cocktail(app, "Screwdriver")
    assert app.session_state.drinks[0].grams == pytest.approx(18.9, abs=0.1)
    assert not incomplete_warnings(app)


def test_app_keeps_warning_until_reset(app):
    add_cocktail(app, "Mimosa")
    select_cocktail(app, "Screwdriver")
    assert any("Mimosa" in text for text in incomplete_warnings(app))
    assert any("stima incompleta" in m.value for m in app.markdown)

    next(b for b in app.button if "Azzera" in b.label).click().run()
    assert not incomplete_warnings(app)


@pytest.mark.parametrize(
    "name", ["Coffee Liqueur", "Erin Cream", "Anis", "Anisette", "Kummel", "St. Germain", "Sherry Cream"]
)
def test_liqueurs_are_marked_alcoholic(name):
    rows = DATA[DATA["strIngredients"] == name]
    assert not rows.empty
    assert rows["Alc_type"].notna().all()
