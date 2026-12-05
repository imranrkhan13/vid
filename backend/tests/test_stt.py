"""Word-level captions: speech-to-text adapters (against mocked HTTP), word->line mapping, the connect flow,
and per-word karaoke. No network is touched."""
import asyncio
import json

import httpx
import pytest

from conftest import signup
from app.media import stt
from app.media import captions as C
from app.providers.base import ProviderError


# ---------------------------------------------------------------- registry + pure parsing
def test_registry_lists_every_named_service():
    ids = {p["id"] for p in stt.list_providers()}
    assert ids == {"soniox", "sarvam", "gradium", "sonix", "aircaps", "bolna", "particle"}
    assert stt.is_stt("soniox") and not stt.is_stt("replicate")
    # only the file-transcribing engines can time captions
    assert {"soniox", "sarvam", "gradium", "sonix", "aircaps"} == set(stt.FILE_STT_IDS)
    assert not stt.provider_info("bolna")["file_stt"] and not stt.provider_info("particle")["file_stt"]


def test_parse_words_normalizes_every_provider_shape():
    assert stt.parse_words("soniox", {"tokens": [{"text": "Hello", "start_ms": 600, "end_ms": 760}]}) == \
        [{"text": "Hello", "start": 0.6, "end": 0.76}]
    assert stt.parse_words("sarvam", {"words": [{"text": "seed", "start": 0.2, "end": 0.5}]}) == \
        [{"text": "seed", "start": 0.2, "end": 0.5}]
    assert stt.parse_words("aircaps", {"words": [{"text": "Hi", "start": 0.48, "end": 0.71}]}) == \
        [{"text": "Hi", "start": 0.48, "end": 0.71}]
    assert stt.parse_words("sonix", {"transcript": [{"words": [{"text": "Hi", "start_time": 1.32, "end_time": 1.58}]}]}) == \
        [{"text": "Hi", "start": 1.32, "end": 1.58}]
    # gradium: rows without timing are dropped, timed ones kept
    assert stt.parse_words("gradium", [{"type": "text", "text": "hey"}, {"text": "there", "start": 0.5, "end": 0.9}]) == \
        [{"text": "there", "start": 0.5, "end": 0.9}]
    # junk/empty never raises
    assert stt.parse_words("sarvam", {"words": [{"text": "", "start": 0, "end": 1}, "x"]}) == []


def test_word_missing_end_is_closed_by_the_next_word():
    w = stt.parse_words("sarvam", {"words": [{"text": "a", "start": 0.0}, {"text": "b", "start": 0.4, "end": 0.6}]})
    assert w[0]["end"] == 0.4


class Row:
    def __init__(self, i, st, en, text):
        self.idx, self.start_time, self.end_time, self.text = i, st, en, text
        self.spoken_seconds = self.words = None
        self.alignment = "even_split"


def test_apply_alignment_snaps_lines_to_the_first_and_last_word():
    rows = [Row(0, 0.0, 2.0, "A seed becomes a tree."), Row(1, 2.0, 4.0, "It grows through the seasons.")]
    words = [{"text": t, "start": s, "end": e} for t, s, e in
             [("A", 0.1, 0.25), ("seed", 0.3, 0.6), ("becomes", 0.7, 1.1), ("a", 1.2, 1.3), ("tree", 1.35, 1.7),
              ("It", 2.2, 2.4), ("grows", 2.45, 2.8), ("through", 2.85, 3.2), ("the", 3.25, 3.4), ("seasons", 3.45, 3.9)]]
    n = stt.apply_alignment(rows, words)
    assert n == 2 and all(r.alignment == "stt_aligned" for r in rows)
    assert rows[0].start_time == 0.1 and rows[0].end_time == 1.7 and rows[0].spoken_seconds == 1.6
    assert [w["text"] for w in rows[0].words] == ["A", "seed", "becomes", "a", "tree"]
    assert rows[1].start_time == 2.2 and rows[1].end_time == 3.9


def test_apply_alignment_never_runs_past_the_next_line_and_keeps_a_minimum():
    rows = [Row(0, 0.0, 1.0, "one two"), Row(1, 1.0, 3.0, "three four")]
    words = [{"text": "one", "start": 0.2, "end": 0.5}, {"text": "two", "start": 0.6, "end": 1.4},   # runs late
             {"text": "three", "start": 1.5, "end": 1.9}, {"text": "four", "start": 2.0, "end": 2.4}]
    stt.apply_alignment(rows, words)
    assert rows[0].end_time <= 1.0            # clamped to the next line's original start
    assert rows[1].start_time == 1.5 and rows[1].end_time == 2.4
    # no words at all -> nothing changes
    r2 = [Row(0, 0, 1, "x")]
    assert stt.apply_alignment(r2, []) == 0 and r2[0].alignment == "even_split"


# ---------------------------------------------------------------- adapter flows (mocked HTTP)
def _patch(monkeypatch, handler, base="https://api.test"):
    def fake_client(provider_id, secret, timeout=120.0):
        return httpx.AsyncClient(base_url=base, transport=httpx.MockTransport(handler))
    monkeypatch.setattr(stt, "_client", fake_client)


def test_soniox_upload_poll_transcript_and_delete(tmp_path, monkeypatch):
    audio = tmp_path / "n.wav"; audio.write_bytes(b"RIFF0000WAVE")
    seen = []

    def h(r):
        seen.append((r.method, r.url.path))
        if r.url.path == "/v1/files":
            return httpx.Response(201, json={"id": "f1"})
        if r.url.path == "/v1/transcriptions":
            return httpx.Response(201, json={"id": "t1"})
        if r.url.path == "/v1/transcriptions/t1":
            return httpx.Response(200, json={"status": "completed"})
        if r.url.path == "/v1/transcriptions/t1/transcript":
            return httpx.Response(200, json={"tokens": [{"text": "Hi", "start_ms": 10, "end_ms": 90}]})
        return httpx.Response(200, json={})
    _patch(monkeypatch, h)
    words = asyncio.run(stt.align_words("soniox", "k-1234567890", audio, {"poll_interval_s": 0}))
    assert words == [{"text": "Hi", "start": 0.01, "end": 0.09}]
    assert ("DELETE", "/v1/transcriptions/t1") in seen and ("DELETE", "/v1/files/f1") in seen


def test_sarvam_is_a_single_call_with_inline_words(tmp_path, monkeypatch):
    audio = tmp_path / "n.wav"; audio.write_bytes(b"RIFF0000WAVE")
    calls = []

    def h(r):
        calls.append(r.method)
        return httpx.Response(200, json={"words": [{"text": "seed", "start": 0.2, "end": 0.5}]})
    _patch(monkeypatch, h)
    words = asyncio.run(stt.align_words("sarvam", "key-1234567890", audio, {}))
    assert words == [{"text": "seed", "start": 0.2, "end": 0.5}] and calls == ["POST"]   # one call, no polling


def test_gradium_reads_ndjson_stream(tmp_path, monkeypatch):
    audio = tmp_path / "n.wav"; audio.write_bytes(b"RIFF0000WAVE")
    body = "\n".join(json.dumps(m) for m in [{"type": "text", "text": "hey"},
                                             {"text": "there", "start": 0.5, "end": 0.9}])

    def h(r):
        return httpx.Response(200, text=body, headers={"content-type": "application/x-ndjson"})
    _patch(monkeypatch, h)
    words = asyncio.run(stt.align_words("gradium", "key-1234567890", audio, {}))
    assert words == [{"text": "there", "start": 0.5, "end": 0.9}]


def test_aircaps_one_request_then_get(tmp_path, monkeypatch):
    audio = tmp_path / "n.wav"; audio.write_bytes(b"RIFF0000WAVE")
    state = {"n": 0}

    def h(r):
        if r.url.path == "/transcribe":
            return httpx.Response(200, json={"id": "t9", "status": "queued"})
        state["n"] += 1
        return httpx.Response(200, json={"id": "t9", "status": "completed",
                                         "words": [{"text": "Hi", "start": 0.48, "end": 0.71}]})
    _patch(monkeypatch, h)
    words = asyncio.run(stt.align_words("aircaps", "aircaps_sk_1234567890", audio, {"poll_interval_s": 0}))
    assert words == [{"text": "Hi", "start": 0.48, "end": 0.71}]


def test_auth_errors_map_to_provider_errors(tmp_path, monkeypatch):
    audio = tmp_path / "n.wav"; audio.write_bytes(b"x")
    _patch(monkeypatch, lambda r: httpx.Response(401))
    with pytest.raises(ProviderError) as e:
        asyncio.run(stt.align_words("sarvam", "badkey-12345", audio, {}))
    assert e.value.code == "AUTHENTICATION_FAILED"


def test_non_file_provider_is_refused(tmp_path):
    with pytest.raises(ProviderError) as e:
        asyncio.run(stt.align_words("particle", "pp_1234567890", tmp_path / "x.wav", {}))
    assert e.value.code == "UNSUPPORTED_REQUEST"


def test_probe_checks_prefix_and_free_endpoint(monkeypatch):
    assert asyncio.run(stt.probe("particle", "not-a-particle-key"))["ok"] is False       # wrong prefix
    assert asyncio.run(stt.probe("aircaps", "sk-wrong"))["ok"] is False

    def h(r):
        if r.url.path == "/v1/me":
            return httpx.Response(200, json={"plan": "pro", "organization": {"name": "acme"}})
        return httpx.Response(404)
    _patch(monkeypatch, h, base="https://api.particle.pro")
    ok = asyncio.run(stt.probe("particle", "pp_abcdef123456"))
    assert ok["ok"] and "pro" in ok["detail"]
    # engines with no free endpoint accept a well-shaped key and say it is checked later
    assert asyncio.run(stt.probe("sonix", "a-long-enough-key"))["ok"] is True


# ---------------------------------------------------------------- captions: per-word karaoke
def test_karaoke_words_emits_a_sweep_per_word():
    ass = C._karaoke_words([{"text": "A", "start": 0.1, "end": 0.25}, {"text": "tree", "start": 0.3, "end": 0.9}])
    assert "\\kf" in ass and "A" in ass and "tree" in ass
    assert C._karaoke_words([]) == ""


def test_build_ass_uses_real_word_timings_when_present():
    spec = C.style_spec("flat", {"ink": "#20303A", "paper": "#FFFFFF"}, 720)
    segs = [{"text": "A seed", "start_time": 0.1, "end_time": 1.0,
             "words": [{"text": "A", "start": 0.1, "end": 0.3}, {"text": "seed", "start": 0.35, "end": 0.9}]}]
    ass = C.build_ass(segs, width=720, height=1280, style=spec, karaoke=True)
    assert ass.count("\\kf") == 2                                   # one sweep per measured word
    assert "A" in ass.split("[Events]")[1]


# ---------------------------------------------------------------- routes
def test_stt_providers_endpoint_lists_and_reports_keys(app_client):
    cl = app_client(); signup(cl, "stt1@example.com")
    d = cl.ok("get", "/api/v1/stt/providers")
    ids = {p["id"] for p in d["providers"]}
    assert {"soniox", "sarvam", "gradium", "sonix", "aircaps", "bolna", "particle"} == ids
    assert d["connected"] == [] and d["default"] == "soniox"
    for p in d["providers"]:
        assert p["key_url"] and p["notes"]


def test_connect_a_key_then_align_is_offered_and_delete_works(app_client):
    cl = app_client(); signup(cl, "stt2@example.com")
    # sarvam has no free probe endpoint, so a well-shaped key is stored
    r = cl.ok("post", "/api/v1/stt/providers/sarvam/connect", json={"api_key": "sarvam-key-123456", "language": "hi-IN"})
    assert r["has_key"] and "sarvam-key-123456" not in str(r)
    d = cl.ok("get", "/api/v1/stt/providers")
    assert "sarvam" in d["connected"]
    sar = [p for p in d["providers"] if p["id"] == "sarvam"][0]
    assert sar["has_key"] and sar["language"] == "hi-IN" and sar["secret_hint"] == "…3456"
    # the unified key list marks it as speech-to-text, so it is not asked of the video flow
    keys = cl.ok("get", "/api/v1/keys")["providers"]
    assert [k for k in keys if k["provider_id"] == "sarvam"][0]["speech_to_text"] is True
    assert cl.ok("delete", "/api/v1/stt/providers/sarvam")["removed"] == 1
    assert cl.ok("get", "/api/v1/stt/providers")["connected"] == []


def test_bulk_key_entry_routes_by_prefix(app_client, env, monkeypatch):
    from app.media import stt
    async def fake_probe(pid, secret, cfg=None):
        return {"ok": True, "detail": "key accepted"}
    monkeypatch.setattr(stt, "probe", fake_probe)
    cl = app_client(); signup(cl, "stt3@example.com")
    res = cl.ok("put", "/api/v1/stt/keys", json={"keys": ["pp_abcdef123456", "aircaps_sk_1234567890"]})
    assert set(res["stored"]) == {"particle", "aircaps"} and res["failed"] == []


def test_named_keys_are_private_and_never_echoed(app_client, env, monkeypatch):
    from app.media import stt
    monkeypatch.setattr(stt, "probe", lambda pid, secret, cfg=None: _async({"ok": True, "detail": "ok"}))
    a = app_client(); signup(a, "stt-a@example.com")
    a.ok("put", "/api/v1/stt/keys", json={"keys": ["pp_secret_key_1234567890"]})
    assert a.ok("get", "/api/v1/stt/providers")["connected"] == ["particle"]
    assert "pp_secret_key_1234567890" not in str(a.ok("get", "/api/v1/stt/providers"))
    b = app_client(); signup(b, "stt-b@example.com")
    assert b.ok("get", "/api/v1/stt/providers")["connected"] == []
    from app.database.models import ProviderCredential
    from app.database.session import new_session
    from app.core.security import decrypt_secret
    db = new_session()
    try:
        cred = db.query(ProviderCredential).filter_by(provider_id="particle").first()
        assert "pp_secret_key_1234567890" not in cred.secret_enc
        assert decrypt_secret(cred.secret_enc, f"{cred.user_id}|particle|{cred.id}") == "pp_secret_key_1234567890"
    finally:
        db.close()


async def _async(v):
    return v


def test_align_requires_audio_then_snaps_lines(app_client, env, monkeypatch):
    from app.media import stt
    cl = app_client(); signup(cl, "stt4@example.com")
    pid = cl.ok("post", "/api/v1/projects", json={"title": "Caps", "concept": "A cloud explains rain",
                                                  "target_duration": 6, "resolution": "720p", "scene_count": 1,
                                                  "require_storyboard_approval": False})["id"]
    cl.ok("post", f"/api/v1/projects/{pid}/plan", json={})
    cl.ok("put", f"/api/v1/projects/{pid}/narration", json={"segments": [
        {"text": "A seed becomes a tree.", "start_time": 0.2, "end_time": 2.0},
        {"text": "It grows.", "start_time": 2.2, "end_time": 4.0}]})
    # no narration audio yet -> a clear 422, never a crash
    r = cl.post(f"/api/v1/projects/{pid}/narration/align", json={})
    assert r.status_code == 422 and ("voice" in r.text.lower() or "audio" in r.text.lower())
    # store a connection + a fake audio track, then stub the engine
    cl.ok("post", "/api/v1/stt/providers/sarvam/connect", json={"api_key": "sarvam-key-123456"})
    from app.database.models import AudioTrack
    from app.database.session import new_session
    from app.storage.local import project_dir
    uid = cl.ok("get", "/api/v1/auth/me")["id"]
    db = new_session()
    wav = project_dir(uid, pid) / "audio" / "n.wav"; wav.parent.mkdir(parents=True, exist_ok=True); wav.write_bytes(b"RIFF")
    db.add(AudioTrack(project_id=pid, kind="master_narration", path=str(wav), duration=6.0)); db.commit(); db.close()

    async def fake_align(provider_id, secret, audio, cfg):
        assert provider_id == "sarvam"
        return [{"text": "A", "start": 0.3, "end": 0.5}, {"text": "seed", "start": 0.55, "end": 1.0},
                {"text": "tree", "start": 1.05, "end": 1.5}, {"text": "It", "start": 2.3, "end": 2.5},
                {"text": "grows", "start": 2.55, "end": 3.0}]
    monkeypatch.setattr(stt, "align_words", fake_align)
    out = cl.ok("post", f"/api/v1/projects/{pid}/narration/align", json={"provider_id": "sarvam"})
    assert out["provider"] == "sarvam" and out["words"] == 5 and out["aligned_segments"] == 2
    segs = out["segments"]
    assert segs[0]["alignment"] == "stt_aligned" and segs[0]["start_time"] == 0.3 and segs[0]["end_time"] == 1.5
    assert segs[0]["words"] == 3


def test_words_column_survives_existing_db(app_client):
    cl = app_client(); signup(cl, "stt5@example.com")
    pid = cl.ok("post", "/api/v1/projects", json={"title": "W", "concept": "x", "target_duration": 6,
                                                  "resolution": "720p", "scene_count": 1,
                                                  "require_storyboard_approval": False})["id"]
    from app.database.session import new_session
    from app.database.models import NarrationSegment
    db = new_session()
    try:
        assert hasattr(NarrationSegment, "words")
        db.add(NarrationSegment(project_id=pid, idx=0, text="hi", start_time=0.0, end_time=1.0,
                                alignment="stt_aligned", words=[{"text": "hi", "start": 0.0, "end": 0.9}]))
        db.commit()
        row = db.query(NarrationSegment).filter_by(project_id=pid).first()
        assert row.words[0]["text"] == "hi"
    finally:
        db.close()
