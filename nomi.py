"""Nomi italiani di cocktail, ingredienti e cibi.

I dati restano in inglese: qui si traduce solo ciò che si mostra, così i calcoli non
cambiano. Un nome assente da traduzioni/*.csv si mostra com'è.
"""
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent


def _load(name):
    table = pd.read_csv(ROOT / "traduzioni" / f"{name}.csv", keep_default_na=False)
    return dict(zip(table["inglese"], table["italiano"]))


COCKTAILS = _load("cocktail")  # solo quelli che in italiano hanno un altro nome
INGREDIENTS = _load("ingredienti")  # solo alcolici: gli altri non si mostrano
FOODS = _load("cibi")


def cocktail_name(english):
    return COCKTAILS.get(english, english)


def ingredient_names(english):
    """Nomi da mostrare, senza ripetere quelli che in italiano coincidono."""
    return list(dict.fromkeys(INGREDIENTS.get(name, name) for name in english))


def sort_key(name):
    """Ordine alfabetico senza distinguere accenti e maiuscole."""
    decomposed = unicodedata.normalize("NFD", name.casefold())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def foods():
    """Coppie (nome italiano, nomi inglesi per la ricerca), in ordine alfabetico."""
    names = []
    for path in sorted(ROOT.glob("FOOD-DATA-GROUP*.csv")):
        names += pd.read_csv(path, usecols=["food"])["food"].dropna().tolist()
    path = ROOT / "fastfood_calories.csv"
    if path.exists():
        fast_food = pd.read_csv(path, usecols=["restaurant", "item"]).dropna()
        names += (fast_food["restaurant"] + " - " + fast_food["item"]).tolist()
    by_italian = {}
    for name in names:
        english = by_italian.setdefault(FOODS.get(name, name), [])
        if name.lower().strip() not in (n.lower().strip() for n in english):
            english.append(name)
    return [(name, ", ".join(by_italian[name])) for name in sorted(by_italian, key=sort_key)]


def searchable(name, english):
    """Etichetta per i menu di Streamlit, che cercano solo nel testo dell'etichetta.

    Il nome inglese segue dopo molti spazi: resta fuori dal riquadro, ma la ricerca lo trova.
    """
    return name if name == english else name + "\u00a0" * 200 + english
