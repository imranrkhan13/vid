#!/bin/sh
# One-time toolchain install for the render engine. Needs: node >= 20, python >= 3.10, ffmpeg >= 7 on PATH (mux.sh checks).
# Downloads: npm packages, Playwright headless shell, Python packages, Kokoro model (~350 MB, Apache 2.0). No paid services.
set -e
cd "$(dirname "$0")"
npm ci
npx playwright-core install chromium-headless-shell
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r requirements-voice.txt
B=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
[ -f core/tts/kokoro-v1.0.onnx ] || curl -L --fail -o core/tts/kokoro-v1.0.onnx $B/kokoro-v1.0.onnx
[ -f core/tts/voices-v1.0.bin ] || curl -L --fail -o core/tts/voices-v1.0.bin $B/voices-v1.0.bin
# Fonts (binary, OFL) are fetched from the upstream MIT repo at the pinned commit and checked by sha256.
U=https://raw.githubusercontent.com/Lemomo-AI/lemo-opuscar/439b98af08b04400f8fd8a8dd19cd773c0c96532/core/fonts
while read -r f h; do
  [ -f core/fonts/$f ] || curl -L --fail -o core/fonts/$f $U/$f
  echo "$h  core/fonts/$f" | sha256sum -c -
done <<'FONTS'
f0.woff2 843bc7a422909eb76d2c8926d327fad8b2aaa63a769d04f31958bb0c66659f40
f1.woff2 4eb357133c42c52eca85b20cf43c0bb0e7d4d2febb53a6ed6b28bf5d7673cce7
f2.woff2 337681f6b85d3ea22d9dd48c593d32a3a2588755a76ad9e3a4c64d014db51db1
f3.woff2 27d49d7c8362279bf81267c615481f4be9548d7568d58889aeb1a6395dd6c070
f4.woff2 159522b82d65463b0dfef9905c4efee76090b21db5546aa7344b0e7587bd4de6
f5.woff2 8d6cd0f298738a92ca9bf6e13f54a9191afd06ce04ea00ebbf24499c017191b7
f6.woff2 8fc678575e83868f82ce5aa6e023f056ea68d480e16dd108b3e14bc375c8fdea
f7.woff2 248300df1647bec49155a5cada1d65f719ae633ef48564d1f19b135a8a5b7f5f
FONTS
