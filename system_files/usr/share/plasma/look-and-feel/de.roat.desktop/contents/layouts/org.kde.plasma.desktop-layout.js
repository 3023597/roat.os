// ROAT OS – Erst-Layout im Stil von Windows 10:
// Taskleiste unten · Startmenü links · angeheftete Programme · Infobereich mit Uhr und Datum · „Desktop anzeigen“ ganz rechts
"use strict";

var panel = new Panel;
panel.location = "bottom";
panel.height = 2 * Math.ceil(gridUnit * 2.4 / 2);
panel.hiding = "none";
panel.alignment = "left";
try { panel.floating = false; } catch (e) { /* ältere Plasma-Versionen */ }

// Startmenü (alphabetische Liste, Suche beim Lostippen)
var start = panel.addWidget("org.kde.plasma.kickoff");
start.currentConfigGroup = ["General"];
start.writeConfig("icon", "roat-start");
start.writeConfig("applicationsDisplay", 1);
start.writeConfig("favoritesDisplay", 1);
start.writeConfig("showActionButtonCaptions", false);
start.writeConfig("switchCategoryOnHover", true);
start.writeConfig("alphaSort", true);
start.currentConfigGroup = ["Shortcuts"];
start.writeConfig("global", "Alt+F1");

// Angeheftete Programme
var tasks = panel.addWidget("org.kde.plasma.icontasks");
tasks.currentConfigGroup = ["General"];
tasks.writeConfig("launchers", [
    "applications:org.kde.dolphin.desktop",
    "applications:com.brave.Browser.desktop",
    "applications:org.mozilla.Thunderbird.desktop",
    "applications:steam.desktop",
    "applications:roat-localtune.desktop",
    "applications:org.kde.discover.desktop"
].join(","));
tasks.writeConfig("groupingStrategy", 1);
tasks.writeConfig("showOnlyCurrentDesktop", false);
tasks.writeConfig("middleClickAction", 2);

panel.addWidget("org.kde.plasma.marginsseparator");

// Infobereich, Uhr mit Datum, Desktop anzeigen
panel.addWidget("org.kde.plasma.systemtray");
var uhr = panel.addWidget("org.kde.plasma.digitalclock");
uhr.currentConfigGroup = ["Appearance"];
uhr.writeConfig("showDate", true);
uhr.writeConfig("dateFormat", "shortDate");
uhr.writeConfig("dateDisplayFormat", 2);
uhr.writeConfig("showSeconds", 0);
uhr.writeConfig("use24hFormat", 2);
panel.addWidget("org.kde.plasma.showdesktop");

// Hintergrundbild auf allen Arbeitsflächen
var flaechen = desktops();
for (var i = 0; i < flaechen.length; ++i) {
    var d = flaechen[i];
    d.wallpaperPlugin = "org.kde.image";
    d.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
    d.writeConfig("Image", "file:///usr/share/wallpapers/ROAT/");
    d.writeConfig("FillMode", 2);
}
