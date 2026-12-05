---
name: vgoh-film
description: Direct a short film rendered entirely in code, in one of this project's built-in styles (e.g. Watercolor Brush 水彩笔刷, Swiss Motion 瑞士动态排版, Chalkboard 黑板粉笔, 16-bit Pixel 像素 RPG, Paper-cut 剪纸, Blueprint 工程蓝图). Use when the user wants a video, film, short, promo, explainer or animation (视频、短片、动画、宣传片), picks or asks for a style, or just gives a topic and wants a finished film. The film is drawn by the render engine in `render-engine/` and narrated with its offline voice. Not for editing or converting the user's own video files.
---

# vgoh-film

Turn a topic and a style into a finished, code-rendered film. Everything here is ours: the drawing engine is
`render-engine/` in this repository, the styles are the project's own catalog, and the app produces the film.

## What a film is here

A film is a web page that draws one frame per time step — a single deterministic function of time — which the
engine screenshots frame by frame in headless Chrome and encodes with ffmpeg. No AI video generation, no stock
footage. Narration is the engine's offline neural voice (Kokoro). The whole pipeline runs on this machine, for
free, with no provider key.

| You want | Where it is |
|---|---|
| The styles and how each looks | `GET /api/v1/styles` (slug, names, category, mood) — the catalog in `backend/app/directors/styles.py` |
| The toolchain and its commands | `render-engine/README.txt`, `render-engine/smoke.sh` |
| How the app calls the engine | `backend/app/providers/render_engine*.py`, `backend/app/media/kokoro.py` |
| Honest status of the whole app | `docs/COVERAGE.md`, `README.md` |

## Steps

1. **Check the toolchain.** Run `sh "<skill dir>/scripts/setup.sh"` once. It installs the engine's Node
   packages, its headless browser and the offline voice model, and prints any system tool that is missing
   (Node ≥ 20, Python ≥ 3.10, ffmpeg ≥ 7). Do not install system software for the user; report what is missing.

2. **Take the brief.** Ask once, in one message: the topic and anything you cannot decide (facts, names,
   must-have shots, the language); whether they have their own voice, music or images; and whether they want to
   review the storyboard first (default: no). Skip what they already answered. Then pick sensible defaults.

3. **Pick the style.** If they named one, match it against the catalog (slug, English or Chinese name). If not,
   suggest two or three that fit the topic and let them choose. The style decides the palette, the drawing
   program, the texture and the type — so it changes the film, not just a label.

4. **Plan.** Choose the structure from the topic (a single journey, a before/after, a countdown, a list that
   turns) — not the obvious first idea. Assign each scene its framing, camera move and duration, and hold on
   screen long enough to read anything written: a title card ≥ 4 s, a caption ≥ 1.8 s.

5. **Render.** For a plain film, use the app: create the story with the chosen style and let it render
   (`POST /api/v1/stories` with `"style": "<slug>"`), or drive the engine directly:
   `cd render-engine && node core/render/video.mjs <scene-dir> --size WxH --fps 24 --out out.mp4`.
   Write each scene's page with `backend/app/providers/render_engine_scene.build_page({"program": …, "palette": …,
   "characters": [...]}, W, H)` so it matches the rest of the project.

6. **Voice and sound.** Narrate with the offline voice: `backend/app/media/kokoro.py` (wraps the engine's
   `core/tts/tts.py`), or the app's `POST /api/v1/projects/{id}/narration/synthesize`. Mux and normalise to
   −14 LUFS with the engine: `sh core/render/mux.sh video.mp4 mix.wav film.mp4 24`.

7. **Check and deliver.** Render a still every second or two (`core/render/still.mjs`) and look at them against
   the chosen style before the full render; render the film once and watch it. Deliver the `.mp4`, a `poster.jpg`,
   the `.srt` when there is narration, and a `CREDITS` file listing every third-party asset and its licence.

## Rules that keep films from looking wrong

- **Deterministic.** No `Date.now()`, no unseeded `Math.random()`. The same scene must render the same frames so
  a retry produces the same clip.
- **Draw for the frame you render.** Lay the page out from `innerWidth`×`innerHeight`; pass `--size WxH` to every
  render tool for vertical or square output.
- **One subject, one goal, one turn.** Hook in the first three seconds; give the ending an echo of the opening.
- **Vary the pace** and give the audience one breath; hold text long enough to read. A film at one even speed
  has failed.
- **One signature move** the style can do and the story needs. Keep the style's grammar; change the story.
- **No borders on maps**, and no third-party characters, logos, melodies or type designs. List every asset you
  did not make in `CREDITS` with its source and licence.

## Copyright

The drawing toolchain is third-party MIT code, vendored under `render-engine/` (see
`render-engine/licenses/` and `THIRD_PARTY_NOTICES.md`). The skills, styles and method here are this project's
own. Do not copy upstream style prompts or demo stories into a user's film; references teach grammar only.
