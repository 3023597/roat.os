#!/usr/bin/env bash
# Pakete ins Image: Firewall, Virenscanner, Laufzeit für Roberts Programme, Drucken/Scannen, Wine.
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

# ── Pflichtpakete aus den Fedora-Paketquellen ──
dnf5 -y install --setopt=install_weak_deps=False \
    clamav clamd clamav-update \
    inotify-tools \
    cifs-utils \
    python3-pyside6 \
    python3-pillow python3-pillow-tk python3-tkinter \
    python3-cryptography \
    python3-pyqt6 python3-grpcio python3-protobuf python3-requests \
    python3-packaging \
    xrdb \
    libnotify portaudio \
    cups-client \
    pulseaudio-utils \
    sane-airscan \
    ark

# ── Optionale Pakete (Namen schwanken zwischen Fedora-Versionen) ──
installieren_optional \
    python3-av python3-sounddevice python3-netaddr \
    python3-slugify python3-pyinotify python3-notify2 \
    skanpage \
    epson-inkjet-printer-escpr epson-inkjet-printer-escpr2 \
    sane-backends-drivers-scanners \
    unar ffmpeg \
    python3-pyside6-webengine qt6-qtwebengine

# ── Wine für Winamp 2.81 (32-Bit-Programm) ──
dnf5 -y install --setopt=install_weak_deps=False wine-core wine-pulseaudio || \
    dnf5 -y install --setopt=install_weak_deps=False wine
# Pflicht: ohne Wine kann die Einrichtung Winamp nicht installieren – dann lieber den Bau abbrechen.
# Fedora liefert kein eigenes „wineboot“-Skript; die Einrichtung ruft es als „wine wineboot“ auf.
command -v wine >/dev/null || { echo "FEHLER: Wine fehlt im Image" >&2; exit 1; }
command -v pactl >/dev/null || { echo "FEHLER: pactl fehlt im Image" >&2; exit 1; }

# ── OpenSnitch (Anwendungs-Firewall) – offizielle Release-Pakete, Prüfsumme festgeschrieben ──
OS_VER="1.8.0"
mkdir -p /tmp/opensnitch
laden_geprueft \
    "https://github.com/evilsocket/opensnitch/releases/download/v${OS_VER}/opensnitch-${OS_VER}-1.x86_64.rpm" \
    /tmp/opensnitch/opensnitch.rpm \
    e06e9119daf764e56455b61c319e496274c0274bb53bb94a0ff1ab72967fea7d
laden_geprueft \
    "https://github.com/evilsocket/opensnitch/releases/download/v${OS_VER}/opensnitch-ui-${OS_VER}-1.noarch.rpm" \
    /tmp/opensnitch/opensnitch-ui.rpm \
    e5527b6b0040f771cd5345d4917269f0fe98b6d06064bae15f4ab937e45b4a08
# python3-pip verlangt das UI-Paket nur für ältere Distributionen – die Abhängigkeiten liefert Fedora.
# Die Paket-Skripte wollen den Dienst sofort starten (geht im Bau nicht) – Dienst und Autostart richtet 40-… ein.
dnf5 -y install --setopt=install_weak_deps=False --setopt=tsflags=noscripts \
    /tmp/opensnitch/opensnitch.rpm /tmp/opensnitch/opensnitch-ui.rpm
command -v opensnitchd >/dev/null && test -x /usr/bin/opensnitch-ui
# Versionsprüfung des UI-Plugins würde GitHub kontaktieren – entfernen.
find /usr/lib/python3/dist-packages/opensnitch/plugins -maxdepth 1 -type d -name versionchecker \
    -exec rm -rf {} + 2>/dev/null || true

# ── TeamViewer (Linux-Version). Dienst bleibt aus und startet nur bei Bedarf. ──
mkdir -p /tmp/teamviewer
if curl --fail --silent --show-error --location --retry 3 \
        --output /tmp/teamviewer/teamviewer.rpm \
        https://download.teamviewer.com/download/linux/teamviewer.x86_64.rpm; then
    curl --fail --silent --location --retry 3 --output /tmp/teamviewer/key.asc \
        https://linux.teamviewer.com/pubkey/currentkey.asc && rpm --import /tmp/teamviewer/key.asc || true
    if rpm --checksig /tmp/teamviewer/teamviewer.rpm | grep -qiE 'digests signatures ok|pgp.*ok|signatures ok'; then
        # /opt ist bei Fedora Atomic ein Verweis nach /var/opt → TeamViewer nach /usr/lib/opt verlegen
        mkdir -p "$(readlink -f /opt)"
        dnf5 -y install --setopt=install_weak_deps=False --setopt=tsflags=noscripts /tmp/teamviewer/teamviewer.rpm || \
            warnung "TeamViewer ließ sich nicht installieren."
        if [[ -d /var/opt/teamviewer && ! -L /var/opt/teamviewer ]]; then
            mkdir -p /usr/lib/opt
            mv /var/opt/teamviewer /usr/lib/opt/teamviewer
        fi
        rm -f /etc/yum.repos.d/teamviewer*.repo
        systemctl disable teamviewerd.service >/dev/null 2>&1 || true
    else
        warnung "TeamViewer-Paket hat keine gültige Signatur – wird nicht installiert."
    fi
else
    warnung "TeamViewer konnte nicht geladen werden – Image wird ohne TeamViewer gebaut."
fi

# ── OpenRazer-Dienst (Kernelmodul bringt Bazzite mit). Nur, wenn sauber aus dem OBS-Repo installierbar. ──
FEDORA_VER="$(rpm -E %fedora)"
cat > /etc/yum.repos.d/roat-openrazer.repo <<EOF
[roat-openrazer]
name=OpenRazer (openSUSE Build Service)
baseurl=https://download.opensuse.org/repositories/hardware:/razer/Fedora_${FEDORA_VER}/
gpgcheck=1
gpgkey=https://download.opensuse.org/repositories/hardware:/razer/Fedora_${FEDORA_VER}/repodata/repomd.xml.key
enabled=1
EOF
if dnf5 -y install --setopt=install_weak_deps=False openrazer-daemon python3-openrazer; then
    hinweis "OpenRazer-Dienst installiert."
elif find /usr/lib/modules -name 'razer*.ko*' 2>/dev/null | grep -q .; then
    # Bazzite bringt das Kernelmodul fertig signiert mit (kmod-openrazer). Das OBS-Paket verlangt zusätzlich
    # die DKMS-Variante, die auf einem Image-System weder nötig noch baubar ist: Abhängigkeiten ohne sie auflösen.
    mkdir -p /tmp/openrazer
    if dnf5 -y download --destdir=/tmp/openrazer openrazer-daemon python3-openrazer; then
        mapfile -t abh < <(rpm -qpR /tmp/openrazer/*.rpm | grep -vE '^(rpmlib|/|openrazer-kernel-modules-dkms|openrazer-daemon|python3-openrazer|python3\.[0-9]+dist\(openrazer)' \
            | sed 's/ *[<>=].*//' | sort -u)
        rpm --import "https://download.opensuse.org/repositories/hardware:/razer/Fedora_${FEDORA_VER}/repodata/repomd.xml.key" || true
        if dnf5 -y install --setopt=install_weak_deps=False "${abh[@]}" && rpm -i --nodeps /tmp/openrazer/*.rpm; then
            hinweis "OpenRazer-Dienst installiert (Kernelmodul von Bazzite)."
        else
            warnung "OpenRazer-Dienst nicht installierbar – Razer-Maus läuft mit Standardtreiber."
        fi
    fi
else
    warnung "OpenRazer-Dienst für Fedora ${FEDORA_VER} nicht verfügbar – Razer-Maus läuft mit Standardtreiber."
fi
rm -f /etc/yum.repos.d/roat-openrazer.repo

# ── Schrift Selawik (Microsoft, SIL Open Font License) ──
mkdir -p /tmp/selawik /usr/share/fonts/selawik
laden_geprueft \
    https://github.com/microsoft/Selawik/releases/download/1.01/Selawik_Release.zip \
    /tmp/selawik/selawik.zip \
    3f62c51e05e3b5a1e6241cf92a371f0be2ea1183aa87b30718bbd40832a8d423
python3 - <<'PY'
import zipfile
with zipfile.ZipFile("/tmp/selawik/selawik.zip") as z:
    for n in z.namelist():
        if n.lower().endswith(".ttf"):
            name = n.rsplit("/", 1)[-1]
            with open(f"/usr/share/fonts/selawik/{name}", "wb") as f:
                f.write(z.read(n))
PY
fc-cache -f /usr/share/fonts/selawik >/dev/null

# ── Laufzeit für Roberts Python-Programme: eigene Umgebung mit Systempaketen ──
python3 -m venv --system-site-packages /usr/lib/roat/python
PIPX=(/usr/lib/roat/python/bin/pip install --no-cache-dir --disable-pip-version-check --only-binary=:all:)
# Optional (für Videos in Fotoalbum/HappyView): ohne passende Wheels öffnen Videos im Standard-Player
python3 -c 'import av' 2>/dev/null || "${PIPX[@]}" "av>=14" || warnung "PyAV nicht installierbar – Videos öffnen im Standard-Player"
python3 -c 'import sounddevice' 2>/dev/null || "${PIPX[@]}" "sounddevice>=0.5" || warnung "sounddevice nicht installierbar"
python3 -c 'import audioop' 2>/dev/null || "${PIPX[@]}" "audioop-lts>=0.2" || warnung "audioop-lts nicht installierbar (Lautstärke im Video-Ton etwas langsamer)"
python3 -c 'import netaddr' 2>/dev/null || "${PIPX[@]}" "netaddr>=1.3" || warnung "netaddr nicht installierbar"
# Kontrolle: Pflichtmodule importierbar?
/usr/lib/roat/python/bin/python - <<'PY'
import importlib
fehlend = []
for m in ("PIL", "PIL.ImageTk", "tkinter", "PySide6.QtWidgets", "cryptography"):
    try:
        importlib.import_module(m)
    except Exception as e:  # noqa: BLE001
        fehlend.append(f"{m}: {e}")
if fehlend:
    raise SystemExit("Python-Module fehlen:\n" + "\n".join(fehlend))
for m in ("av", "sounddevice", "audioop", "netaddr"):
    try:
        importlib.import_module(m)
        print("optional vorhanden:", m)
    except Exception as e:  # noqa: BLE001
        print("optional fehlt:", m, e)
print("Python-Laufzeit vollständig.")
PY
