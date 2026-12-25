#!/usr/bin/env bash
# Builds the MoDocs Android application in a pinned upstream checkout whose engine is already built.
# Usage: build-app.sh ABI EVIDENCE   (run from the upstream checkout)
set -euo pipefail
abi=$1 evidence=$2
repo=$(cd "$(dirname "$0")/../.." && pwd)
export CONFIG_SHELL=/bin/bash
for change in "$repo"/tools/android/patches/*.patch; do git apply --verbose "$change"; done
./autogen.sh > "$evidence/app-autogen.log" 2>&1
./configure --enable-androidapp --with-lo-builddir="$PWD/engine" --with-android-abi="$abi" \
  --with-app-name=MoDocs --with-app-package-name=net.iegy.modocs --with-app-branding="$repo/packaging/android/brand" \
  --with-android-package-versioncode=0.8.0-80 --with-vendor='Mohammed Hussein | iegy.net' --with-info-url=https://iegy.net/modocs/ \
  > "$evidence/app-configure.log" 2>&1 || { tail -40 "$evidence/app-configure.log"; exit 1; }
make -j"$(nproc)" > "$evidence/app-make.log" 2>&1 || { grep -nE 'rror|\*\*\*' "$evidence/app-make.log" | tail -40; tail -40 "$evidence/app-make.log"; exit 1; }
cd android
./gradlew --no-daemon --console=plain assembleDebug assembleRelease > "$evidence/gradle.log" 2>&1 || { grep -nE 'rror|FAILED|went wrong' -A6 "$evidence/gradle.log" | tail -60; exit 1; }
find . -name '*.apk' -exec ls -la {} +
find . -name '*.apk' -exec cp {} "$evidence/" \;
cd "$evidence" && sha256sum ./*.apk | tee SHA256SUMS
