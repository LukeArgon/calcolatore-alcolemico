"""Stima dell'alcol nei cocktail di data_cocktails.csv."""

from typing import NamedTuple

import pandas as pd

from alcohol import grams_of_alcohol

# Gradazione tipica (frazione) per ogni valore di Alc_type.
# Sono valori medi: i singoli prodotti della stessa categoria possono variare.
ABV_BY_TYPE = {
    "Absinthe": 0.60,
    "Aperol": 0.11,
    "Beer": 0.05,
    "Bitters": 0.44,
    "Brandy": 0.40,
    "Cachaca": 0.40,
    "Campari": 0.25,
    "Champagne": 0.12,
    "Cider": 0.05,
    "Creamy Liqueur": 0.20,
    "Gin": 0.40,
    "Ouzo": 0.40,
    "Pisco": 0.40,
    "Port": 0.20,
    "Prosecco": 0.11,
    "Rum": 0.40,
    "Sambuca": 0.38,
    "Schnapps": 0.20,
    "Sweet Liqueur": 0.25,
    "Tequila": 0.40,
    "Triple Sec": 0.35,
    "Vermouth": 0.16,
    "Vodka": 0.40,
    "Whisky": 0.40,
    "Wine": 0.12,
}


class CocktailEstimate(NamedTuple):
    grams: float
    missing: list  # ingredienti alcolici non conteggiati

    @property
    def is_complete(self):
        return not self.missing


def estimate_cocktail(ingredients):
    """Stima i grammi di alcol dalle righe (ingredienti) di un cocktail.

    Alc_type vuoto significa analcolico. Gli ingredienti alcolici senza una
    quantità in ml, o di tipo sconosciuto, finiscono in `missing`: in quel caso
    `grams` è solo un minimo.
    """
    grams = 0.0
    missing = []
    alcoholic = ingredients[ingredients["Alc_type"].notna()]
    volumes = pd.to_numeric(alcoholic["Value_ml"], errors="coerce")
    for name, alc_type, ml in zip(alcoholic["strIngredients"], alcoholic["Alc_type"], volumes):
        abv = ABV_BY_TYPE.get(alc_type)
        if abv is None or pd.isna(ml):
            missing.append(name)
        else:
            grams += grams_of_alcohol(ml, abv)
    return CocktailEstimate(grams, missing)
