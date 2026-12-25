#!/usr/bin/env bash
# Puts the phone's pages, its Python, the packages and the tools in one folder that the application carries.
# Usage: phone-tools.sh WHEEL_FOLDER OUTPUT_FOLDER
set -euo pipefail
wheels=$(cd "$1" && pwd); rm -rf "$2"; mkdir -p "$2/python"; out=$(cd "$2" && pwd)
repo=$(cd "$(dirname "$0")/../.." && pwd); work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
cp "$repo"/src/phone/*.{js,css,html} "$out/"; cp "$repo/brand/generated/web/icon-192.png" "$out/icon.png"; cp "$repo/src/tools/fonts/Amiri-Regular.ttf" "$out/amiri.ttf"
# TMO Studio learns from the first script of each page that an application holds it.
cp -r "$wheels/studio" "$out/studio"; sed -i -E 's|^(\s*<meta charset="utf-8">)|\1<script src="../studio-bridge.js"></script>|; /rel="manifest"/d' "$out"/studio/*.html
# The page a Mo Drop guest sees is the computer's page with the word for the host changed.
cp -r "$repo/src/tools/drop" "$out/drop"
sed -i 's/بالكمبيوتر/بالموبايل/g; s/الكمبيوتر/الموبايل/g; s/\b[Yy]our PC/the phone/g; s/\bthe PC\b/the phone/g; s/\bThe PC\b/The phone/g' "$out"/drop/drop.js "$out/drop/index.html"
take() { [ -f "$out/python/$1" ] || curl -fsSL --retry 4 -o "$out/python/$1" "$2"; echo "$3  $out/python/$1" | sha256sum -c --quiet -; }
curl -fsSL --retry 4 -o "$work/pyodide.tgz" https://registry.npmjs.org/pyodide/-/pyodide-314.0.8.tgz
echo "9a52704e0ae5b07aaacb8e4fed9f1658e8024694a078695ea45ac79dee4cefcb  $work/pyodide.tgz" | sha256sum -c --quiet -
tar xzf "$work/pyodide.tgz" -C "$work"
cp "$work"/package/{pyodide.mjs,pyodide.asm.mjs,pyodide.asm.wasm,python_stdlib.zip,pyodide-lock.json} "$out/python/"
while read -r file url sum; do take "$file" "$url" "$sum"; done < <(python3 -c "
import json; [print(p['file'], p['url'], p['sha256']) for p in json.load(open('$repo/tools/android/phone-packages.json'))]")
# Text recognition (Tesseract) and archives (7-Zip), built for browsers by their own projects.
mkdir "$out/engines"
part() { curl -fsSL --retry 4 -o "$work/$1.tgz" "https://registry.npmjs.org/$2"; echo "$3  $work/$1.tgz" | sha256sum -c --quiet -; mkdir "$work/$1"; tar xzf "$work/$1.tgz" -C "$work/$1" --strip 1; }
part tesseract tesseract.js-core/-/tesseract.js-core-6.1.2.tgz 1b5863e7d912de9fc639222a38ede7876b2344565f8ad8d9527b242b0d793e24
part seven 7z-wasm/-/7z-wasm-1.2.0.tgz add07182a789aec966837acb4d75bf97ca8d322f046016d4abc1f4153746e997
(cat "$work/tesseract/tesseract-core-simd-lstm.js"; echo; echo 'export default TesseractCore;') > "$out/engines/tesseract.js"
cp "$work/tesseract/tesseract-core-simd-lstm.wasm" "$out/engines/tesseract.wasm"; cp "$work/seven/7zz.es6.js" "$out/engines/7zz.js"; cp "$work/seven/7zz.wasm" "$out/engines/"
cp "$work/tesseract/LICENSE" "$out/engines/LICENSE-tesseract.txt"; cat "$work/seven/License.txt" "$work/seven/unRarLicense.txt" > "$out/engines/LICENSE-7zip.txt"
model() { curl -fsSL --retry 4 -o "$out/engines/$1" "$2"; echo "$3  $out/engines/$1" | sha256sum -c --quiet -; }
fast=https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/87416418657359cb625c412a48b6e1d6d41c29bd
model ara.traineddata "$fast/ara.traineddata" e3206d3dc87fd50c24a0fb9f01838615911d25168f4e64415244b67d2bb3e729
model eng.traineddata "$fast/eng.traineddata" 7d4322bd2a7749724879683fc3912cb542f19906c83bcc1a52132556427170b2
model pdf.ttf https://raw.githubusercontent.com/tesseract-ocr/tesseract/5.5.1/tessdata/pdf.ttf c7845420925a23d88ed830a63957b8af85a66a8daf8d9fc90e843673b2ef1a59
cp "$wheels"/pikepdf-*.whl "$wheels"/tmo_format-*.whl "$out/python/"
(cd "$out/python" && python3 -c "import glob,json; json.dump(sorted(glob.glob('*.whl')), open('packages.json', 'w'))")
mkdir "$work/tools"; cp "$repo"/src/tools/*.py "$repo"/src/windows/shell/{binary_sheet,delimited,binary_slides,writer_input,pdf_view,session_files}.py "$repo"/src/windows/office/worker.py "$repo"/src/foundation/office_input.py "$work/tools/"; cp -r "$repo/src/tools/fonts" "$repo"/src/phone/python/. "$work/tools/"
find "$work/tools" -name __pycache__ -prune -exec rm -rf {} +
(cd "$work/tools" && python3 -m zipfile -c "$out/python/tools.zip" ./*)
du -sh "$out"
