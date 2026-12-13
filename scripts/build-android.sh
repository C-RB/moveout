#!/usr/bin/env bash
# Genera el APK de depuración.
#   ./scripts/build-android.sh         datos simulados
#   ./scripts/build-android.sh --api   conectado a la API local (docker compose up -d --build)
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
API_PORT="${API_PORT:-8100}"

if [ "${1:-}" = "--api" ]; then
  # Token de desarrollo del usuario de scripts/datos-de-prueba.sql; vence en 30 días.
  MOVEOUT_API_TOKEN="$(cd "$ROOT" && docker compose exec -T api python -c "
import os, time, jwt
claims = {'sub': '00000000-0000-4000-8000-0000000000aa', 'exp': int(time.time()) + 30 * 86400}
print(jwt.encode(claims, os.environ['JWT_SECRET'], algorithm='HS256'))")"
  export MOVEOUT_API_TOKEN
  export MOVEOUT_API_URL="http://localhost:$API_PORT"
fi

(cd "$ROOT/frontend" && npx rspeedy build)
# La carpeta no está en git porque solo contiene archivos generados o descargados.
mkdir -p "$ROOT/android/app/src/main/assets"
cp "$ROOT/frontend/dist/main.lynx.bundle" "$ROOT/android/app/src/main/assets/main.lynx.bundle"

[ -f "$ROOT/android/app/src/main/assets/pose_landmarker_full.task" ] || "$ROOT/scripts/fetch-pose-model.sh"

(cd "$ROOT/android" && ./gradlew :app:assembleDebug)
echo "APK: $ROOT/android/app/build/outputs/apk/debug/app-debug.apk"
if [ "${1:-}" = "--api" ]; then
  echo "Con el teléfono por USB: adb reverse tcp:$API_PORT tcp:$API_PORT"
fi
