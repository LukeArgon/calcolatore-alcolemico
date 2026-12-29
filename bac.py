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


def estimate_bac(doses, weight_kg, gender, when):
    """Tasso stimato in g/L all'istante `when`. `doses`: coppie (istante, grammi di alcol).

    Tra un drink e l'altro il tasso scende fino a zero e non oltre: le pause a
    tasso zero non riducono i drink successivi. Ogni drink conta per intero dal suo
    orario, come se fosse assorbito subito; quelli dopo `when` non contano.

    Il cibo non entra nel calcolo: rallenta l'assorbimento, ma di quanto dipende
    da pasto, orario e persona, e l'app non conosce questi dati.
    """
    if weight_kg <= 0:
        raise ValueError("Il peso deve essere maggiore di zero")
    bac, last = 0.0, None
    for at, grams in sorted(doses):
        if grams < 0:
            raise ValueError("L'alcol non può essere negativo")
        if at > when:
            break
        if last is not None:
            bac = _eliminate(bac, at - last)
        bac += grams / (weight_kg * WIDMARK_R[gender])
        last = at
    return bac if last is None else _eliminate(bac, when - last)


def _eliminate(bac, elapsed):
    return max(0.0, bac - ELIMINATION_RATE * elapsed.total_seconds() / 3600)


def legal_limit(categories):
    """Limite in g/L: zero se vale almeno una categoria dell'art. 186-bis."""
    return ZERO_LIMIT if categories else STANDARD_LIMIT


def assess(bac, has_drunk, limit):
    """Esito da mostrare: 'no_alcohol', 'zero_limit', 'over', 'under' o 'estimated_zero'.

    Con il limite zero basta aver bevuto: una stima di 0 non prova che il tasso sia 0.
    """
    if not has_drunk:
        return "no_alcohol"
    if limit == ZERO_LIMIT:
        return "zero_limit"
    if bac > limit:
        return "over"
    return "under" if bac > 0 else "estimated_zero"
