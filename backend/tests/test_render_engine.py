"""render-engine provider: scene-program generation (always) and a real end-to-end render (only where the
toolchain is installed, i.e. node + the engine's dependencies + ffmpeg 7, the same things a production host needs).
"""
import asyncio
import json
import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest

from app.providers import render_engine_scene as S
from app.providers.base import GenerationRequest, ProviderContext
from app.providers.render_engine import RenderEngineProvider, scene_payload, scene_seed

HANDOFF = {"scene_title": "The Water Cycle", "emotion": "warm", "motion": "slow push in",
           "style": {"style": "clean illustrated animation", "palette": {"sky": "#FFD6A5", "ground": "#4F8A5B", "accent": "#FF7A59"}},
           "characters": [{"name": "Pip", "palette": {"body": "#4F46E5", "skin": "#F2C9A0", "hair": "#3B2A20"}, "scale": 1.0}]}
REQ = GenerationRequest("k", "proj1", "sc0", 0, "a cloud", "", 3.0, 3.0, "16:9", 1280, 720, 24, handoff=HANDOFF)


def _engine_root() -> Path:
    from app.core.config import settings
    return settings.render_engine_dir


def toolchain_ready() -> bool:
    root = _engine_root()
    has_ffmpeg = bool(shutil.which("ffmpeg") or os.environ.get("VGOH_RENDER_ENGINE_FFMPEG_DIR") or Path("/tmp/bin/ffmpeg").exists())
    return bool(shutil.which("node") and (root / "core" / "render" / "video.mjs").is_file()
                and (root / "node_modules" / "playwright-core").exists() and has_ffmpeg)


# --- scene program (pure: no node, no ffmpeg) ------------------------------------------------------------------
def test_scene_seed_is_deterministic_and_scene_specific():
    assert scene_seed("p", "s0") == scene_seed("p", "s0")
    assert scene_seed("p", "s0") != scene_seed("p", "s1")


def test_scene_payload_carries_palette_characters_and_timing():
    p = scene_payload("proj1", "sc0", 2, HANDOFF, REQ)
    assert p["duration"] == 3.0 and p["fps"] == 24 and p["scene_index"] == 2
    assert p["palette"] == HANDOFF["style"]["palette"]
    assert p["characters"][0]["name"] == "Pip" and p["characters"][0]["palette"]["body"] == "#4F46E5"
    assert p["title"] == "The Water Cycle"


def test_build_page_exposes_the_render_engine_contract_and_uses_the_palette():
    html = S.build_page(scene_payload("proj1", "sc0", 0, HANDOFF, REQ), 1280, 720)
    assert "window.DUR" in html and "window.render" in html      # the demo contract video.mjs drives
    assert "1280" in html and "720" in html
    low = html.lower()
    for color in ("#ffd6a5", "#4f8a5b", "#ff7a59"):              # palette reaches the drawn page
        assert color in low


def test_normalize_defaults_bad_input():
    n = S.normalize({})
    assert n["duration"] >= 0.5 and n["palette"]["sky"].startswith("#") and n["characters"] == []
    big = S.normalize({"characters": [{"name": f"c{i}"} for i in range(9)]})
    assert len(big["characters"]) <= 3                          # cast is capped to what a shot can hold


def test_capabilities_declare_a_real_free_engine():
    p = RenderEngineProvider(ProviderContext("u", "c", "render_engine"))
    caps = asyncio.run(p.get_capabilities())
    assert caps["is_mock"] is False and caps["cost_per_second"] == 0.0 and caps["open_source"] is True
    assert "9:16" in caps["aspect_ratios"] and "16:9" in caps["aspect_ratios"]


def test_health_reports_unavailable_when_engine_is_missing(monkeypatch, tmp_path):
    monkeypatch.setenv("VGOH_RENDER_ENGINE_DIR", str(tmp_path / "nope"))
    p = RenderEngineProvider(ProviderContext("u", "c", "render_engine"))
    h = asyncio.run(p.check_health())
    assert h["ok"] is False and "render-engine" in h["detail"]


def test_rejects_a_clip_longer_than_the_budget(monkeypatch, tmp_path):
    monkeypatch.setenv("VGOH_DATA_DIR", str(tmp_path / "d"))
    monkeypatch.setenv("VGOH_RENDER_ENGINE_MAX_SECONDS", "10")
    p = RenderEngineProvider(ProviderContext("u", "c", "render_engine"))
    req = GenerationRequest("k", "p", "s", 0, "x", "", 30.0, 30.0, "16:9", 1280, 720, 24)
    with pytest.raises(Exception):
        asyncio.run(p.submit_generation(req))


# --- real render (skipped unless the host has the toolchain) ---------------------------------------------------
@pytest.mark.skipif(not toolchain_ready(), reason="render-engine toolchain not installed on this host")
def test_end_to_end_render_produces_an_mp4(env, monkeypatch):
    root = _engine_root()
    monkeypatch.setenv("VGOH_RENDER_ENGINE_DIR", str(root))
    if (root / ".venv" / "bin" / "python").exists():
        monkeypatch.setenv("VGOH_RENDER_ENGINE_PYTHON", str(root / ".venv" / "bin" / "python"))
    if os.environ.get("VGOH_RENDER_ENGINE_FFMPEG_DIR"):
        pass
    elif os.path.isdir("/tmp/bin"):
        monkeypatch.setenv("VGOH_RENDER_ENGINE_FFMPEG_DIR", "/tmp/bin")
    from app.core.config import settings
    p = RenderEngineProvider(ProviderContext("u", "c", "render_engine"))
    assert asyncio.run(p.check_health())["ok"]
    req = GenerationRequest("k2", "proj1", "sc0", 0, "a cloud", "", 2.0, 2.0, "16:9", 640, 360, 24, handoff=HANDOFF)

    async def go():
        jid = await p.submit_generation(req)
        for _ in range(300):
            st = await p.get_job_status(jid)
            if st.state in ("succeeded", "failed"):
                return st, jid
            await asyncio.sleep(0.5)
        raise AssertionError("render did not finish in time")

    st, jid = asyncio.run(go())
    assert st.state == "succeeded", st.detail
    dest = asyncio.run(p.download_result(jid, Path(env) / "clip.mp4"))
    assert dest.stat().st_size > 1000
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(dest)]).decode()
    assert "video" in out
    assert asyncio.run(p.find_job_by_idempotency_key("k2")) == jid
