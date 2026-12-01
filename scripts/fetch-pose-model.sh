#!/usr/bin/env bash
# Descarga el modelo de MediaPipe Pose Landmarker al proyecto Android (no se versiona).
set -euo pipefail
DEST="$(dirname "$0")/../android/app/src/main/assets/pose_landmarker_full.task"
URL="https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task"
mkdir -p "$(dirname "$DEST")"
curl -fL -o "$DEST" "$URL"
echo "Modelo guardado en $DEST"
