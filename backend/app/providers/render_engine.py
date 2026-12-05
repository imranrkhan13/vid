"""render-engine provider: real, free, code-rendered videos (no key, no cost, no third party).

Each scene is rendered as a designed motion-graphic shot by the vendored render-engine
(render-engine/: headless Chrome draws frames -> ffmpeg), in the project's own storyboard palette.
This is REAL rendered video (not a simulation), so it is NOT marked as a mock; what it is not is
an AI film model: it draws what the storyboard describes with deterministic graphics and type.
No credits are spent; the only cost is CPU time on the host running it.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any

from app.core.config import settings
from .base import (CostEstimate, GenerationRequest, JobStatus, ProviderContext, ProviderError, QuotaInfo, VideoProvider)


def _jobs_dir(cred_id: str) -> Path:
    return settings.render_engine_jobs_dir / cred_id


def _load(p: Path) -> dict:
    return json.loads(p.read_text())


def _save(p: Path, d: dict):
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d))
    os.replace(tmp, p)


def scene_seed(project_id: str, scene_id: str) -> int:
    return int(hashlib.sha256(f"{project_id}:{scene_id}".encode()).hexdigest(), 16) % 2_000_000_000


def _heading(description: str, scene_index: int) -> str:
    """A short on-screen title for a scene.

    The storyboard's scene ``title`` is the director's full beat sentence, which reads badly drawn as a
    heading. Pull out the film's own subject (the trailing sentence the director appends) for the opening
    title card, and otherwise use the late beat's chapter label ("Opening", "Setup", "Turning point"), or the
    beat's first short clause. Returns "" when there is nothing to show.
    """
    text = (description or "").strip()
    if not text:
        return ""
    body, sep, tail = text.rpartition(". ")
    if sep and 2 <= len(tail) <= 48 and scene_index == 0:      # the subject sentence -> the film's title card
        return tail.strip().rstrip(". ")
    head = text.split(":", 1)[0].strip()
    if head and head != text and len(head) <= 24:              # an arc label -> a chapter marker
        return head
    first = text
    for ch in ",;:":
        first = first.split(ch, 1)[0]
    first = first.split(".", 1)[0].strip()
    if len(first) > 44:
        first = first[:44].rsplit(" ", 1)[0].strip()
    return first


def scene_payload(project_id: str, scene_id: str, scene_index: int, handoff: dict[str, Any], request: GenerationRequest) -> dict[str, Any]:
    """Turn the harness handoff (storyboard scene + style + characters) into the generator's input."""
    style = handoff.get("style", {}) or {}
    return {
        "scene_index": scene_index,
        "name": scene_id,
        "duration": request.duration,
        "fps": request.fps,
        "seed": scene_seed(project_id, scene_id),
        "title": _heading(handoff.get("scene_description") or handoff.get("scene_title") or "", scene_index),
        "style": style.get("style") or "",
        "program": style.get("program") or "flat",
        "texture": style.get("texture") or "grain",
        "upper": bool(style.get("upper")),
        "mood": handoff.get("emotion") or style.get("lighting") or "",
        "motion": handoff.get("motion") or "",
        "palette": style.get("palette") or {},
        "characters": [{"name": c.get("name"), "palette": c.get("palette") or {}, "scale": c.get("scale", 1.0)}
                       for c in (handoff.get("characters") or [])],
    }


class RenderEngineProvider(VideoProvider):
    category = "native_api"

    def __init__(self, ctx: ProviderContext):
        super().__init__(ctx)
        self.dir = _jobs_dir(ctx.credential_id)
        self.dir.mkdir(parents=True, exist_ok=True)
        (self.dir / "jobs").mkdir(exist_ok=True)

    # --- helpers -----------------------------------------------------------------------------------
    def _available(self) -> tuple[bool, str]:
        root = settings.render_engine_dir
        if not (root / "core" / "render" / "video.mjs").is_file():
            return False, f"render-engine not found at {root} (set VGOH_RENDER_ENGINE_DIR)"
        if not (root / "node_modules" / "playwright-core").exists():
            return False, "render-engine dependencies are not installed (npm install in render-engine/)"
        node = settings.render_engine_node or "node"
        if shutil.which(node) is None and not Path(node).exists():
            return False, f"node executable '{node}' not found (set VGOH_RENDER_ENGINE_NODE)"
        return True, "render-engine present"

    # --- interface ---------------------------------------------------------------------------------
    async def get_capabilities(self) -> dict[str, Any]:
        return {"label": "render-engine (code-rendered film, free)", "is_mock": False, "modes": ["text_to_video"],
                "min_duration": 1, "max_duration": settings.render_engine_max_seconds,
                "aspect_ratios": ["9:16", "16:9", "1:1", "4:3", "3:4", "21:9", "2:1", "2.35:1"], "max_width": 2160, "max_height": 3840,
                "first_frame": False, "last_frame": False, "multi_reference": False, "character_reference": False,
                "audio": False, "watermark": False, "commercial_ok": True, "open_source": True,
                "cost_per_second": 0.0, "unit": "renders", "paid": False, "est_latency_s": 20, "speed_score": 0.5, "concurrency": 1,
                "source": "deterministic code-rendered motion graphics (render-engine, MIT): real rendered frames, not AI generation, not a simulation"}

    async def check_health(self) -> dict[str, Any]:
        ok, detail = self._available()
        return {"ok": ok, "detail": detail}

    async def get_quota(self) -> QuotaInfo:
        return QuotaInfo(available=1e9, unit="renders", source="user_entered", detail="no credits: rendered locally on this host (CPU only)")

    async def estimate_cost(self, request: GenerationRequest) -> CostEstimate:
        return CostEstimate(0.0, "renders", False, "high", "free: rendered on the host CPU, no provider credits or money")

    async def find_job_by_idempotency_key(self, key: str) -> str | None:
        f = self.dir / f"idem_{hashlib.sha256(key.encode()).hexdigest()[:24]}.json"
        return _load(f)["job_id"] if f.exists() else None

    async def submit_generation(self, request: GenerationRequest) -> str:
        existing = await self.find_job_by_idempotency_key(request.idempotency_key)
        if existing:
            return existing
        if request.duration > settings.render_engine_max_seconds + 1e-6:
            raise ProviderError("UNSUPPORTED_REQUEST", f"clip {request.duration:.1f}s exceeds the {settings.render_engine_max_seconds:.0f}s the render engine is allowed")
        if request.duration < 1 - 1e-6:
            raise ProviderError("UNSUPPORTED_REQUEST", "clip shorter than 1s")
        if request.width % 2 or request.height % 2:
            raise ProviderError("UNSUPPORTED_REQUEST", "width and height must be even")
        job_id = "re_" + uuid.uuid4().hex[:12]
        jd = self.dir / "jobs" / job_id
        jd.mkdir(parents=True)
        payload = scene_payload(request.project_id, request.scene_id, request.scene_index, request.handoff, request)
        _save(jd / "request.json", {"scene": payload, "width": request.width, "height": request.height,
                                    "fps": request.fps, "duration": request.duration})
        _save(jd / "state.json", {"state": "running", "cost": 0.0, "scene_index": request.scene_index, "created_at": time.time(),
                                  "idempotency_key": request.idempotency_key})
        _save(self.dir / f"idem_{hashlib.sha256(request.idempotency_key.encode()).hexdigest()[:24]}.json", {"job_id": job_id})
        env = dict(os.environ)
        env["VGOH_DATA_DIR"] = str(settings.data_dir)
        subprocess.Popen([sys.executable, "-m", "app.providers.render_engine_render", str(jd)], start_new_session=True, env=env,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=str(Path(__file__).resolve().parents[2]))
        return job_id

    async def get_job_status(self, job_id: str) -> JobStatus:
        f = self.dir / "jobs" / job_id / "state.json"
        if not f.exists():
            return JobStatus(state="unknown", detail="job not found")
        st = _load(f)
        return JobStatus(state=st["state"], error_code=st.get("error_code"), detail=st.get("detail"),
                         actual_cost=0.0 if st["state"] == "succeeded" else None)

    async def download_result(self, job_id: str, dest: Path) -> Path:
        src = self.dir / "jobs" / job_id / "out.mp4"
        if not src.exists():
            raise ProviderError("DOWNLOAD_FAILED", "rendered file missing")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dest)
        return dest

    async def cancel_job(self, job_id: str) -> None:
        f = self.dir / "jobs" / job_id / "state.json"
        if f.exists():
            st = _load(f)
            if st["state"] in ("queued", "running"):
                st["state"] = "cancelled"
                _save(f, st)
