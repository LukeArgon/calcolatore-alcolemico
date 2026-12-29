"""Prepara i dati dell'app Android partendo da quelli e dal codice dell'app Streamlit.

Costanti, limiti e grammi dei cocktail li calcola il codice Python: così le due app
non possono avere numeri diversi. I file generati non si salvano nel repository.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "android/app/src/main/assets/generati"
sys.path.insert(0, str(ROOT))

import pandas as pd

from alcohol import ETHANOL_DENSITY_G_PER_ML
from bac import ELIMINATION_RATE, STANDARD_LIMIT, WIDMARK_R, ZERO_LIMIT, ZERO_LIMIT_CATEGORIES
from cocktails import estimate_cocktail
from drinks import FUTURE_MARGIN
from nomi import cocktail_name, foods, ingredient_names, sort_key
from ui import SCALE_MAX


def cocktails():
    """Nome italiano, grammi, ingredienti senza quantità, nome inglese per la ricerca."""
    data = pd.read_csv(ROOT / "data_cocktails.csv")
    result = []
    for name in sorted(data["strDrink"].unique(), key=lambda n: sort_key(cocktail_name(n))):
        estimate = estimate_cocktail(data[data["strDrink"] == name])
        result.append([cocktail_name(name), float(estimate.grams), ingredient_names(estimate.missing), name])
    return result


def data():
    return {
        "densita": ETHANOL_DENSITY_G_PER_ML,
        "widmark": WIDMARK_R,
        "eliminazione": ELIMINATION_RATE,
        "limite": STANDARD_LIMIT,
        "limiteZero": ZERO_LIMIT,
        "categorieLimiteZero": ZERO_LIMIT_CATEGORIES,
        "margineFuturoMs": FUTURE_MARGIN.total_seconds() * 1000,
        "fondoScala": SCALE_MAX,
        "cocktail": cocktails(),
        "cibi": foods(),
    }


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    content = data()
    text = json.dumps(content, ensure_ascii=False, allow_nan=False)
    (OUT / "dati.js").write_text(f"var DATI = {text};\n", encoding="utf-8")
    products = (ROOT / "android/prodotti.tsv").read_text(encoding="utf-8")
    (OUT / "prodotti.js").write_text(f"var PRODOTTI = {json.dumps(chr(10) + products, ensure_ascii=False)};\n", encoding="utf-8")
    for name in ("overpass.woff2", "overpass-LICENSE.txt"):
        shutil.copy(ROOT / "static" / name, OUT / name)
    print(f"{len(content['cocktail'])} cocktail, {len(content['cibi'])} cibi, {products.count(chr(10))} prodotti")
