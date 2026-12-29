"""Stima del tasso alcolemico (formula di Widmark) e confronto con i limiti italiani.

Il risultato è una stima teorica: non serve a decidere se guidare.
"""

# Fattore di distribuzione di Widmark (valori medi).
WIDMARK_R = {"Maschio": 0.68, "Femmina": 0.55}

# Eliminazione media in g/L all'ora. Nella popolazione varia circa da 0,10 a 0,25.
ELIMINATION_RATE = 0.15

# Art. 186 Codice della Strada: l'illecito scatta sopra 0,5 g/L.
STANDARD_LIMIT = 0.5

# Art. 186-bis (e codice 68 sulla patente, art. 186 comma 9-ter): nessun alcol.
ZERO_LIMIT = 0.0
ZERO_LIMIT_CATEGORIES = [
    "Ho meno di 21 anni",
    "Ho la patente B da meno di 3 anni",
    "Guido per lavoro (trasporto di persone o cose)",
    "Guido autobus o veicoli oltre 3,5 t",
    "Ho il codice 68 (niente alcol) sulla patente",
]


def estimate_bac(alcohol_g, weight_kg, gender, hours):
    """Tasso stimato in g/L, mai negativo.

    Il cibo non entra nel calcolo: rallenta l'assorbimento, ma di quanto dipende
    da pasto, orario e persona, e l'app non conosce questi dati.
    """
    if weight_kg <= 0:
        raise ValueError("Il peso deve essere maggiore di zero")
    if alcohol_g < 0 or hours < 0:
        raise ValueError("Alcol e ore non possono essere negativi")
    peak = alcohol_g / (weight_kg * WIDMARK_R[gender])
    return max(0.0, peak - ELIMINATION_RATE * hours)


def legal_limit(categories):
    """Limite in g/L: zero se vale almeno una categoria dell'art. 186-bis."""
    return ZERO_LIMIT if categories else STANDARD_LIMIT


def assess(bac, alcohol_g, limit):
    """Esito da mostrare: 'no_alcohol', 'zero_limit', 'over', 'under' o 'estimated_zero'.

    Con il limite zero basta aver bevuto: una stima di 0 non prova che il tasso sia 0.
    """
    if alcohol_g <= 0:
        return "no_alcohol"
    if limit == ZERO_LIMIT:
        return "zero_limit"
    if bac > limit:
        return "over"
    return "under" if bac > 0 else "estimated_zero"
