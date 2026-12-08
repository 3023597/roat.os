#!/usr/bin/env bash
# Roberts Programme und die ROAT-Werkzeuge ins Image legen (Startmenü-Ordner „ROAT Software“).
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

ZIEL=/usr/lib/roat/apps
mkdir -p "${ZIEL}"
for app in gemeinsam fotoalbum happyview wetter sentinel einrichtung spiele-import; do
    if [[ -d "${CTX}/apps/${app}" ]]; then
        cp -a "${CTX}/apps/${app}" "${ZIEL}/"
    else
        warnung "apps/${app} fehlt"
    fi
done
# Tests und Entwicklerdateien gehören nicht ins Image
find "${ZIEL}" -depth \( -name tests -o -name '__pycache__' -o -name '*.bat' \) -exec rm -rf {} +

# Startbefehle und Startmenü-Einträge
install -m 0755 "${CTX}"/apps/bin/roat-* /usr/bin/
install -m 0644 "${CTX}"/apps/desktop/*.desktop /usr/share/applications/
for f in /usr/share/applications/roat-*.desktop; do
    desktop-file-validate "${f}" || { echo "Ungültig: ${f}" >&2; exit 1; }
done

# Programmsymbole aus den Original-.ico-Dateien
/usr/lib/roat/python/bin/python - "${CTX}/apps" <<'PY'
import sys, pathlib
from PIL import Image
quelle = pathlib.Path(sys.argv[1])
paare = {
    "roat-fotoalbum": "fotoalbum/Fotoalbum.ico",
    "roat-happyview": "happyview/HappyView.ico",
    "roat-wetter": "wetter/app.ico",
    "roat-localtune": "localtune/LocalTune.Linux/Assets/LocalTune.ico",
    "roat-sidebar": "sidebar/RoatSidebar.Linux/Assets/roat-sidebar.ico",
    "roat-defender": "sentinel/roat_defender/assets/sentinel.ico",
}
for name, rel in paare.items():
    p = quelle / rel
    if not p.exists():
        print("Symbol fehlt:", p)
        continue
    with Image.open(p) as ico:
        groessen = sorted(ico.info.get("sizes", {(ico.width, ico.height)}), reverse=True)
        ico.size = groessen[0]
        bild = ico.convert("RGBA")
    for g in (48, 64, 128, 256):
        ziel = pathlib.Path(f"/usr/share/icons/hicolor/{g}x{g}/apps/{name}.png")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        bild.resize((g, g), Image.LANCZOS).save(ziel)
    print("Symbol:", name)
PY
gtk-update-icon-cache -f /usr/share/icons/hicolor >/dev/null 2>&1 || true

# LocalTune und ROAT's Sidebar (.NET, für Linux gebaut) samt gemeinsamer Laufzeit
for teil in dotnet localtune sidebar; do
    if [[ -d "${CTX}/dotnet-out/${teil}" ]]; then
        rm -rf "/usr/lib/roat/${teil}"
        cp -a "${CTX}/dotnet-out/${teil}" "/usr/lib/roat/${teil}"
    fi
done

# TeamViewer startet über ROAT (Dienst nur bei Bedarf)
for f in /usr/share/applications/com.teamviewer.TeamViewer.desktop /usr/share/applications/teamviewer.desktop; do
    [[ -f "${f}" ]] && desktop-file-edit --set-key=NoDisplay --set-value=true "${f}"
done
if [[ ! -x /usr/lib/opt/teamviewer/tv_bin/script/teamviewer ]] && ! command -v teamviewer >/dev/null; then
    rm -f /usr/share/applications/roat-teamviewer.desktop
fi

# Optionale lokale KI: nur als Skript beigelegt, nichts wird automatisch installiert
install -Dm0755 "${CTX}/apps/optional/lokale-ki-installieren.sh" /usr/share/roat/optional/lokale-ki-installieren.sh

# Erststart: Einrichtungsassistent
install -Dm0644 "${CTX}/apps/desktop/autostart/roat-einrichtung-erststart.desktop" \
    /etc/xdg/autostart/roat-einrichtung-erststart.desktop
