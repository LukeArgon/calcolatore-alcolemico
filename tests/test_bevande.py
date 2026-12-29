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


def scegli(at, tipo):
    radio = at.radio[0]
    return radio.set_value(next(o for o in radio.options if tipo in o)).run()


def campo(at, etichetta):
    return next(n for n in at.number_input if n.label == etichetta)


def aggiungi(at):
    next(b for b in at.button if b.label == "➕ Aggiungi Bevanda").click().run()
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
    assert app.session_state.total_alc_g == pytest.approx(grammi, abs=0.01)
    assert app.session_state.num_drinks == 1
    assert app.session_state.log == [f"Drink: {tipo} {ml} ml, {gradi:.1f}% (+{grammi:.1f}g)"]


def test_valori_modificati_si_sommano(app):
    campo(app, "Quantità (ml)").set_value(500)
    campo(app, "Gradazione (% vol)").set_value(8.0)
    aggiungi(app)
    aggiungi(app)
    assert app.session_state.total_alc_g == pytest.approx(2 * 500 * 0.08 * 0.789)
    assert app.session_state.num_drinks == 2
    assert app.metric[0].value == "2"
    assert app.metric[1].value == "63.1"


def test_drink_personalizzato(app):
    scegli(app, "Personalizzato")
    app.text_input[0].set_value("Cibo: Spritz")
    campo(app, "Quantità (ml)").set_value(180)
    campo(app, "Gradazione (% vol)").set_value(11.0)
    aggiungi(app)
    assert app.session_state.total_alc_g == pytest.approx(180 * 0.11 * 0.789)
    assert app.session_state.num_drinks == 1
    # Il nome non deve attivare il bonus cibo, che cerca "Cibo:" nella cronologia
    assert "Cibo:" not in app.session_state.log[0]
    assert "Spritz 180 ml, 11.0%" in app.session_state.log[0]
