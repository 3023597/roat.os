#!/usr/bin/env bash
# ROAT OS – Hauptskript des Image-Baus. Ruft die Teilschritte der Reihe nach auf.
# Läuft im Containerfile mit /ctx = Bau-Kontext (build_files, system_files, apps, dotnet-out).
set -euo pipefail

export CTX=/ctx
export IMAGE_NAME="${IMAGE_NAME:-roat-os}"
export IMAGE_VENDOR="${IMAGE_VENDOR:-3023597}"
export IMAGE_FLAVOR="${IMAGE_FLAVOR:-main}"
export BASE_IMAGE="${BASE_IMAGE:-ghcr.io/ublue-os/bazzite:stable}"

# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

for step in \
    10-pakete.sh \
    20-systemdateien.sh \
    30-desktop.sh \
    40-offline-ab-werk.sh \
    50-roat-defender.sh \
    60-programme.sh \
    70-spiele.sh \
    80-marke.sh \
    90-abschluss.sh
do
    abschnitt "ROAT OS: ${step}"
    bash "${CTX}/${step}"
    abschnitt_ende
done

echo "ROAT OS (${IMAGE_NAME}, Basis ${BASE_IMAGE}) fertig gebaut."
