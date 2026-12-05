# VGOH: AI Video Generation Harness

Multi-user web app that plans a video from a brief, generates scenes through the providers each user connects (bring your own key), switches to the next provider when credits run out while carrying the full creative context, and exports one MP4.

- Live demo: https://vgoh.onrender.com (free host: cold starts, small CPU, short-lived disk)
- Original spec: [docs/SPEC.md](docs/SPEC.md). Honest per-section status: [docs/COVERAGE.md](docs/COVERAGE.md). Providers tried: [docs/PROVIDER_RESEARCH.md](docs/PROVIDER_RESEARCH.md).

## Honest status

- Mock providers (MOCK A/B/C) are simulations for testing orchestration. They are not AI generation and are labeled MOCK everywhere.
- render_engine (free, default): a real, running code-render engine (the vendored [render-engine](render-engine/), MIT). It draws each scene as a motion-graphic shot via headless Chrome and encodes it with ffmpeg, then the free offline neural voice (Kokoro) narrates at export. Real rendered frames, not a simulation — and not an AI film model. Verified end to end on this host. It needs node, the engine's dependencies, its browser and ffmpeg 7 installed; the provider reports unhealthy and drops out of selection where they are missing.
- Styles: a film is rendered in one of this project's own **styles** (look catalog at `GET /api/v1/styles`, ~40 named looks mapped to nine drawing programs, e.g. Watercolor Brush 水彩笔刷, Swiss Motion 瑞士动态排版, 16-bit Pixel 像素 RPG). The chosen style sets the palette, the drawing grammar, the texture and the type of every scene — it changes the film, not just a label. Pick one when creating a project/story (`"style": "<slug>"`); empty or unknown falls back to the default look. The directing method is written up as the repository's own skill, [plugin/skills/vgoh-film](plugin/skills/vgoh-film/SKILL.md).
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

### Styles and the filmmaking skill

The look of a film is a first-class choice. `backend/app/directors/styles.py` is the catalog (~40 styles
grouped in ~14 categories), each mapped to one of nine drawing **programs** plus a palette, a texture and a
type treatment; `backend/app/providers/assets/scene.js` draws them. The style flows brief → planner
(`style_bible`) → handoff → the rendered page, so two styles really do render different frames (there is a
test that checks the pixels differ). `GET /api/v1/styles` lists the catalog; the New-video form and the
one-shot hero both have a style picker.

The directing method — how to take a brief, pick a style, plan a structure that isn't the obvious first
idea, render, narrate and deliver — is the repository's own skill in
[`plugin/skills/vgoh-film/`](plugin/skills/vgoh-film/SKILL.md). It is the project's own writing; the
vendored toolchain is third-party MIT code (see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)).

Tests: `cd backend && .venv/bin/python -m pytest tests -q` (PostgreSQL: `python tests/run_on_postgres.py`).

## Security model

Each user's provider keys are encrypted on the server, never returned to the browser, and used only for that user's jobs. Writes need an `X-VGOH` header. Projects, media and credits are isolated per user. Free-trial pool mode is limited to operator-verified user IDs (env `VGOH_FREE_TRIAL_VERIFIED_USER_IDS`); any other connection of a possibly paid provider stays blocked until paid spend is approved.

## Known limitations

- Free hosting: ephemeral disk (media is mirrored into PostgreSQL within per-user and total budgets; over budget the project pauses with a clear message), free database expires after 30 days, 512MB RAM. The free plan is too small to run the render engine, so `render_engine` is only usable where the app has ~1 GB.
- Replicate does not expose its free allowance by API; exhaustion shows up as HTTP 402 and hands off to the next provider.
- No GPU workers, no benchmarking. Narration is the free offline voice (Kokoro, else eSpeak NG), not a hosted neural TTS.
