# Spiele-Kompatibilität unter ROAT OS

Stand: **9. Dezember 2026**. Grundlage: die im Briefing genannten Spiele und Launcher aus Roberts
Systeminfo, abgeglichen mit ProtonDB, der Anti-Cheat-Liste von GamingOnLinux und den Hersteller-Foren.
Spiele ändern sich mit jedem Update – vor dem Umzug eines Spiels kurz auf ProtonDB nachsehen.

**Legende:** 🟢 läuft · 🟡 läuft mit Einschränkungen · 🔴 nur Windows (Dual-Boot nutzen)

## Spiele

| Spiel | Status | Was zu beachten ist | Quelle |
|---|---|---|---|
| **EA SPORTS FC 25 / 26 / 27** | 🔴 nur Windows | EA Javelin Anticheat lässt Linux/Proton nicht zu – auch nicht offline-Karriere über den normalen Start. EA hat 2026 per Stellenanzeige Linux-Unterstützung für Javelin in Aussicht gestellt, angekündigt ist nichts. | GamingOnLinux Anti-Cheat-Liste (Status „Broken“ für FC 24–27); EA-Forum (Community-Manager: FC 26 nicht kompatibel) |
| **Microsoft Flight Simulator 2020** (Microsoft-Store-Version) | 🔴 nur Windows | Die Store-/Xbox-App-Fassung hängt an Windows-Diensten und lässt sich unter Linux nicht installieren. Nur die **Steam-Fassung** läuft über Proton (ohne Garantie, VR unzuverlässig) – die Store-Lizenz gilt dort nicht. | flyawaysimulation.com (Linux-Ratgeber MSFS); MSFS-Forum |
| **Xbox-App / Game Pass für PC** | 🔴 nur Windows | Keine Linux-Version, läuft nicht unter Wine/Proton. Alternative nur Cloud-Gaming im Browser. | allgemein bekannt; s. o. |
| **Cyberpunk 2077** | 🟢 läuft | ProtonDB „Gold“ bei rund 2 800 Berichten, Steam Deck Verified. Auf Nvidia mit aktuellem Treiber inkl. DLSS und Raytracing; nach großen Patches ggf. GE-Proton wählen. Startoption für schnelleren Start: `--launcher-skip`. GOG-Fassung über Heroic. | ProtonDB App 1091500; gamingpcguru.com Statusbericht (Nov. 2026) |
| **Red Dead Redemption 2** | 🟢 Story · 🟡 Online | ProtonDB „Gold“ mit Tendenz „Platinum“, Steam Deck „Playable“. Red Dead Online funktioniert ebenfalls, kein blockierender Anti-Cheat; gelegentlich hakt der Rockstar Launcher nach Updates. | ProtonDB App 1174180; gamingpcguru.com Statusbericht (Nov. 2026) |
| **Star Citizen** | 🟡 Einschränkungen | Keine offizielle Unterstützung. Läuft über den **LUG Helper** der Star-Citizen-Linux-Community (Lutris + eigener Wine-Runner), Easy Anti-Cheat wird dabei passend eingerichtet. Nach Spiel-Updates kann es haken, bis die Community nachzieht. | Star Citizen LUG (GitHub `starcitizen-lug/lug-helper`, Wiki); GamingOnLinux: Anti-Cheat „Works“ |
| **Ready or Not** | 🟢 Einzelspieler · 🟡 Mehrspieler | Einzelspieler läuft gut (Leistung ähnlich Windows). Mehrspieler auf offiziellen Servern hängt vom Anti-Cheat-Stand ab; wechselt das Spiel auf FACEIT, bleiben nur Community-Server. | ProtonDB App 1144200 |

## Launcher

| Launcher | Status | Weg in ROAT OS | Hinweis |
|---|---|---|---|
| **Steam** | 🟢 | vorinstalliert | Proton und GE-Proton dabei; Spiele-Import für S:/O: |
| **Epic Games, GOG** | 🟢 | **Heroic** (vorinstalliert) | Anmeldung in Heroic |
| **EA app** | 🟡 | Lutris (Installationsskript „EA App“) oder Steam-Spiel mit Proton | Läuft meist, EA-Updates brechen sie aber immer wieder; Valve und die Lutris-Runner reparieren das jeweils nach (zuletzt Proton Experimental im Januar 2026). Javelin-Spiele bleiben trotzdem gesperrt. |
| **Ubisoft Connect** | 🟢 | Lutris-Skript oder als Steam-Spiel mit Proton | GE-Proton bringt regelmäßig Ubisoft-Korrekturen mit |
| **Battle.net** | 🟢 | Lutris-Skript | – |
| **Rockstar Games Launcher** | 🟢/🟡 | wird von RDR2/GTA automatisch mitgestartet | gelegentliche Anmeldeprobleme nach Updates |
| **RSI Launcher** (Star Citizen) | 🟡 | LUG Helper | siehe Star Citizen |

## Unter Linux nicht nötig

| Windows-Programm | Ersatz in ROAT OS |
|---|---|
| Cheat Engine, WeMod | entfällt |
| Razer Synapse | OpenRazer (Treiber) – DPI/Tasten per Polychromatic aus „Programme installieren“ |
| NVIDIA App | Nvidia-Treiber kommt mit dem System, Updates wöchentlich mit dem Image |
| MSI Afterburner + RTSS | **MangoHud** (FPS, Temperaturen, Auslastung; Umschalt rechts + F12) |
| Gigabyte RGB Fusion | **OpenRGB** |

## Faustregel

1. Spiel auf `https://www.protondb.com` suchen. **Platinum/Gold** → bedenkenlos umziehen.
2. Steht dort ein Anti-Cheat mit Status „Broken“ (Liste: `https://areweanticheatyet.com` bzw.
   GamingOnLinux), bleibt das Spiel unter Windows.
3. Läuft ein Spiel mit dem Standard-Proton nicht: Steam → Eigenschaften → Kompatibilität →
   **GE-Proton** wählen.

### Quellen

* ProtonDB – Cyberpunk 2077: `https://www.protondb.com/app/1091500`
* ProtonDB – Red Dead Redemption 2: `https://www.protondb.com/app/1174180`
* ProtonDB – Ready or Not: `https://www.protondb.com/app/1144200`
* GamingOnLinux – Anti-Cheat EA Javelin: `https://www.gamingonlinux.com/anticheat/vendor/ea-javelin-anticheat/`
* GamingOnLinux – EA SPORTS FC 26: `https://www.gamingonlinux.com/itemdb/app/43028`
* GamingOnLinux – Javelin-Stellenanzeige (März 2026): `https://www.gamingonlinux.com/2026/03/ea-javelin-anticheat-job-listing-mentions-future-support-for-linux-and-proton/`
* GamingOnLinux – EA app per Proton Experimental repariert (Jan./Feb. 2026): `https://www.gamingonlinux.com/2026/01/proton-experimental-updated-to-fix-the-ea-app-again-on-steamos-linux/`
* EA-Forum – FC 26 unter Linux: `https://forums.ea.com/discussions/fc-26-technical-issues-es/ea-fc-26-no-inicia-en-linux-nobara-43--fedora-desde-epic-games/13554267`
* Star Citizen LUG Helper: `https://github.com/starcitizen-lug/lug-helper`
* Statusberichte Cyberpunk / RDR2: `https://gamingpcguru.com/cyberpunk-2077-on-linux-status/`, `https://gamingpcguru.com/red-dead-redemption-2-on-linux-status/`
* MSFS unter Linux: `https://flyawaysimulation.com/ask/answers/microsoft-flight-simulator-ubuntu-linux/`
