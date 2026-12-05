"""Styled captions (burn-time subtitles).

The export writes two subtitle files from the same timed segments: a portable `.srt` for players, and a
styled `.ass` that ffmpeg's libass renders onto the picture when the user asks to burn captions in.
The `.ass` look is picked from the film's *style* (program/palette), so captions match the film instead of
the one default look — Swiss stays clean Helvetica, Chalkboard is handwritten, Pixel is blocky mono, and the
outline/text colours follow the style's ink and paper.

Timing comes from the narration segments; when the offline neural voice measured each line, the segment
carries that real spoken length and the caption lands on the voice (see `kokoro.synthesize` -> `dur.json`).

Only text placement is ours; libass and the fonts are the host's.
"""
from __future__ import annotations

from typing import Any

from app.media.ffmpeg import fmt_srt_time


def buf_time(seconds: float) -> str:
    """ASS timestamp H:MM:SS.cc (centiseconds)."""
    s = max(0.0, float(seconds))
    h = int(s // 3600)
    m = int((s % 3600) // 60)
    sec = s % 60
    return f"{h:d}:{m:02d}:{sec:05.2f}"


def ass_color(hex_rgb: str) -> str:
    """#RRGGBB -> ASS &HAABBGGRR (opaque)."""
    h = (hex_rgb or "#FFFFFF").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    if len(h) != 6:
        h = "FFFFFF"
    r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    return f"&H00{b:02X}{g:02X}{r:02X}"


def _luma(hex_rgb: str) -> float:
    h = (hex_rgb or "#000000").lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    try:
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        return 0.0
    return (0.299 * r + 0.587 * g + 0.114 * b) / 255.0


# Font families resolve through the host's fontconfig (DejaVu, Liberation, WenQuanYi are common); the
# name is only a hint, so a missing family falls back rather than failing the export.
_FONT_BY_PROGRAM = {
    "brush": "Georgia",
    "chalk": "Comic Sans MS",
    "swiss": "Helvetica",
    "pixel": "Liberation Mono",
    "papercut": "DejaVu Sans",
    "neon": "DejaVu Sans",
    "blueprint": "Liberation Mono",
    "halftone": "DejaVu Sans",
    "flat": "DejaVu Sans",
}


def style_spec(program: str, palette: dict[str, Any] | None, width: int, *, uppercase: bool = False) -> dict[str, Any]:
    """Caption look for a drawing program + palette, sized for the frame."""
    pal = palette or {}
    ink = pal.get("ink") or "#FFFFFF"
    paper = pal.get("paper") or "#000000"
    accent = pal.get("accent") or "#FFD166"
    dark_bg = _luma(paper) < 0.5 or _luma(pal.get("sky") or "#FFFFFF") < 0.45
    text = ink if dark_bg else "#FFFFFF"
    outline = "#000000" if _luma(text) > 0.5 else "#FFFFFF"
    border = max(2, round(width / 480))
    style = {
        "font": _FONT_BY_PROGRAM.get(program, "DejaVu Sans"),
        "size": max(18, round(width * 0.043)),
        "primary": ass_color(text),
        "outline_color": ass_color(outline),
        "back_color": "&H64000000" if not dark_bg else "&H50000000",
        "outline": border,
        "shadow": 0,
        "bold": -1 if program in ("swiss", "halftone", "neon", "pixel") else 0,
        "borderstyle": 1,          # outline + shadow (no full box) -> readable on any footage
        "align": 2,                # bottom-centre
        "margin_v": max(28, round(width * 0.055)),
        "margin_lr": max(24, round(width * 0.06)),
        "uppercase": uppercase,
        "highlight": ass_color(accent),
    }
    return style


def _ass_escape(text: str) -> str:
    return (text or "").replace("\\", "\\\\").replace("{", "(").replace("}", ")").replace("\n", "\\N").strip()


def _karaoke(text: str, spoken: float, dur: float, highlight: str, primary: str) -> str:
    """Two-tone line for a fully-spoken segment: the spoken words in the accent colour."""
    if spoken <= 0 or dur <= 0 or spoken >= dur:      # only when the voice does not fill the whole caption
        return _ass_escape(text)
    k = max(1, int(round(spoken * 100)))
    return f"{{\\c{highlight}}}{_ass_escape(text)}{{\\kf{k}\\c{primary}}}"


def _karaoke_words(words: list[Any]) -> str:
    """Per-word karaoke from speech-to-text timings: libass sweeps the highlight across each word as it is
    spoken (the Style's SecondaryColour is the highlight). Each word carries the gap to the next word so the
    sweep keeps pace with speech instead of pausing on the spaces."""
    cleaned = []
    for w in words:
        if not isinstance(w, dict):
            continue
        t = str(w.get("text") or "").strip()
        try:
            s, e = float(w.get("start")), float(w.get("end"))
        except (TypeError, ValueError):
            continue
        if t:
            cleaned.append((t, s, e))
    if not cleaned:
        return ""
    parts = []
    for i, (t, s, e) in enumerate(cleaned):
        dur = max(e - s, 0.01)
        if i + 1 < len(cleaned):
            dur = max(dur, cleaned[i + 1][1] - s)     # fold the pause before the next word into this one's sweep
        parts.append(f"{{\\kf{max(1, int(round(dur * 100)))}}}{_ass_escape(t)}")
    return " ".join(parts)


def build_ass(segments: list[Any], *, width: int, height: int, style: dict[str, Any], title: str = "",
              karaoke: bool = False) -> str:
    """Render timed segments to an ASS subtitle file in the given caption style."""
    def get(seg, k, default=None):
        return (seg.get(k) if isinstance(seg, dict) else getattr(seg, k, default))

    s = style
    header = [
        "[Script Info]",
        f"ScriptType: v4.00+",
        f"PlayResX: {int(width)}",
        f"PlayResY: {int(height)}",
        "WrapStyle: 0",
        "ScaledBorderAndShadow: yes",
        f"Title: {_ass_escape(title) or 'VGOH captions'}",
        "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, "
        "Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, "
        "Alignment, MarginL, MarginR, MarginV, Encoding",
        f"Style: VGOH,{s['font']},{s['size']},{s['primary']},{s['highlight']},{s['outline_color']},{s['back_color']},"
        f"{s['bold']},0,0,0,100,100,0,0,{s['borderstyle']},{s['outline']},{s['shadow']},{s['align']},"
        f"{s['margin_lr']},{s['margin_lr']},{s['margin_v']},1",
        "",
        "[Events]",
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    events = []
    for seg in segments:
        text = (get(seg, "text") or "").strip()
        if not text:
            continue
        start = float(get(seg, "start_time") or 0.0)
        end = float(get(seg, "end_time") or 0.0)
        if end - start < 0.05:
            end = start + max(0.4, min(2.0, len(text) / 15.0))
        if s["uppercase"]:
            text = text.upper()
        spoken = float(get(seg, "spoken_seconds") or 0.0)
        words = get(seg, "words")
        word_body = _karaoke_words(words) if (karaoke and words) else ""
        if word_body:                                      # real per-word timings (speech-to-text aligned)
            body = word_body
        elif karaoke:
            body = _karaoke(text, spoken, end - start, s["highlight"], s["primary"])
        else:
            body = _ass_escape(text)
        events.append(f"Dialogue: 0,{buf_time(start)},{buf_time(end)},VGOH,,0,0,0,,{body}")
    return "\n".join(header + events) + "\n"
