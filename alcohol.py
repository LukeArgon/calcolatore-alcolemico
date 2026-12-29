"""Calcolo dei grammi di alcol."""

ETHANOL_DENSITY = 0.789  # g/ml


def grams_of_alcohol(ml, abv):
    """Grammi di alcol puro in `ml` di bevanda; `abv` è una frazione (0.40 = 40%)."""
    return ml * abv * ETHANOL_DENSITY
