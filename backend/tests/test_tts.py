"""Free local TTS (eSpeak NG): real synthesis, real ffmpeg mix, and the narration ends up in the exported MP4's audio stream."""
import subprocess

import pytest

from conftest import drive, signup
from test_manual_import_e2e import make_clip


def test_synthesized_narration_is_in_the_export(app_client, env):
    cl = app_client(); signup(cl)
    pid = cl.ok("post", "/api/v1/projects", json={"title": "Voice", "concept": "A cloud explains rain", "target_duration": 8, "resolution": "720p",
                                                   "scene_count": 2, "require_storyboard_approval": False})["id"]
    cl.ok("post", f"/api/v1/projects/{pid}/plan", json={})
    segs = cl.ok("put", f"/api/v1/projects/{pid}/narration", json={"segments": [
        {"text": "Clouds hold tiny drops of water.", "start_time": 0.2, "end_time": 3.8},
        {"text": "When they grow heavy, the drops fall as rain.", "start_time": 4.2, "end_time": 7.8}]})
    r = cl.ok("post", f"/api/v1/projects/{pid}/narration/synthesize?voice=basic")
    assert r["segments"] == 2 and r["engine"] == "espeak-ng" and 7.0 < r["duration"] <= 8.05
    cl.ok("post", "/api/v1/providers/manual/connect", json={"label": "me", "config": {}})
    cl.ok("post", f"/api/v1/projects/{pid}/generate")
    for n in range(2):
        drive(lambda: len(cl.ok("get", f"/api/v1/projects/{pid}/manual-tasks")) > 0, timeout=60)
        t = cl.ok("get", f"/api/v1/projects/{pid}/manual-tasks")[0]
        clip = make_clip(env / f"c{n}.mp4", t["duration"])
        assert cl.put(f"/api/v1/scenes/{t['scene_id']}/import?filename=c{n}.mp4", content=clip.read_bytes()).status_code < 300
    drive(lambda: cl.ok("get", f"/api/v1/projects/{pid}")["status"] == "COMPLETED", timeout=100)
    exp = [e for e in cl.ok("get", f"/api/v1/projects/{pid}")["exports"] if e["status"] == "DONE"][0]
    out = env / "voiced.mp4"; out.write_bytes(cl.get(f"/api/v1/exports/{exp['id']}/files/video").content)
    streams = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(out)]).decode().split()
    assert "audio" in streams and "video" in streams
    # the audio is real speech energy, not silence: speech gaps exist but mean volume is above the noise floor
    v = subprocess.run(["ffmpeg", "-i", str(out), "-vn", "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    mean = float([l for l in v.splitlines() if "mean_volume" in l][0].split(":")[1].split()[0])
    assert mean > -50, v[-300:]


def _planned(cl):
    pid = cl.ok("post", "/api/v1/projects", json={"title": "Voice", "concept": "A cloud explains rain", "target_duration": 6, "resolution": "720p",
                                                   "scene_count": 2, "require_storyboard_approval": False})["id"]
    cl.ok("post", f"/api/v1/projects/{pid}/plan", json={})
    cl.ok("put", f"/api/v1/projects/{pid}/narration", json={"segments": [
        {"text": "Clouds hold tiny drops of water.", "start_time": 0.2, "end_time": 3.0},
        {"text": "When they grow heavy, the drops fall as rain.", "start_time": 3.2, "end_time": 5.8}]})
    return pid


def test_default_voice_is_the_offline_neural_one_when_installed(app_client, env):
    """The render-engine ships a free offline neural voice (Kokoro); when it is installed, the default
    synthesize uses it in place of the eSpeak baseline and stores the same master-narration track."""
    from app.media import kokoro
    if not kokoro.available():
        pytest.skip("offline neural voice (Kokoro) not installed on this host")
    cl = app_client(); signup(cl)
    pid = _planned(cl)
    r = cl.ok("post", f"/api/v1/projects/{pid}/narration/synthesize")
    assert r["engine"] == "kokoro" and r["segments"] == 2 and 5.5 < r["duration"] <= 6.05
    assert r.get("voice")


def test_baseline_voice_still_works_when_neural_is_unavailable(app_client, env, monkeypatch):
    """The button must never dead-end: with no neural voice on the host the default falls back to eSpeak."""
    monkeypatch.setenv("VGOH_RENDER_ENGINE_DIR", str(env / "no-engine"))
    cl = app_client(); signup(cl)
    pid = _planned(cl)
    r = cl.ok("post", f"/api/v1/projects/{pid}/narration/synthesize")
    assert r["engine"] == "espeak-ng" and r["segments"] == 2
