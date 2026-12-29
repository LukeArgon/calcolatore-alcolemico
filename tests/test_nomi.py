"""Nomi italiani: completi, senza doppioni e trovabili anche in inglese."""
from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from nomi import COCKTAILS, FOODS, INGREDIENTS, cocktail_name, foods, ingredient_names, sort_key

ROOT = Path(__file__).resolve().parent.parent
DATA = pd.read_csv(ROOT / "data_cocktails.csv")


def food_names():
    names = [n for p in ROOT.glob("FOOD-DATA-GROUP*.csv") for n in pd.read_csv(p)["food"]]
    fast_food = pd.read_csv(ROOT / "fastfood_calories.csv")
    return set(names) | set(fast_food["restaurant"] + " - " + fast_food["item"])


def test_every_shown_name_is_translated():
    assert food_names() == set(FOODS)
    assert set(DATA[DATA["Alc_type"].notna()]["strIngredients"]) == set(INGREDIENTS)
    assert set(COCKTAILS) <= set(DATA["strDrink"])
    for table in (COCKTAILS, FOODS, INGREDIENTS):
        assert all(name and name == name.strip() for name in table.values())


def test_cocktails_stay_distinct():
    names = [cocktail_name(n).casefold() for n in DATA["strDrink"].unique()]
    assert len(names) == len(set(names))


def test_international_names_do_not_change():
    assert [cocktail_name(n) for n in ("Mojito", "Screwdriver", "Negroni")] == ["Mojito", "Screwdriver", "Negroni"]
    assert cocktail_name("Mulled Wine") == "Vin brulé"


def test_foods_are_sorted_and_keep_every_english_name():
    listed = foods()
    names = [name for name, _ in listed]
    assert names == sorted(set(names), key=sort_key)
    english = " | ".join(text for _, text in listed).lower()
    assert all(name.lower().strip() in english for name in food_names())
    assert dict(listed)["Petto di pollo crudo"] == "chicken breast raw"


def test_same_ingredient_is_listed_once():
    assert ingredient_names(["Sweet Vermouth", "Gin", "Sweet Vermouth Red"]) == ["Vermouth rosso", "Gin"]


@pytest.fixture
def app(monkeypatch):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
    return at


def test_app_records_italian_names(app):
    next(s for s in app.selectbox if s.label == "Cocktail").select("Mulled Wine").run()
    next(b for b in app.button if b.label == "Aggiungi cocktail").click().run()
    next(s for s in app.selectbox if s.label == "Cibo").select("Petto di pollo crudo").run()
    next(b for b in app.button if b.label == "Aggiungi cibo").click().run()
    assert not app.exception
    assert app.session_state.drinks[0].name == "Vin brulé"
    assert app.session_state.log[-1][1] == "Cibo: Petto di pollo crudo"
