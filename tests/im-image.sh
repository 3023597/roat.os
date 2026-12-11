#!/usr/bin/bash
# Rauchtest im fertigen Image (läuft im Bau-Workflow in einem Wegwerf-Container):
#   1) System: Dienste, Masken, Firewall-Regeln, Signatur-Richtlinie, Desktop-Einträge
#   2) Programme: jedes ROAT-Programm startet unter einem virtuellen Bildschirm und läuft 12 s ohne Absturz
# Aufruf: podman run --rm -v ./tests:/t:ro,Z <image> bash /t/im-image.sh
set -uo pipefail
fehler=0
ok()    { echo "  ok    $*"; }
nein()  { echo "  FEHLER $*"; fehler=$((fehler + 1)); }
pruefe() { local name="$1"; shift; if "$@" >/dev/null 2>&1; then ok "${name}"; else nein "${name}"; fi; }

echo "== System"
for u in opensnitch.service clamd@scan.service roat-freshclam.timer roat-flatpak-verwaltung.service \
         roat-signatur-umstellung.service roat-heimnetz.service uupd.timer; do
    zustand="$(systemctl is-enabled "${u}" 2>/dev/null)"
    [[ "${zustand}" == enabled ]] && ok "${u} aktiviert" || nein "${u} ist '${zustand}'"
done
for u in rpm-ostree-countme.timer geoclue.service fwupd-refresh.timer clamav-freshclam.service; do
    zustand="$(systemctl is-enabled "${u}" 2>/dev/null)"
    [[ "${zustand}" == masked || "${zustand}" == "" || "${zustand}" == not-found ]] && ok "${u} aus (${zustand:-fehlt})" \
        || nein "${u} ist '${zustand}'"
done
for u in roat-defender-waechter.service roat-defender-wochenscan.timer; do
    zustand="$(systemctl --global is-enabled "${u}" 2>/dev/null)"
    [[ "${zustand}" == enabled ]] && ok "Benutzerdienst ${u}" || nein "Benutzerdienst ${u} ist '${zustand}'"
done
pruefe "Firewall-Regeln gültiges JSON" bash -c 'for f in /etc/opensnitchd/rules/*.json; do python3 -m json.tool "$f" >/dev/null || exit 1; done'
pruefe "Firewall: Standard verweigern" grep -q '"DefaultAction": "deny"' /etc/opensnitchd/default-config.json
pruefe "Keine Verbindungsprüfung (NetworkManager)" grep -rqs 'enabled=false' /etc/NetworkManager/conf.d /usr/lib/NetworkManager/conf.d
pruefe "Signatur-Richtlinie gültig" python3 -m json.tool /etc/containers/policy.json
if [[ -f /etc/pki/containers/roat-os.pub ]]; then
    pruefe "Signatur-Richtlinie enthält ROAT" grep -q 'roat-os' /etc/containers/policy.json
else
    echo "  hinweis kein Signaturschlüssel im Image (Secret SIGNING_SECRET fehlt)"
fi
pruefe "PAM: PIN vor Passwort" bash -c 'grep -lqs pin-pruefen /etc/pam.d/* /usr/lib/pam.d/*'
pruefe "os-release: ROAT OS" grep -q '^PRETTY_NAME="ROAT OS' /usr/lib/os-release
pruefe "Desktop-Einträge gültig" bash -c 'for f in /usr/share/applications/roat-*.desktop; do desktop-file-validate "$f" || exit 1; done'
pruefe "Symbole vorhanden" bash -c 'for n in roat-fotoalbum roat-happyview roat-wetter roat-defender roat-localtune roat-sidebar; do
    ls /usr/share/icons/hicolor/*/apps/${n}.* >/dev/null 2>&1 || exit 1; done'
pruefe "Startmenü-Kategorie ROAT Software" bash -c 'grep -rqs "X-ROAT-Software" /etc/xdg/menus /usr/share/desktop-directories'
pruefe "Flatpak-Liste" test -s /usr/share/roat/flatpaks.list
pruefe "Wine (für Winamp)" command -v wine
pruefe "pactl (Sound-Einrichtung)" command -v pactl
pruefe "Hardware-Watchdog gesperrt" grep -qs "blacklist sp5100_tco" /usr/lib/modprobe.d/roat-kein-hardware-watchdog.conf
for p in steam lutris ark skanpage openrazer-daemon openrgb clamdscan inotifywait mangohud; do
    command -v "${p}" >/dev/null 2>&1 && ok "Programm ${p}" || echo "  hinweis Programm ${p} nicht als Befehl vorhanden"
done
test -d /usr/lib/opt/teamviewer && ok "TeamViewer" || echo "  hinweis TeamViewer nicht im Image"
pruefe ".NET-Laufzeit" /usr/lib/roat/dotnet/dotnet --list-runtimes
pruefe "Python-Module" /usr/lib/roat/python/bin/python -c 'import PIL.ImageTk, tkinter, PySide6.QtWidgets, cryptography'
echo "  Größe /usr: $(du -sh /usr 2>/dev/null | cut -f1)"

echo "== Programme (Start unter virtuellem Bildschirm)"
if ! command -v Xvfb >/dev/null 2>&1; then
    dnf -y -q install xorg-x11-server-Xvfb >/dev/null 2>&1 || echo "  hinweis Xvfb nicht installierbar"
fi
if command -v Xvfb >/dev/null 2>&1; then
    # Virtuellen Bildschirm starten; im Nvidia-Image kann die GLX-Erweiterung fehlen → dann ohne GLX
    XPID=""
    for extra in "" "-extension GLX"; do
        # shellcheck disable=SC2086
        Xvfb :77 -screen 0 1920x1080x24 -nolisten tcp ${extra} >/tmp/xvfb.log 2>&1 &
        XPID=$!
        for _ in $(seq 1 20); do [[ -S /tmp/.X11-unix/X77 ]] && break; sleep 0.5; done
        if [[ -S /tmp/.X11-unix/X77 ]] && kill -0 "${XPID}" 2>/dev/null; then
            echo "  virtueller Bildschirm läuft ${extra:+(${extra})}"
            # Ohne GLX (nur im Test – am PC übernimmt der Nvidia-Treiber) zeichnet die Web-Ansicht in Software
            [[ -n "${extra}" ]] && export ROAT_TEST_OHNE_GLX=1
            break
        fi
        echo "  hinweis Xvfb ${extra:-mit GLX} startet nicht:"; tail -n 5 /tmp/xvfb.log | sed 's/^/          /'
        kill "${XPID}" 2>/dev/null; rm -f /tmp/.X11-unix/X77 /tmp/.X77-lock; XPID=""
    done
    [[ -n "${XPID}" ]] || nein "virtueller Bildschirm startet nicht"
    export DISPLAY=:77 XDG_RUNTIME_DIR=/tmp/xdg-run QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox"
    if [[ -n "${ROAT_TEST_OHNE_GLX:-}" ]]; then
        export QTWEBENGINE_CHROMIUM_FLAGS="--no-sandbox --disable-gpu --use-gl=disabled" QT_QUICK_BACKEND=software QT_XCB_GL_INTEGRATION=none LIBGL_ALWAYS_SOFTWARE=1
    fi
    mkdir -p "${XDG_RUNTIME_DIR}" && chmod 700 "${XDG_RUNTIME_DIR}"
    for app in roat-fotoalbum roat-happyview roat-wetter roat-defender-gui roat-einrichtung roat-spiele-import \
               roat-localtune roat-sidebar; do
        home="$(mktemp -d)"
        log="/tmp/${app}.log"
        HOME="${home}" timeout 12 dbus-run-session -- "${app}" >"${log}" 2>&1
        rc=$?
        if [[ ${rc} -eq 124 ]]; then
            ok "${app} läuft"
        else
            nein "${app} beendet mit Code ${rc}"
            tail -n 25 "${log}" | sed 's/^/          /'
        fi
    done
    kill "${XPID}" 2>/dev/null
else
    nein "kein virtueller Bildschirm – Programmstart nicht geprüft"
fi

echo
if [[ ${fehler} -eq 0 ]]; then echo "Rauchtest bestanden."; else echo "Rauchtest: ${fehler} Fehler."; fi
exit $(( fehler > 0 ))
