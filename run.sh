#!/usr/bin/env bash
# Run the whole app: backend API + built frontend, plus the render-engine toolchain it uses to draw clips.
#
# render-engine needs Node (>=20), Python (>=3.10), ffmpeg 7 and its browser + voice model installed;
# setup.sh does that once. This script only *points* the backend at the toolchain and starts things.
set -e
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
RE="$ROOT/render-engine"

# Point the backend at the toolchain it already has. ffmpeg 7 must be found on PATH (or via
# VGOH_RENDER_ENGINE_FFMPEG_DIR, which you can export yourself); the engine's Node deps live in RE/.
export VGOH_RENDER_ENGINE_DIR="${VGOH_RENDER_ENGINE_DIR:-$RE}"
export PATH="$RE/node_modules/.bin:$PATH"
if [ -x "$RE/.venv/bin/python" ] && [ -z "$VGOH_RENDER_ENGINE_PYTHON" ]; then
  export VGOH_RENDER_ENGINE_PYTHON="$RE/.venv/bin/python"
fi

# Build the frontend once on first run so the backend can serve the whole app from /.
if [ ! -f "$ROOT/frontend/out/index.html" ]; then
  echo "[run] building frontend …"
  npm --prefix "$ROOT/frontend" install
  npm --prefix "$ROOT/frontend" run build
fi

echo "[run] starting the app on http://localhost:${PORT:-8000}  (Ctrl-C to stop)"
exec "$ROOT/backend/.venv/bin/uvicorn" app.main:app --app-dir "$ROOT/backend" --host 0.0.0.0 --port "${PORT:-8000}"
