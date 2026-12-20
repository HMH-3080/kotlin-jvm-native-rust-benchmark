#!/usr/bin/env bash
# Download/build setup for the optimization round only (Kotlin/Native 2.5.0 local toolchain).
# Everything is kept under work/ (ignored by Git); no system-wide installation or configuration is changed.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
mkdir -p work/toolchains work/konan-data-2.5.0
if [ ! -x work/toolchains/kotlin-native-prebuilt-linux-x86_64-2.5.0/bin/kotlinc-native ]; then
  URL="https://repo1.maven.org/maven2/org/jetbrains/kotlin/kotlin-native-prebuilt/2.5.0/kotlin-native-prebuilt-2.5.0-linux-x86_64.tar.gz"
  echo "Downloading Kotlin/Native 2.5.0 from Maven Central: $URL"
  curl -L --fail --retry 2 -o work/toolchains/kn-2.5.0.tar.gz "$URL"
  tar -xzf work/toolchains/kn-2.5.0.tar.gz -C work/toolchains
  rm work/toolchains/kn-2.5.0.tar.gz
fi
echo "Kotlin/Native 2.5.0 ready at work/toolchains/kotlin-native-prebuilt-linux-x86_64-2.5.0"
