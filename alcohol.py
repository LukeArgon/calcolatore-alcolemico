"""Formula comune per i grammi di alcol puro."""

ETHANOL_DENSITY_G_PER_ML = 0.789


def grams_of_alcohol(ml, abv):
    """Grammi di alcol in `ml` di bevanda; `abv` è una frazione (0.40 = 40%)."""
    return ml * abv * ETHANOL_DENSITY_G_PER_ML
