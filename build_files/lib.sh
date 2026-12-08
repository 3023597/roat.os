#!/usr/bin/env bash
# Gemeinsame Hilfsfunktionen für die Bau-Skripte.

abschnitt() { echo "::group::$*"; }
abschnitt_ende() { echo "::endgroup::"; }
hinweis() { echo "::notice::$*"; }
warnung() { echo "::warning::$*"; }

# Datei herunterladen und gegen eine SHA-256-Prüfsumme prüfen.
#   laden_geprueft <url> <ziel> <sha256>
laden_geprueft() {
    local url="$1" ziel="$2" summe="$3"
    curl --fail --silent --show-error --location --retry 5 --retry-delay 5 \
        --output "${ziel}" "${url}"
    echo "${summe}  ${ziel}" | sha256sum --check --status || {
        echo "Prüfsumme stimmt nicht: ${url}" >&2
        sha256sum "${ziel}" >&2
        return 1
    }
}

# Pakete installieren, die fehlen dürfen (z. B. weil Fedora sie umbenannt hat).
installieren_optional() {
    dnf5 -y install --setopt=install_weak_deps=False --skip-unavailable "$@" || \
        warnung "Optionale Pakete nicht vollständig installierbar: $*"
}

# Systemd-Einheit maskieren, falls vorhanden (kein Fehler, wenn es sie nicht gibt).
maskieren() {
    local einheit
    for einheit in "$@"; do
        systemctl mask "${einheit}" >/dev/null 2>&1 || true
    done
}

# Systemd-Benutzereinheit global abschalten (ohne Fehler, wenn sie fehlt).
global_aus() {
    local einheit
    for einheit in "$@"; do
        systemctl --global disable "${einheit}" >/dev/null 2>&1 || true
    done
}
