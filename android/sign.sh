#!/usr/bin/env bash
# Builds the release .aab and signs it with your upload key.
# First run: creates the key (you choose the password; keytool asks for it here in the terminal).
# Writes the key's SHA-256 fingerprint into ../assetlinks/.well-known/assetlinks.json.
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
./gradlew --no-daemon -q bundleRelease
OUT=app/build/outputs/bundle/release/app-release.aab
SIGNED=fehmarnshopping-$(grep -o 'versionCode [0-9]*' app/build.gradle | grep -o '[0-9]*').aab

echo "== Signing (enter the key password)"
read -rsp "Key password: " PW; echo; export PW
jarsigner -keystore "$KEY" -storepass:env PW -sigalg SHA256withRSA -digestalg SHA-256 \
          -signedjar "$SIGNED" "$OUT" "$ALIAS" >/dev/null
jarsigner -verify "$SIGNED" >/dev/null && echo "Signed: android/$SIGNED"

# SHA-256 of the DER certificate, as AA:BB:...; computed directly because `keytool -list -v` crashes in some locales
FP=$(keytool -exportcert -keystore "$KEY" -alias "$ALIAS" -storepass:env PW | sha256sum | cut -d' ' -f1 | tr a-f A-F | sed 's/../&:/g; s/:$//')
unset PW
mkdir -p ../assetlinks/.well-known
# add the key to the list, keeping fingerprints already there (the debug key of test builds, Play's app-signing key)
python3 -I - "$FP" ../assetlinks/.well-known/assetlinks.json <<'PY'
import json, os, sys
fp, path = sys.argv[1], sys.argv[2]
data = json.load(open(path)) if os.path.exists(path) else [{
    "relation": ["delegate_permission/common.handle_all_urls"],
    "target": {"namespace": "android_app", "package_name": "io.github.stalbin.fehmarnshopping", "sha256_cert_fingerprints": []}}]
fps = data[0]["target"]["sha256_cert_fingerprints"]
if fp not in fps: fps.append(fp)
json.dump(data, open(path, "w"), indent=2)
PY
echo "Upload key fingerprint: $FP"
echo "Wrote assetlinks/.well-known/assetlinks.json. After the first upload, also add the"
echo "'App signing key' SHA-256 from Play Console (Test and release > App integrity) to that list."
