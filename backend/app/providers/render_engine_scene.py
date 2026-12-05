"""Builds a render-engine page (index.html) for one harness scene.

The harness plans a scene as text + characters + a style; the chosen style picks a *program* (the drawing
grammar: flat, brush, chalk, swiss, pixel, papercut, neon, blueprint, halftone) plus a palette, texture and
type treatment. This module turns that into a self-contained page the render engine drives: it injects the
scene's config into the drawing routine in `assets/scene.js`, which exposes window.DUR, window.render(t) and
window.READY exactly as render-engine expects.

It is a plain, deterministic drawing function (no AI): the same scene always renders the same frames, so a
scene can be re-rendered after a retry. The result is real rendered video, not a simulation.
"""
from __future__ import annotations

from typing import Any

_ASSET = __import__("pathlib").Path(__file__).with_name("assets") / "scene.js"

# The page is one self-contained file: no network, no external fonts. The drawing routine comes from
# assets/scene.js (kept as a real .js file so it stays readable and lintable); we only inject the config.
_PAGE = """<!doctype html>
<html><head><meta charset="utf-8">
<style>html,body{margin:0;padding:0;background:#000;overflow:hidden}canvas{display:block}</style>
</head><body>
<canvas id="c" width="__W__" height="__H__"></canvas>
<script>
__ENGINE__
</script>
</body></html>
"""


def _color(value: Any, default: str) -> str:
    if isinstance(value, str) and value.startswith("#") and len(value) in (4, 7):
        return value
    return default


def normalize(data: dict[str, Any]) -> dict[str, Any]:
    pal = data.get("palette") or {}
    chars = []
    for c in (data.get("characters") or [])[:3]:
        cp = c.get("palette") or {}
        chars.append({"name": str(c.get("name") or "")[:40],
                      "body": _color(cp.get("body") or c.get("body"), "#4F46E5"),
                      "skin": _color(cp.get("skin") or c.get("skin"), "#F2C9A0"),
                      "hair": _color(cp.get("hair") or c.get("hair"), "#3B2A20"),
                      "scale": float(c.get("scale") or 1.0)})
    return {
        "scene_index": int(data.get("scene_index") or 0),
        "duration": max(0.5, float(data.get("duration") or 4.0)),
        "fps": int(data.get("fps") or 24),
        "seed": int(data.get("seed") or 1),
        "name": str(data.get("name") or "")[:40],
        "title": str(data.get("title") or "")[:120],
        "style": str(data.get("style") or "")[:200],
        "mood": str(data.get("mood") or "")[:80],
        "motion": str(data.get("motion") or "")[:120],
        "program": str(data.get("program") or "flat")[:24],
        "texture": str(data.get("texture") or "grain")[:16],
        "upper": bool(data.get("upper")),
        "palette": {"sky": _color(pal.get("sky"), "#BFE3FF"), "ground": _color(pal.get("ground"), "#8ED081"),
                    "accent": _color(pal.get("accent"), "#FFB703"), "ink": _color(pal.get("ink"), "#20303A"),
                    "paper": _color(pal.get("paper"), "#FFFFFF")},
        "characters": chars,
    }


def build_page(data: dict[str, Any], width: int, height: int) -> str:
    cfg = normalize(data)
    engine = _ASSET.read_text(encoding="utf-8").replace("/*__CFG__*/null", __import__("json").dumps(cfg, ensure_ascii=False))
    return _PAGE.replace("__W__", str(int(width))).replace("__H__", str(int(height))).replace("__ENGINE__", engine)
