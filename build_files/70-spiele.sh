#!/usr/bin/env bash
# Spiele: GE-Proton fest im Image, MangoHud-Vorgaben (Ersatz für Afterburner/RTSS), keine Launcher im Autostart.
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

# ── GE-Proton (neueste Version beim Bau, mit Prüfsumme des Herausgebers) ──
GE_URL="$(curl -fsSL -o /dev/null -w '%{url_effective}' https://github.com/GloriousEggroll/proton-ge-custom/releases/latest)"
GE_TAG="${GE_URL##*/}"
[[ "${GE_TAG}" =~ ^GE-Proton[0-9]+-[0-9]+$ ]] || { echo "GE-Proton-Version nicht ermittelbar: ${GE_URL}" >&2; exit 1; }
mkdir -p /tmp/ge /usr/share/steam/compatibilitytools.d
BASIS="https://github.com/GloriousEggroll/proton-ge-custom/releases/download/${GE_TAG}"
curl -fsSL --retry 5 -o "/tmp/ge/${GE_TAG}.tar.gz" "${BASIS}/${GE_TAG}.tar.gz"
curl -fsSL --retry 5 -o "/tmp/ge/${GE_TAG}.sha512sum" "${BASIS}/${GE_TAG}.sha512sum"
( cd /tmp/ge && sed -E "s#\s+.*${GE_TAG}\.tar\.gz#  ${GE_TAG}.tar.gz#" "${GE_TAG}.sha512sum" | sha512sum -c - )
tar -xzf "/tmp/ge/${GE_TAG}.tar.gz" -C /usr/share/steam/compatibilitytools.d/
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
