# SafeNight per Android

L'app è una pagina salvata nell'APK (`app/src/main/assets`), senza internet e senza permessi.
GitHub Actions la compila, la prova su un emulatore e, a ogni modifica di `main`, pubblica
`SafeNight.apk` nelle [release](https://github.com/LukeArgon/calcolatore-alcolemico/releases/latest).

- Costanti, cocktail e cibi arrivano dal codice Python con `genera_dati.py`.
- I nomi italiani stanno in `traduzioni/*.csv` e li usa anche l'app Streamlit: i dati di partenza restano in inglese.
- `calcoli.js` traduce `bac.py` e `drinks.py`: se cambi gli uni, cambia l'altro. `tests/test_android.py` li confronta.
- `firma/firma.sh` firma l'APK con il segreto `ANDROID_SIGNING_KEY`. Finché manca, la firma è temporanea e l'APK esce nella release [prova](https://github.com/LukeArgon/calcolatore-alcolemico/releases/tag/prova). La chiave non va mai salvata qui.
