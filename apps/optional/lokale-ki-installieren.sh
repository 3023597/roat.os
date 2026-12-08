#!/usr/bin/bash
# ROAT OS – optionale lokale KI (wird NICHT automatisch installiert).
# Aufruf bei Bedarf:  bash /usr/share/roat/optional/lokale-ki-installieren.sh
# Installiert Ollama und AnythingLLM als Flatpak in den Benutzerbereich, LM Studio als AppImage-Hinweis.
# Danach fragt die Firewall (OpenSnitch) bei der ersten Verbindung nach – Modelle laden braucht Internet.
set -euo pipefail
echo "Optionale lokale KI für ROAT OS"
echo "Es werden installiert (nur für dich, nicht systemweit):"
echo "  • Alpaca (Oberfläche mit eingebautem Ollama)   – Flathub: com.jeffser.Alpaca"
echo "  • AnythingLLM                                   – Flathub: com.anythingllm.anythingllm"
read -r -p "Fortfahren? [j/N] " antwort
[[ "${antwort,,}" == "j" ]] || { echo "Abgebrochen."; exit 0; }
flatpak install --user -y flathub com.jeffser.Alpaca
flatpak install --user -y flathub com.anythingllm.anythingllm || \
    echo "AnythingLLM ist auf Flathub nicht verfügbar – Download über https://anythingllm.com (AppImage)."
cat <<'TXT'

Fertig.
• Alpaca enthält Ollama; Modelle lädst du in Alpaca über „Modelle verwalten“.
• LM Studio gibt es als AppImage unter https://lmstudio.ai – herunterladen, ausführbar machen, starten.
• Die Grafikkarte (RTX 3090) wird über die Nvidia-Treiber des Images genutzt.
TXT
