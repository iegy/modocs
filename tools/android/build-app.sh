#!/usr/bin/env bash
# Builds the MoDocs Android application in a pinned upstream checkout whose engine is already built.
# Usage: build-app.sh ABI EVIDENCE PHONE   (run from the upstream checkout; PHONE is the folder phone-tools.sh made)
set -euo pipefail
abi=$1 evidence=$2 phone=$(cd "$3" && pwd)
repo=$(cd "$(dirname "$0")/../.." && pwd)
export CONFIG_SHELL=/bin/bash
for change in "$repo"/tools/android/patches/*.patch; do git apply --verbose "$change"; done
cp -r "$repo/src/android/java/." android/app/src/main/java/
mkdir -p android/app/src/main/assets; cp -r "$phone" android/app/src/main/assets/phone
./autogen.sh > "$evidence/app-autogen.log" 2>&1
./configure --enable-androidapp --with-lo-builddir="$PWD/engine" --with-android-abi="$abi" \
  --with-app-name=MoDocs --with-app-package-name=net.iegy.modocs --with-app-branding="$repo/packaging/android/brand" \
  --with-android-package-versioncode=0.8.0-87 --with-vendor='Mohammed Hussein | iegy.net' --with-info-url=https://iegy.net/modocs/ \
  > "$evidence/app-configure.log" 2>&1 || { tail -40 "$evidence/app-configure.log"; exit 1; }
make -j"$(nproc)" > "$evidence/app-make.log" 2>&1 || { grep -nE 'rror|\*\*\*' "$evidence/app-make.log" | tail -40; tail -40 "$evidence/app-make.log"; exit 1; }
cd android
# Libraries come from public repositories that are now and then out of reach. Only that is worth another try.
for try in 1 2 3; do
  ./gradlew --no-daemon --console=plain assembleDebug assembleRelease > "$evidence/gradle.log" 2>&1 && break
  if [ "$try" = 3 ] || ! grep -qE 'Could not (resolve|GET|HEAD|download)' "$evidence/gradle.log"; then grep -nE 'rror|FAILED|went wrong' -A6 "$evidence/gradle.log" | tail -60; exit 1; fi
  sleep 30
done
find . -name '*.apk' -exec ls -la {} +
find . -name '*.apk' -exec cp {} "$evidence/" \;
cd "$evidence" && sha256sum ./*.apk | tee SHA256SUMS
