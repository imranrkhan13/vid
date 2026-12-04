# VGOH: AI Video Generation Harness

Multi-user web app that plans a video from a brief, generates scenes through the providers each user connects (bring your own key), switches to the next provider when credits run out while carrying the full creative context, and exports one MP4.

- Live demo: https://vgoh.onrender.com (free host: cold starts, small CPU, short-lived disk)
- Original spec: [docs/SPEC.md](docs/SPEC.md). Honest per-section status: [docs/COVERAGE.md](docs/COVERAGE.md). Providers tried: [docs/PROVIDER_RESEARCH.md](docs/PROVIDER_RESEARCH.md).

## Honest status

- Mock providers (MOCK A/B/C) are simulations for testing orchestration. They are not AI generation and are labeled MOCK everywhere.
- render_engine (free, default): a real, running code-render engine (the vendored [render-engine](render-engine/), MIT). It draws each scene as a motion-graphic shot in the project's own palette via headless Chrome and encodes it with ffmpeg, then the free offline neural voice (Kokoro) narrates at export. Real rendered frames, not a simulation — and not an AI film model. Verified end to end on this host. It needs node, the engine's dependencies, its browser and ffmpeg 7 installed; the provider reports unhealthy and drops out of selection where they are missing.
- Real adapter: Replicate (minimax/video-01) and Pollinations. Neither has been verified end to end through the app with real credits.
- Not complete versus the spec. The frontend is Vite + React (JavaScript), not Next.js/TypeScript/Tailwind.
- Quality checks are OpenCV heuristics, not a judgment of artistic quality or character identity.

## Run locally

```
./run.sh            # sets up the render-engine paths, builds the frontend, starts the backend on :8000
```

Or by hand:

```
cd backend && python -m venv .venv && .venv/bin/pip install -r requirements.txt
cd ../frontend && npm i && npm run build      # outputs frontend/out, served by the backend
cd ../backend && .venv/bin/uvicorn app.main:app --port 8000
```

### The render engine (the free default generator)

`render_engine` renders real clips on this host, so its toolchain must be present or it just drops out
of provider selection (the health check reports why). Run `render-engine/setup.sh` once to install node
deps, the browser and the offline voice model; it needs Node >= 20, Python >= 3.10 and ffmpeg >= 7.
Point the app at it with `VGOH_RENDER_ENGINE_DIR` (default `./render-engine`), `VGOH_RENDER_ENGINE_FFMPEG_DIR`
(a directory holding ffmpeg 7 when it is not on `PATH`) and `VGOH_RENDER_ENGINE_PYTHON` (a Python with
`kokoro-onnx` for the voice; defaults to `render-engine/.venv/bin/python`). Those tools may be missing on
the deployed free host — the engine needs roughly 1 GB and the free plan gives 512 MB, so it is meant to
run where the app has the memory. Where they are missing the provider simply reports unhealthy and drops
out, and the app falls back to the other connected providers.

Tests: `cd backend && .venv/bin/python -m pytest tests -q` (PostgreSQL: `python tests/run_on_postgres.py`).

## Security model

Each user's provider keys are encrypted on the server, never returned to the browser, and used only for that user's jobs. Writes need an `X-VGOH` header. Projects, media and credits are isolated per user. Free-trial pool mode is limited to operator-verified user IDs (env `VGOH_FREE_TRIAL_VERIFIED_USER_IDS`); any other connection of a possibly paid provider stays blocked until paid spend is approved.

## Known limitations

- Free hosting: ephemeral disk (media is mirrored into PostgreSQL within per-user and total budgets; over budget the project pauses with a clear message), free database expires after 30 days, 512MB RAM. The free plan is too small to run the render engine, so `render_engine` is only usable where the app has ~1 GB.
- Replicate does not expose its free allowance by API; exhaustion shows up as HTTP 402 and hands off to the next provider.
- No GPU workers, no benchmarking. Narration is the free offline voice (Kokoro, else eSpeak NG), not a hosted neural TTS.
