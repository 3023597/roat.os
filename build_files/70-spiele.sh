#!/usr/bin/env bash
# Spiele: GE-Proton fest im Image, MangoHud-Vorgaben (Ersatz für Afterburner/RTSS), keine Launcher im Autostart.
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

# ── GE-Proton (neueste Version beim Bau, mit Prüfsumme des Herausgebers) ──
# Die Release-Dateien werden über die GitHub-API gesucht (Dateiname und Packformat haben sich schon geändert).
mkdir -p /tmp/ge /usr/share/steam/compatibilitytools.d
# Beim Bau auf GitHub steht ein kurzlebiges Token als Build-Secret bereit (sonst greift die API-Drosselung).
API_KOPF=(-H 'Accept: application/vnd.github+json')
if [[ -s /run/secrets/github_token ]]; then
    API_KOPF+=(-H "Authorization: Bearer $(< /run/secrets/github_token)")
fi
curl -fsSL --retry 5 --retry-all-errors --retry-delay 10 "${API_KOPF[@]}" \
    https://api.github.com/repos/GloriousEggroll/proton-ge-custom/releases/latest -o /tmp/ge/release.json
read -r GE_TAG GE_ARCHIV_URL GE_SUMME_URL < <(python3 - <<'PY'
import json, re
r = json.load(open("/tmp/ge/release.json"))
tag = r["tag_name"]
assets = {a["name"]: a["browser_download_url"] for a in r["assets"]}
archiv = next((n for n in assets if n.startswith(tag) and re.search(r"\.tar\.(gz|zst|xz)$", n)), "")
summe = next((n for n in assets if n.startswith(tag) and n.endswith(".sha512sum")), "")
print(tag, assets.get(archiv, "-"), assets.get(summe, "-"))
PY
)
[[ "${GE_TAG}" =~ ^GE-Proton[0-9]+-[0-9]+$ && "${GE_ARCHIV_URL}" != - && "${GE_SUMME_URL}" != - ]] \
    || { echo "GE-Proton-Release nicht auswertbar (${GE_TAG})" >&2; exit 1; }
GE_DATEI="/tmp/ge/${GE_ARCHIV_URL##*/}"
curl -fsSL --retry 5 -o "${GE_DATEI}" "${GE_ARCHIV_URL}"
curl -fsSL --retry 5 -o /tmp/ge/summe "${GE_SUMME_URL}"
SOLL="$(awk '{print $1; exit}' /tmp/ge/summe)"
IST="$(sha512sum "${GE_DATEI}" | awk '{print $1}')"
[[ -n "${SOLL}" && "${SOLL}" == "${IST}" ]] || { echo "GE-Proton: Prüfsumme stimmt nicht" >&2; exit 1; }
tar -xaf "${GE_DATEI}" -C /usr/share/steam/compatibilitytools.d/
rm -rf /tmp/ge
echo "${GE_TAG}" > /usr/share/steam/compatibilitytools.d/ROAT-GE-PROTON-VERSION
hinweis "GE-Proton ${GE_TAG} im Image."

# ── MangoHud: Anzeige wie Afterburner/RTSS (FPS, Frametime, CPU/GPU-Last und -Temperatur, VRAM, RAM) ──
install -d /etc/skel/.config/MangoHud
cat > /etc/skel/.config/MangoHud/MangoHud.conf <<'EOF2'
# ROAT OS – MangoHud (Ein/Aus im Spiel: Umschalt rechts + F12)
legacy_layout=false
position=top-left
font_size=22
background_alpha=0.35
round_corners=6
fps
frametime
frame_timing=1
cpu_stats
cpu_temp
cpu_load_change
gpu_stats
gpu_temp
gpu_core_clock
gpu_mem_clock
gpu_power
vram
ram
toggle_hud=Shift_R+F12
fps_limit_method=late
EOF2

# ── Keine Launcher im Autostart (Bazzite startet Steam sonst still mit) ──
rm -f /etc/skel/.config/autostart/steam.desktop /etc/xdg/autostart/steam.desktop
