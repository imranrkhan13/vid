"""The harness style catalog.

A *style* is the visual grammar a film is drawn in: a palette, a mood, a motion and camera idiom, and a
**program** — the drawing routine the render engine runs to make the background and shots. Picking a style
therefore changes what the render_engine provider actually draws, not just a label.

This is our own catalog. The style *idea* (a library of code-rendered looks, picked per film) follows the
approach described by the Lemo-Opuscar project (MIT), whose toolchain we vendor as render-engine/; the
names, palettes, descriptions and the program implementations here are ours and are deliberately generic
(art-technique names are not owned by anyone). Anything style-specific is data in this file, so a new style
is a new dict, no code change.

`palette` always carries sky/ground/accent because the quality gate (app/quality/qa.py) reads those; the
other keys (ink/paper) are used by the programs.
"""
from __future__ import annotations

from typing import Any

PROGRAMS = ("flat", "brush", "chalk", "swiss", "pixel", "papercut", "neon", "blueprint", "halftone")


def _s(slug: str, en: str, cn: str, category: str, program: str, palette: dict[str, str], *,
       mood: str = "", motion: str = "", texture: str = "grain", upper: bool = False) -> dict[str, Any]:
    return {"slug": slug, "en": en, "cn": cn, "category": category, "program": program, "palette": palette,
            "mood": mood, "motion": motion, "texture": texture, "upper": upper}


# The default when nothing is chosen: the friendly flat explainer the engine shipped with.
DEFAULT = _s("flat-explainer", "Flat Explainer", "扁平讲解", "Graphic & Type", "flat",
             {"sky": "#BFE3FF", "ground": "#8ED081", "accent": "#FFB703", "ink": "#20303A", "paper": "#FFFFFF"},
             mood="bright", motion="slow push in", texture="grain")

CATALOG: list[dict[str, Any]] = [
    # --- Graphic & Type ---------------------------------------------------------------------------
    _s("swiss-motion", "Swiss Motion", "瑞士动态排版", "Graphic & Type", "swiss",
       {"sky": "#F4F4F2", "ground": "#111111", "accent": "#E10600", "ink": "#111111", "paper": "#F4F4F2"},
       mood="clean", motion="hard on-grid cut", upper=True),
    _s("flat-explainer", "Flat Explainer", "扁平讲解", "Graphic & Type", "flat",
       {"sky": "#BFE3FF", "ground": "#8ED081", "accent": "#FFB703", "ink": "#20303A", "paper": "#FFFFFF"},
       mood="bright", motion="slow push in"),
    _s("art-deco", "Art Deco", "装饰艺术", "Graphic & Type", "swiss",
       {"sky": "#0E1E2A", "ground": "#C9A227", "accent": "#E8C86A", "ink": "#0E1E2A", "paper": "#F3E9D2"},
       mood="elegant", motion="symmetry reveal", texture="grain"),
    _s("bauhaus", "Bauhaus", "包豪斯几何", "Graphic & Type", "swiss",
       {"sky": "#F2E8D5", "ground": "#1B1B1B", "accent": "#D62828", "ink": "#1B1B1B", "paper": "#F2E8D5"},
       mood="bold", motion="geometric wipe", upper=True),
    # --- Painting & Illustration ------------------------------------------------------------------
    _s("watercolor", "Watercolor Brush", "水彩笔刷", "Painting & Illustration", "brush",
       {"sky": "#DCEBF5", "ground": "#7FB3A6", "accent": "#E2725B", "ink": "#2A3B45", "paper": "#FBF7EF"},
       mood="soft", motion="gentle drift", texture="paper"),
    _s("oil-paint", "Impasto Oil", "油画厚涂", "Painting & Illustration", "brush",
       {"sky": "#6E8FA8", "ground": "#6B7A3A", "accent": "#C4502E", "ink": "#20211C", "paper": "#2E2A24"},
       mood="rich", motion="slow camera pan", texture="grain"),
    _s("ink-wash", "Ink Wash", "水墨", "Painting & Illustration", "brush",
       {"sky": "#EDE9DF", "ground": "#3A3A38", "accent": "#8C1C13", "ink": "#1A1A18", "paper": "#EDE9DF"},
       mood="calm", motion="ink bloom reveal", texture="paper"),
    _s("colored-pencil", "Colored Pencil", "彩铅插画", "Painting & Illustration", "chalk",
       {"sky": "#EFF3F6", "ground": "#8FB98B", "accent": "#E4A11B", "ink": "#3A3A38", "paper": "#FAF8F2"},
       mood="warm", motion="hand-drawn wobble", texture="paper"),
    _s("crayon-cartoon", "Crayon Cartoon", "蜡笔卡通", "Painting & Illustration", "chalk",
       {"sky": "#FFF3C4", "ground": "#7FC97F", "accent": "#F45B69", "ink": "#4A3B2A", "paper": "#FFFDF5"},
       mood="playful", motion="bouncy steps", texture="paper"),
    # --- Sketch & Board ---------------------------------------------------------------------------
    _s("whiteboard", "Whiteboard Explainer", "白板讲解", "Sketch & Board", "chalk",
       {"sky": "#FFFFFF", "ground": "#D9DDE1", "accent": "#2563EB", "ink": "#2B2B2B", "paper": "#FFFFFF"},
       mood="clear", motion="draw-on reveal", texture="paper"),
    _s("chalkboard", "Chalkboard", "黑板粉笔", "Sketch & Board", "chalk",
       {"sky": "#22312C", "ground": "#1B2722", "accent": "#F4EFE0", "ink": "#F4EFE0", "paper": "#22312C"},
       mood="studious", motion="chalk draw-on", texture="grain"),
    _s("sketchnote", "Sketchnote", "视觉笔记", "Sketch & Board", "chalk",
       {"sky": "#FBF6E9", "ground": "#E4D9BE", "accent": "#E08A2E", "ink": "#3A3630", "paper": "#FBF6E9"},
       mood="friendly", motion="note pop-in", texture="paper"),
    _s("stick-explainer", "Stick-figure Explainer", "火柴人讲解", "Sketch & Board", "flat",
       {"sky": "#F7F7F5", "ground": "#EDEDEA", "accent": "#111111", "ink": "#111111", "paper": "#F7F7F5"},
       mood="simple", motion="line-by-line"),
    # --- Traditional Crafts -----------------------------------------------------------------------
    _s("ukiyoe", "Ukiyo-e", "浮世绘", "Traditional Crafts", "flat",
       {"sky": "#E7DCC2", "ground": "#1F3B57", "accent": "#B5432F", "ink": "#1A1A1A", "paper": "#E7DCC2"},
       mood="dramatic", motion="wave-line reveal", texture="paper", upper=True),
    _s("papercut", "Paper-cut", "剪纸", "Traditional Crafts", "papercut",
       {"sky": "#B5121B", "ground": "#7A0C12", "accent": "#F2E4C8", "ink": "#3A0808", "paper": "#F2E4C8"},
       mood="festive", motion="layered slide", texture="paper"),
    _s("stained-glass", "Stained Glass", "彩色玻璃", "Traditional Crafts", "flat",
       {"sky": "#2B1A4A", "ground": "#123A2E", "accent": "#E0A82E", "ink": "#100C1A", "paper": "#EAD9A6"},
       mood="luminous", motion="light sweep", texture="grain"),
    _s("gilded", "Gilded Illumination", "金箔彩绘", "Traditional Crafts", "brush",
       {"sky": "#2E2440", "ground": "#1C1630", "accent": "#D4AF37", "ink": "#EDE3C8", "paper": "#2E2440"},
       mood="ornate", motion="gold shimmer", texture="grain"),
    # --- Print & Printmaking ----------------------------------------------------------------------
    _s("riso", "Risograph Print", "孔版印刷", "Print & Printmaking", "halftone",
       {"sky": "#F5EFE6", "ground": "#2A4B8D", "accent": "#FF4F58", "ink": "#23252B", "paper": "#F5EFE6"},
       mood="punky", motion="offset layer", texture="halftone"),
    _s("halftone-dossier", "Halftone Dossier", "网点档案", "Print & Printmaking", "halftone",
       {"sky": "#F2F2F0", "ground": "#1A1A1A", "accent": "#1A1A1A", "ink": "#1A1A1A", "paper": "#F2F2F0"},
       mood="serious", motion="stamp cut"),
    _s("woodcut", "Woodcut Print", "木刻版画", "Print & Printmaking", "flat",
       {"sky": "#E8DFC8", "ground": "#20180F", "accent": "#8C3B1E", "ink": "#20180F", "paper": "#E8DFC8"},
       mood="earthy", motion="carved line grow", texture="paper", upper=True),
    _s("silkscreen", "Silkscreen Poster", "丝印海报", "Print & Printmaking", "halftone",
       {"sky": "#F0E6D2", "ground": "#0E6E5C", "accent": "#F4A300", "ink": "#22262B", "paper": "#F0E6D2"},
       mood="graphic", motion="poster wipe"),
    # --- Diagrams ---------------------------------------------------------------------------------
    _s("blueprint", "Blueprint", "工程蓝图", "Diagrams", "blueprint",
       {"sky": "#0B3D91", "ground": "#0A3276", "accent": "#CFE0FF", "ink": "#EAF1FF", "paper": "#0B3D91"},
       mood="technical", motion="dimension draw", texture="grid", upper=True),
    _s("isometric", "Isometric Infographic", "等距信息图", "Diagrams", "flat",
       {"sky": "#EEF3F7", "ground": "#C9D6E2", "accent": "#2F80ED", "ink": "#2B3A4A", "paper": "#FFFFFF"},
       mood="orderly", motion="isometric slide"),
    _s("exploded-teardown", "Exploded Teardown", "产品拆解", "Diagrams", "blueprint",
       {"sky": "#F4F1EA", "ground": "#2B2B2B", "accent": "#E2603B", "ink": "#2B2B2B", "paper": "#F4F1EA"},
       mood="precise", motion="parts separate"),
    # --- Cartoons ---------------------------------------------------------------------------------
    _s("cel-anime", "Cel Anime", "赛璐璐动画", "Cartoons", "flat",
       {"sky": "#9FD3F0", "ground": "#3E7A57", "accent": "#E85D75", "ink": "#1B2430", "paper": "#FFFFFF"},
       mood="bright", motion="cel snap"),
    _s("rubber-hose", "Rubber-hose Cartoon", "橡皮管卡通", "Cartoons", "flat",
       {"sky": "#FFF6E0", "ground": "#E9E2CE", "accent": "#1A1A1A", "ink": "#1A1A1A", "paper": "#FFF6E0"},
       mood="bouncy", motion="squash and stretch", upper=True),
    _s("midcentury", "Mid-century Cartoon", "扁平卡通", "Cartoons", "flat",
       {"sky": "#F2E3C3", "ground": "#4E7C6A", "accent": "#D9552B", "ink": "#2A2A28", "paper": "#F2E3C3"},
       mood="retro", motion="flat slide"),
    # --- Games ------------------------------------------------------------------------------------
    _s("pixel-rpg", "16-bit Pixel", "像素 RPG", "Games", "pixel",
       {"sky": "#2E2A5A", "ground": "#3E8E5A", "accent": "#F0C420", "ink": "#101020", "paper": "#20204A"},
       mood="adventurous", motion="tile scroll", texture="none"),
    _s("pixel-25d", "2.5D Pixel", "2.5D 像素", "Games", "pixel",
       {"sky": "#16324F", "ground": "#2E7D6B", "accent": "#FF7A59", "ink": "#0A1420", "paper": "#102A3F"},
       mood="moody", motion="parallax tiles", texture="none"),
    # --- Film & Tape ------------------------------------------------------------------------------
    _s("ascii-crt", "CRT Terminal", "CRT 字符终端", "Film & Tape", "halftone",
       {"sky": "#050A05", "ground": "#041004", "accent": "#33FF66", "ink": "#33FF66", "paper": "#050A05"},
       mood="retro-tech", motion="scan drift", texture="scanlines", upper=True),
    _s("silent-film", "Silent Film", "默片", "Film & Tape", "halftone",
       {"sky": "#E9E4D8", "ground": "#1C1C1C", "accent": "#1C1C1C", "ink": "#1C1C1C", "paper": "#E9E4D8"},
       mood="nostalgic", motion="iris", texture="grain", upper=True),
    _s("found-footage", "Found Footage", "录像带", "Film & Tape", "halftone",
       {"sky": "#2A2622", "ground": "#141210", "accent": "#D8C9A8", "ink": "#D8C9A8", "paper": "#2A2622"},
       mood="eerie", motion="handheld", texture="scanlines"),
    # --- Screens & Interfaces ---------------------------------------------------------------------
    _s("dark-keynote", "Dark Tech Keynote", "暗色科技发布", "Screens & Interfaces", "neon",
       {"sky": "#0B1220", "ground": "#0F1A2E", "accent": "#38BDF8", "ink": "#E5EDF7", "paper": "#0B1220"},
       mood="premium", motion="glide", texture="grid", upper=True),
    _s("hologram-hud", "Sci-fi HUD", "科幻全息界面", "Screens & Interfaces", "neon",
       {"sky": "#04121A", "ground": "#062430", "accent": "#35E0D8", "ink": "#CFF7F4", "paper": "#04121A"},
       mood="futuristic", motion="HUD sweep", texture="scanlines", upper=True),
    _s("spreadsheet", "Spreadsheet Film", "表格动画", "Screens & Interfaces", "flat",
       {"sky": "#FFFFFF", "ground": "#E8EAED", "accent": "#1A73E8", "ink": "#3C4043", "paper": "#FFFFFF"},
       mood="plain", motion="cell fill"),
    _s("dither", "1-bit Dither", "1-bit 点阵", "Screens & Interfaces", "pixel",
       {"sky": "#E8E8E8", "ground": "#111111", "accent": "#111111", "ink": "#111111", "paper": "#E8E8E8"},
       mood="stark", motion="dither burn", texture="none", upper=True),
    # --- Light & Lines ----------------------------------------------------------------------------
    _s("neon-tubes", "Neon Tubes", "霓虹灯管", "Light & Lines", "neon",
       {"sky": "#0A0614", "ground": "#120A22", "accent": "#FF3DAE", "ink": "#F3E9FF", "paper": "#0A0614"},
       mood="nightlife", motion="glow pulse", texture="scanlines"),
    _s("circuit-board", "Circuit Board", "电路板", "Light & Lines", "neon",
       {"sky": "#06231A", "ground": "#083A2A", "accent": "#3DFFA0", "ink": "#CFFAE8", "paper": "#06231A"},
       mood="tech", motion="trace pulse", texture="grid", upper=True),
    _s("flow-field", "Flow-field Lines", "流场风线", "Light & Lines", "neon",
       {"sky": "#0C1024", "ground": "#141A34", "accent": "#7CC4FF", "ink": "#E3ECFF", "paper": "#0C1024"},
       mood="dreamy", motion="field flow", texture="grain"),
    # --- 3D & Miniature ---------------------------------------------------------------------------
    _s("lowpoly-island", "Low-poly Island", "低多边形", "3D & Miniature", "flat",
       {"sky": "#BEE3F0", "ground": "#5FA86B", "accent": "#F2A65A", "ink": "#2B3A45", "paper": "#FFFFFF"},
       mood="calm", motion="orbit drift"),
    _s("tilt-shift", "Tilt-Shift Miniature", "移轴微缩", "3D & Miniature", "papercut",
       {"sky": "#CDE6F2", "ground": "#7BAE7F", "accent": "#E06B5A", "ink": "#3A4450", "paper": "#EDF3F5"},
       mood="toylike", motion="shallow focus slide"),
    # --- Instruments & Evidence -------------------------------------------------------------------
    _s("satellite", "Satellite Briefing", "卫星简报", "Instruments & Evidence", "blueprint",
       {"sky": "#0A1420", "ground": "#0E2030", "accent": "#66D9C0", "ink": "#DCEBF2", "paper": "#0A1420"},
       mood="analytical", motion="sweep", texture="grid", upper=True),
    _s("xray", "Security X-ray", "安检 X 光", "Instruments & Evidence", "blueprint",
       {"sky": "#020A12", "ground": "#04121E", "accent": "#57C8FF", "ink": "#BEE9FF", "paper": "#020A12"},
       mood="clinical", motion="scan line", texture="scanlines", upper=True),
    _s("thermal", "Thermal Camera", "热成像", "Instruments & Evidence", "neon",
       {"sky": "#160A2A", "ground": "#2A0A2A", "accent": "#FFB000", "ink": "#FFE9B0", "paper": "#160A2A"},
       mood="urgent", motion="heat sweep", texture="grain"),
    # --- Data & Maps ------------------------------------------------------------------------------
    _s("dataviz", "Data Storytelling", "数据叙事", "Data & Maps", "flat",
       {"sky": "#F7F9FC", "ground": "#DDE5EE", "accent": "#4361EE", "ink": "#243447", "paper": "#FFFFFF"},
       mood="clear", motion="chart grow"),
    _s("transit-map", "Transit Map", "地铁线路图", "Data & Maps", "blueprint",
       {"sky": "#FBFBF8", "ground": "#D8D8D2", "accent": "#E63946", "ink": "#333333", "paper": "#FBFBF8"},
       mood="orderly", motion="line extend"),
    _s("map-explainer", "Map Explainer", "立体地图解说", "Data & Maps", "blueprint",
       {"sky": "#DCE9F2", "ground": "#9DB9C9", "accent": "#D7263D", "ink": "#2B3A45", "paper": "#DCE9F2"},
       mood="geographic", motion="zoom to region"),
]

_BY_KEY: dict[str, dict[str, Any]] = {}
for _st in CATALOG:
    for _k in (_st["slug"].lower(), _st["en"].lower(), _st["cn"].lower()):
        _BY_KEY.setdefault(_k, _st)


def list_styles() -> list[dict[str, Any]]:
    return [{"slug": s["slug"], "en": s["en"], "cn": s["cn"], "category": s["category"], "mood": s["mood"]} for s in CATALOG]


def resolve(name_or_slug: str | None) -> dict[str, Any]:
    """Match by slug, English name, Chinese name, or a substring of any of them; else the default."""
    if not name_or_slug:
        return DEFAULT
    key = str(name_or_slug).strip().lower()
    if key in _BY_KEY:
        return _BY_KEY[key]
    for s in CATALOG:                       # loose match: "watercolour", "swiss", "pixel"
        for cand in (s["slug"], s["en"].lower(), s["cn"]):
            if cand and (cand in key or key in cand):
                return s
    return DEFAULT


def default_style() -> dict[str, Any]:
    return DEFAULT
