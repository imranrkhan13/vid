"""Captions: the styled .ass they are burned with, and that burning them really changes the picture.

Also covers the voice picker: the offline voices list and a chosen voice reaching the narration.
"""
import subprocess

import pytest

from conftest import drive, signup
from test_manual_import_e2e import make_clip
from app.media import captions as C
from app.media import kokoro


def test_ass_time_and_colour():
    assert C.buf_time(0) == "0:00:00.00"
    assert C.buf_time(1.809) == "0:00:01.81"
    assert C.buf_time(3661.5) == "1:01:01.50"
    assert C.ass_color("#FF0000") == "&H000000FF"     # ASS is BGR
    assert C.ass_color("#0f0") == "&H0000FF00"
    assert C.ass_color("nonsense") == "&H00FFFFFF"


def test_style_spec_matches_the_program():
    swiss = C.style_spec("swiss", {"ink": "#111111", "paper": "#F4F4F2", "accent": "#E10600"}, 1080, uppercase=True)
    pixel = C.style_spec("pixel", {"ink": "#101020", "paper": "#20204A", "accent": "#F0C420"}, 1080)
    assert swiss["font"].startswith("Helvetica") and swiss["bold"] == -1 and swiss["uppercase"] is True
    assert pixel["font"].startswith("Liberation Mono")
    # dark styles get light text; light styles get white text with a dark outline
    assert swiss["primary"] == C.ass_color("#FFFFFF")
    assert swiss["size"] > 18 and swiss["outline"] >= 2 and swiss["margin_v"] > 0


def test_build_ass_from_segments():
    segs = [
        {"text": "A seed becomes a tree.", "start_time": 0.2, "end_time": 2.0, "spoken_seconds": 1.6},
        {"text": "It grows through the seasons", "start_time": 2.2, "end_time": 4.4, "spoken_seconds": 1.8},
    ]
    spec = C.style_spec("flat", {"ink": "#20303A", "paper": "#FFFFFF", "sky": "#BFE3FF"}, 720)
    ass = C.build_ass(segs, width=720, height=1280, style=spec, title="Seasons")
    assert "[Script Info]" in ass and "PlayResX: 720" in ass and "PlayResY: 1280" in ass
    assert "Style: VGOH,DejaVu Sans" in ass
    assert ass.count("Dialogue:") == 2
    assert "0:00:00.20" in ass and "0:00:02.00" in ass
    # braces in user text are neutralised so they cannot inject ASS override tags
    evil = C.build_ass([{"text": "danger {\\c&HFF0000}", "start_time": 0, "end_time": 1}], width=720, height=1280, style=spec)
    assert "{\\c" not in evil.split("[Events]")[1]


def test_karaoke_highlight():
    spec = C.style_spec("flat", {"ink": "#20303A", "paper": "#FFFFFF"}, 720)
    segs = [{"text": "Hello world", "start_time": 0, "end_time": 3.0, "spoken_seconds": 1.5}]
    ass = C.build_ass(segs, width=720, height=1280, style=spec, karaoke=True)
    assert "\\kf150" in ass and "\\c" in ass


def test_voices_endpoint_lists_presets(app_client):
    cl = app_client(); signup(cl)
    d = cl.ok("get", "/api/v1/voices")
    ids = {v["id"] for v in d["voices"]}
    assert {"bm_george", "af_heart", "zf_xiaoxiao"} <= ids
    for v in d["voices"]:
        assert v["name"] and v["lang"] and v["gender"]


def test_voice_default_follows_the_style_program():
    assert kokoro.default_voice("swiss") == "bf_emma"
    assert kokoro.default_voice("pixel") == "am_adam"
    assert kokoro.default_voice("") == kokoro.DEFAULT_VOICE
    assert kokoro.voice_lang("zf_xiaoxiao") == "cmn"
    assert kokoro.voice_lang("bm_george") == "en-gb"


def _imported_project(cl, env, *, style=None, burn=False, karaoke=False):
    body = {"title": "Caps", "concept": "A cloud explains rain", "target_duration": 6, "resolution": "720p",
            "scene_count": 2, "require_storyboard_approval": False}
    if style:
        body["style"] = style
    pid = cl.ok("post", "/api/v1/projects", json=body)["id"]
    cl.ok("post", f"/api/v1/projects/{pid}/plan", json={})
    cl.ok("put", f"/api/v1/projects/{pid}/narration", json={"segments": [
        {"text": "Clouds hold tiny drops of water.", "start_time": 0.3, "end_time": 2.8},
        {"text": "When they grow heavy, the drops fall as rain.", "start_time": 3.0, "end_time": 5.7}]})
    cl.ok("post", "/api/v1/providers/manual/connect", json={"label": "me", "config": {}})
    cl.ok("post", f"/api/v1/projects/{pid}/generate")
    for n in range(2):
        drive(lambda: len(cl.ok("get", f"/api/v1/projects/{pid}/manual-tasks")) > 0, timeout=60)
        t = cl.ok("get", f"/api/v1/projects/{pid}/manual-tasks")[0]
        clip = make_clip(env / f"c{n}.mp4", t["duration"])
        assert cl.put(f"/api/v1/scenes/{t['scene_id']}/import?filename=c{n}.mp4", content=clip.read_bytes()).status_code < 300
    drive(lambda: cl.ok("get", f"/api/v1/projects/{pid}")["status"] == "COMPLETED", timeout=100)
    ex = cl.ok("post", f"/api/v1/projects/{pid}/export", json={"burn_subtitles": burn, "captions_karaoke": karaoke})
    drive(lambda: cl.ok("get", f"/api/v1/exports/{ex['id']}")["status"] in ("DONE", "FAILED"), timeout=120)
    return pid, ex["id"]


def test_export_produces_a_styled_ass_file(app_client, env):
    cl = app_client(); signup(cl)
    pid, eid = _imported_project(cl, env, style="chalkboard", burn=True)
    d = cl.ok("get", f"/api/v1/exports/{eid}")
    assert d["status"] == "DONE" and "captions" in d["files"]
    ass = cl.get(f"/api/v1/exports/{eid}/files/captions").text
    assert "[V4+ Styles]" in ass and "Comic Sans MS" in ass     # chalkboard -> handwritten caption font
    assert "Clouds hold tiny drops of water." in ass


def test_burned_captions_change_the_picture(app_client, env):
    """Burning captions must actually draw them: the same film with and without captions differs, and in the
    lower band where the captions sit."""
    cl = app_client(); signup(cl)
    _, plain = _imported_project(cl, env, style="flat", burn=False)
    _, capped = _imported_project(cl, env, style="flat", burn=True)
    p = env / "plain.mp4"; p.write_bytes(cl.get(f"/api/v1/exports/{plain}/files/video").content)
    q = env / "capped.mp4"; q.write_bytes(cl.get(f"/api/v1/exports/{capped}/files/video").content)

    def mean_band(path):
        # average luminance of the bottom third (where the captions are placed), one mid-frame
        out = subprocess.run(["ffmpeg", "-v", "error", "-ss", "1.2", "-i", str(path), "-frames:v", "1",
                              "-vf", "crop=iw:ih/3:0:ih*2/3,scale=1:1", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                             capture_output=True).stdout
        return out[0] if out else 255

    assert mean_band(p) != mean_band(q), "burning captions must change the lower band of the frame"


@pytest.mark.skipif(not kokoro.available(), reason="offline neural voice not installed")
def test_chosen_voice_is_used_and_captions_get_timed(app_client, env):
    cl = app_client(); signup(cl)
    pid = cl.ok("post", "/api/v1/projects", json={"title": "V", "concept": "A cloud explains rain", "target_duration": 6,
                                                  "resolution": "720p", "scene_count": 2, "require_storyboard_approval": False})["id"]
    cl.ok("post", f"/api/v1/projects/{pid}/plan", json={})
    cl.ok("put", f"/api/v1/projects/{pid}/narration", json={"segments": [
        {"text": "Clouds hold tiny drops of water.", "start_time": 0.3, "end_time": 2.8},
        {"text": "When they grow heavy, the drops fall as rain.", "start_time": 3.0, "end_time": 5.7}]})
    r = cl.ok("post", f"/api/v1/projects/{pid}/narration/synthesize", json={"voice": "af_heart", "speed": 0.98})
    assert r["engine"] == "kokoro" and r["voice"] == "af_heart"
    assert r.get("timed_segments") == 2
    segs = cl.ok("get", f"/api/v1/projects/{pid}/narration")
    assert all(s["alignment"] == "kokoro_measured" for s in segs), segs
    assert all(s["end_time"] - s["start_time"] > 0.4 for s in segs)
