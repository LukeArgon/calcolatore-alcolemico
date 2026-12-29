"""Frammenti HTML del nuovo aspetto. Nessun calcolo: ricevono valori già pronti."""

from html import escape

# Fondo scala della barra, in g/L: oltre, l'indicatore resta a fine corsa.
SCALE_MAX = 2.0


def number(value, decimals=1):
    """Numero con la virgola decimale: 0.5 diventa '0,5'."""
    return f"{value:.{decimals}f}".replace(".", ",")


def _percent(value):
    return f"{min(max(value / SCALE_MAX, 0), 1) * 100:.1f}%"


def result_sign(bac, limit, details):
    """Cartello con il tasso stimato, il limite di legge e la scala."""
    limit_text = number(limit) if limit else "0"
    ticks = "".join(
        f'<span style="left:{_percent(t)}">{number(t) if t % 1 else int(t)}</span>'
        for t in (0, 0.5, 1, 1.5, 2)
    )
    return (
        '<div class="sn-sign">'
        '<div class="sn-sign-top">'
        '<div class="sn-rate">'
        '<div class="sn-label">Tasso stimato</div>'
        f'<div class="sn-value">{number(bac, 2)} <small>g/L</small></div>'
        "</div>"
        '<div class="sn-limit">'
        f'<div class="sn-roundel">{limit_text}</div>'
        "<div>Limite<br>per te</div>"
        "</div></div>"
        f'<div class="sn-scale" style="--limit:{_percent(limit)};--rate:{_percent(bac)}" aria-hidden="true">'
        '<div class="sn-track"><i></i></div>'
        f'<div class="sn-ticks">{ticks}</div>'
        "</div>"
        f'<div class="sn-profile">{escape(details)}. '
        '<a href="#profilo" target="_self">Modifica</a></div>'
        "</div>"
    )


def activity_list(entries):
    """Cronologia, coppie (ora, testo) già ordinate. Il testo può venire dall'utente."""
    items = "".join(f"<li><b>{escape(at)}</b> {escape(text)}</li>" for at, text in entries)
    return f'<ul class="sn-log">{items}</ul>'
