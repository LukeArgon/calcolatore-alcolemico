#!/usr/bin/env bash
# Firma un APK. Uso: firma.sh app-release-unsigned.apk SafeNight.apk
#
# La chiave privata arriva dal segreto GitHub ANDROID_SIGNING_KEY e non va mai nel
# repository. certificato.pem invece è pubblico: è contenuto in ogni APK.
# Se si cambia la chiave, chi ha già l'app deve disinstallarla prima di aggiornarla.
set -euo pipefail
cartella=$(cd "$(dirname "$0")" && pwd)
strumenti="$ANDROID_HOME/build-tools/$(ls "$ANDROID_HOME/build-tools" | grep -v -- - | sort -V | tail -1)"  # senza le versioni -rc
lavoro=$(mktemp -d)
trap 'rm -rf "$lavoro"' EXIT
umask 077

certificato="$cartella/certificato.pem"
if [ -n "${ANDROID_SIGNING_KEY:-}" ]; then
  # Incollando dal telefono possono restare spazi o a capo di Windows
  printf '%s\n' "$ANDROID_SIGNING_KEY" | tr -d '\r' | sed 's/^[[:space:]]*//;s/[[:space:]]*$//' > "$lavoro/chiave.pem"
  if ! openssl pkey -in "$lavoro/chiave.pem" -pubout -out "$lavoro/pubblica.pem" 2>/dev/null ||
     ! openssl x509 -in "$certificato" -noout -pubkey | cmp -s - "$lavoro/pubblica.pem"; then
    echo "::error::Il segreto ANDROID_SIGNING_KEY non contiene la chiave giusta: va incollato tutto il file, righe BEGIN ed END comprese."
    exit 1
  fi
elif [ "${CHIAVE_DI_PROVA:-}" = "true" ]; then
  echo "::notice::Segreto ANDROID_SIGNING_KEY assente: firma di prova, APK da non distribuire."
  certificato="$lavoro/certificato.pem"
  openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -nodes -days 30 -subj "/CN=Prova" \
    -keyout "$lavoro/chiave.pem" -out "$certificato" 2>/dev/null
else
  echo "::error::Manca il segreto ANDROID_SIGNING_KEY: senza, l'APK non si può pubblicare."
  exit 1
fi

openssl pkcs8 -topk8 -nocrypt -in "$lavoro/chiave.pem" -outform DER -out "$lavoro/chiave.pk8"
"$strumenti/zipalign" -f -p 4 "$1" "$lavoro/allineato.apk"
"$strumenti/apksigner" sign --key "$lavoro/chiave.pk8" --cert "$certificato" --out "$2" "$lavoro/allineato.apk"
"$strumenti/apksigner" verify --print-certs "$2"
