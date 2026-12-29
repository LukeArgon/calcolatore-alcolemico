from datetime import datetime, timezone
import glob
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from alcohol import grams_of_alcohol
from bac import ZERO_LIMIT_CATEGORIES, assess, estimate_bac, legal_limit
from cocktails import estimate_cocktail
from drinks import Drink, day_label, resolve_time, user_timezone
from ui import activity_list, number, result_sign

# --- CONFIGURAZIONE PAGINA ---
st.set_page_config(page_title="SafeNight: alcol e idratazione", page_icon=":material/shield:", layout="wide")
st.html(Path(__file__).with_name("style.css"))

# --- BEVANDE RAPIDE: (ml, gradazione %) predefiniti, modificabili dall'utente ---
CUSTOM_DRINK = ":material/edit: Personalizzato"
QUICK_DRINKS = {
    ":material/sports_bar: Birra": (330, 5.0),
    ":material/wine_bar: Vino": (125, 12.0),
    ":material/liquor: Superalcolico": (40, 40.0),
    CUSTOM_DRINK: (200, 10.0),
}

# --- CARICAMENTO DATI ---
@st.cache_data
def load_all_data():
    # Cocktail
    df_cocktails = pd.read_csv('data_cocktails.csv') if os.path.exists('data_cocktails.csv') else pd.DataFrame()
    # Cibo
    food_list = []
    for f in glob.glob('FOOD-DATA-GROUP*.csv'):
        temp_df = pd.read_csv(f, usecols=['food'])
        food_list.append(temp_df.rename(columns={'food': 'item_name'}))
    if os.path.exists('fastfood_calories.csv'):
        ff_df = pd.read_csv('fastfood_calories.csv', usecols=['restaurant', 'item'])
        ff_df['item_name'] = ff_df['restaurant'] + " - " + ff_df['item']
        food_list.append(ff_df[['item_name']])
    
    if food_list:
        full_food_df = pd.concat(food_list, ignore_index=True)
        full_food_df['clean'] = full_food_df['item_name'].str.lower().str.strip()
        full_food_df = full_food_df.drop_duplicates(subset=['clean']).sort_values('clean')
        final_food_list = full_food_df['item_name'].tolist()
    else:
        final_food_list = []
    return df_cocktails, final_food_list

db_cocktails, list_food = load_all_data()

# --- STATO DELLA SESSIONE (MEMORIA) ---
# I totali si ricavano da `drinks`: così correggere o togliere un drink aggiorna tutto.
if 'drinks' not in st.session_state: st.session_state.drinks = []
if 'water_glasses' not in st.session_state: st.session_state.water_glasses = 0
if 'pee_events' not in st.session_state: st.session_state.pee_events = 0
if 'log' not in st.session_state: st.session_state.log = []  # (istante, testo), drink esclusi

now = datetime.now(timezone.utc)
tz = user_timezone(st.context.timezone)
drinks = st.session_state.drinks


def add_log(text):
    st.session_state.log.append((now, text))


def change_time(drink, key):
    """Applica l'ora scelta; se è nel futuro il drink tiene quella di prima."""
    clock = st.session_state[key]
    moment = resolve_time(clock, drink.at, datetime.now(timezone.utc), tz)
    if moment is None:
        st.session_state.time_error = f"Le {clock:%H:%M} non sono ancora passate: l'ora di {drink.name} non è cambiata."
    else:
        drink.at = moment


def remove_drink(drink):
    st.session_state.drinks.remove(drink)


# --- STRUTTURA ---
# Il risultato sta in alto, ma si riempie alla fine: dipende dai campi più in basso.
st.title("SafeNight")
col_result, col_input = st.columns([5, 6], gap="large")
result_area = col_result.container(key="risultato")

with col_input:
    # --- CONSUMI ---
    st.header("Registra i consumi", anchor=False)
    with st.container(key="consumi"):
        tab_quick, tab_cocktail, tab_food = st.tabs(["Bevanda", "Cocktail", "Cibo"])

        # Birra, vino, superalcolico o drink personalizzato
        with tab_quick:
            drink_type = st.radio("Che cosa bevi?", list(QUICK_DRINKS), key="tipo_bevanda")
            default_ml, default_abv = QUICK_DRINKS[drink_type]
            drink_label = drink_type.split(" ", 1)[1]
            if drink_type == CUSTOM_DRINK:
                custom_name = st.text_input("Nome del drink (facoltativo)", max_chars=40)
                drink_label = custom_name.strip() or drink_label
            with st.container(horizontal=True):
                # Una chiave per tipo: cambiando bevanda tornano i suoi valori predefiniti
                drink_ml = st.number_input("Quantità (ml)", 1, 2000, default_ml, step=5, key=f"ml_{drink_type}")
                drink_abv = st.number_input("Gradazione (% vol)", 0.1, 100.0, default_abv, step=0.5, format="%.1f", key=f"abv_{drink_type}")
            if st.button("Aggiungi bevanda", type="primary", width="stretch"):
                drink_g = grams_of_alcohol(drink_ml, drink_abv / 100)
                drinks.append(Drink(f"{drink_label} {drink_ml} ml, {number(drink_abv)}%", drink_g, now))
                st.rerun()

        # Cocktail dal database
        with tab_cocktail:
            if db_cocktails.empty:
                st.info("L'elenco dei cocktail non è disponibile. Usa la scheda Bevanda.")
            else:
                drink_names = sorted(db_cocktails['strDrink'].unique().tolist())
                selected_drink = st.selectbox("Cocktail", drink_names, index=None, placeholder="Cerca un cocktail")
                if selected_drink:
                    estimate = estimate_cocktail(db_cocktails[db_cocktails['strDrink'] == selected_drink])
                    if not estimate.is_complete:
                        st.warning(
                            f"**Stima incompleta per {selected_drink}.** Manca la quantità in ml di "
                            f"{', '.join(estimate.missing)}. L'alcol reale è superiore ai {number(estimate.grams)} g calcolati."
                        )
                if st.button("Aggiungi cocktail", type="primary", width="stretch", disabled=not selected_drink):
                    drinks.append(Drink(selected_drink, estimate.grams, now, tuple(estimate.missing)))
                    st.rerun()

        # Cibo dal database
        with tab_food:
            if list_food:
                selected_food = st.selectbox("Cibo", list_food, index=None, placeholder="Cerca un cibo")
                st.caption("Il cibo resta nella cronologia, ma non abbassa il tasso stimato.")
                if st.button("Aggiungi cibo", type="primary", width="stretch", disabled=not selected_food):
                    add_log(f"Cibo: {selected_food}")
                    st.rerun()
            else:
                st.info("L'elenco dei cibi non è disponibile.")

    # --- ORA DI OGNI DRINK ---
    if drinks:
        st.header("I tuoi drink", anchor=False)
        with st.container(key="drink"):
            st.caption("Ogni drink prende l'ora in cui lo aggiungi. Se l'hai bevuto prima, correggila qui.")
            if 'time_error' in st.session_state:
                st.error(st.session_state.pop('time_error'))
            for drink in sorted(drinks, key=lambda d: d.at):
                with st.container(key=f"voce_{drink.id}", gap="small"):
                    st.text(
                        f"{drink.name} (almeno {number(drink.grams)} g, stima incompleta)" if drink.missing
                        else f"{drink.name} (+{number(drink.grams)} g)"
                    )
                    with st.container(horizontal=True, vertical_alignment="center"):
                        time_key = f"time_{drink.id}"
                        st.session_state[time_key] = drink.at.astimezone(tz).time().replace(second=0, microsecond=0, fold=0)
                        st.time_input(
                            f"Ora di {drink.name}", key=time_key, step=300, label_visibility="collapsed", width=130,
                            on_change=change_time, args=(drink, time_key),
                        )
                        st.markdown(day_label(drink.at, now, tz), width="stretch")
                        st.button("Togli", key=f"remove_{drink.id}", on_click=remove_drink, args=(drink,))

    # --- ACQUA E BAGNO ---
    st.header("Acqua e bagno", anchor=False)
    with st.container(key="acqua"):
        with st.container(horizontal=True):
            if st.button("Acqua", icon=":material/water_drop:", width="stretch"):
                st.session_state.water_glasses += 1
                add_log("Idratazione: +1 bicchiere acqua")
                st.rerun()
            if st.button("Bagno", icon=":material/wc:", width="stretch"):
                st.session_state.pee_events += 1
                add_log("Evento: Minzione")
                st.rerun()
        st.caption("Conta un bicchiere da 200 ml di acqua o di un'altra bevanda analcolica.")

    # --- PROFILO ---
    st.header("Il tuo profilo", anchor="profilo")
    with st.container(key="profilo_dati"):
        with st.container(horizontal=True):
            weight = st.number_input("Peso (kg)", 40, 150, 70)
            gender = st.selectbox("Sesso", ["Maschio", "Femmina"])
        zero_limit_reasons = st.multiselect(
            "Limite zero: quali ti riguardano?",
            ZERO_LIMIT_CATEGORIES,
            placeholder="Nessuna",
            help="Per queste categorie la legge vieta di guidare dopo aver bevuto qualsiasi quantità di alcol.",
        )

    # --- CRONOLOGIA E RESET ---
    with st.expander("Cronologia"):
        entries = st.session_state.log + [
            (d.at, f"{d.name} (+{number(d.grams)} g)"
                   + (f", stima incompleta: non conteggiati {', '.join(d.missing)}" if d.missing else ""))
            for d in drinks
        ]
        if entries:
            st.markdown(
                activity_list([(f"{at.astimezone(tz):%H:%M}", text) for at, text in sorted(entries, reverse=True)]),
                unsafe_allow_html=True,
            )
        else:
            st.caption("Qui trovi tutto quello che registri durante la serata.")
    if st.button("Azzera la serata", icon=":material/delete:"):
        st.session_state.drinks = []
        st.session_state.water_glasses = 0
        st.session_state.pee_events = 0
        st.session_state.log = []
        st.rerun()


# --- RISULTATO ---
# Si aggiorna a ogni interazione e, a pagina aperta, ogni minuto: il tasso cambia col tempo.
@st.fragment(run_every=60)
def show_result():
    current = datetime.now(timezone.utc)
    limit = legal_limit(zero_limit_reasons)
    bac = estimate_bac([(d.at, d.grams) for d in drinks], weight, gender, current)
    outcome = assess(bac, any(d.has_alcohol for d in drinks), limit)

    details = f"Calcolato alle {current.astimezone(tz):%H:%M} per {weight} kg, {gender.lower()}"
    st.markdown(result_sign(bac, limit, details), unsafe_allow_html=True)
    with st.container(key="esito"):
        if outcome == "no_alcohol":
            st.info("Nessun alcol registrato.")
        elif outcome == "zero_limit":
            st.error("Per te il limite è zero e hai bevuto. Non guidare!")
        elif outcome == "over":
            st.error("Stima sopra il limite legale. Non guidare!")
        elif outcome == "under":
            st.warning("Stima sotto il limite, ma il tasso reale può superarlo e i riflessi sono alterati.")
        else:
            st.warning("Stima pari a zero, ma potresti avere ancora alcol nel sangue.")


with result_area:
    show_result()

    incomplete = dict.fromkeys(d.name for d in drinks if d.missing)
    if incomplete:
        st.warning(
            "**Stima incompleta.** Il totale di alcol e il tasso sono sottostimati: quantità mancanti in "
            f"{', '.join(incomplete)}."
        )

    st.warning(
        "**È solo una stima: non usarla per decidere se guidare.** "
        "Il tasso reale può essere più alto. Se hai bevuto, non guidare."
    )

    with st.container(key="contatori"):
        st.metric("Drink", len(drinks))
        st.metric("Alcol (g)", number(sum(d.grams for d in drinks)))
        st.metric("Acqua", st.session_state.water_glasses)
        st.metric("Bagno", st.session_state.pee_events)

    if st.session_state.water_glasses < len(drinks):
        st.info("Bevi almeno un bicchiere d'acqua per ogni drink, per evitare la disidratazione.")

    st.caption(
        "Formula di Widmark con valori medi, calcolata dall'ora di ogni drink. Non considera il cibo, "
        "perché il suo effetto non è prevedibile."
    )
