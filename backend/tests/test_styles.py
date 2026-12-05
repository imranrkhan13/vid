"""The style catalog: validity, the resolver, and that a chosen style actually reaches the rendered page."""
from app.directors import styles as S
from app.directors import director as D
from app.providers.render_engine import scene_payload
from app.providers.render_engine_scene import build_page
from app.providers.base import GenerationRequest


def test_catalog_is_valid():
    assert len(S.CATALOG) >= 24
    slugs = [s["slug"] for s in S.CATALOG]
    assert len(slugs) == len(set(slugs)), "slugs must be unique"
    assert S.DEFAULT["slug"] in slugs
    for s in S.CATALOG:
        assert s["program"] in S.PROGRAMS, s
        for k in ("sky", "ground", "accent", "ink", "paper"):
            assert s["palette"][k].startswith("#"), (s["slug"], k)
        assert s["en"] and s["cn"] and s["category"]


def test_resolver_matches_by_slug_name_and_chinese():
    assert S.resolve("watercolor")["slug"] == "watercolor"
    assert S.resolve("Watercolor Brush")["slug"] == "watercolor"
    assert S.resolve("水彩笔刷")["slug"] == "watercolor"
    assert S.resolve("swiss")["slug"] == "swiss-motion"      # loose substring
    assert S.resolve("")["slug"] == S.DEFAULT["slug"]
    assert S.resolve("definitely-not-a-style")["slug"] == S.DEFAULT["slug"]


def test_planner_sets_the_style_into_the_bible_and_every_scene_prompt():
    plan = D.plan_heuristic({"target_duration": 6, "scene_count": 2, "concept": "A seed becomes a tree", "style": "pixel-rpg"}, [])
    sb = plan["style_bible"]
    assert sb["slug"] == "pixel-rpg" and sb["program"] == "pixel"
    assert sb["palette"]["sky"] == "#2E2A5A"
    for sc in plan["scenes"]:
        assert "16-bit Pixel" in sc["prompt"], sc["prompt"][:80]


def test_chosen_style_reaches_the_rendered_page():
    plan = D.plan_heuristic({"target_duration": 4, "scene_count": 1, "concept": "x", "style": "chalkboard"}, [])
    sb = plan["style_bible"]
    req = GenerationRequest("k", "p", "s0", 0, "x", "", 3, 3, "16:9", 640, 360, 24,
                            handoff={"scene_title": "Hello", "style": sb, "motion": "walk", "characters": []})
    payload = scene_payload("p", "s0", 0, req.handoff, req)
    assert payload["program"] == "chalk"
    html = build_page(payload, 640, 360)
    assert '"program": "chalk"' in html
    assert "window.render" in html and "window.DUR" in html


def test_unknown_style_falls_back_to_default():
    plan = D.plan_heuristic({"target_duration": 4, "scene_count": 1, "concept": "x", "style": "no-such-style"}, [])
    assert plan["style_bible"]["slug"] == S.DEFAULT["slug"]


def test_styles_endpoint_lists_the_catalog(app_client):
    from conftest import signup
    cl = app_client(); signup(cl)
    d = cl.ok("get", "/api/v1/styles")
    assert d["default"] == S.DEFAULT["slug"]
    slugs = {s["slug"] for s in d["styles"]}
    assert {"watercolor", "swiss-motion", "pixel-rpg"} <= slugs
    assert len(d["styles"]) == len(S.CATALOG)


def test_project_accepts_a_style(app_client):
    from conftest import signup
    cl = app_client(); signup(cl)
    p = cl.ok("post", "/api/v1/projects", json={"title": "S", "concept": "A seed becomes a tree", "target_duration": 4,
                                                "resolution": "720p", "scene_count": 1, "style": "watercolor"})
    cl.ok("post", f"/api/v1/projects/{p['id']}/plan", json={})
    full = cl.ok("get", f"/api/v1/projects/{p['id']}")
    assert full["scenes"]
    # the plan's style reached the storyboard prompt
    assert "Watercolor Brush" in full["scenes"][0]["prompt"]


# --- real render: the style must change the pixels (skipped without the toolchain) ----------------------------
import asyncio as _asyncio
import os as _os
import shutil as _shutil
from pathlib import Path as _Path


def _toolchain_ready():
    from app.core.config import settings
    root = settings.render_engine_dir
    has_ffmpeg = bool(_shutil.which("ffmpeg") or _os.environ.get("VGOH_RENDER_ENGINE_FFMPEG_DIR") or _Path("/tmp/bin/ffmpeg").exists())
    return bool(_shutil.which("node") and (root / "core" / "render" / "video.mjs").is_file()
                and (root / "node_modules" / "playwright-core").exists() and has_ffmpeg)


def _render_program(env, monkeypatch, program, palette, title):
    from app.core.config import settings
    root = settings.render_engine_dir
    monkeypatch.setenv("VGOH_RENDER_ENGINE_DIR", str(root))
    if (root / ".venv" / "bin" / "python").exists():
        monkeypatch.setenv("VGOH_RENDER_ENGINE_PYTHON", str(root / ".venv" / "bin" / "python"))
    if not _os.environ.get("VGOH_RENDER_ENGINE_FFMPEG_DIR") and _os.path.isdir("/tmp/bin"):
        monkeypatch.setenv("VGOH_RENDER_ENGINE_FFMPEG_DIR", "/tmp/bin")
    from app.providers.render_engine import RenderEngineProvider
    from app.providers.base import ProviderContext, GenerationRequest
    p = RenderEngineProvider(ProviderContext("u", "c", "render_engine"))
    handoff = {"scene_title": title, "style": {"style": "t", "program": program, "palette": palette, "texture": "none"},
               "motion": "walk", "characters": [{"name": "Pip", "palette": {"body": "#4F46E5", "skin": "#F2C9A0", "hair": "#3B2A20"}}]}
    req = GenerationRequest("k-" + program, "p", "s0", 0, "x", "", 1.0, 1.0, "16:9", 320, 180, 24, handoff=handoff)

    async def go():
        jid = await p.submit_generation(req)
        for _ in range(300):
            st = await p.get_job_status(jid)
            if st.state in ("succeeded", "failed"):
                return st, jid
            await _asyncio.sleep(0.5)
        raise AssertionError("render did not finish")

    st, jid = _asyncio.run(go())
    assert st.state == "succeeded", st.detail
    return _asyncio.run(p.download_result(jid, _Path(env) / f"{program}.mp4"))


def test_a_style_changes_the_rendered_pixels(env, monkeypatch):
    import subprocess
    if not _toolchain_ready():
        import pytest
        pytest.skip("render-engine toolchain not installed on this host")
    flat = _render_program(env, monkeypatch, "flat", {"sky": "#BFE3FF", "ground": "#8ED081", "accent": "#FFB703", "ink": "#20303A", "paper": "#FFFFFF"}, "Flat")
    pixel = _render_program(env, monkeypatch, "pixel", {"sky": "#2E2A5A", "ground": "#3E8E5A", "accent": "#F0C420", "ink": "#101020", "paper": "#20204A"}, "Pixel")

    def mean_rgb(path):
        out = subprocess.run(["ffmpeg", "-i", str(path), "-vf", "select=eq(n\\,12),scale=1:1", "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                             capture_output=True).stdout
        return tuple(out[:3])

    a, b = mean_rgb(flat), mean_rgb(pixel)
    dist = sum(abs(x - y) for x, y in zip(a, b))
    assert dist > 30, f"two different styles must render visibly different frames (mean RGB distance {dist}, flat={a} pixel={b})"
