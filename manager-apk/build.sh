#!/bin/bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
SDK_DIR="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}}"
if [ ! -d "$SDK_DIR" ] && [ -d "$HOME/Android/Sdk" ]; then SDK_DIR="$HOME/Android/Sdk"; fi
TOOLS_DIR="$SDK_DIR/build-tools/36.1.0"
PLATFORM_JAR="$SDK_DIR/platforms/android-36/android.jar"
BUILD_DIR="$PROJECT_DIR/build"
KEY_DIR="$PROJECT_DIR/.signing"
for tool in javac jar keytool python3; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
for tool in aapt2 aapt d8 zipalign apksigner; do
    [ -x "$TOOLS_DIR/$tool" ] || { echo "Missing Android tool: $TOOLS_DIR/$tool" >&2; exit 1; }
done
[ -f "$PLATFORM_JAR" ] || { echo "Install platforms;android-36 in your Android SDK." >&2; exit 1; }
VERSION="$(python3 - "$PROJECT_DIR/AndroidManifest.xml" <<'PY'
import sys, xml.etree.ElementTree as E
print(E.parse(sys.argv[1]).getroot().get('{http://schemas.android.com/apk/res/android}versionName'))
PY
)"
OUTPUT_APK="$PROJECT_DIR/output/singbox-manager-$VERSION.apk"
umask 077
mkdir -p "$BUILD_DIR/classes" "$BUILD_DIR/dex" "$KEY_DIR" "$PROJECT_DIR/output"
chmod 700 "$KEY_DIR"
"$TOOLS_DIR/aapt2" compile --dir "$PROJECT_DIR/res" -o "$BUILD_DIR/resources.zip"
"$TOOLS_DIR/aapt2" link -o "$BUILD_DIR/base.apk" -I "$PLATFORM_JAR" --manifest "$PROJECT_DIR/AndroidManifest.xml" -A "$PROJECT_DIR/assets" "$BUILD_DIR/resources.zip"
javac --release 8 -encoding UTF-8 -classpath "$PLATFORM_JAR" -d "$BUILD_DIR/classes" "$PROJECT_DIR/src/io/local/singboxmanager/MainActivity.java"
jar cf "$BUILD_DIR/classes.jar" -C "$BUILD_DIR/classes" .
"$TOOLS_DIR/d8" --min-api 26 --lib "$PLATFORM_JAR" --output "$BUILD_DIR/dex" "$BUILD_DIR/classes.jar"
python3 - "$BUILD_DIR" <<'PY'
import sys, zipfile, pathlib
base = pathlib.Path(sys.argv[1])
with zipfile.ZipFile(base / 'base.apk') as src, zipfile.ZipFile(base / 'unsigned.apk', 'w') as dest:
    for item in src.infolist():
        dest.writestr(item, src.read(item.filename))
    for path in sorted((base / 'dex').glob('*.dex')):
        dest.write(path, path.name)
PY
"$TOOLS_DIR/zipalign" -f -p 4 "$BUILD_DIR/unsigned.apk" "$BUILD_DIR/aligned.apk"
# Local self-signing default; for private release keys supply passwords via env.
export SIGNING_STORE_PASSWORD="${SIGNING_STORE_PASSWORD:-local-manager-build}"
export SIGNING_KEY_PASSWORD="${SIGNING_KEY_PASSWORD:-$SIGNING_STORE_PASSWORD}"
SIGNING_KEY_ALIAS="${SIGNING_KEY_ALIAS:-local-manager}"
if [ ! -f "$KEY_DIR/local-manager.p12" ]; then
    keytool -genkeypair -keystore "$KEY_DIR/local-manager.p12" -storetype PKCS12 -alias "$SIGNING_KEY_ALIAS" -keyalg RSA -keysize 3072 -validity 10000 -storepass:env SIGNING_STORE_PASSWORD -keypass:env SIGNING_KEY_PASSWORD -dname "CN=Local Sing-box Manager"
    chmod 600 "$KEY_DIR/local-manager.p12"
fi
"$TOOLS_DIR/apksigner" sign --ks "$KEY_DIR/local-manager.p12" --ks-key-alias "$SIGNING_KEY_ALIAS" --ks-pass env:SIGNING_STORE_PASSWORD --key-pass env:SIGNING_KEY_PASSWORD --out "$OUTPUT_APK" "$BUILD_DIR/aligned.apk"
"$TOOLS_DIR/apksigner" verify --verbose "$OUTPUT_APK"
"$TOOLS_DIR/aapt" dump badging "$OUTPUT_APK"
python3 - "$OUTPUT_APK" <<'PY'
import hashlib, pathlib, sys
p = pathlib.Path(sys.argv[1])
print(hashlib.sha256(p.read_bytes()).hexdigest(), p.name)
PY

