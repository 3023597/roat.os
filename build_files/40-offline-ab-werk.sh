#!/usr/bin/env bash
# „Offline ab Werk“: Firewall an (ausgehend verweigern), Telemetrie und Hintergrund-Verbindungen aus.
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

# ── Firewall ──
systemctl enable opensnitch.service
systemctl enable roat-heimnetz.service
# Oberfläche für die Nachfragen startet mit der Anmeldung
if [[ ! -e /etc/xdg/autostart/opensnitch_ui.desktop && -f /usr/share/applications/opensnitch_ui.desktop ]]; then
    ln -s /usr/share/applications/opensnitch_ui.desktop /etc/xdg/autostart/opensnitch_ui.desktop
fi
[[ -e /etc/xdg/autostart/opensnitch_ui.desktop ]] || { echo "OpenSnitch-Oberfläche fehlt" >&2; exit 1; }

# ── Zähl- und Prüfdienste nach außen ──
maskieren \
    rpm-ostree-countme.timer rpm-ostree-countme.service \
    geoclue.service \
    fwupd-refresh.timer \
    rpm-ostreed-automatic.timer \
    brew-update.timer brew-upgrade.timer brew-setup.service \
    bazzite-flatpak-manager.service \
    tailscaled.service
# KDE-Absturzberichte (DrKonqi/Sentry) nie senden
global_aus drkonqi-coredump-launcher.socket drkonqi-sentry-postman.path drkonqi-sentry-postman.timer \
    ntfs-nag.service
systemctl --global mask drkonqi-sentry-postman.service drkonqi-sentry-postman.path drkonqi-sentry-postman.timer \
    >/dev/null 2>&1 || true

# ── Updates: einmal pro Woche über uupd (System + Flatpaks), Virensignaturen über eigenen Timer ──
systemctl enable uupd.timer >/dev/null 2>&1 || warnung "uupd.timer nicht gefunden"
systemctl enable roat-freshclam.timer
systemctl enable roat-flatpak-verwaltung.service
systemctl enable roat-signatur-umstellung.service

# Interne Laufwerke bindet die ROAT-Einrichtung gezielt ein (S:, O:, Spiele-SSD), nicht pauschal
systemctl disable ublue-os-media-automount.service >/dev/null 2>&1 || true

# Flatpak: Fedora-Quelle nie benutzen, nur Flathub
rm -f /etc/flatpak/remotes.d/fedora*.flatpakrepo 2>/dev/null || true
