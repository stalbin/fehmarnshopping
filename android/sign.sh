#!/usr/bin/env bash
# Builds the release .aab and signs it with your upload key.
# First run: creates the key (you choose the password; keytool asks for it here in the terminal).
# Usage: ./sign.sh [versionCode] [versionName]   (default 1 and 1.0; raise versionCode for every upload)
#
# KEEP upload-key.jks AND ITS PASSWORD SAFE. Without them you cannot publish updates.
# The key is never committed (android/.gitignore excludes *.jks).
set -euo pipefail
cd "$(dirname "$0")"
KEY="${KEY:-$HOME/fehmarnshopping-upload-key.jks}"
ALIAS=upload
for j in /usr/lib/jvm/java-17-openjdk-amd64 /usr/lib/jvm/java-21-openjdk-amd64; do
  [ -x "$j/bin/javac" ] && export JAVA_HOME="$j" && break
done
[ -f local.properties ] || echo "sdk.dir=$HOME/Android/Sdk" > local.properties

if [ ! -f "$KEY" ]; then
  echo "== Creating upload key $KEY (valid 30 years). Choose a password and write it down."
  keytool -genkeypair -v -keystore "$KEY" -alias "$ALIAS" -keyalg RSA -keysize 2048 -validity 10950 \
          -dname "CN=Fehmarnshopping, O=stalbin, C=SE"
fi

echo "== Building"
CODE="${1:-1}"; NAME="${2:-1.0}"
./gradlew --no-daemon -q bundleRelease -PversionCode="$CODE" -PversionName="$NAME"
OUT=app/build/outputs/bundle/release/app-release.aab
SIGNED=fehmarnshopping-$CODE.aab

echo "== Signing (enter the key password)"
read -rsp "Key password: " PW; echo; export PW
jarsigner -keystore "$KEY" -storepass:env PW -sigalg SHA256withRSA -digestalg SHA-256 \
          -signedjar "$SIGNED" "$OUT" "$ALIAS" >/dev/null
jarsigner -verify "$SIGNED" >/dev/null && echo "Signed: android/$SIGNED"

unset PW
