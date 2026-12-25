#!/usr/bin/env bash
# Builds pikepdf and the qpdf library inside it for the phone's Python. No ready package exists for this version.
# Usage: pikepdf-wasm.sh OUTPUT_FOLDER   (needs Python 3.14 as python3.14, cmake and git)
set -euo pipefail
out=$(mkdir -p "$1" && cd "$1" && pwd); work=$(mktemp -d); cd "$work"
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
ls -la "$out"
