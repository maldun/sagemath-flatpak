#!/usr/bin/env bash
# Build (and optionally install / bundle) the SageMath flatpak.
#
#   ./build.sh               build and install for the current user
#   ./build.sh --bundle      additionally write sagemath-<version>.flatpak
#   ./build.sh --no-install  only build into ./build-dir and ./repo
#   ./build.sh --jobs 8      limit parallel compile jobs (default: all cores)
#
# Needs: flatpak, ~25 GB free disk space, ~40 min on 24 cores (several hours on 4).
set -euo pipefail

APP_ID=org.sagemath.SageMath
MANIFEST=org.sagemath.SageMath.yml
BUILDER_ID=org.flatpak.Builder

cd "$(dirname "$(readlink -f "$0")")"

install=1
bundle=0
jobs=""
while [ $# -gt 0 ]; do
    case "$1" in
        --bundle) bundle=1 ;;
        --no-install) install=0 ;;
        --jobs) jobs="$2"; shift ;;
        -h|--help) sed -n '2,9p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
        *) echo "unknown option: $1 (see --help)" >&2; exit 2 ;;
    esac
    shift
done

command -v flatpak >/dev/null || { echo "flatpak is not installed; see https://flatpak.org/setup/" >&2; exit 1; }

echo ">> Making sure the Flathub remote and flatpak-builder are available (user installation)"
flatpak remote-add --user --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo
flatpak info --user "$BUILDER_ID" >/dev/null 2>&1 || flatpak info --system "$BUILDER_ID" >/dev/null 2>&1 \
    || flatpak install --user -y --noninteractive flathub "$BUILDER_ID"

args=(--user --force-clean --install-deps-from=flathub --ccache --repo=repo)
[ "$install" = 1 ] && args+=(--install)
[ -n "$jobs" ] && args+=(--jobs="$jobs")

echo ">> Building $APP_ID (log: build.log)"
if ! flatpak run --filesystem=host "$BUILDER_ID" "${args[@]}" build-dir "$MANIFEST" 2>&1 | tee build.log; then
    echo "Build failed, see build.log" >&2
    exit 1
fi

if [ "$bundle" = 1 ]; then
    version=$(sed -n 's/.*<release version="\([^"]*\)".*/\1/p' data/$APP_ID.metainfo.xml | head -1)
    echo ">> Writing sagemath-$version.flatpak"
    flatpak build-bundle --runtime-repo=https://dl.flathub.org/repo/flathub.flatpakrepo \
        repo "sagemath-$version.flatpak" "$APP_ID"
fi

echo ">> Done."
[ "$install" = 1 ] && echo "   Run with: flatpak run $APP_ID"
exit 0
