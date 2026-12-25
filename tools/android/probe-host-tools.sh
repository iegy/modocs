#!/usr/bin/env bash
# Run from the freshly configured engine on the x86-64 Linux build host.
set -euo pipefail
engine=$(pwd -P)
evidence=${1:?pass an absolute evidence directory}
mkdir -p "$evidence"
checker="$(dirname "$(realpath "$0")")/../check_android_host_tools.py"
registry="$engine/workdir/UnoApiTarget/udkapi.rdb"
native="$engine/workdir_for_build/LinkTarget/Executable"
test ! -e "$registry"

settings() {
    grep -HE '^(export )?(OS|CPUNAME|CC|CXX|CROSS_COMPILING|WORKDIR|INSTDIR|INSTROOT)(_FOR_BUILD)?=' config_{host,build}.mk
}

settings > "$evidence/bindings-before.txt"
config_rc=0
python3 "$checker" "$engine" --config-only > "$evidence/config-check-before.log" 2>&1 || config_rc=$?
cat "$evidence/config-check-before.log"
echo "Original config checker exit=$config_rc"

# Save the actual make/timeout exit even if the toolchain or a download fails.
native_rc=0
/usr/bin/time -v timeout --kill-after=30s 20m make -j"$(nproc)" cross-toolset > "$evidence/cross-toolset.log" 2>&1 || native_rc=$?
tail -40 "$evidence/cross-toolset.log"
echo "cross-toolset exit=$native_rc"
if (( native_rc != 0 )); then exit "$native_rc"; fi
for tool in concat-deps svidl unoidl-write; do
    test -x "$native/$tool"
    file -L "$native/$tool" | tee -a "$evidence/native-tools.txt"
    readelf -h "$native/$tool" | grep -F 'Advanced Micro Devices X86-64' >> "$evidence/native-tools.txt"
    sha256sum "$native/$tool" >> "$evidence/native-tools.txt"
done

build_registry() {
    timeout --kill-after=15s 3m make -C udkapi -j2 verbose=t "$registry"
}

if (( config_rc != 0 )); then
    before_rc=0
    build_registry > "$evidence/registry-before.log" 2>&1 || before_rc=$?
    tail -8 "$evidence/registry-before.log"
    echo "Before correction: registry exit=$before_rc"
    test "$before_rc" -eq 2
    grep -F "$engine/workdir/LinkTarget/Executable/unoidl-write" "$evidence/registry-before.log" | tail -2
    test ! -e "$registry"
fi
python3 "$checker" "$engine" --repair-known-paths --config-only
settings > "$evidence/bindings-after.txt"
python3 "$checker" "$engine"
build_registry 2>&1 | tee "$evidence/registry-after.log"
grep -F "$native/unoidl-write" "$evidence/registry-after.log" > /dev/null
test -s "$registry"
# Check the binary UNO registry signature independently of gbuild's exit code.
python3 - "$registry" <<'PY'
from pathlib import Path
import sys
with Path(sys.argv[1]).open("rb") as registry:
    if registry.read(8) != b"UNOIDL\xff\x00":
        sys.exit("Unexpected UNO type registry signature")
PY
cp "$registry" "$evidence/"
(cd "$evidence" && sha256sum udkapi.rdb | tee registry.sha256)
