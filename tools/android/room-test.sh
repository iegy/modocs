#!/usr/bin/env bash
# Builds the phone's Mo Drop room for a computer and tests it. Needs Java and Python's cryptography package.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "$here/../.." && pwd); work=$(mktemp -d); trap 'rm -rf "$work"' EXIT
curl -fsSL --retry 6 --retry-delay 15 --retry-all-errors -o "$work/json.jar" https://repo1.maven.org/maven2/org/json/json/20250517/json-20250517.jar
echo "3ea61b2a06e31edf1c91134fe9106b0ebb16628be169f3db75bc7a2b06b45796  $work/json.jar" | sha256sum -c --quiet -
mkdir "$work/classes"; javac -d "$work/classes" -cp "$work/json.jar" "$repo/src/android/java/net/iegy/modocs/DropRoom.java" "$here/room/Main.java"
PYTHONPATH="$repo/src/tools" python3 -c "import sys, tool_drop; open(sys.argv[1], 'wb').write(tool_drop.certificate('127.0.0.1')[0])" "$work/room.pem"
LC_ALL=C.UTF-8 python3 "$here/room/test_room.py" "$work" "$work/classes" "$work/json.jar" "$repo/src/tools/drop"
