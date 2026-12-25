#!/usr/bin/env bash
# Puts the phone's pages, its Python, the packages and the tools in one folder that the application carries.
# Usage: phone-tools.sh PIKEPDF_WHEEL_FOLDER OUTPUT_FOLDER
set -euo pipefail
wheels=$(cd "$1" && pwd); rm -rf "$2"; mkdir -p "$2/python"; out=$(cd "$2" && pwd)
repo=$(cd "$(dirname "$0")/../.." && pwd); work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
cp "$repo"/src/phone/*.{js,css,html} "$out/"; cp "$repo/brand/generated/web/icon-192.png" "$out/icon.png"; cp "$repo/src/tools/fonts/Amiri-Regular.ttf" "$out/amiri.ttf"
take() { [ -f "$out/python/$1" ] || curl -fsSL --retry 4 -o "$out/python/$1" "$2"; echo "$3  $out/python/$1" | sha256sum -c --quiet -; }
curl -fsSL --retry 4 -o "$work/pyodide.tgz" https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz
echo "9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb  $work/pyodide.tgz" | sha256sum -c --quiet -
tar xzf "$work/pyodide.tgz" -C "$work"
cp "$work"/package/{pyodide.mjs,pyodide.asm.mjs,pyodide.asm.wasm,python_stdlib.zip,pyodide-lock.json} "$out/python/"
while read -r file url sum; do take "$file" "$url" "$sum"; done < <(python3 -c "
import json; [print(p['file'], p['url'], p['sha256']) for p in json.load(open('$repo/tools/android/phone-packages.json'))]")
cp "$wheels"/pikepdf-*.whl "$out/python/"
(cd "$out/python" && python3 -c "import glob,json; json.dump(sorted(glob.glob('*.whl')), open('packages.json', 'w'))")
mkdir "$work/tools"; cp "$repo"/src/tools/*.py "$work/tools/"; cp -r "$repo/src/tools/fonts" "$repo"/src/phone/python/. "$work/tools/"
find "$work/tools" -name __pycache__ -prune -exec rm -rf {} +
(cd "$work/tools" && python3 -m zipfile -c "$out/python/tools.zip" ./*)
du -sh "$out"
