#!/usr/bin/env bash
# Name, Logo, Bildinformationen und Signaturprüfung für ROAT OS.
set -euo pipefail
# shellcheck source=build_files/lib.sh
source "${CTX}/lib.sh"

# ── Name im Bootmenü und in den Systeminformationen ──
OSR=/usr/lib/os-release
FEDORA_VER="$(rpm -E %fedora)"
sed -i -E "s|^PRETTY_NAME=.*|PRETTY_NAME=\"ROAT OS (Bazzite, Fedora ${FEDORA_VER})\"|" "${OSR}"
grep -q '^VARIANT_ID=' "${OSR}" && sed -i -E "s|^VARIANT_ID=.*|VARIANT_ID=${IMAGE_NAME}|" "${OSR}" || echo "VARIANT_ID=${IMAGE_NAME}" >> "${OSR}"
sed -i -E '/^(HOME_URL|DOCUMENTATION_URL|SUPPORT_URL|BUG_REPORT_URL)=/d' "${OSR}"
echo "HOME_URL=\"https://github.com/${IMAGE_VENDOR}/roat.os\"" >> "${OSR}"

cat > /etc/xdg/kcm-about-distrorc <<EOF2
[General]
Name=ROAT OS
LogoPath=/usr/share/icons/hicolor/scalable/apps/roat-os.svg
Website=https://github.com/${IMAGE_VENDOR}/roat.os
Variant=${IMAGE_NAME} · Basis Bazzite · Fedora ${FEDORA_VER}
EOF2

# ── Bildinformationen für ujust/uupd (eigenes Image als Update-Quelle) ──
INFO=/usr/share/ublue-os/image-info.json
if [[ -f "${INFO}" ]]; then
    python3 - "${INFO}" <<PY
import json, sys
p = sys.argv[1]
d = json.load(open(p))
d.update({"image-name": "${IMAGE_NAME}", "image-vendor": "${IMAGE_VENDOR}",
          "image-ref": "ostree-image-signed:docker://ghcr.io/${IMAGE_VENDOR}/${IMAGE_NAME}",
          "image-tag": "latest", "image-flavor": "${IMAGE_FLAVOR}", "base-image-name": d.get("base-image-name", "kinoite")})
json.dump(d, open(p, "w"), indent=2)
PY
fi

# ── Signaturprüfung: ROAT-Images nur mit gültiger cosign-Signatur annehmen ──
if [[ -f "${CTX}/keys/cosign.pub" ]]; then
    install -Dm0644 "${CTX}/keys/cosign.pub" /etc/pki/containers/roat-os.pub
    install -Dm0644 /dev/stdin /etc/containers/registries.d/roat-os.yaml <<EOF2
docker:
  ghcr.io/${IMAGE_VENDOR}:
    use-sigstore-attachments: true
EOF2
    POLICY=/etc/containers/policy.json
    [[ -f "${POLICY}" ]] || echo '{"default":[{"type":"insecureAcceptAnything"}],"transports":{"docker":{}}}' > "${POLICY}"
    python3 - "${POLICY}" "${IMAGE_VENDOR}" <<'PY'
import json, sys
p, vendor = sys.argv[1], sys.argv[2]
d = json.load(open(p))
docker = d.setdefault("transports", {}).setdefault("docker", {})
regel = [{"type": "sigstoreSigned", "keyPath": "/etc/pki/containers/roat-os.pub",
          "signedIdentity": {"type": "matchRepository"}}]
for name in ("roat-os", "roat-os-nvidia"):
    docker[f"ghcr.io/{vendor}/{name}"] = regel
json.dump(d, open(p, "w"), indent=4)
print("Signaturprüfung für ghcr.io/%s/roat-os* eingetragen." % vendor)
PY
else
    warnung "Kein Signaturschlüssel (Secret SIGNING_SECRET) – Image ohne Signaturprüfung gebaut (siehe Installationsanleitung, Schritt 1)."
fi
