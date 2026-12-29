"""Codici a barre: estrazione da Open Food Facts e ricerca nell'app Android."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "android"))

from aggiorna_prodotti import OUT, extract, normalize_code, package_ml, product_name, strength

CODES = {
    "8001435500013": "8001435500013",
    "80067955": "80067955",
    "0000080067955": "80067955",
    "012000161155": "0012000161155",  # UPC-A
    "8001435500014": None,
    "123": None,
    "": None,
    "abc": None,
}


@pytest.fixture(scope="module")
def android():
    if shutil.which("node") is None:
        pytest.skip("serve Node.js")
    subprocess.run([sys.executable, ROOT / "android/genera_dati.py"], check=True)

    def run(cases):
        out = subprocess.run(["node", ROOT / "android/prova_calcoli.js"], input=json.dumps(cases),
                             capture_output=True, text=True, check=True)
        return json.loads(out.stdout)

    return run


def row(**changes):
    return {"code": "8001435500013", "product_name": "Birra", "brands": "Moretti", "quantity": "66 cl",
            "product_quantity": "660", "alcohol_100g": "4.6", "categories_tags": "en:beers",
            "countries_tags": "en:france", **changes}


def test_codes_are_normalized_like_in_the_app(android):
    assert {code: normalize_code(code) for code in CODES} == CODES
    assert android([["normalizzaCodice", code] for code in CODES]) == list(CODES.values())


def test_suspicious_values_stay_empty():
    assert [strength(v, True) for v in ("4.6", "5", "", "0", "1.36363636363636", "40")] == ["4.6", "5", "", "", "", ""]
    assert strength("40", False) == "40"
    assert package_ml("66 cl", "660.0", True) == "660"
    # Confezioni multiple, pesi e unità sbagliate
    for quantity, value in (("6 x 33 cl", "1980"), ("6x330ml", "1980"), ("33ML", "33"), ("500 g", "500"), ("", ""), ("5 l", "5000")):
        assert package_ml(quantity, value, True) == ""


def test_names_include_the_brand_once():
    assert product_name("Birra", "Heineken, Ichnusa") == "Birra Heineken, Ichnusa"
    assert product_name("Birra Moretti  IPA", "Moretti") == "Birra Moretti IPA"
    assert product_name("", "") == ""


def test_only_beers_and_italian_alcohol_are_kept():
    wine = {"categories_tags": "en:alcoholic-beverages,en:wines"}
    assert extract([row()]) == {"8001435500013": ("Birra Moretti", "660", "4.6", "b")}
    assert extract([row(**wine)]) == {}
    assert extract([row(**wine, countries_tags="en:italy")])["8001435500013"][3] == ""
    assert extract([row(categories_tags="en:chocolates", countries_tags="en:italy")]) == {}


def test_every_product_is_found_in_the_app(android):
    lines = [line.split("\t") for line in OUT.read_text(encoding="utf-8").splitlines()]
    assert len(lines) > 10_000 and all(len(line) == 5 for line in lines)
    sample = lines[::50] + [lines[0], lines[-1]]
    assert android([["cercaProdotto", line[0]] for line in sample]) == [
        {"nome": name, "ml": int(ml) if ml else None, "gradi": float(abv) if abv else None, "birra": beer == "b"}
        for _, name, ml, abv, beer in sample
    ]
    assert android([["cercaProdotto", "0000000000000"]]) == [None]
