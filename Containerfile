# ROAT OS – eigenes System-Image auf Basis von Bazzite
#
# Gebaut wird es von .github/workflows/build.yml in zwei Varianten:
#   roat-os-nvidia  ← ghcr.io/ublue-os/bazzite-nvidia-open:stable  (Nvidia ab GTX 16 / RTX 20)
#   roat-os         ← ghcr.io/ublue-os/bazzite:stable              (AMD- und Intel-Grafik)
#
# Alles steckt im Image – auf den PCs wird nichts per rpm-ostree nachinstalliert.

ARG BASE_IMAGE="ghcr.io/ublue-os/bazzite:stable"
ARG DOTNET_SDK_IMAGE="mcr.microsoft.com/dotnet/sdk:10.0"

# ── Stufe 1: Roberts .NET-Programme (LocalTune, ROAT's Sidebar) für Linux bauen ──
FROM ${DOTNET_SDK_IMAGE} AS dotnet-build
COPY apps/localtune /src/localtune
COPY apps/sidebar /src/sidebar
COPY build_files/dotnet-publish.sh /dotnet-publish.sh
RUN bash /dotnet-publish.sh /src /out

# ── Stufe 2: Bau-Dateien, die nicht ins fertige Image gehören ──
FROM scratch AS ctx
COPY build_files /
COPY system_files /system_files
COPY apps /apps
COPY keys /keys
COPY --from=dotnet-build /out /dotnet-out

# ── Stufe 3: das eigentliche Image ──
FROM ${BASE_IMAGE}

ARG IMAGE_NAME="roat-os"
ARG IMAGE_VENDOR="3023597"
ARG IMAGE_FLAVOR="main"
ARG BASE_IMAGE

RUN --mount=type=bind,from=ctx,source=/,target=/ctx \
    --mount=type=cache,dst=/var/cache \
    --mount=type=cache,dst=/var/log \
    --mount=type=tmpfs,dst=/tmp \
    --mount=type=secret,id=github_token \
    IMAGE_NAME="${IMAGE_NAME}" IMAGE_VENDOR="${IMAGE_VENDOR}" \
    IMAGE_FLAVOR="${IMAGE_FLAVOR}" BASE_IMAGE="${BASE_IMAGE}" \
    bash /ctx/build.sh

RUN bootc container lint
