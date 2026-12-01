#!/usr/bin/env bash
# Genera el APK de depuración.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"

(cd "$ROOT/frontend" && npx rspeedy build)
# La carpeta no está en git porque solo contiene archivos generados o descargados.
mkdir -p "$ROOT/android/app/src/main/assets"
cp "$ROOT/frontend/dist/main.lynx.bundle" "$ROOT/android/app/src/main/assets/main.lynx.bundle"

[ -f "$ROOT/android/app/src/main/assets/pose_landmarker_full.task" ] || "$ROOT/scripts/fetch-pose-model.sh"

(cd "$ROOT/android" && ./gradlew :app:assembleDebug)
echo "APK: $ROOT/android/app/build/outputs/apk/debug/app-debug.apk"
