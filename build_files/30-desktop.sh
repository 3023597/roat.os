#!/usr/bin/env bash
# Plasma im Stil von Windows 10: Farbschema, Layout, Anmeldung per PIN, Aufräumen von Bazzite-Vorgaben.
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

# ── Farbschema „ROAT Dunkel“: Breeze Dark mit Akzent #4A5459 (Auswahl/Fokus), Taskleiste ohne Akzent ──
python3 - <<'PY'
import configparser, pathlib
quelle = pathlib.Path("/usr/share/color-schemes/BreezeDark.colors")
ziel = pathlib.Path("/usr/share/color-schemes/ROATDunkel.colors")
c = configparser.RawConfigParser(strict=False, interpolation=None)
c.optionxform = str
c.read(quelle, encoding="utf-8")
akzent, hell, hover = "74,84,89", "125,140,148", "96,110,117"
for gruppe in ("Colors:Selection",):
    if c.has_section(gruppe):
        c.set(gruppe, "BackgroundNormal", akzent)
        c.set(gruppe, "BackgroundAlternate", "64,73,78")
        c.set(gruppe, "DecorationFocus", hell)
        c.set(gruppe, "DecorationHover", hover)
for gruppe in ("Colors:Button", "Colors:View", "Colors:Window", "Colors:Complementary", "Colors:Header", "Colors:Tooltip"):
    if c.has_section(gruppe):
        c.set(gruppe, "DecorationFocus", hell)
        c.set(gruppe, "DecorationHover", hover)
if not c.has_section("General"):
    c.add_section("General")
c.set("General", "Name", "ROAT Dunkel")
c.set("General", "ColorScheme", "ROATDunkel")
c.set("General", "AccentColor", akzent)
with open(ziel, "w", encoding="utf-8") as f:
    c.write(f, space_around_delimiters=False)
print("Farbschema geschrieben:", ziel)
PY

# ── Bazzite-Vorgaben, die nicht zu ROAT passen ──
# Steam-Autostart, Bazzite-Portal und -Ankündigungen, Plasma-Willkommensfenster, Discover-Updatehinweise
rm -f /etc/skel/.config/autostart/steam.desktop \
      /etc/skel/.config/autostart/bazzite-portal.desktop \
      /etc/xdg/autostart/bazzite-announcement.desktop \
      /etc/xdg/autostart/org.kde.discover.notifier.desktop \
      /etc/xdg/autostart/org.kde.plasma-welcome.desktop \
      /etc/xdg/autostart/org.kde.plasma.welcome.desktop
# Bazzites eigene Taskleisten-Belegung nicht über unsere legen
rm -f /usr/share/plasma/shells/org.kde.plasma.desktop/contents/updates/bazzite-pins.js
# Startmenü-Favoriten und Suche (Fedora-KDE-Profil, wird nach /etc/xdg gelesen)
PROFIL=/usr/share/kde-settings/kde-profile/default/xdg
if [[ -d "${PROFIL}" ]]; then
    cat > "${PROFIL}/kicker-extra-favoritesrc" <<'EOF'
[General]
Prepend=org.kde.dolphin.desktop;com.brave.Browser.desktop;org.mozilla.firefox.desktop;org.mozilla.Thunderbird.desktop;org.onlyoffice.desktopeditors.desktop;steam.desktop;roat-localtune.desktop;roat-fotoalbum.desktop;roat-defender.desktop;systemsettings.desktop;
IgnoreDefaults=true
EOF
    cp /etc/xdg/krunnerrc "${PROFIL}/krunnerrc"
fi
# Zweiten App-Store (Bazaar) ausblenden – „Programme installieren“ ist Discover
for f in /usr/share/applications/io.github.kolunmi.Bazaar.desktop /usr/share/applications/bazzite-portal.desktop \
         /usr/share/applications/io.github.ublue_os.yafti_gtk.desktop; do
    [[ -f "${f}" ]] && desktop-file-edit --set-key=NoDisplay --set-value=true "${f}" || true
done
if [[ -f /usr/share/applications/org.kde.discover.desktop ]]; then
    desktop-file-edit --set-name="Programme installieren" --set-generic-name="App-Store" \
        /usr/share/applications/org.kde.discover.desktop || true
fi

# ── Anmeldung und Sperrbildschirm per PIN (pam_exec; ohne PIN gilt wie gewohnt das Passwort) ──
python3 - <<'PY'
import pathlib, re
ZEILE = "auth       [success=done default=ignore]  pam_exec.so quiet expose_authtok /usr/libexec/roat/pin-pruefen"
geaendert = []
for name in ("plasmalogin", "sddm", "kde", "kscreensaver"):
    for basis in ("/etc/pam.d", "/usr/lib/pam.d"):
        p = pathlib.Path(basis) / name
        if not p.is_file() or "pin-pruefen" in p.read_text():
            continue
        zeilen = p.read_text().splitlines()
        # vor die eigentliche Passwortprüfung setzen, damit vorgelagerte Prüfungen (nologin, faillock) weiter greifen
        idx = next((i for i, z in enumerate(zeilen)
                    if re.match(r"\s*-?auth\s+", z) and re.search(r"(password-auth|system-auth|pam_unix\.so|common-auth)", z)),
                   None)
        if idx is None:
            idx = next((i for i, z in enumerate(zeilen) if re.match(r"\s*-?auth\s+", z)), len(zeilen))
        zeilen.insert(idx, ZEILE)
        p.write_text("\n".join(zeilen) + "\n")
        geaendert.append(str(p))
print("PIN-Anmeldung eingebunden in:", ", ".join(geaendert) or "KEINE DATEI GEFUNDEN")
if not geaendert:
    raise SystemExit("PAM-Dateien für Anmeldung/Sperrbildschirm nicht gefunden")
PY

# ── Aufwecken per Maus und Tastatur aus dem Energiesparmodus ──
cat > /usr/lib/udev/rules.d/90-roat-aufwecken.rules <<'EOF'
# ROAT OS: USB-Tastaturen und -Mäuse dürfen den PC aus dem Energiesparmodus wecken
ACTION=="add", SUBSYSTEM=="usb", ENV{DEVTYPE}=="usb_interface", DRIVER=="usbhid", RUN+="/bin/sh -c 'echo enabled > /sys$devpath/../power/wakeup'"
EOF

# ── Startmenü-Ordner „ROAT Software“ ──
mkdir -p /etc/xdg/menus/applications-merged /usr/share/desktop-directories
cat > /etc/xdg/menus/applications-merged/roat-software.menu <<'EOF'
<!DOCTYPE Menu PUBLIC "-//freedesktop//DTD Menu 1.0//EN" "http://www.freedesktop.org/standards/menu-spec/menu-1.0.dtd">
<Menu>
  <Name>Applications</Name>
  <Menu>
    <Name>ROAT Software</Name>
    <Directory>roat-software.directory</Directory>
    <Include><Category>X-ROAT-Software</Category></Include>
  </Menu>
</Menu>
EOF
cat > /usr/share/desktop-directories/roat-software.directory <<'EOF'
[Desktop Entry]
Type=Directory
Name=ROAT Software
Icon=roat-os
EOF

gtk-update-icon-cache -f /usr/share/icons/hicolor >/dev/null 2>&1 || true
