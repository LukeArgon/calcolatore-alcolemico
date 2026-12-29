"""Prove sull'app vera: il risultato deve seguire sempre i dati attuali."""
from datetime import datetime, timedelta, timezone
import re
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from streamlit.testing.v1 import AppTest

from bac import ZERO_LIMIT_CATEGORIES, estimate_bac
from drinks import Drink

ROOT = Path(__file__).parent.parent
ROME = ZoneInfo("Europe/Rome")  # fuso usato quando il browser non lo comunica


@pytest.fixture
def app(monkeypatch):
    monkeypatch.chdir(ROOT)
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=60).run()
    assert not at.exception
    return at


def shown(at):
    assert not at.exception
    sign = next(m.value for m in at.markdown if "sn-value" in m.value)
    return re.search(r'sn-value">([\d,]+)', sign).group(1)


def expected(at, weight=70, gender="Maschio"):
    doses = [(d.at, d.grams) for d in at.session_state.drinks]
    return f"{estimate_bac(doses, weight, gender, datetime.now(timezone.utc)):.2f}".replace(".", ",")


def move_back(at, index, **delta):
    """Corregge l'ora del drink come farebbe l'utente, scrivendo solo HH:MM."""
    drink = at.session_state.drinks[index]
    clock = (drink.at - timedelta(**delta)).astimezone(ROME).time().replace(second=0, microsecond=0)
    at.time_input(key=f"time_{drink.id}").set_value(clock).run()
    assert not at.exception


def click(at, text):
    next(b for b in at.button if text in b.label).click()
    return at.run()


def widget(widgets, text):
    return next(w for w in widgets if text in w.label)


def add_drink(at):
    widget(at.selectbox, "Cocktail").select("Negroni").run()
    return click(at, "Aggiungi cocktail")


def test_result_follows_every_input(app):
    seen = [shown(app)]

    def check(**profile):
        assert shown(app) == expected(app, **profile)
        assert shown(app) != seen[-1]
        seen.append(shown(app))

    add_drink(app)
    check()
    add_drink(app)
    check()
    widget(app.number_input, "Peso").set_value(50).run()
    check(weight=50)
    widget(app.selectbox, "Sesso").select("Femmina").run()
    check(weight=50, gender="Femmina")
    move_back(app, 0, hours=3)
    check(weight=50, gender="Femmina")
    click(app, "Togli")
    check(weight=50, gender="Femmina")


def test_reset_clears_result(app):
    add_drink(app)
    click(app, "Azzera")
    assert shown(app) == "0,00"
    assert not app.time_input
    assert any("Nessun alcol" in i.value for i in app.info)


def test_food_does_not_lower_result(app):
    add_drink(app)
    before = shown(app)
    food = widget(app.selectbox, "Cibo")
    food.select(food.options[0]).run()
    click(app, "Aggiungi cibo")
    assert any(text.startswith("Cibo:") for _, text in app.session_state.log)
    assert shown(app) == before


def test_zero_limit_driver(app):
    add_drink(app)
    assert not app.error
    app.multiselect[0].select(ZERO_LIMIT_CATEGORIES[0]).run()
    assert any("limite è zero" in e.value for e in app.error)
    move_back(app, 0, hours=17)
    assert shown(app) == "0,00"
    assert any("limite è zero" in e.value for e in app.error)


def test_estimate_notice_always_visible(app):
    assert any("non usarla per decidere se guidare" in w.value for w in app.warning)


def test_long_pause_does_not_lower_the_second_drink(app):
    add_drink(app)
    only_one = shown(app)
    add_drink(app)
    move_back(app, 0, hours=17)
    assert shown(app) == only_one


def test_future_time_is_refused(app):
    add_drink(app)
    before = app.session_state.drinks[0].at
    move_back(app, 0, hours=-2)
    assert app.session_state.drinks[0].at == before
    assert app.time_input[0].value == before.astimezone(ROME).time().replace(second=0, microsecond=0)
    assert any("non sono ancora passate" in e.value for e in app.error)
    app.run()
    assert not app.error


def test_zero_limit_with_unknown_quantity(app):
    # Un cocktail senza quantità vale 0 g, ma chi ha il limite zero ha comunque bevuto
    app.session_state.drinks.append(Drink("Mimosa", 0.0, datetime.now(timezone.utc), ("Champagne",)))
    app.multiselect[0].select(ZERO_LIMIT_CATEGORIES[0]).run()
    assert any("limite è zero" in e.value for e in app.error)


def test_incomplete_estimate_shown_with_result(app):
    widget(app.selectbox, "Cocktail").select("Mimosa").run()
    click(app, "Aggiungi cocktail")
    widget(app.selectbox, "Cocktail").select("Negroni").run()
    assert any("Stima incompleta" in w.value and "Mimosa" in w.value for w in app.warning)


def test_drink_name_cannot_inject_html(app):
    radio = app.radio[0]
    radio.set_value(next(o for o in radio.options if "Personalizzato" in o)).run()
    app.text_input[0].set_value("<img src=x>")
    click(app, "Aggiungi bevanda")
    history = next(m.value for m in app.markdown if "sn-log" in m.value)
    assert "&lt;img" in history and "<img" not in history
