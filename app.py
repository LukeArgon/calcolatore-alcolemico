from alcohol import grams_of_alcohol
import streamlit as st
import pandas as pd
import glob
import os

from cocktails import estimate_cocktail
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
if 'total_alc_g' not in st.session_state: st.session_state.total_alc_g = 0.0
if 'num_drinks' not in st.session_state: st.session_state.num_drinks = 0
if 'water_glasses' not in st.session_state: st.session_state.water_glasses = 0
if 'pee_events' not in st.session_state: st.session_state.pee_events = 0
if 'log' not in st.session_state: st.session_state.log = []
if 'incomplete_cocktails' not in st.session_state: st.session_state.incomplete_cocktails = []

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
        st.session_state.total_alc_g = 0.0
        st.session_state.num_drinks = 0
        st.session_state.water_glasses = 0
        st.session_state.pee_events = 0
        st.session_state.log = []
        st.session_state.incomplete_cocktails = []
        st.session_state.pop("hours", None)
        st.rerun()

# --- HEADER: METRICHE IN TEMPO REALE ---
st.title("🛡️ SafeNight Tracker")
col_m1, col_m2, col_m3, col_m4 = st.columns(4)
col_m1.metric("🍷 Drink Assunti", st.session_state.num_drinks)
col_m2.metric("⚖️ Alcol Totale (g)", f"{st.session_state.total_alc_g:.1f}")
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
                entry = f"Drink: {selected_drink} (+{estimate.grams:.1f}g)"
                if not estimate.is_complete:
                    entry += f" ⚠️ stima incompleta, non conteggiati: {', '.join(estimate.missing)}"
                    st.session_state.incomplete_cocktails.append(selected_drink)
                st.session_state.total_alc_g += estimate.grams
                st.session_state.num_drinks += 1
                st.session_state.log.append(entry)
                st.rerun()
        if st.session_state.incomplete_cocktails:
            st.warning(
                "⚠️ Il totale di alcol e il tasso sono sottostimati: quantità mancanti in "
                f"{', '.join(dict.fromkeys(st.session_state.incomplete_cocktails))}."
            )

    # Birra, vino, superalcolico o drink personalizzato
    st.write("---")
    drink_type = st.radio("Inserimento rapido:", list(QUICK_DRINKS), horizontal=True)
    default_ml, default_abv = QUICK_DRINKS[drink_type]
    drink_label = drink_type.split(" ", 1)[1]
    if drink_type == CUSTOM_DRINK:
        custom_name = st.text_input("Nome del drink (facoltativo):", max_chars=40)
        # Senza ":" il nome non può essere scambiato per una voce "Cibo:" della cronologia
        drink_label = custom_name.replace(":", " ").strip() or drink_label
    c_ml, c_abv = st.columns(2)
    # Una chiave per tipo: cambiando bevanda tornano i suoi valori predefiniti
    drink_ml = c_ml.number_input("Quantità (ml)", 1, 2000, default_ml, step=5, key=f"ml_{drink_type}")
    drink_abv = c_abv.number_input("Gradazione (% vol)", 0.1, 100.0, default_abv, step=0.5, format="%.1f", key=f"abv_{drink_type}")
    if st.button("➕ Aggiungi Bevanda"):
        drink_g = grams_of_alcohol(drink_ml, drink_abv / 100)
        st.session_state.total_alc_g += drink_g
        st.session_state.num_drinks += 1
        st.session_state.log.append(f"Drink: {drink_label} {drink_ml} ml, {drink_abv:.1f}% (+{drink_g:.1f}g)")
        st.rerun()

    # Cibo dal Database
    st.write("---")
    if list_food:
        selected_food = st.selectbox("Seleziona Cibo (Database):", [""] + list_food)
        if st.button("🍞 Aggiungi Cibo"):
            if selected_food != "":
                st.session_state.log.append(f"Cibo: {selected_food}")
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
            st.session_state.log.append("Idratazione: +1 bicchiere acqua")
            st.rerun()
            
    # Minzione
    c_pee1, c_pee2 = st.columns([3, 1])
    with c_pee1:
        st.write("Evento di minzione (Bagno)")
    with c_pee2:
        if st.button("🚽 +1"):
            st.session_state.pee_events += 1
            st.session_state.log.append("Evento: Minzione")
            st.rerun()

# --- CALCOLO FINALE ---
st.divider()
st.subheader("📊 Calcolo Tasso Alcolemico (Widmark)")

st.warning(
    "⚠️ **È solo una stima: non usarla per decidere se guidare.** "
    "Il tasso reale può essere più alto. Se hai bevuto, non guidare."
)

# Ricalcolato a ogni interazione: il risultato segue sempre i dati attuali.
col_res1, col_res2 = st.columns(2)
with col_res1:
    hours = st.slider("Ore passate dal primo drink:", 0.0, 12.0, 0.0, key="hours")
    st.caption(
        "Formula di Widmark con valori medi. Non considera il cibo, perché il suo effetto "
        "non è prevedibile. Se tra un drink e l'altro è passato molto tempo, "
        "la stima può essere troppo bassa."
    )

with col_res2:
    alcohol_g = st.session_state.total_alc_g
    limit = legal_limit(zero_limit_reasons)
    bac = estimate_bac(alcohol_g, weight, gender, hours)
    outcome = assess(bac, alcohol_g, limit)

    st.header(f"Tasso stimato: {bac:.2f} g/L")
    st.caption(f"Limite di legge per te: {limit:.1f} g/L")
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

    # Suggerimento Idratazione
    if st.session_state.water_glasses < st.session_state.num_drinks:
        st.info("💡 Consiglio: Bevi almeno un bicchiere d'acqua per ogni drink per evitare la disidratazione.")

# Registro attività
with st.expander("📝 Vedi Cronologia Attività"):
    for entry in reversed(st.session_state.log):
        st.write(entry)
