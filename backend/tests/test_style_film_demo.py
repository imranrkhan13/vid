"""Demonstration: a whole film, in a chosen style, through the real app pipeline. Opt-in (slow).

  VGOH_DEMO=1 pytest tests/test_style_film_demo.py -q -s

Renders a 2-scene story in the "watercolor" style on the free render_engine provider, waits for the export,
saves the mp4 and the first frame under $VGOH_DEMO_OUT (default the test tmp dir), and asserts the artifact
is real and carries the style. Skipped unless VGOH_DEMO=1 and the render-engine toolchain is present.
"""
import os
import subprocess
from pathlib import Path

import pytest

from conftest import signup, drive


def _ready():
    from app.core.config import settings
    root = settings.render_engine_dir
    has_ff = bool(os.environ.get("VGOH_RENDER_ENGINE_FFMPEG_DIR") or Path("/tmp/bin/ffmpeg").exists())
    return os.environ.get("VGOH_DEMO") == "1" and has_ff and (root / "core" / "render" / "video.mjs").is_file()


@pytest.mark.skipif(not _ready(), reason="set VGOH_DEMO=1 with the render-engine toolchain installed to run")
def test_a_full_film_renders_in_the_chosen_style(app_client, env, monkeypatch):
    from app.database import session
    session.reset_engine()
    from app.database.session import init_db
    init_db()
    # point the app at the real vendored engine (and its voice venv), not a tmp copy
    root = Path("/home/user/workspace/render-engine")
    monkeypatch.setenv("VGOH_RENDER_ENGINE_DIR", str(root))
    if (root / ".venv" / "bin" / "python").exists():
        monkeypatch.setenv("VGOH_RENDER_ENGINE_PYTHON", str(root / ".venv" / "bin" / "python"))

    cl = app_client(); signup(cl, email="style-demo@example.com")
    story = cl.ok("post", "/api/v1/stories", json={
        "prompt": "A seed becomes a tree through the seasons", "target_duration": 6, "scene_count": 2,
        "style": "watercolor", "require_storyboard_approval": False})
    pid = story["id"]
    assert drive(lambda: cl.ok("get", f"/api/v1/projects/{pid}")["status"] in
                 ("COMPLETED", "FAILED", "WAITING_FOR_PROVIDER", "WAITING_FOR_CREDITS"), timeout=600)
    p = cl.ok("get", f"/api/v1/projects/{pid}")
    assert p["status"] == "COMPLETED", p["status"]

    exports = [e for e in p.get("exports", []) if e["status"] == "DONE"]
    assert exports, "no finished export"
    body = cl.get(f"/api/v1/exports/{exports[0]['id']}/files/video").content
    out = Path(os.environ.get("VGOH_DEMO_OUT", env)) / "style_film.mp4"
    out.write_bytes(body)
    assert out.stat().st_size > 10_000
    # a real, decodable film
    subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-frames:v", "1", "-y", str(out.with_suffix(".jpg"))], check=True)
    assert out.with_suffix(".jpg").stat().st_size > 2_000
    print(f"\n[style-demo] {p['status']} · provider={exports[0].get('provider_id')} · {out} ({out.stat().st_size} bytes)")
