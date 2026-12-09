#!/usr/bin/env bash
# Abschluss: Selbstprüfung des Images und Aufräumen.
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

fehler=0
pruefe() { if ! eval "$2" >/dev/null 2>&1; then echo "FEHLT: $1" >&2; fehler=1; else echo "ok: $1"; fi; }
pruefe "OpenSnitch"                 "command -v opensnitchd && test -f /etc/xdg/autostart/opensnitch_ui.desktop"
pruefe "Firewall verweigert"        "grep -q '\"DefaultAction\": \"deny\"' /etc/opensnitchd/default-config.json"
pruefe "ClamAV"                     "command -v clamdscan && command -v freshclam"
pruefe "PIN-Anmeldung"              "grep -rqs pin-pruefen /etc/pam.d /usr/lib/pam.d"
pruefe "Schrift Selawik"            "fc-list : family | grep -i selawik"
pruefe "Farbschema"                 "test -f /usr/share/color-schemes/ROATDunkel.colors"
pruefe "Layout"                     "test -f /usr/share/plasma/look-and-feel/de.roat.desktop/contents/layouts/org.kde.plasma.desktop-layout.js"
pruefe "Countme maskiert"           "test \"\$(readlink /etc/systemd/system/rpm-ostree-countme.timer)\" = /dev/null"
pruefe "Kein Steam-Autostart"       "! test -e /etc/skel/.config/autostart/steam.desktop"
pruefe "GE-Proton"                  "ls -d /usr/share/steam/compatibilitytools.d/GE-Proton*"
for app in fotoalbum happyview wetter sentinel einrichtung spiele-import; do
    [[ -d "${CTX}/apps/${app}" ]] || { warnung "Programm ${app} fehlt im Repository"; continue; }
done
pruefe "Fotoalbum"                  "test -x /usr/bin/roat-fotoalbum"
pruefe "HappyView"                  "test -x /usr/bin/roat-happyview"
pruefe "Roberts Wetter"             "test -x /usr/bin/roat-wetter"
pruefe "ROAT Defender (Sentinel)"   "test -x /usr/bin/roat-defender-gui"
pruefe "Einrichtungsassistent"      "test -x /usr/bin/roat-einrichtung"
pruefe "Spiele-Import"              "test -x /usr/bin/roat-spiele-import"
if [[ -d "${CTX}/dotnet-out/localtune" ]]; then
    pruefe "LocalTune"              "test -x /usr/bin/roat-localtune && test -f /usr/lib/roat/localtune/LocalTune.Linux.dll"
    pruefe "ROAT's Sidebar"         "test -x /usr/bin/roat-sidebar && test -f /usr/lib/roat/sidebar/RoatSidebar.Linux.dll"
    pruefe ".NET-Laufzeit"          "/usr/lib/roat/dotnet/dotnet --list-runtimes | grep Microsoft.NETCore.App"
else
    warnung "LocalTune/ROAT's Sidebar nicht gebaut."
fi
[[ ${fehler} -eq 0 ]] || { echo "Selbstprüfung fehlgeschlagen." >&2; exit 1; }

# Aufräumen (Cache-Mounts bleiben außen vor)
rm -rf /tmp/* /var/tmp/* 2>/dev/null || true
find /usr/lib/roat -name '__pycache__' -prune -o -name '*.py' -print0 | xargs -0 -r /usr/lib/roat/python/bin/python -m compileall -q >/dev/null 2>&1 || true
