#!/usr/bin/env bash
# Baut LocalTune und ROAT's Sidebar für Linux (läuft in der .NET-SDK-Bau-Stufe des Containerfiles).
#   dotnet-publish.sh <quellordner> <zielordner>
set -euo pipefail
SRC="$1"; OUT="$2"
export DOTNET_CLI_TELEMETRY_OPTOUT=1 DOTNET_NOLOGO=1 DOTNET_SKIP_FIRST_TIME_EXPERIENCE=1
mkdir -p "${OUT}"
for paar in "localtune:localtune/LocalTune.Linux/LocalTune.Linux.csproj" "sidebar:sidebar/RoatSidebar.Linux/RoatSidebar.Linux.csproj"; do
    name="${paar%%:*}"; projekt="${SRC}/${paar#*:}"
    if [[ ! -f "${projekt}" ]]; then
        echo "WARNUNG: ${projekt} fehlt – ${name} wird übersprungen." >&2
        continue
    fi
    dotnet publish "${projekt}" -c Release -r linux-x64 --self-contained false -p:DebugType=none -o "${OUT}/${name}"
done
# Gemeinsame .NET-Laufzeit (nur Runtime, kein SDK) für beide Programme
DOTNET_HOME="$(dirname "$(readlink -f "$(command -v dotnet)")")"
mkdir -p "${OUT}/dotnet/shared"
cp -a "${DOTNET_HOME}/dotnet" "${DOTNET_HOME}/host" "${DOTNET_HOME}/LICENSE.txt" "${DOTNET_HOME}/ThirdPartyNotices.txt" "${OUT}/dotnet/" 2>/dev/null || \
    cp -a "${DOTNET_HOME}/dotnet" "${DOTNET_HOME}/host" "${OUT}/dotnet/"
cp -a "${DOTNET_HOME}/shared/Microsoft.NETCore.App" "${OUT}/dotnet/shared/"
"${OUT}/dotnet/dotnet" --list-runtimes
