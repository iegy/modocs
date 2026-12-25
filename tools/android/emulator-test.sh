#!/usr/bin/env bash
# Installs the x86_64 application on an emulator, opens documents, and tries the touch gestures people use.
# Usage: emulator-test.sh APK EVIDENCE [API]
# Android 36 is the oldest image whose browser engine can run the editor.
set -uo pipefail
apk=$1 evidence=$2 api=${3:-36}
repo=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p "$evidence"; failed=0
tools="$ANDROID_HOME/cmdline-tools/latest/bin"; adb="$ANDROID_HOME/platform-tools/adb"
step() { echo "$(date +%T) $*"; }
sh_() { timeout 60 "$adb" shell "$@"; }
shot() { timeout 30 "$adb" exec-out screencap -p > "$evidence/$1.png"; }
say() { echo "$1  $2" | tee -a "$evidence/result.txt"; [ "$1" = ok ] || failed=1; }
export ANDROID_AVD_HOME="$evidence/../avd"; mkdir -p "$ANDROID_AVD_HOME"
image="system-images;android-$api;google_apis;x86_64"
step download; (yes || true) | timeout 600 "$tools/sdkmanager" "platform-tools" "emulator" "$image" > "$evidence/sdk.log" 2>&1
step create; echo no | timeout 60 "$tools/avdmanager" create avd --force -n phone -k "$image" -d pixel_6 > "$evidence/avd.log" 2>&1 || cat "$evidence/avd.log"
step start; nohup "$ANDROID_HOME/emulator/emulator" -avd phone -no-window -no-audio -no-boot-anim -no-snapshot -no-metrics -gpu swiftshader_indirect -memory 4096 -cores 4 -partition-size 6000 > "$evidence/emulator.log" 2>&1 < /dev/null &
timeout 180 "$adb" wait-for-device || { say FAIL "the emulator starts"; tail -20 "$evidence/emulator.log"; exit 1; }
for _ in $(seq 150); do [ "$(sh_ getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] && break; sleep 2; done
step booted; sleep 10
sh_ settings put global window_animation_scale 0
step install; timeout 400 "$adb" install -r -g "$apk" || { say FAIL "the application installs"; exit 1; }
package=$("$ANDROID_HOME"/build-tools/37.0.0/aapt2 dump packagename "$apk" 2>/dev/null || ls -d "$ANDROID_HOME"/build-tools/* | tail -1 | xargs -I{} {}/aapt2 dump packagename "$apk")
echo "package $package"; sh_ dumpsys package com.google.android.webview | grep versionName | head -1; "$adb" logcat -c
step home; sh_ monkey -p "$package" -c android.intent.category.LAUNCHER 1 > /dev/null; sleep 12; shot home
sh_ pidof "$package" > /dev/null && say ok "the application starts" || say FAIL "the application starts"
step phone
timeout 60 "$adb" push "$repo/tests/fixtures/phone.pdf" /sdcard/Download/phone.pdf > /dev/null; sh_ am force-stop "$package"
sh_ content call --uri content://media/external/file --method scan_file --arg /storage/emulated/0/Download/phone.pdf > /dev/null; sleep 2
id=$(sh_ content query --uri content://media/external/file --projection _id --where "\"_display_name='phone.pdf'\"" | grep -oE '_id=[0-9]+' | tail -1 | cut -d= -f2)
sh_ am start -W -n "$package/net.iegy.modocs.HomeActivity" -a android.intent.action.VIEW -d "content://media/external/file/$id" -t application/pdf --grant-read-uri-permission | grep -E "Status|Error"
timeout 60 "$adb" push "$repo/tests/fixtures/windows-engine/writer.docx" /sdcard/Download/word.docx > /dev/null
sh_ content call --uri content://media/external/file --method scan_file --arg /storage/emulated/0/Download/word.docx > /dev/null; sleep 2
word=$(sh_ content query --uri content://media/external/file --projection _id --where "\"_display_name='word.docx'\"" | grep -oE '_id=[0-9]+' | tail -1 | cut -d= -f2)
timeout 600 node "$repo/tools/android/home.mjs" "$adb" "$package" "$evidence" || failed=1
mkdir -p "$evidence/results"; timeout 60 "$adb" pull /sdcard/Download/MoDocs "$evidence/results/" > /dev/null 2>&1
declare -A types=([docx]=application/vnd.openxmlformats-officedocument.wordprocessingml.document [xlsx]=application/vnd.openxmlformats-officedocument.spreadsheetml.sheet [pptx]=application/vnd.openxmlformats-officedocument.presentationml.presentation)
declare -A files=([docx]=windows-engine/writer.docx [xlsx]=windows-engine/calc.xlsx [pptx]=windows-engine/impress.pptx)
for kind in docx xlsx pptx; do
  step "$kind"
  timeout 60 "$adb" push "$repo/tests/fixtures/${files[$kind]}" "/sdcard/Download/test.$kind" > /dev/null
  sh_ am force-stop "$package"; sleep 1
# The editor opens what the Android file picker hands over, so give it a content address and not a path.
  sh_ content call --uri content://media/external/file --method scan_file --arg "/storage/emulated/0/Download/test.$kind" > /dev/null; sleep 2
  id=$(sh_ content query --uri content://media/external/file --projection _id --where "\"_display_name='test.$kind'\"" | grep -oE '_id=[0-9]+' | tail -1 | cut -d= -f2)
  echo "$kind is content://media/external/file/$id"
  sh_ am start -W -n "$package/org.libreoffice.androidlib.LOActivity" -a android.intent.action.VIEW -d "content://media/external/file/$id" -t "${types[$kind]}" --grant-read-uri-permission --grant-write-uri-permission | grep -E "Status|Error"
  sleep 8
  sh_ pidof "$package:editor" > /dev/null && say ok "$kind stays open" || say FAIL "$kind stays open"
  timeout 300 node "$repo/tools/android/touch.mjs" "$adb" "$package" "$kind" "$evidence" || failed=1
done
# A document lent for reading only, as chat applications do: MoDocs offers a copy and opens it for editing.
step borrowed; sh_ am force-stop "$package"; sleep 1
sh_ am start -W -n "$package/org.libreoffice.androidlib.LOActivity" -a android.intent.action.VIEW -d "content://media/external/file/$word" -t "${types[docx]}" --grant-read-uri-permission | grep -E "Status|Error"
at=""
for _ in $(seq 25); do
  sh_ uiautomator dump /sdcard/ui.xml > /dev/null 2>&1; at=$(sh_ cat /sdcard/ui.xml | grep -ioE 'text="Edit a copy"[^>]*bounds="[^"]*"' | grep -oE '\[[0-9]+,[0-9]+\]' | tr -d '[]' | tr '\n' ' ')
  [ -n "$at" ] && break; sleep 2
done
shot borrowed
if [ -n "$at" ]; then
  read -r a b <<< "$at"; sh_ input tap $(((${a%,*} + ${b%,*}) / 2)) $(((${a#*,} + ${b#*,}) / 2)); sleep 15; shot borrowed-copy
  sh_ ls /sdcard/Documents/MoDocs | grep -q docx && sh_ pidof "$package:editor" > /dev/null && say ok "a borrowed document is copied and opened" || say FAIL "a borrowed document is copied and opened"
else say FAIL "a copy is offered for a borrowed document"; fi
"$adb" logcat -d > "$evidence/logcat.txt"
if grep -q "FATAL EXCEPTION\|Fatal signal.*modocs" "$evidence/logcat.txt"; then say FAIL "nothing crashed"; grep -A12 "FATAL EXCEPTION\|Fatal signal" "$evidence/logcat.txt" | head -40; else say ok "nothing crashed"; fi
timeout 20 "$adb" emu kill > /dev/null 2>&1
exit $failed
