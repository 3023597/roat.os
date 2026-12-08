#!/usr/bin/env bash
# ROAT Defender: ClamAV-Dienst, Signatur-Updates, Echtzeitprüfung des Downloads-Ordners, Wochen-Scan.
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

SCAN=/etc/clamd.d/scan.conf
[[ -f "${SCAN}" ]] || { echo "clamd-Konfiguration fehlt" >&2; exit 1; }
# Beispiel-Sperre entfernen und alle Schlüssel, die ROAT setzt, vorher löschen (keine Doppelungen)
sed -i -E '/^\s*Example\b/d; /^\s*(LocalSocket|LocalSocketGroup|LocalSocketMode|FixStaleSocket|ExcludePath|MaxThreads|ConcurrentDatabaseReload|User)\b/d' "${SCAN}"
cat >> "${SCAN}" <<'EOF'

# ── ROAT Defender ──
User clamscan
LocalSocket /run/clamd.scan/clamd.sock
LocalSocketMode 666
FixStaleSocket yes
MaxThreads 4
ConcurrentDatabaseReload no
ExcludePath ^/proc/
ExcludePath ^/sys/
ExcludePath ^/var/home/[^/]+/\.local/share/Steam/
ExcludePath ^/var/home/[^/]+/\.steam/
ExcludePath ^/var/home/[^/]+/\.cache/
ExcludePath ^/var/home/[^/]+/\.local/share/roat-defender/
EOF

FRESH=/etc/freshclam.conf
if [[ -f "${FRESH}" ]]; then
    sed -i -E '/^\s*Example\b/d; /^\s*(NotifyClamd|Checks)\b/d' "${FRESH}"
    printf '\n# ROAT Defender\nChecks 1\n' >> "${FRESH}"
fi

# Signaturen holt roat-freshclam.timer (wöchentlich, beim ersten Start sofort) – nicht der Dauerdienst
systemctl disable clamav-freshclam.service >/dev/null 2>&1 || true
maskieren clamav-freshclam.service
systemctl enable clamd@scan.service

# Benutzerdienste: Echtzeitprüfung Downloads + Wochen-Scan
systemctl --global enable roat-defender-waechter.service roat-defender-wochenscan.timer

clamd --version
