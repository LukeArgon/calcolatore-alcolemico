from datetime import datetime, timezone
import glob
import os

import pandas as pd
import streamlit as st

from alcohol import grams_of_alcohol
from cocktails import estimate_cocktail
from drinks import Drink, day_label, resolve_time, user_timezone
from bac import ZERO_LIMIT_CATEGORIES, assess, estimate_bac, legal_limit

# --- CONFIGURAZIONE PAGINA ---
st.set_page_config(page_title="SafeNight: Alcol & Idratazione", page_icon="🛡️", layout="wide")

# --- BEVANDE RAPIDE: (ml, gradazione %) predefiniti, modificabili dall'utente ---
CUSTOM_DRINK = "✏️ Personalizzato"
QUICK_DRINKS = {
    "🍺 Birra": (330, 5.0),
    "🍷 Vino": (125, 12.0),
    "🥃 Superalcolico": (40, 40.0),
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


# --- SIDEBAR: PROFILO & RESET ---
with st.sidebar:
    st.header("👤 Profilo Utente")
    weight = st.number_input("Peso (kg)", 40, 150, 70)
    gender = st.selectbox("Sesso", ["Maschio", "Femmina"])
    zero_limit_reasons = st.multiselect(
        "Limite zero: quali ti riguardano?",
        ZERO_LIMIT_CATEGORIES,
        placeholder="Nessuna",
        help="Per queste categorie la legge vieta di guidare dopo aver bevuto qualsiasi quantità di alcol.",
    )
    st.divider()
    if st.button("🗑️ Reset Totale Sessione"):
        st.session_state.drinks = []
        st.session_state.water_glasses = 0
        st.session_state.pee_events = 0
        st.session_state.log = []
        st.rerun()

# --- HEADER: METRICHE IN TEMPO REALE ---
st.title("🛡️ SafeNight Tracker")
col_m1, col_m2, col_m3, col_m4 = st.columns(4)
col_m1.metric("🍷 Drink Assunti", len(drinks))
col_m2.metric("⚖️ Alcol Totale (g)", f"{sum(d.grams for d in drinks):.1f}")
col_m3.metric("💧 Acqua (Bicchieri)", st.session_state.water_glasses)
col_m4.metric("🚽 Minzione", st.session_state.pee_events)

st.divider()

# --- SEZIONE INPUT ---
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("📥 Registra Consumi")
    
    # Cocktail dal Database
    if not db_cocktails.empty:
        drink_names = sorted(db_cocktails['strDrink'].unique().tolist())
        selected_drink = st.selectbox("Seleziona Cocktail (Database):", [""] + drink_names)
        if selected_drink != "":
            estimate = estimate_cocktail(db_cocktails[db_cocktails['strDrink'] == selected_drink])
            if not estimate.is_complete:
                st.warning(
                    f"⚠️ Stima incompleta per {selected_drink}: manca la quantità in ml di "
                    f"{', '.join(estimate.missing)}. L'alcol reale è superiore ai {estimate.grams:.1f} g calcolati."
                )
        if st.button("➕ Aggiungi Cocktail"):
            if selected_drink != "":
                drinks.append(Drink(selected_drink, estimate.grams, now, tuple(estimate.missing)))
                st.rerun()
        incomplete = dict.fromkeys(d.name for d in drinks if d.missing)
        if incomplete:
            st.warning(
                "⚠️ Il totale di alcol e il tasso sono sottostimati: quantità mancanti in "
                f"{', '.join(incomplete)}."
            )

    # Birra, vino, superalcolico o drink personalizzato
    st.write("---")
    drink_type = st.radio("Inserimento rapido:", list(QUICK_DRINKS), horizontal=True)
    default_ml, default_abv = QUICK_DRINKS[drink_type]
    drink_label = drink_type.split(" ", 1)[1]
    if drink_type == CUSTOM_DRINK:
        custom_name = st.text_input("Nome del drink (facoltativo):", max_chars=40)
        drink_label = custom_name.strip() or drink_label
    c_ml, c_abv = st.columns(2)
    # Una chiave per tipo: cambiando bevanda tornano i suoi valori predefiniti
    drink_ml = c_ml.number_input("Quantità (ml)", 1, 2000, default_ml, step=5, key=f"ml_{drink_type}")
    drink_abv = c_abv.number_input("Gradazione (% vol)", 0.1, 100.0, default_abv, step=0.5, format="%.1f", key=f"abv_{drink_type}")
    if st.button("➕ Aggiungi Bevanda"):
        drink_g = grams_of_alcohol(drink_ml, drink_abv / 100)
        drinks.append(Drink(f"{drink_label} {drink_ml} ml, {drink_abv:.1f}%", drink_g, now))
        st.rerun()

    # Cibo dal Database
    st.write("---")
    if list_food:
        selected_food = st.selectbox("Seleziona Cibo (Database):", [""] + list_food)
        if st.button("🍞 Aggiungi Cibo"):
            if selected_food != "":
                add_log(f"Cibo: {selected_food}")
                st.rerun()

with col_right:
    st.subheader("💧 Idratazione & Salute")
    
    # Acqua e Analcolici
    c_water1, c_water2 = st.columns([3, 1])
    with c_water1:
        st.write("Bicchiere d'acqua o analcolico (200ml)")
    with c_water2:
        if st.button("💧 +1"):
            st.session_state.water_glasses += 1
            add_log("Idratazione: +1 bicchiere acqua")
            st.rerun()
            
    # Minzione
    c_pee1, c_pee2 = st.columns([3, 1])
    with c_pee1:
        st.write("Evento di minzione (Bagno)")
    with c_pee2:
        if st.button("🚽 +1"):
            st.session_state.pee_events += 1
            add_log("Evento: Minzione")
            st.rerun()

# --- ORA DI OGNI DRINK ---
if drinks:
    st.divider()
    st.subheader("🕒 I tuoi drink")
    st.caption("Ogni drink prende l'ora in cui lo aggiungi. Se l'hai bevuto prima, correggila qui.")
    if 'time_error' in st.session_state:
        st.error(st.session_state.pop('time_error'))
    for drink in sorted(drinks, key=lambda d: d.at):
        c_name, c_time, c_day, c_remove = st.columns([5, 3, 1, 1], vertical_alignment="center")
        c_name.text(f"{drink.name} (+{drink.grams:.1f}g)")
        time_key = f"time_{drink.id}"
        st.session_state[time_key] = drink.at.astimezone(tz).time().replace(second=0, microsecond=0, fold=0)
        c_time.time_input(
            f"Ora di {drink.name}", key=time_key, step=300, label_visibility="collapsed",
            on_change=change_time, args=(drink, time_key),
        )
        c_day.write(day_label(drink.at, now, tz))
        c_remove.button("✕", key=f"remove_{drink.id}", help="Togli questo drink", on_click=remove_drink, args=(drink,))

# --- CALCOLO FINALE ---
st.divider()
st.subheader("📊 Calcolo Tasso Alcolemico (Widmark)")

st.warning(
    "⚠️ **È solo una stima: non usarla per decidere se guidare.** "
    "Il tasso reale può essere più alto. Se hai bevuto, non guidare."
)


# Si aggiorna a ogni interazione e, a pagina aperta, ogni minuto: il tasso cambia col tempo.
@st.fragment(run_every=60)
def show_result():
    current = datetime.now(timezone.utc)
    limit = legal_limit(zero_limit_reasons)
    bac = estimate_bac([(d.at, d.grams) for d in drinks], weight, gender, current)
    outcome = assess(bac, any(d.has_alcohol for d in drinks), limit)

    st.header(f"Tasso stimato: {bac:.2f} g/L")
    st.caption(f"Calcolato alle {current.astimezone(tz):%H:%M}. Limite di legge per te: {limit:.1f} g/L")
    if outcome == "no_alcohol":
        st.info("Nessun alcol registrato.")
    elif outcome == "zero_limit":
        st.error("🚨 Per te il limite è zero e hai bevuto. Non guidare!")
    elif outcome == "over":
        st.error("🚨 Stima SOPRA IL LIMITE LEGALE. Non guidare!")
    elif outcome == "under":
        st.warning("⚠️ Stima sotto il limite, ma il tasso reale può superarlo e i riflessi sono alterati.")
    else:
        st.warning("⚠️ Stima pari a zero, ma potresti avere ancora alcol nel sangue.")


show_result()
st.caption(
    "Formula di Widmark con valori medi, calcolata dall'ora di ogni drink. Non considera il cibo, "
    "perché il suo effetto non è prevedibile."
)

# Suggerimento Idratazione
if st.session_state.water_glasses < len(drinks):
    st.info("💡 Consiglio: Bevi almeno un bicchiere d'acqua per ogni drink per evitare la disidratazione.")

# Registro attività
with st.expander("📝 Vedi Cronologia Attività"):
    entries = st.session_state.log + [
        (d.at, f"Drink: {d.name} (+{d.grams:.1f}g)"
               + (f" ⚠️ stima incompleta, non conteggiati: {', '.join(d.missing)}" if d.missing else ""))
        for d in drinks
    ]
    for at, text in sorted(entries, reverse=True):
        st.write(f"{at.astimezone(tz):%H:%M} · {text}")
