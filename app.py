import streamlit as st
import pandas as pd
import glob
import os

from bac import ZERO_LIMIT_CATEGORIES, assess, estimate_bac, legal_limit

# --- CONFIGURAZIONE PAGINA ---
st.set_page_config(page_title="SafeNight: Alcol & Idratazione", page_icon="🛡️", layout="wide")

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
        if st.button("➕ Aggiungi Cocktail"):
            if selected_drink != "":
                ingredients = db_cocktails[db_cocktails['strDrink'] == selected_drink]
                calc_g = (pd.to_numeric(ingredients['Value_ml'], errors='coerce').sum()) * 0.12 * 0.8 # Stima media
                st.session_state.total_alc_g += calc_g
                st.session_state.num_drinks += 1
                st.session_state.log.append(f"Drink: {selected_drink} (+{calc_g:.1f}g)")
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
