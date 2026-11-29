#!/bin/sh
# End-to-end check: render frames, speak one line, check it by speech-to-text, mux to an mp4. Exits non-zero on any failure.
set -e
cd "$(dirname "$0")"
OUT=${1:-/tmp/render-engine-smoke}; mkdir -p "$OUT"
node core/render/still.mjs smoke 0.5 --out "$OUT"
node core/render/video.mjs smoke --size 1280x720 --fps 24 --workers 1 --out "$OUT/silent.mp4"
echo '[{"id":"a","text":"The lantern tree glowed softly in the dark.","voice":"bm_george"}]' > "$OUT/lines.json"
.venv/bin/python core/tts/tts.py "$OUT/lines.json" "$OUT/tts"
.venv/bin/python core/tts/asr_check.py "$OUT/lines.json" "$OUT/tts"
sh core/render/mux.sh "$OUT/silent.mp4" "$OUT/tts/a.wav" "$OUT/final.mp4" 24 0
ffprobe -v error -show_entries stream=codec_name,width,height,duration -of csv "$OUT/final.mp4"
echo "smoke ok: $OUT/final.mp4"
