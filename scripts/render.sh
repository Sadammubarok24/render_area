#!/usr/bin/env bash
set -euo pipefail

# Konfigurasi default (bisa di-override lewat environment variable)
INPUT_FILE="${INPUT_FILE:-}"
OUTPUT_FILE="${OUTPUT_FILE:-output/render.mp4}"
RESOLUTION="${RESOLUTION:-1920x1080}"
FPS="${FPS:-30}"
DURATION="${DURATION:-5}"
CRF="${CRF:-20}"
PRESET="${PRESET:-medium}"

if ! command -v ffmpeg >/dev/null 2>&1; then
  echo "Error: ffmpeg tidak ditemukan. Silakan install ffmpeg terlebih dahulu." >&2
  exit 1
fi

mkdir -p "$(dirname "$OUTPUT_FILE")"

if [[ -n "$INPUT_FILE" ]]; then
  if [[ ! -f "$INPUT_FILE" ]]; then
    echo "Error: File input tidak ditemukan: $INPUT_FILE" >&2
    exit 1
  fi

  echo "Merender '$INPUT_FILE' -> '$OUTPUT_FILE' (${RESOLUTION} @ ${FPS}fps)..."
  ffmpeg -y \
    -i "$INPUT_FILE" \
    -vf "scale=${RESOLUTION}:force_original_aspect_ratio=decrease,pad=${RESOLUTION}:(ow-iw)/2:(oh-ih)/2,fps=${FPS}" \
    -c:v libx264 \
    -preset "$PRESET" \
    -crf "$CRF" \
    -pix_fmt yuv420p \
    -c:a aac \
    -b:a 192k \
    -movflags +faststart \
    "$OUTPUT_FILE"
else
  echo "INPUT_FILE kosong. Membuat video test-card -> '$OUTPUT_FILE' (${RESOLUTION} @ ${FPS}fps, ${DURATION}s)..."
  ffmpeg -y \
    -f lavfi -i "testsrc2=size=${RESOLUTION}:rate=${FPS}:duration=${DURATION}" \
    -f lavfi -i "sine=frequency=440:duration=${DURATION}" \
    -c:v libx264 \
    -preset "$PRESET" \
    -crf "$CRF" \
    -pix_fmt yuv420p \
    -c:a aac \
    -b:a 128k \
    -shortest \
    -movflags +faststart \
    "$OUTPUT_FILE"
fi

echo "Render selesai: $OUTPUT_FILE"
