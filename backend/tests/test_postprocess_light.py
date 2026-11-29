from pathlib import Path
from app.media import postprocess as P


def test_light_chain_is_default_and_threads_limited(monkeypatch, tmp_path):
    seen = {}
    monkeypatch.setattr(P.fx, "probe", lambda s: {"width": 704, "height": 384})
    monkeypatch.setattr(P.fx, "run", lambda cmd, timeout=0: seen.update(cmd=cmd, timeout=timeout))
    monkeypatch.delenv("VGOH_POSTPROCESS", raising=False)
    monkeypatch.delenv("VGOH_X264_PRESET", raising=False)
    r = P.postprocess(Path("a.mp4"), tmp_path / "b.mp4", width=1080, height=1920, fps=30)
    c = " ".join(seen["cmd"])
    assert r["applied"] and "hqdn3d" not in c and "unsharp" not in c and "-preset veryfast" in c and "-threads 1" in c and seen["timeout"] <= 300
    monkeypatch.setenv("VGOH_POSTPROCESS", "full")
    P.postprocess(Path("a.mp4"), tmp_path / "b.mp4", width=1080, height=1920, fps=30)
    assert "hqdn3d" in " ".join(seen["cmd"])
