import sys
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from alcohol import grams_of_alcohol


def test_birra_330_ml_al_5_percento():
    assert grams_of_alcohol(330, 0.05) == pytest.approx(13.02, abs=0.01)


@pytest.fixture
def app(monkeypatch):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
    return at


def totale(at):
    return sum(d.grams for d in at.session_state.drinks)


def scegli(at, tipo):
    radio = at.radio[0]
    return radio.set_value(next(o for o in radio.options if tipo in o)).run()


def campo(at, etichetta):
    return next(n for n in at.number_input if n.label == etichetta)


def aggiungi(at):
    next(b for b in at.button if b.label == "Aggiungi bevanda").click().run()
    assert not at.exception


@pytest.mark.parametrize(
    "tipo, ml, gradi, grammi",
    [("Birra", 330, 5.0, 13.02), ("Vino", 125, 12.0, 11.835), ("Superalcolico", 40, 40.0, 12.624)],
)
def test_valori_predefiniti(app, tipo, ml, gradi, grammi):
    scegli(app, tipo)
    assert campo(app, "Quantità (ml)").value == ml
    assert campo(app, "Gradazione (% vol)").value == gradi
    aggiungi(app)
    assert totale(app) == pytest.approx(grammi, abs=0.01)
    assert len(app.session_state.drinks) == 1
    assert app.session_state.drinks[0].name == f"{tipo} {ml} ml, {gradi:.1f}%".replace(".", ",")


def test_valori_modificati_si_sommano(app):
    campo(app, "Quantità (ml)").set_value(500)
    campo(app, "Gradazione (% vol)").set_value(8.0)
    aggiungi(app)
    aggiungi(app)
    assert totale(app) == pytest.approx(2 * 500 * 0.08 * 0.789)
    assert len(app.session_state.drinks) == 2
    assert app.metric[0].value == "2"
    assert app.metric[1].value == "63,1"


def test_drink_personalizzato(app):
    scegli(app, "Personalizzato")
    app.text_input[0].set_value("Spritz")
    campo(app, "Quantità (ml)").set_value(180)
    campo(app, "Gradazione (% vol)").set_value(11.0)
    aggiungi(app)
    assert totale(app) == pytest.approx(180 * 0.11 * 0.789)
    assert len(app.session_state.drinks) == 1
    assert app.session_state.drinks[0].name == "Spritz 180 ml, 11,0%"
