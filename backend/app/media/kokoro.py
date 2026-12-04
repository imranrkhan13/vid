"""Free neural narration with the render-engine's offline Kokoro voice (render-engine/core/tts/tts.py).

Unlike the eSpeak baseline (robotic), Kokoro is a small neural TTS that sounds like a person.
It runs offline, in-process on the target host via kokoro-onnx, with no key and no cost, so it is
the preferred voice whenever it is installed; the caller falls back to eSpeak when it is not.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from app.core.config import settings


def _python() -> str | None:
    """A python that has kokoro-onnx. Explicit setting first, then <render-engine>/.venv, then this interpreter."""
    cand = settings.render_engine_python
    if cand:
        return cand if Path(cand).exists() or shutil.which(cand) else None
    venv = settings.render_engine_dir / ".venv" / "bin" / "python"
    if venv.exists():
        return str(venv)
    return None


def _script() -> Path | None:
    s = settings.render_engine_dir / "core" / "tts" / "tts.py"
    return s if s.is_file() else None


def _model_ready() -> bool:
    d = settings.render_engine_dir / "core" / "tts"
    return (d / "kokoro-v1.0.onnx").is_file() and (d / "voices-v1.0.bin").is_file()


def available() -> bool:
    py = _python()
    return bool(py and _script() and _model_ready())


def _env() -> dict[str, str]:
    env = dict(os.environ)
    extra = []
    if settings.render_engine_ffmpeg_dir:
        extra.append(settings.render_engine_ffmpeg_dir)
    if extra:
        env["PATH"] = os.pathsep.join(extra + [env.get("PATH", "")])
    return env


def synthesize(segments: list[dict], target_duration: float, dest: Path, *, voice: str = "bm_george", speed: float = 0.98,
               workdir: Path | None = None) -> dict:
    """Speak each narration segment at its start time and write one master WAV. Raises on failure."""
    lines = [s for s in segments if (s.get("text") or "").strip()]
    if not lines:
        raise ValueError("no narration text to speak")
    py = _python()
    script = _script()
    if not (py and script and _model_ready()):
        raise RuntimeError("the offline neural voice (Kokoro) is not installed")
    tmp = Path(workdir) if workdir else Path(tempfile.mkdtemp(prefix="kokoro_"))
    tmp.mkdir(parents=True, exist_ok=True)
    tts_out = tmp / "parts"
    try:
        lines_json = tmp / "lines.json"
        lines_json.write_text(json.dumps([{"id": str(i), "text": s["text"][:1000], "voice": voice, "speed": speed}
                                          for i, s in enumerate(lines)]), encoding="utf-8")
        p = subprocess.run([py, str(script), str(lines_json), str(tts_out)], env=_env(),
                           capture_output=True, text=True, timeout=settings.render_engine_timeout)
        if p.returncode != 0:
            raise RuntimeError(f"Kokoro voice failed: {(p.stderr or p.stdout or '').strip()[-300:]}")
        # place each spoken line at its start time over a silent bed the length of the project
        cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "lavfi", "-t", f"{target_duration:.3f}", "-i", "anullsrc=r=48000:cl=mono"]
        filt, labels = [], ""
        for i, s in enumerate(lines):
            wav = tts_out / f"{i}.wav"
            if not wav.exists():
                continue
            cmd += ["-i", str(wav)]
            ms = int(max(0.0, float(s.get("start_time") or 0.0)) * 1000)
            filt.append(f"[{i + 1}:a]aresample=48000,adelay={ms}|{ms}[a{i}]")
            labels += f"[a{i}]"
        if not filt:
            raise RuntimeError("the voice engine produced no audio")
        filt.append(f"[0:a]{labels}amix=inputs={len(filt) + 1}:normalize=0:duration=first,")
        filt[-1] += f"atrim=0:{target_duration:.3f},afade=t=in:st=0:d=0.2[out]"
        dest.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(cmd + ["-filter_complex", ";".join(filt), "-map", "[out]", "-ac", "1", "-ar", "48000", str(dest)],
                       check=True, capture_output=True, text=True, timeout=settings.render_engine_timeout)
        return {"engine": "kokoro", "voice": voice, "segments": len(lines), "duration": target_duration}
    finally:
        if workdir is None:
            shutil.rmtree(tmp, ignore_errors=True)
