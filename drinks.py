"""Drink registrati e loro orario.

Gli orari si salvano in UTC. L'utente vede e scrive solo l'ora (HH:MM) nel suo
fuso: il giorno si ricava da qui, così le serate oltre la mezzanotte funzionano.
"""
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo

DEFAULT_TIMEZONE = "Europe/Rome"

# Un'ora futura entro questo margine è un errore di battitura; oltre, è di ieri.
# Senza margine, alle 23:00 "23:30" diventerebbe ieri e il tasso sarebbe quasi azzerato.
FUTURE_MARGIN = timedelta(hours=6)


@dataclass
class Drink:
    name: str
    grams: float
    at: datetime  # UTC
    missing: tuple = ()  # alcolici senza quantità: i grammi sono sottostimati
    id: str = field(default_factory=lambda: uuid4().hex)

    @property
    def has_alcohol(self):
        return self.grams > 0 or bool(self.missing)


def user_timezone(name):
    """Fuso del browser, oppure quello italiano se manca o non è valido."""
    try:
        return ZoneInfo(name or DEFAULT_TIMEZONE)
    except (KeyError, ValueError, OSError):
        return ZoneInfo(DEFAULT_TIMEZONE)


def resolve_time(clock: time, reference: datetime, now: datetime, tz):
    """Istante UTC dell'ora `clock` più vicino a `reference`, mai dopo `now`.

    Restituisce None se l'ora è nel futuro di poco, quindi quasi certamente sbagliata.
    """
    day = reference.astimezone(tz).date()
    # fold: quando torna l'ora solare le 02:30 esistono due volte
    candidates = [
        datetime.combine(day + timedelta(days=offset), clock.replace(fold=fold), tz).astimezone(timezone.utc)
        for offset in (-2, -1, 0, 1)
        for fold in (0, 1)
    ]

    def distance(moment):
        return abs(moment - reference)

    nearest = min(candidates, key=distance)
    if now < nearest <= now + FUTURE_MARGIN:
        return None
    return min((c for c in candidates if c <= now), key=distance)


def day_label(moment, now, tz):
    """'oggi', 'ieri' o la data, nel fuso dell'utente."""
    day = moment.astimezone(tz).date()
    days_ago = (now.astimezone(tz).date() - day).days
    return {0: "oggi", 1: "ieri"}.get(days_ago, f"{day:%d/%m}")
