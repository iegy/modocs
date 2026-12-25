#!/usr/bin/env bash
# Builds two packages for the phone's Python that have no ready build: pikepdf with its qpdf library, and the TMO engine.
# Usage: python-wasm.sh OUTPUT_FOLDER   (needs Python 3.14 as python3.14, cmake, git and rustup)
set -euo pipefail
out=$(mkdir -p "$1" && cd "$1" && pwd); repo=$(cd "$(dirname "$0")/../.." && pwd); work=$(mktemp -d); cd "$work"
pyodide=314.0.8 emsdk=5.0.3 qpdf=12.4.4 pikepdf=10.19.0
python3.14 -m venv py; . py/bin/activate
pip install -q pyodide-build==0.39.4 pip
pyodide xbuildenv install "$pyodide" > xbuildenv.log 2>&1 || { tail -20 xbuildenv.log; exit 1; }
git clone -q --depth 1 --branch "$emsdk" https://github.com/emscripten-core/emsdk
emsdk/emsdk install "$emsdk" > emsdk.log 2>&1; emsdk/emsdk activate "$emsdk" >> emsdk.log 2>&1; . emsdk/emsdk_env.sh > /dev/null 2>&1
embuilder build --pic zlib libjpeg >> emsdk.log 2>&1
curl -fsSL -o qpdf.tar.gz "https://github.com/qpdf/qpdf/releases/download/v$qpdf/qpdf-$qpdf.tar.gz"
echo "a01a144904e591f075ffb9e9e559efb52996279badd88ac46d662d3bbc5e36ef  qpdf.tar.gz" | sha256sum -c -
pip download -q --no-deps --no-binary :all: --no-build-isolation -d src "pikepdf==$pikepdf" 2> /dev/null || curl -fsSL -o pikepdf.tar.gz "$(python -c "import json,urllib.request;print(next(u['url'] for u in json.load(urllib.request.urlopen('https://pypi.org/pypi/pikepdf/$pikepdf/json'))['urls'] if u['packagetype']=='sdist'))")"
[ -f pikepdf.tar.gz ] || mv src/*.tar.gz pikepdf.tar.gz
echo "9d280439b616c3044b5713c52c2fce2fed6ed7768a578348d62b2ac3829ed4e7  pikepdf.tar.gz" | sha256sum -c -
tar xzf qpdf.tar.gz; tar xzf pikepdf.tar.gz
root=$(em-config CACHE)/sysroot; libraries=$root/lib/wasm32-emscripten/pic
flags="-O2 -g0 -fPIC -fwasm-exceptions -sSUPPORT_LONGJMP=wasm"
emcmake cmake -S "qpdf-$qpdf" -B qpdf-build -G "Unix Makefiles" -DCMAKE_BUILD_TYPE=Release -DBUILD_SHARED_LIBS=OFF -DBUILD_STATIC_LIBS=ON \
  -DUSE_IMPLICIT_CRYPTO=OFF -DREQUIRE_CRYPTO_NATIVE=ON -DCMAKE_C_FLAGS="$flags" -DCMAKE_CXX_FLAGS="$flags" -DRANDOM_DEVICE=/dev/urandom \
  -DZLIB_H_PATH="$root/include" -DZLIB_LIB_PATH="$libraries/libz.a" -DLIBJPEG_H_PATH="$root/include" -DLIBJPEG_LIB_PATH="$libraries/libjpeg.a" > qpdf.log 2>&1 || { tail -30 qpdf.log; exit 1; }
make -C qpdf-build -j"$(nproc)" libqpdf >> qpdf.log 2>&1 || { tail -30 qpdf.log; exit 1; }
export QPDF_SOURCE_TREE=$work/qpdf-$qpdf QPDF_BUILD_LIBDIR=$work/qpdf-build/libqpdf LDFLAGS="$libraries/libz.a $libraries/libjpeg.a" SKBUILD_CMAKE_ARGS="-DCMAKE_CXX_FLAGS=-includecstdio"
cd "pikepdf-$pikepdf"; pyodide build . --outdir "$out" > "$work/pikepdf.log" 2>&1 || { tail -40 "$work/pikepdf.log"; exit 1; }

# The TMO engine, from the same commit as on Windows.
commit=$(grep -oE '[0-9a-f]{40}' "$repo/third_party/tmo/README.md" | head -1)
git init -q "$work/tmo"; git -C "$work/tmo" fetch -q --depth 1 https://github.com/iegy/tmo "$commit"; git -C "$work/tmo" checkout -q FETCH_HEAD
unset LDFLAGS SKBUILD_CMAKE_ARGS
# TMO Studio: its pages and its three engines for a browser, built as on Windows.
(
  cd "$work/tmo"; rustup target add wasm32-unknown-unknown > "$work/studio.log" 2>&1
  cargo install --quiet --locked wasm-bindgen-cli --version "$(grep -A1 'name = "wasm-bindgen"' Cargo.lock | grep -oE '[0-9]+\.[0-9]+\.[0-9]+')" --root "$work/bindgen" >> "$work/studio.log" 2>&1 || { tail -20 "$work/studio.log"; exit 1; }
  for part in "pkg" "pkg-create --features create" "pkg-import --features import"; do
    read -ra words <<< "$part"
    cargo build --quiet --locked --target wasm32-unknown-unknown -p tmo-wasm --profile wasm "${words[@]:1}"
    "$work/bindgen/bin/wasm-bindgen" --target web --no-typescript --remove-name-section --remove-producers-section --out-dir "viewer/${words[0]}" target/wasm32-unknown-unknown/wasm/tmo_wasm.wasm
  done
  cp fonts/{NotoNaskhArabic,Amiri,NotoKufiArabic,NotoSansArabic}-Regular.ttf LICENSE NOTICE viewer/
  rm -f viewer/{build.sh,check-i18n.py,sw.js,manifest.webmanifest} viewer/pkg*/.gitignore; cp -r viewer "$out/studio"
)
# Its functions are also marked for JavaScript pages. Those marks ask for a loader that Python does not have, so they come off here.
sed -i -E '/^\s*#\[wasm_bindgen(\([^]]*\))?\]\s*$/d; s/^use wasm_bindgen::prelude::\*;$/pub struct JsError(#[allow(dead_code)] String);\nimpl JsError { pub fn new(text: \&str) -> Self { JsError(text.to_string()) } }/' "$work/tmo/crates/tmo-wasm/src/lib.rs"
sed -i -E '/^wasm-bindgen\b/d' "$work/tmo/crates/tmo-wasm/Cargo.toml"
rust=$(pyodide config get rust_toolchain); rustup toolchain install "$rust" --profile minimal --target wasm32-unknown-emscripten > "$work/rust.log" 2>&1 || { tail -5 "$work/rust.log"; exit 1; }
export RUSTUP_TOOLCHAIN=$rust CARGO_BUILD_TARGET=wasm32-unknown-emscripten RUSTFLAGS="$(pyodide config get rustflags)"
cd "$work/tmo/packages/python"; pyodide build . --outdir "$out" > "$work/tmo.log" 2>&1 || { tail -40 "$work/tmo.log"; exit 1; }
ls -la "$out"
