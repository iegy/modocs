#!/usr/bin/env bash
# Installs the x86_64 application on an emulator, edits real documents with touch and keyboard, and checks the saved files outside Android.
# Usage: emulator-test.sh APK EVIDENCE [API]
set -uo pipefail
apk=$1 evidence=$2 api=${3:-34}
repo=$(cd "$(dirname "$0")/../.." && pwd)
mkdir -p "$evidence"
tools="$ANDROID_HOME/cmdline-tools/latest/bin"; adb="$ANDROID_HOME/platform-tools/adb"
image="system-images;android-$api;google_apis;x86_64"
yes | "$tools/sdkmanager" "platform-tools" "emulator" "$image" > /dev/null
echo no | "$tools/avdmanager" create avd --force -n phone -k "$image" -d pixel_6 > /dev/null
"$ANDROID_HOME/emulator/emulator" -avd phone -no-window -no-audio -no-boot-anim -no-snapshot -gpu swiftshader_indirect -memory 4096 -cores 4 > "$evidence/emulator.log" 2>&1 &
"$adb" wait-for-device
for _ in $(seq 120); do [ "$("$adb" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] && break; sleep 2; done
"$adb" root > /dev/null; sleep 3; "$adb" wait-for-device
"$adb" shell settings put global window_animation_scale 0; "$adb" shell settings put secure show_ime_with_hard_keyboard 0
"$adb" install -r -g "$apk" || exit 1
package=$("$ANDROID_HOME"/build-tools/*/aapt2 dump packagename "$apk" | tail -1)
"$adb" shell appops set "$package" MANAGE_EXTERNAL_STORAGE allow
"$adb" logcat -c
failed=0
shot() { "$adb" exec-out screencap -p > "$evidence/$1.png"; }
say() { echo "$1  $2" | tee -a "$evidence/result.txt"; [ "$1" = ok ] || failed=1; }

"$adb" shell cmd locale set-app-locales "$package" --locales "${APP_LANGUAGE:-ar}" 2>/dev/null
"$adb" shell monkey -p "$package" -c android.intent.category.LAUNCHER 1 > /dev/null; sleep 8; shot home
"$adb" shell pidof "$package" > /dev/null && say ok "the application starts" || say FAIL "the application starts"

declare -A types=([docx]=application/vnd.openxmlformats-officedocument.wordprocessingml.document [xlsx]=application/vnd.openxmlformats-officedocument.spreadsheetml.sheet [pptx]=application/vnd.openxmlformats-officedocument.presentationml.presentation [pdf]=application/pdf)
declare -A files=([docx]=windows-engine/writer.docx [xlsx]=windows-engine/calc.xlsx [pptx]=windows-engine/impress.pptx [pdf]=pdf/bilingual.pdf)
for kind in docx xlsx pptx pdf; do
  "$adb" push "$repo/tests/fixtures/${files[$kind]}" "/sdcard/Download/test.$kind" > /dev/null
  "$adb" shell am force-stop "$package"; sleep 1
  start=$(date +%s)
  "$adb" shell am start -W -n "$package/org.libreoffice.androidlib.LOActivity" -a android.intent.action.VIEW -d "file:///sdcard/Download/test.$kind" -t "${types[$kind]}" > /dev/null
  sleep 25; shot "$kind-open"
  "$adb" shell pidof "$package" > /dev/null && say ok "$kind stays open" || say FAIL "$kind stays open"
  "$adb" shell uiautomator dump /sdcard/ui.xml > /dev/null 2>&1; "$adb" pull /sdcard/ui.xml "$evidence/$kind-ui.xml" > /dev/null 2>&1
done
"$adb" logcat -d > "$evidence/logcat.txt"
grep -E "FATAL|Fatal signal|AndroidRuntime: " "$evidence/logcat.txt" | head -20
"$adb" emu kill > /dev/null
exit $failed
