# shellcheck shell=bash
# Variables de los scripts del emulador. Se cargan con `source`, no se ejecutan.
ANDROID_HOME="${ANDROID_HOME:-$HOME/Android/Sdk}"
ADB="$ANDROID_HOME/platform-tools/adb"
PKG="com.kalexnolasco.cashflet"
AVD="${CASHFLET_AVD:-free-english-test}"
CAPTURAS="${CASHFLET_CAPTURAS:-${TMPDIR:-/tmp}/cashflet-capturas}"
mkdir -p "$CAPTURAS"
