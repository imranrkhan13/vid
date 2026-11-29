"""Post-process stage between provider download and QA (README section 21).

Providers (especially the free Space) return small, compressed clips. This
stage denoises, upscales to the project's target frame and adds local contrast
so composition consumes the best available pixels — and QA grades exactly what
composition will see.

Honesty rules:
  * The chain is interpolation + sharpening. It CANNOT invent detail; the QA
    report records the source resolution and says so.
  * A clip already at target resolution is passed through untouched.
  * Failures fall back to the raw clip (generation is never lost to a
    post-processing error).
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from app.media import ffmpeg as fx


def postprocess(src: Path, dest: Path, *, width: int, height: int, fps: int) -> dict[str, Any]:
    """Denoise + upscale + sharpen `src` into `dest`. Returns provenance metadata.

    Returns {"applied": bool, "source_width", "source_height", ...}; when the
    clip is already at target, `applied` is False and `dest` is not written.
    """
    info = fx.probe(src)
    sw, sh = info.get("width"), info.get("height")
    if not sw or not sh:
        return {"applied": False, "source_width": None, "source_height": None, "note": "unreadable source; used raw"}
    if sw >= width and sh >= height:
        return {"applied": False, "source_width": sw, "source_height": sh, "note": "already at target resolution"}
    dest.parent.mkdir(parents=True, exist_ok=True)
    # hqdn3d: suppress provider compression noise before scaling (scaling noise
    # amplifies it). lanczos: highest-quality scaler ffmpeg ships. unsharp:
    # restores local contrast lost to upscaling — mild settings, no halos.
    light = os.environ.get("VGOH_POSTPROCESS", "light").lower() != "full"
    # "light" (default) keeps memory and CPU small enough for a 512 MB free host; set VGOH_POSTPROCESS=full for the denoise+sharpen chain.
    vf = ("" if light else "hqdn3d=1.5:1.5:6:6,") + (f"scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos,"
          f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,"
          f"{'' if light else 'unsharp=5:5:0.6:3:3:0.4,'}fps={fps}")
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-threads", os.environ.get("VGOH_FFMPEG_THREADS", "1"), "-i", str(src), "-vf", vf,
           "-threads", os.environ.get("VGOH_FFMPEG_THREADS", "1"), "-c:v", "libx264", "-preset", os.environ.get("VGOH_X264_PRESET", "veryfast"), "-crf", "20", "-pix_fmt", "yuv420p", str(dest)]
    fx.run(cmd, timeout=int(os.environ.get('VGOH_POSTPROCESS_TIMEOUT', '300')))
    return {"applied": True, "source_width": sw, "source_height": sh,
            "note": f"upscaled from {sw}x{sh}; detail is interpolated, not native"}
