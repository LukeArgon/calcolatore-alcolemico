"""Prova l'APK su un emulatore: tocca l'app come una persona e legge lo schermo.

Uso: python android/prova_emulatore.py SafeNight.apk cartella_screenshot
"""
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

APP = "it.lukeargon.safenight"


def adb(*args, **kwargs):
    return subprocess.run(["adb", *args], check=True, capture_output=True, timeout=120, **kwargs).stdout


def nodes():
    for _ in range(5):
        adb("shell", "uiautomator", "dump", "/sdcard/ui.xml")
        content = adb("exec-out", "cat", "/sdcard/ui.xml").decode()
        if content.strip().startswith("<?xml"):
            return list(ET.fromstring(content).iter("node"))
        time.sleep(2)
    raise AssertionError("schermata illeggibile")


def label(node):
    return node.get("text") or node.get("content-desc") or ""


def wait_for(text, seconds=60, exact=False):
    """Aspetta un testo visibile; se serve, scorre verso il basso."""
    end = time.time() + seconds
    seen = []
    while time.time() < end:
        found = nodes()
        seen = [label(n) for n in found if label(n)]
        for node in found:
            if text == label(node) or (not exact and text in label(node)):
                x1, y1, x2, y2 = map(int, re.findall(r"-?\d+", node.get("bounds")))
                if y2 - y1 > 10:
                    return (x1 + x2) // 2, (y1 + y2) // 2
        time.sleep(1)
    raise AssertionError(f"'{text}' non trovato. Sullo schermo: {seen}")


def tap(text, **kwargs):
    x, y = wait_for(text, **kwargs)
    adb("shell", "input", "tap", str(x), str(y))
    time.sleep(1)


def tap_system_button(name):
    """Tocca un pulsante di Android dal suo id: il testo dipende dalla lingua del telefono."""
    for _ in range(20):
        for node in nodes():
            if node.get("resource-id", "").endswith(f":id/{name}"):
                x1, y1, x2, y2 = map(int, re.findall(r"-?\d+", node.get("bounds")))
                adb("shell", "input", "tap", str((x1 + x2) // 2), str((y1 + y2) // 2))
                time.sleep(1)
                return
        time.sleep(1)
    raise AssertionError(f"pulsante {name} non trovato")


def swipe_down():
    adb("shell", "input", "swipe", "500", "1600", "500", "600", "600")
    time.sleep(1)


def start():
    adb("shell", "am", "start", "-W", "-n", f"{APP}/.MainActivity")


def main(apk, folder):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)

    def screenshot(name):
        (folder / f"{name}.png").write_bytes(adb("exec-out", "screencap", "-p"))

    adb("install", "-r", apk)
    adb("shell", "cmd", "connectivity", "airplane-mode", "enable")  # deve funzionare senza internet
    try:
        start()
        wait_for("Nessun alcol registrato.")
        wait_for("non usarla per decidere se guidare")
        screenshot("1-avvio")

        swipe_down()
        tap("Aggiungi bevanda", exact=True)
        screenshot("2-bevanda")
        # Lo stato deve sopravvivere alla chiusura dell'app
        adb("shell", "am", "force-stop", APP)
        start()
        # 330 ml al 5% per 70 kg, uomo
        wait_for("0,27")
        wait_for("Stima sotto il limite")
        screenshot("3-riapertura")

        swipe_down()
        tap("Cocktail", exact=True)
        tap("Cerca un cocktail")
        adb("shell", "input", "text", "negroni")
        time.sleep(2)
        screenshot("4-ricerca")
        tap("Negroni", exact=True)
        tap("Aggiungi cocktail", exact=True)
        adb("shell", "am", "force-stop", APP)
        start()
        wait_for("Stima sopra il limite legale. Non guidare!")
        screenshot("5-sopra-il-limite")

        # Indietro chiude la ricerca, non l'app
        swipe_down()
        tap("Cocktail", exact=True)
        tap("Cerca un cocktail")
        wait_for("Chiudi", exact=True)
        adb("shell", "input", "keyevent", "BACK")  # tastiera
        time.sleep(1)
        if any(label(n) == "Chiudi" for n in nodes()):
            adb("shell", "input", "keyevent", "BACK")
            time.sleep(1)
        wait_for("Aggiungi cocktail", exact=True)

        # Codice a barre: fotocamera negata, poi codice scritto a mano, senza internet
        permissions = adb("shell", "dumpsys", "package", APP).decode()
        assert "android.permission.INTERNET" not in permissions, "l'app non deve usare internet"
        tap("Bevanda", exact=True)
        tap("Scansiona il codice a barre")
        tap_system_button("permission_deny_button")
        wait_for("Non posso usare la fotocamera")
        screenshot("6-fotocamera-negata")
        tap("Codice a barre", exact=True)
        adb("shell", "input", "text", "8001435500013")
        adb("shell", "input", "keyevent", "ENTER")
        wait_for("Prodotto trovato")
        screenshot("7-prodotto")
        tap("Conferma e aggiungi", exact=True)
        wait_for("Aggiungi bevanda", exact=True)

        # Con il permesso si apre la fotocamera, e Indietro torna all'app
        tap("Scansiona il codice a barre")
        tap_system_button("permission_allow_foreground_only_button")
        time.sleep(8)
        screenshot("8-fotocamera")
        texts = [label(n) for n in nodes() if label(n)]
        if any("Inquadra il codice a barre" in t for t in texts):
            print("Fotocamera aperta, codice non inquadrato")
            adb("shell", "input", "keyevent", "BACK")
        else:
            # Il codice sul muro è quello confermato sopra: l'app se lo ricorda
            print("Codice letto dalla fotocamera")
            wait_for("Sono i dati che hai confermato l'ultima volta")
            tap("Chiudi", exact=True)
        wait_for("Scansiona il codice a barre")
    except BaseException:
        screenshot("errore")
        print(adb("logcat", "-d", "-t", "300", "*:W").decode(errors="replace"))
        raise
    print("Prova sull'emulatore riuscita")


if __name__ == "__main__":
    main(*sys.argv[1:])
