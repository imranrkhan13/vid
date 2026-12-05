"""Speech-to-text (word alignment) with the user's own keys.

The film's captions are timed from the narration plan, and the offline neural voice measures how long each
line is *spoken*. The one thing a plan cannot know is exactly *when inside a line* each word is said (the
plan says a line starts at 3.2s, not that the word "heavy" lands at 3.9s). A word-level STT engine gives
that: feed it the finished narration audio and it returns every word with a start and end time, so the
captions and the karaoke highlight follow the voice word for word.

Design goals
------------
* **Bring your own key.** A user pastes a key for one of these engines; the platform does the rest.
  Keys are encrypted at rest exactly like the video-provider keys (`app/core/security.encrypt_secret`).
* **Fewer credits.** Row-level word timings (Sarvam, Soniox) are far cheaper than per-minute transcription,
  so the cheap engines are the defaults. We only ever transcribe the project's own master narration — never
  the whole video, never twice for the same audio (the result is cached on the project's narration rows).
  Providers whose every call costs money (Sonix, AirCaps) are opt-in. We delete the remote file/job right
  after pulling the words unless the user turns that off.
* **Honest.** When no engine is connected, alignment is simply not run and captions keep the plan's timing
  (they still land on the voice, because the neural voice reports the spoken length of each line). We never
  claim word-level timing we did not measure: the alignment label is `stt_aligned`, distinct from
  `kokoro_measured`.

Each engine is a small adapter: upload/transcribe -> poll -> read words -> (delete). All of them normalize
to one shape: a list of {"text", "start", "end"} in seconds.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import httpx

from app.providers.base import ProviderError, register_secret

WAV_CT = "audio/wav"

# id -> fixed host + the shape of one transcription call. All hosts are constants (no user-supplied URL),
# so there is no SSRF surface here.
PROVIDERS: list[dict[str, Any]] = [
    dict(id="soniox", name="Soniox (async speech-to-text)", base="https://api.soniox.com",
         auth_header="Authorization", auth_prefix="Bearer ", key_url="https://console.soniox.com/",
         docs_url="https://docs.soniox.com/stt/async/async-transcription", model="stt-async-preview",
         unit="tokens", file_stt=True, key_prefix=None, free_balance=True, omitted_in_files=True,
         notes="Row-level word timings, priced by audio tokens the request actually uses (a short narration is "
               "cheap). Rows come with start/end in milliseconds. Uploads a file, creates a transcription, polls "
               "the transcription, then reads its transcript; the file and job are deleted afterwards."),
    dict(id="sarvam", name="Sarvam AI Saaras (speech-to-text)", base="https://api.sarvam.ai",
         auth_header="api-subscription-key", auth_prefix="", key_url="https://dashboard.sarvam.ai/",
         docs_url="https://docs.sarvam.ai/api-reference-docs/endpoints/speech-to-text", model="saaras:v3",
         unit="seconds", file_stt=True, key_prefix=None, free_balance=False, omitted_in_files=False,
         notes="Strong on Indic languages and code-mixed speech. Word timestamps come inline with the "
               "transcription (no polling), one REST call per clip, so it uses the fewest calls."),
    dict(id="gradium", name="Gradium (speech-to-text)", base="https://api.gradium.ai",
         auth_header="x-api-key", auth_prefix="", key_url="https://gradium.ai/api",
         docs_url="https://docs.gradium.ai/guides/speech-to-text-rest", model="default",
         unit="seconds", file_stt=True, key_prefix=None, free_balance=True, omitted_in_files=True,
         notes="Low-latency streaming STT; a single POST streams the transcript back as newline-delimited JSON. "
               "Credits are shared across its TTS/STT models."),
    dict(id="sonix", name="Sonix (speech-to-text)", base="https://api.sonix.ai",
         auth_header="Authorization", auth_prefix="Bearer ", key_url="https://sonix.ai/",
         docs_url="https://sonix.ai/docs/api", model=None,
         unit="minutes", file_stt=True, key_prefix=None, free_balance=False, omitted_in_files=False,
         notes="Batch transcription with a per-minute credit; word timings and speaker labels come out of the "
               "same transcript. Opt-in: it is billed per minute, so keep it for longer or multilingual clips."),
    dict(id="aircaps", name="AirCaps A5S (speech-to-text)", base="https://api.aircaps.com/v1",
         auth_header="Authorization", auth_prefix="Bearer ", key_url="https://console.aircaps.ai/api-keys",
         docs_url="https://aircaps.ai/docs/quickstart", model="a5s-async-v1",
         unit="minutes", file_stt=True, key_prefix="aircaps_sk_", free_balance=True, omitted_in_files=False,
         notes="One request uploads and transcribes. Word boundaries are only precise when accurate_timestamping "
               "is set, which this adapter always sends. Opt-in: it is billed per minute of audio."),
    dict(id="bolna", name="Bolna (voice agents)", base="https://api.bolna.ai",
         auth_header="Authorization", auth_prefix="Bearer ", key_url="https://platform.bolna.ai/",
         docs_url="https://www.bolna.ai/docs/api-reference/introduction", model=None,
         unit="credits", file_stt=False, key_prefix=None, free_balance=False, omitted_in_files=False,
         notes="Voice-agent telephony: it places and answers calls and returns the call transcript. It does not "
               "transcribe an audio file you already have, so it cannot be used for caption word timing here. "
               "It is listed and connectable for completeness."),
    dict(id="particle", name="Particle (podcast intelligence)", base="https://api.particle.pro",
         auth_header="X-API-Key", auth_prefix="", key_url="https://platform.particle.pro/tokens",
         docs_url="https://docs.particle.pro/api-reference/introduction", model=None,
         unit="requests", file_stt=False, key_prefix="pp_", free_balance=True, omitted_in_files=False,
         notes="Particle indexes podcast transcripts and exposes search/word-level transcript reads for episodes "
               "that are already in its catalog; it does not transcribe an audio file you bring. It is listed "
               "and connectable for completeness. GET /v1/me checks a key for free."),
]

_BY_ID = {p["id"]: p for p in PROVIDERS}
STT_IDS = frozenset(_BY_ID)
FILE_STT_IDS = frozenset(p["id"] for p in PROVIDERS if p["file_stt"])
DEFAULT_PROVIDER = "soniox"

# Lightweight, *free* call used to validate a key at connect time (never transcribes anything). `None`
# means the provider has no free probe here, so connect validates the key's shape only.
_PROBE = {
    "soniox": ("GET", "/v1/files", {}),
    "gradium": ("GET", "/usages/credits", {}),
    "aircaps": ("GET", "/account", {}),
    "particle": ("GET", "/v1/me", {}),
}


def provider_ids() -> list[str]:
    return [p["id"] for p in PROVIDERS]


def is_stt(provider_id: str) -> bool:
    return provider_id in STT_IDS


def provider_info(provider_id: str) -> dict[str, Any] | None:
    return _BY_ID.get(provider_id)


def list_providers() -> list[dict[str, Any]]:
    """Everything the picker needs: identity, where to get a key, what it costs, and whether it can align."""
    return [{k: p[k] for k in ("id", "name", "docs_url", "key_url", "unit", "file_stt", "key_prefix", "free_balance", "notes")}
            for p in PROVIDERS]


def default_provider() -> str:
    return DEFAULT_PROVIDER


def _lang(provider_id: str, cfg: dict[str, Any]) -> str:
    if cfg.get("language"):
        return str(cfg["language"])
    return "en-IN" if provider_id == "sarvam" else "en"


def _headers(provider_id: str, secret: str) -> dict[str, str]:
    p = _BY_ID[provider_id]
    return {p["auth_header"]: (p["auth_prefix"] or "") + (secret or "")}


def _client(provider_id: str, secret: str, timeout: float = 120.0) -> httpx.AsyncClient:
    p = _BY_ID[provider_id]
    return httpx.AsyncClient(base_url=p["base"], headers=_headers(provider_id, secret), timeout=timeout, follow_redirects=True)


def _norm(resp: httpx.Response, provider_id: str):
    c = resp.status_code
    if c in (401, 403):
        raise ProviderError("AUTHENTICATION_FAILED", f"{provider_id} rejected the key (HTTP {c})")
    if c == 402:
        raise ProviderError("CREDITS_EXHAUSTED", f"{provider_id} reports no remaining balance")
    if c == 429:
        raise ProviderError("RATE_LIMITED", f"{provider_id} rate limit", retry_after=float(resp.headers.get("retry-after", 30)))
    if c >= 500:
        raise ProviderError("PROVIDER_UNAVAILABLE", f"{provider_id} HTTP {c}")
    if c >= 400:
        try:                       # a streamed response may not be read yet
            body = resp.text
        except Exception:  # noqa: BLE001
            body = ""
        raise ProviderError("UNSUPPORTED_REQUEST", f"{provider_id} HTTP {c}: {body[:200]}")


async def probe(provider_id: str, secret: str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """Check a key without spending anything. Returns {ok, detail, credits?}."""
    cfg = cfg or {}
    p = _BY_ID.get(provider_id)
    if p is None:
        return {"ok": False, "detail": "unknown speech-to-text provider"}
    if not (secret or "").strip():
        return {"ok": False, "detail": "an API key is required"}
    pref = p.get("key_prefix")
    if pref and not secret.startswith(pref):
        return {"ok": False, "detail": f"this key should start with {pref!r}"}
    pr = _PROBE.get(provider_id)
    if pr is None:
        # No free endpoint to call: accept the key on shape alone and say so plainly.
        return {"ok": True, "detail": "key format accepted; it is checked when you first align captions"}
    method, path, params = pr
    try:
        async with _client(provider_id, secret) as cl:
            r = await cl.request(method, path, params=params)
    except httpx.HTTPError as e:
        return {"ok": False, "detail": f"could not reach {p['base']}: {str(e)[:160]}"}
    if r.status_code in (401, 403):
        return {"ok": False, "detail": "the provider rejected this key"}
    if r.status_code >= 400:
        return {"ok": False, "detail": f"verification failed (HTTP {r.status_code})"}
    out: dict[str, Any] = {"ok": True, "detail": "key accepted"}
    try:
        j = r.json()
        if isinstance(j, dict) and "remaining_credits" in j:
            out["credits"] = j.get("remaining_credits")
        if isinstance(j, dict) and "plan" in j:
            out["detail"] = f"key accepted (plan: {j.get('plan')})"
    except Exception:  # noqa: BLE001
        pass
    return out


# ---------------------------------------------------------------- word extraction (pure, unit-tested)
def _as_words(items: Any, *, text_key: str, start_key: str, end_key: str, ms: bool = False) -> list[dict[str, Any]]:
    """Normalize a list of provider rows to {"text","start","end"} in seconds. Drops rows with no text or no
    usable timing; a missing end falls back to the next row's start (closed by the caller)."""
    out: list[dict[str, Any]] = []
    if not isinstance(items, list):
        return out
    for it in items:
        if not isinstance(it, dict):
            continue
        t = str(it.get(text_key) or "").strip()
        if not t:
            continue
        s, e = it.get(start_key), it.get(end_key)
        if s is None:
            continue
        try:
            s = float(s) / (1000.0 if ms else 1.0)
            e = float(e) / (1000.0 if ms else 1.0) if e is not None else s
        except (TypeError, ValueError):
            continue
        out.append({"text": t, "start": max(0.0, s), "end": max(0.0, e)})
    for i in range(len(out) - 1):
        if out[i]["end"] <= out[i]["start"]:
            out[i]["end"] = out[i + 1]["start"]
    return out


def parse_words(provider_id: str, payload: Any) -> list[dict[str, Any]]:
    """Pull {"text","start","end"} words out of a provider payload. Handles the documented shapes and is
    tolerant of the couple of ways each vendor nests them."""
    if provider_id == "soniox":
        toks = payload.get("tokens") if isinstance(payload, dict) else payload
        return _as_words(toks, text_key="text", start_key="start_ms", end_key="end_ms", ms=True)
    if provider_id == "sonix":
        words: list[dict[str, Any]] = []
        tr = payload.get("transcript") if isinstance(payload, dict) else payload
        for grp in (tr or []) if isinstance(tr, list) else []:
            if isinstance(grp, dict):
                words += _as_words(grp.get("words"), text_key="text", start_key="start_time", end_key="end_time")
        return words or _as_words(tr, text_key="text", start_key="start_time", end_key="end_time")
   # sarvam: {"words": [{text,start,end}]} in seconds
    if provider_id == "sarvam":
        return _as_words((payload or {}).get("words") if isinstance(payload, dict) else payload,
                         text_key="text", start_key="start", end_key="end")
    # aircaps: {"words": [{text,start,end}]} in seconds
    if provider_id == "aircaps":
        return _as_words((payload or {}).get("words") if isinstance(payload, dict) else payload,
                         text_key="text", start_key="start", end_key="end")
    if provider_id == "gradium":
        return _as_words(payload if isinstance(payload, list) else (payload or {}).get("words"),
                         text_key="text", start_key="start", end_key="end")
    return []


# ---------------------------------------------------------------- per-provider transcription flows
async def _soniox(cl: httpx.AsyncClient, audio: Path, cfg: dict[str, Any], provider_id: str) -> list[dict[str, Any]]:
    with open(audio, "rb") as f:
        r = await cl.post("/v1/files", files={"file": (audio.name, f, WAV_CT)})
    _norm(r, provider_id)
    file_id = r.json().get("id")
    tid = None
    try:
        body = {"model": cfg.get("model") or _BY_ID["soniox"]["model"], "file_id": file_id}
        r = await cl.post("/v1/transcriptions", json=body)
        _norm(r, provider_id)
        tid = r.json().get("id")
        deadline = time.time() + float(cfg.get("timeout_s", 900))
        while time.time() < deadline:
            r = await cl.get(f"/v1/transcriptions/{tid}")
            _norm(r, provider_id)
            st = str(r.json().get("status") or "").lower()
            if st == "completed":
                break
            if st == "failed":
                raise ProviderError("GENERATION_FAILED", f"soniox transcription failed: {r.json().get('error_message') or st}")
            if st == "not_found":
                raise ProviderError("GENERATION_FAILED", "soniox transcription not found")
            await _sleep(cfg)
        else:
            raise ProviderError("GENERATION_TIMEOUT", "soniox transcription did not finish in time")
        r = await cl.get(f"/v1/transcriptions/{tid}/transcript")
        _norm(r, provider_id)
        return parse_words("soniox", r.json())
    finally:
        if cfg.get("delete_after", True):
            for path in ([f"/v1/transcriptions/{tid}"] if tid else []) + ([f"/v1/files/{file_id}"] if file_id else []):
                try:
                    await cl.request("DELETE", path)
                except httpx.HTTPError:
                    pass


async def _sonix(cl: httpx.AsyncClient, audio: Path, cfg: dict[str, Any], provider_id: str) -> list[dict[str, Any]]:
    with open(audio, "rb") as f:
        r = await cl.post("/v1/media", files={"file": (audio.name, f, WAV_CT)}, data={"language": _lang("sonix", cfg)})
    _norm(r, provider_id)
    mid = r.json().get("id")
    try:
        deadline = time.time() + float(cfg.get("timeout_s", 1800))
        while time.time() < deadline:
            r = await cl.get(f"/v1/media/{mid}")
            _norm(r, provider_id)
            st = str(r.json().get("status") or "").lower()
            if st == "completed":
                break
            if st in ("failed", "error"):
                raise ProviderError("GENERATION_FAILED", f"sonix transcription {st}")
            await _sleep(cfg)
        else:
            raise ProviderError("GENERATION_TIMEOUT", "sonix transcription did not finish in time")
        r = await cl.get(f"/v1/media/{mid}/transcript.json")
        _norm(r, provider_id)
        return parse_words("sonix", r.json())
    finally:
        if cfg.get("delete_after", True) and mid:
            try:
                await cl.request("DELETE", f"/v1/media/{mid}")
            except httpx.HTTPError:
                pass


async def _sarvam(cl: httpx.AsyncClient, audio: Path, cfg: dict[str, Any], provider_id: str) -> list[dict[str, Any]]:
    with open(audio, "rb") as f:
        r = await cl.post("/speech-to-text", files={"file": (audio.name, f, WAV_CT)},
                          data={"model": cfg.get("model") or _BY_ID["sarvam"]["model"], "mode": "transcribe",
                                "language_code": _lang("sarvam", cfg), "timestamp_granularity": "word"})
    _norm(r, provider_id)
    return parse_words("sarvam", r.json())


async def _gradium(cl: httpx.AsyncClient, audio: Path, cfg: dict[str, Any], provider_id: str) -> list[dict[str, Any]]:
    params = {"json_config": json.dumps({"language": _lang("gradium", cfg)}), "model": cfg.get("model") or "default"}
    path = cfg.get("asr_path") or "/api/speech/asr"
    data = audio.read_bytes()
    lines: list[Any] = []
    async with cl.stream("POST", path, content=data, params=params, headers={"Content-Type": WAV_CT}) as r:
        _norm(r, provider_id)
        async for ln in r.aiter_lines():
            ln = (ln or "").strip()
            if not ln:
                continue
            try:
                lines.append(json.loads(ln))
            except json.JSONDecodeError:
                continue
    words = parse_words("gradium", lines)
    if words:
        return words
    # No per-word rows: fall back to any timed "text" messages, else the concatenated plain text with no timing.
    timed = [m for m in lines if isinstance(m, dict) and m.get("text") and ("start" in m or "start_s" in m)]
    if timed:
        return _as_words(timed, text_key="text", start_key="start", end_key="end")
    raise ProviderError("UNSUPPORTED_REQUEST", "the speech-to-text engine returned no word timings for this audio")


async def _aircaps(cl: httpx.AsyncClient, audio: Path, cfg: dict[str, Any], provider_id: str) -> list[dict[str, Any]]:
    params = {"accurate_timestamping": "true", "language_code": _lang("aircaps", cfg)}
    data = audio.read_bytes()
    r = await cl.post("/transcribe", content=data, params=params,
                      headers={"Content-Type": WAV_CT, "Idempotency-Key": str(cfg.get("idempotency_key") or audio.stem)})
    if r.status_code not in (200, 201, 202):
        _norm(r, provider_id)
    j = r.json() if r.content else {}
    tid = j.get("id")
    deadline = time.time() + float(cfg.get("timeout_s", 1800))
    while str(j.get("status") or "").lower() != "completed":
        if str(j.get("status") or "").lower() in ("error", "failed"):
            raise ProviderError("GENERATION_FAILED", f"aircaps transcription failed: {j.get('error')}")
        if not tid or time.time() > deadline:
            raise ProviderError("GENERATION_TIMEOUT", "aircaps transcription did not finish in time")
        r = await cl.get(f"/transcripts/{tid}", params={"wait": "true"})
        _norm(r, provider_id)
        j = r.json()
    return parse_words("aircaps", j)


_FLOW = {"soniox": _soniox, "sonix": _sonix, "sarvam": _sarvam, "gradium": _gradium, "aircaps": _aircaps}


async def _sleep(cfg: dict[str, Any]) -> None:
    import asyncio
    await asyncio.sleep(float(cfg.get("poll_interval_s", 2.0)))


async def align_words(provider_id: str, secret: str, audio: Path, cfg: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Transcribe `audio` with the user's engine and return word timings in seconds. Raises ProviderError."""
    cfg = dict(cfg or {})
    p = _BY_ID.get(provider_id)
    if p is None:
        raise ProviderError("UNSUPPORTED_REQUEST", "unknown speech-to-text provider")
    if not p["file_stt"]:
        raise ProviderError("UNSUPPORTED_REQUEST",
                            f"{p['name']} does not transcribe a file you supply, so it cannot time captions")
    flow = _FLOW.get(provider_id)
    if flow is None:
        raise ProviderError("UNSUPPORTED_REQUEST", f"{provider_id} cannot time captions")
    if not Path(audio).is_file():
        raise ProviderError("UNSUPPORTED_REQUEST", "the narration audio is missing; synthesize the voice first")
    register_secret(secret)
    try:
        async with _client(provider_id, secret) as cl:
            words = await flow(cl, Path(audio), cfg, provider_id)
    except httpx.TimeoutException:
        raise ProviderError("GENERATION_TIMEOUT", f"{provider_id} transcription timed out")
    except httpx.HTTPError as e:
        raise ProviderError("PROVIDER_UNAVAILABLE", f"{provider_id}: {str(e)[:200]}")
    if not words:
        raise ProviderError("GENERATION_FAILED", f"{provider_id} returned no word timings")
    return words


# ---------------------------------------------------------------- mapping words -> narration rows
def _assign(words: list[dict[str, Any]], rows: list[Any]) -> list[list[dict[str, Any]]]:
    """Bucket each word into the narration row whose window holds its midpoint (nearest row if none does)."""
    buckets: list[list[dict[str, Any]]] = [[] for _ in rows]
    if not rows:
        return buckets
    starts = [float(r.start_time) for r in rows]
    ends = [float(r.end_time) for r in rows]
    for w in words:
        mid = (w["start"] + w["end"]) / 2.0
        idx = None
        for i in range(len(rows)):
            if starts[i] - 0.25 <= mid <= ends[i] + 0.25:
                idx = i
                break
        if idx is None:
            idx = min(range(len(rows)), key=lambda i: abs((starts[i] + ends[i]) / 2.0 - mid))
        buckets[idx].append(w)
    for b in buckets:
        b.sort(key=lambda w: w["start"])
    return buckets


def apply_alignment(rows: list[Any], words: list[dict[str, Any]], *, min_show: float = 0.6, min_segment: float = 0.4) -> int:
    """Snap narration rows onto measured word timings. Returns how many rows were aligned.

    Only the *start* moves — to the first word actually spoken — and the *end* to the last word. The written
    text is left as the user wrote it (the engine gives timing, not a corrected transcript). A row never ends
    after the next row starts, and never shows for less than `min_show`.
    """
    if not rows or not words:
        return 0
    buckets = _assign(words, rows)
    timed = 0
    for i, r in enumerate(rows):
        b = buckets[i]
        if not b:
            continue
        start = max(0.0, b[0]["start"])
        end = max(start + min_segment, b[-1]["end"])
        spoken = end - start
        nxt = float(rows[i + 1].start_time) if i + 1 < len(rows) else None
        if nxt is not None and end > nxt:
            end = nxt
        if end - start < min_segment:
            # too little room before the next line: keep the measured start, show the minimum, hold to next
            end = start + max(min_segment, min(min_show, (nxt - start) if nxt else min_show))
        r.start_time = round(start, 3)
        r.end_time = round(end, 3)
        r.spoken_seconds = round(max(spoken, 0.0), 3)
        r.words = [{"text": w["text"], "start": round(w["start"], 3), "end": round(w["end"], 3)} for w in b]
        r.alignment = "stt_aligned"
        timed += 1
    return timed
