#!/usr/bin/env bash
# ROAT-Dateien ins System kopieren (system_files/ → /) und Rechte setzen.
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

cp -a "${CTX}/system_files/." /

# Ausführbare Dateien
find /usr/libexec/roat /usr/bin -maxdepth 1 -type f \( -name 'roat-*' -o -path '/usr/libexec/roat/*' \) \
    -exec chmod 0755 {} +
chmod 0755 /etc/NetworkManager/dispatcher.d/90-roat-heimnetz

# Firewall-Regeln und Konfiguration: nur root darf schreiben
chmod 0644 /etc/opensnitchd/rules/*.json /etc/opensnitchd/default-config.json
# Verzeichnis für PIN-Prüfwerte (Inhalt legt der PIN-Assistent an, je Benutzer 0400)
install -d -m 0711 /usr/lib/roat
