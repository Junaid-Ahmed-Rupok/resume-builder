#!/usr/bin/env bash
# Emulator check used by the GitHub build: install the APK, open the app, try the sample,
# open the preview and press "Save PDF". Saves a screenshot after each step in $SHOTS and
# fails if the app crashed or the page logged an error.
set -u
APK="$1"
SHOTS="${SHOTS:-shots}"
PKG=com.seamline.app
mkdir -p "$SHOTS"

shot() { adb exec-out screencap -p > "$SHOTS/$1.png"; }

# Tap the first thing on screen whose text or description is exactly $1.
tap() {
  adb shell uiautomator dump /sdcard/ui.xml >/dev/null 2>&1
  adb pull /sdcard/ui.xml "$SHOTS/ui.xml" >/dev/null 2>&1
  local xy
  xy=$(python3 - "$1" "$SHOTS/ui.xml" <<'PY'
import re, sys
import xml.etree.ElementTree as ET
label, path = sys.argv[1], sys.argv[2]
for node in ET.parse(path).iter("node"):
    if label in (node.get("text", "").strip(), node.get("content-desc", "").strip()):
        x1, y1, x2, y2 = map(int, re.findall(r"\d+", node.get("bounds")))
        print((x1 + x2) // 2, (y1 + y2) // 2)
        break
PY
)
  if [ -z "$xy" ]; then
    echo "::warning::Couldn't find \"$1\" on screen"
    return 1
  fi
  adb shell input tap $xy
}

adb logcat -c
adb install -r "$APK" || exit 1
adb shell am start -W -n "$PKG/.MainActivity"
sleep 15
shot 1-home
tap "Try the sample" && sleep 5
shot 2-editor
tap "Preview" && sleep 4
shot 3-preview
tap "Save PDF" && sleep 8
shot 4-save-pdf
adb shell input keyevent KEYCODE_BACK
sleep 3
shot 5-back

adb logcat -d > "$SHOTS/logcat.txt"
status=0
if grep -q "FATAL EXCEPTION" "$SHOTS/logcat.txt"; then
  echo "::error::The app crashed. See logcat.txt."
  status=1
fi
if grep -E "chromium.*(Uncaught|Refused to)" "$SHOTS/logcat.txt"; then
  echo "::error::The builder page logged an error. See logcat.txt."
  status=1
fi
if ! adb shell pidof "$PKG" >/dev/null; then
  echo "::error::The app isn't running at the end of the check."
  status=1
fi
exit $status
