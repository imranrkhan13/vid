"""Renders one scene clip with the vendored render-engine (headless Chrome frames -> ffmpeg).

Runs detached, like mock_render: the provider's submit_generation writes request.json + state.json
and starts `python -m app.providers.render_engine_render <job_dir>`; get_job_status reads state.json.

Video only: the clip is silent. Narration is added once at export through the project's
master-narration track (Kokoro, see app/media/kokoro.py), so it is not baked in here and cannot be
lost when composition concatenates the scene clips.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path


def _env(root: Path) -> dict[str, str]:
    from app.core.config import settings
    env = dict(os.environ)
    extra = []
    if settings.render_engine_ffmpeg_dir:
        extra.append(settings.render_engine_ffmpeg_dir)
    if extra:
        env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
    env.setdefault("RENDER_SLOTS", "1")   # a free CPU host renders one film at a time
    return env


def _node() -> str:
    from app.core.config import settings
    return settings.render_engine_node or "node"


def main(job_dir: Path) -> None:
    from app.core.config import settings
    from app.providers.render_engine_scene import build_page

    req = json.loads((job_dir / "request.json").read_text())
    st = json.loads((job_dir / "state.json").read_text())
    root = settings.render_engine_dir
    w, h, fps = int(req["width"]), int(req["height"]), int(req["fps"])
    dur = float(req["duration"])
    scene_dir = job_dir / "scene"
    scene_dir.mkdir(parents=True, exist_ok=True)
    (scene_dir / "index.html").write_text(build_page(req.get("scene", {}), w, h), encoding="utf-8")

    out = job_dir / "out.tmp.mp4"
    cmd = [_node(), "core/render/video.mjs", str(scene_dir), "--size", f"{w}x{h}", "--fps", str(fps),
           "--workers", "1", "--out", str(out)]
    log = job_dir / "render.log"
    with open(log, "w") as lf:
        p = subprocess.run(cmd, cwd=str(root), env=_env(root), stdout=lf, stderr=subprocess.STDOUT,
                           timeout=settings.render_engine_timeout)
    if p.returncode != 0 or not out.exists() or out.stat().st_size == 0:
        tail = ""
        try:
            tail = log.read_text(errors="ignore").strip()[-600:]
        except OSError:
            pass
        raise RuntimeError(f"render-engine exited {p.returncode}: {tail}")
    # frame-accurate to the requested length; the engine's own DUR drives the render
    out.rename(job_dir / "out.mp4")
    st.update(state="succeeded", finished_at=time.time(), render_seconds=round(max(0.0, float(req.get("duration", dur))), 3))
    (job_dir / "state.json").write_text(json.dumps(st))


if __name__ == "__main__":
    jd = Path(sys.argv[1])
    try:
        main(jd)
    except Exception as e:  # noqa: BLE001
        try:
            s = json.loads((jd / "state.json").read_text())
            s.update(state="failed", error_code="GENERATION_FAILED", detail=str(e)[:400])
            (jd / "state.json").write_text(json.dumps(s))
        except Exception:  # noqa: BLE001
            pass
