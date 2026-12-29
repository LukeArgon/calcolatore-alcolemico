import glob
import os
from pathlib import Path

import pandas as pd
import streamlit as st

from alcohol import grams_of_alcohol
from bac import ZERO_LIMIT_CATEGORIES, assess, estimate_bac, legal_limit
from cocktails import estimate_cocktail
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
if 'total_alc_g' not in st.session_state: st.session_state.total_alc_g = 0.0
if 'num_drinks' not in st.session_state: st.session_state.num_drinks = 0
if 'water_glasses' not in st.session_state: st.session_state.water_glasses = 0
if 'pee_events' not in st.session_state: st.session_state.pee_events = 0
if 'log' not in st.session_state: st.session_state.log = []
if 'incomplete_cocktails' not in st.session_state: st.session_state.incomplete_cocktails = []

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
                # Senza ":" il nome non può essere scambiato per una voce "Cibo:" della cronologia
                drink_label = custom_name.replace(":", " ").strip() or drink_label
            with st.container(horizontal=True):
                # Una chiave per tipo: cambiando bevanda tornano i suoi valori predefiniti
                drink_ml = st.number_input("Quantità (ml)", 1, 2000, default_ml, step=5, key=f"ml_{drink_type}")
                drink_abv = st.number_input("Gradazione (% vol)", 0.1, 100.0, default_abv, step=0.5, format="%.1f", key=f"abv_{drink_type}")
            if st.button("Aggiungi bevanda", type="primary", width="stretch"):
                drink_g = grams_of_alcohol(drink_ml, drink_abv / 100)
                st.session_state.total_alc_g += drink_g
                st.session_state.num_drinks += 1
                st.session_state.log.append(f"Drink: {drink_label} {drink_ml} ml, {drink_abv:.1f}% (+{drink_g:.1f}g)")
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
                    entry = f"Drink: {selected_drink} (+{estimate.grams:.1f}g)"
                    if not estimate.is_complete:
                        entry += f" ⚠️ stima incompleta, non conteggiati: {', '.join(estimate.missing)}"
                        st.session_state.incomplete_cocktails.append(selected_drink)
                    st.session_state.total_alc_g += estimate.grams
                    st.session_state.num_drinks += 1
                    st.session_state.log.append(entry)
                    st.rerun()

        # Cibo dal database
        with tab_food:
            if list_food:
                selected_food = st.selectbox("Cibo", list_food, index=None, placeholder="Cerca un cibo")
                st.caption("Il cibo resta nella cronologia, ma non abbassa il tasso stimato.")
                if st.button("Aggiungi cibo", type="primary", width="stretch", disabled=not selected_food):
                    st.session_state.log.append(f"Cibo: {selected_food}")
                    st.rerun()
            else:
                st.info("L'elenco dei cibi non è disponibile.")

    # --- ACQUA E BAGNO ---
    st.header("Acqua e bagno", anchor=False)
    with st.container(key="acqua"):
        with st.container(horizontal=True):
            if st.button("Acqua", icon=":material/water_drop:", width="stretch"):
                st.session_state.water_glasses += 1
                st.session_state.log.append("Idratazione: +1 bicchiere acqua")
                st.rerun()
            if st.button("Bagno", icon=":material/wc:", width="stretch"):
                st.session_state.pee_events += 1
                st.session_state.log.append("Evento: Minzione")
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
        hours = st.slider("Ore passate dal primo drink", 0.0, 12.0, 0.0, key="hours")

    # --- CRONOLOGIA E RESET ---
    st.header("Cronologia", anchor=False)
    if st.session_state.log:
        st.markdown(activity_list(st.session_state.log), unsafe_allow_html=True)
    else:
        st.caption("Qui trovi tutto quello che registri durante la serata.")
    if st.button("Azzera la serata", icon=":material/delete:"):
        st.session_state.total_alc_g = 0.0
        st.session_state.num_drinks = 0
        st.session_state.water_glasses = 0
        st.session_state.pee_events = 0
        st.session_state.log = []
        st.session_state.incomplete_cocktails = []
        st.session_state.pop("hours", None)
        st.rerun()

# --- RISULTATO ---
# Ricalcolato a ogni interazione: segue sempre i dati attuali.
alcohol_g = st.session_state.total_alc_g
limit = legal_limit(zero_limit_reasons)
bac = estimate_bac(alcohol_g, weight, gender, hours)
outcome = assess(bac, alcohol_g, limit)

with result_area:
    st.markdown(result_sign(bac, limit, f"{weight} kg, {gender.lower()}"), unsafe_allow_html=True)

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

    if st.session_state.incomplete_cocktails:
        st.warning(
            "**Stima incompleta.** Il totale di alcol e il tasso sono sottostimati: quantità mancanti in "
            f"{', '.join(dict.fromkeys(st.session_state.incomplete_cocktails))}."
        )

    st.warning(
        "**È solo una stima: non usarla per decidere se guidare.** "
        "Il tasso reale può essere più alto. Se hai bevuto, non guidare."
    )

    with st.container(key="contatori"):
        st.metric("Drink", st.session_state.num_drinks)
        st.metric("Alcol (g)", number(alcohol_g))
        st.metric("Acqua", st.session_state.water_glasses)
        st.metric("Bagno", st.session_state.pee_events)

    if st.session_state.water_glasses < st.session_state.num_drinks:
        st.info("Bevi almeno un bicchiere d'acqua per ogni drink, per evitare la disidratazione.")

    st.caption(
        "Formula di Widmark con valori medi. Non considera il cibo, perché il suo effetto "
        "non è prevedibile. Se tra un drink e l'altro è passato molto tempo, "
        "la stima può essere troppo bassa."
    )
