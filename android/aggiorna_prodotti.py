"""Estrae da Open Food Facts le bevande alcoliche da riconoscere col codice a barre.

Uso: python android/aggiorna_prodotti.py en.openfoodfacts.org.products.csv.gz
Il file completo (oltre 1,5 GB) si scarica da
https://openfoodfacts-ds.s3.eu-west-3.amazonaws.com/en.openfoodfacts.org.products.csv.gz

Tiene le birre di tutto il mondo e gli altri alcolici venduti in Italia. I valori
sospetti restano vuoti: meglio chiederli a chi ha l'etichetta davanti che proporli sbagliati.
"""
import csv
import gzip
import re
import sys
from pathlib import Path

OUT = Path(__file__).resolve().parent / "prodotti.tsv"
MAX_NAME = 60


def normalize_code(code):
    """Codice a 8 o 13 cifre come in Open Food Facts, o None se la cifra di controllo è sbagliata."""
    if not re.fullmatch(r"[0-9]{1,14}", code):
        return None
    code = code.lstrip("0")
    if not 6 <= len(code) <= 13:
        return None
    code = code.zfill(8 if len(code) <= 8 else 13)
    digits = [int(c) for c in reversed(code)]
    return code if (sum(digits[::2]) + 3 * sum(digits[1::2])) % 10 == 0 else None


def clean(text):
    return re.sub(r"\s+", " ", (text or "").replace("&quot;", '"').replace("&#39;", "'").replace("&amp;", "&")).strip()


def product_name(name, brands):
    name = clean(name)
    brands = [b for b in map(clean, brands.split(",")) if b][:2]
    if not name or not any(b.lower() in name.lower() for b in brands):
        name = " ".join(filter(None, [name, ", ".join(brands)]))
    return name[:MAX_NAME].strip()


def number(text):
    try:
        return float(text)
    except (TypeError, ValueError):
        return 0.0


def strength(text, beer):
    """Gradazione in % vol. Zero è spesso un dato mancante; molti decimali indicano una conversione sbagliata."""
    value = number(text)
    if not 0.1 <= value <= (20 if beer else 80) or abs(value - round(value, 2)) > 1e-6:
        return ""
    return f"{value:.2f}".rstrip("0").rstrip(".")


def package_ml(quantity, normalized, beer):
    """Contenuto di una confezione singola in ml."""
    value = number(normalized)
    if re.search(r"\d\s*[x×*]|[x×*]\s*\d|\+|\bk?gr?\b", quantity or "", re.IGNORECASE):
        return ""
    if not (100 if beer else 20) <= value <= 2000:
        return ""
    return str(round(value))


def extract(rows):
    products = {}
    for row in rows:
        categories = (row["categories_tags"] or "").split(",")
        beer = "en:beers" in categories
        italian = "en:italy" in (row["countries_tags"] or "").split(",")
        if not (beer or (italian and "en:alcoholic-beverages" in categories)):
            continue
        code = normalize_code(row["code"] or "")
        name = product_name(row["product_name"], row["brands"] or "")
        if code and name:
            products[code] = (
                name,
                package_ml(row["quantity"], row["product_quantity"], beer),
                strength(row["alcohol_100g"], beer),
                "b" if beer else "",
            )
    return products


def main(source):
    csv.field_size_limit(10**9)
    with gzip.open(source, "rt", encoding="utf-8", newline="") as file:
        products = extract(csv.DictReader(file, delimiter="\t", quoting=csv.QUOTE_NONE))
    lines = ["\t".join((code, *products[code])) for code in sorted(products)]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"{len(lines)} prodotti, {sum(1 for p in products.values() if p[2])} con gradazione")


if __name__ == "__main__":
    main(sys.argv[1])
