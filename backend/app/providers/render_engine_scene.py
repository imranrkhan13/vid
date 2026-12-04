"""Builds a render-engine page (index.html) for one harness scene.

The harness plans a scene as text + characters + a style palette. The render-engine
(render-engine/: headless-Chrome frames -> ffmpeg, offline Kokoro voice) draws a film from a
page that exposes window.DUR (seconds) and window.render(t). This module turns the scene's
metadata into such a page: a designed, deterministic motion-graphic shot in the project's own
palette, with the storyboard title as an animated card and the cast as simple moving figures.

It is a plain drawing function (no AI): the same scene always renders the same frames. The
result is real rendered video, not a simulation, so the provider is NOT marked as a mock.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

# The page is one self-contained file: no network, no external fonts (system faces only, so
# render-engine never reports a missing @font-face), no imports. It only sets window.DUR,
# window.render(t) and window.READY, exactly as render-engine's still.mjs/video.mjs expect.
_PAGE = """<!doctype html>
<html><head><meta charset="utf-8">
<style>html,body{margin:0;padding:0;background:#000;overflow:hidden}canvas{display:block}</style>
</head><body>
<canvas id="c" width="__W__" height="__H__"></canvas>
<script>
const C = /*__CFG__*/null;
const cv = document.getElementById('c'), x = cv.getContext('2d');
const W = cv.width, H = cv.height;
window.DUR = C.duration;

// deterministic RNG so a re-render is identical (the engine may render a scene again after a retry)
function mulberry(a){ return function(){ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; }; }
const rnd = mulberry(C.seed);
const lerp=(a,b,t)=>a+(b-a)*t;
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const ease=t=>{t=clamp(t,0,1);return t*t*(3-2*t);};

// -- colour helpers (all scene colours come from the style palette) ----------
function hex(h){ h=(h||'#808080').replace('#',''); if(h.length===3)h=h[0]+h[0]+h[1]+h[1]+h[2]+h[2];
  return [parseInt(h.slice(0,2),16),parseInt(h.slice(2,4),16),parseInt(h.slice(4,6),16)]; }
function rgba(c,a){ return 'rgba('+c[0]+','+c[1]+','+c[2]+','+a+')'; }
function shade(c,f){ return [clamp(c[0]*f,0,255)|0, clamp(c[1]*f,0,255)|0, clamp(c[2]*f,0,255)|0]; }
function mixc(a,b,t){ return [lerp(a[0],b[0],t)|0, lerp(a[1],b[1],t)|0, lerp(a[2],b[2],t)|0]; }
const css=c=>'rgb('+c[0]+','+c[1]+','+c[2]+')';
const hexs=c=>'#'+c.map(v=>clamp(v|0,0,255).toString(16).padStart(2,'0')).join('');

const SKY = hex(C.palette.sky), GROUND = hex(C.palette.ground), ACCENT = hex(C.palette.accent);
const NIGHT = /night|dark|evening|dusk|space|myst/.test((C.mood+' '+C.style).toLowerCase());
const DARK = NIGHT ? 0.42 : 1.0;                    // night scenes are dimmed, never blacked out

// -- static layout, computed once from the seed ------------------------------
const horizon = H*0.60;
const hills = [0,1,2].map(i=>({ off: rnd()*10, amp: H*(0.03+0.02*i), base: horizon - H*0.02*(2-i),
  freq: 1.2+0.6*i, dark: (i===0?1.06:i===1?0.92:0.80) }));
const clouds = [0,1,2,3,4].map(()=>({ x: rnd()*W, y: H*(0.08+0.22*rnd()), s: 0.6+rnd()*0.9, v: 0.006+0.02*rnd() }));
const trees = [0,1,2,3,4,5].map(()=>({ x: W*(0.05+0.9*rnd()), s: 0.5+rnd()*0.7, phase: rnd()*6.28 }));
const stars = NIGHT ? [0,1,2,3,4,5,6,7,8,9,10,11].map(()=>({x:rnd()*W,y:rnd()*horizon,s:0.5+rnd()})) : [];

// cast: each figure is a simple, fully palette-coloured character so QA can find the colours
const cast = (C.characters||[]).slice(0,3).map((ch,i)=>({
  name: ch.name||('Character '+(i+1)), body: hex(ch.body||'#4F46E5'), skin: hex(ch.skin||'#F2C9A0'), hair: hex(ch.hair||'#3B2A20'),
  scale: clamp(ch.scale||1,0.6,1.6),
  x0: 0.16+0.26*i, dir: i%2===0?1:-1 }));
if (!cast.length) cast.push({name:'', body:ACCENT, skin:hex('#F2C9A0'), hair:hex('#3B2A20'), scale:1, x0:0.3, dir:1});
const walker = /walk|run|travel|move|journey|explor/.test((C.motion||'').toLowerCase());

function fig(cx, baseY, s, ch, t, u){
  const bob = (walker? Math.sin(t*8+cx)*0.03 : Math.sin(t*1.8)*0.012)*s;
  const y = baseY + bob;
  const ph = walker? Math.sin(t*8+cx) : 0;
  const bw = 0.30*s, bh = 0.52*s, hd = 0.24*s;
  // legs
  x.strokeStyle = css(shade(ch.body,0.55)); x.lineWidth = Math.max(2, 0.06*s); x.lineCap='round';
  for (const side of [-1,1]){
    x.beginPath(); x.moveTo(cx+side*0.07*s, y); x.lineTo(cx+side*0.07*s + side*ph*0.06*s, y+bh*0.62); x.stroke();
  }
  // body (exact palette colour: QA reads the character palette from pixels)
  x.fillStyle = css(ch.body);
  rrect(cx-bw/2, y-bh*0.62, bw, bh*0.62, bw*0.32); x.fill();
  // arms
  x.strokeStyle = css(shade(ch.body,0.85)); x.lineWidth = Math.max(2,0.055*s);
  for (const side of [-1,1]){
    x.beginPath(); x.moveTo(cx+side*bw*0.5, y-bh*0.42); x.lineTo(cx+side*(bw*0.5+0.06*s), y-bh*0.06 + side*ph*0.05*s); x.stroke();
  }
  // head
  x.fillStyle = css(ch.skin); x.beginPath(); x.arc(cx, y-bh*0.62-hd*0.55, hd*0.55, 0, 6.2832); x.fill();
  x.fillStyle = css(ch.hair); x.beginPath();
  x.arc(cx, y-bh*0.62-hd*0.72, hd*0.56, Math.PI*1.02, Math.PI*1.98); x.fill();
  // eyes
  x.fillStyle = 'rgba(30,30,30,0.9)';
  for (const side of [-1,1]){ x.beginPath(); x.arc(cx+side*hd*0.18, y-bh*0.62-hd*0.58, hd*0.07, 0, 6.2832); x.fill(); }
}
function rrect(px,py,w,h,r){ x.beginPath(); x.moveTo(px+r,py); x.arcTo(px+w,py,px+w,py+h,r);
  x.arcTo(px+w,py+h,px,py+h,r); x.arcTo(px,py+h,px,py,r); x.arcTo(px,py,px+w,py,r); x.closePath(); }

function wrap(text, maxw, font){
  x.font = font; const words = String(text||'').split(/\\s+/), lines=[]; let cur='';
  for (const w of words){ const t=(cur?cur+' ':'')+w; if (x.measureText(t).width>maxw && cur){ lines.push(cur); cur=w; } else cur=t; }
  if (cur) lines.push(cur); return lines;
}

window.render = function(t){
  const u = clamp(t/C.duration, 0, 1);
  // sky
  const g = x.createLinearGradient(0,0,0,horizon);
  g.addColorStop(0, css(shade(mixc(SKY, hex('#ffffff'), 0.18), DARK)));
  g.addColorStop(1, css(shade(mixc(SKY, hex('#ffffff'), 0.42), DARK)));
  x.fillStyle = g; x.fillRect(0,0,W,horizon+2);
  // stars (night only)
  if (NIGHT){ x.fillStyle='rgba(255,255,255,0.9)';
    for (const s of stars){ const tw=0.5+0.5*Math.sin(t*2+s.x); x.globalAlpha=0.3+0.6*tw; x.beginPath(); x.arc(s.x,s.y,s.s*1.4,0,6.2832); x.fill(); } x.globalAlpha=1; }
  // sun / moon: slow arc in the accent colour
  const sx = W*(0.18+0.64*u), sy = horizon - H*(0.34+0.06*Math.sin(Math.PI*u));
  x.save();
  const halo = x.createRadialGradient(sx,sy,H*0.02,sx,sy,H*0.16);
  halo.addColorStop(0, rgba(ACCENT,0.55*DARK)); halo.addColorStop(1, rgba(ACCENT,0));
  x.fillStyle=halo; x.beginPath(); x.arc(sx,sy,H*0.16,0,6.2832); x.fill();
  x.fillStyle = css(shade(mixc(ACCENT, hex('#ffffff'),0.25), DARK));
  x.beginPath(); x.arc(sx,sy,H*0.055,0,6.2832); x.fill();
  x.restore();
  // clouds
  for (const cl of clouds){ cl.x += cl.v; if (cl.x > W+cl.s*W*0.12) cl.x = -cl.s*W*0.12;
    const cxp=cl.x, cyp=cl.y, r=H*0.05*cl.s;
    x.fillStyle = rgba(mixc(hex('#ffffff'), SKY, 0.35), 0.75*DARK+0.2);
    x.beginPath(); x.arc(cxp,cyp,r,0,6.2832); x.arc(cxp+r*1.1,cyp+r*0.2,r*0.8,0,6.2832); x.arc(cxp-r*1.05,cyp+r*0.25,r*0.7,0,6.2832); x.fill(); }
  // hills (parallax)
  for (const h of hills){
    x.fillStyle = css(shade(GROUND, h.dark*DARK));
    x.beginPath(); x.moveTo(0, H);
    for (let px=0; px<=W; px+=W/48){
      const yy = h.base - Math.sin((px/W)*h.freq*6.2832 + h.off + t*0.05)*h.amp - Math.cos((px/W)*h.freq*3.1)*h.amp*0.4;
      x.lineTo(px, yy);
    }
    x.lineTo(W,H); x.closePath(); x.fill();
  }
  // ground band
  x.fillStyle = css(shade(GROUND, 0.96*DARK)); x.fillRect(0,horizon+ (H-horizon)*0.12, W, H);
  // foreground trees / posts (sway)
  for (const tr of trees){
    const s = H*0.22*tr.s, bx = tr.x, by = horizon + (H-horizon)*0.16, sw = Math.sin(t*1.6+tr.phase)*0.04*s;
    x.strokeStyle = css(shade(GROUND,0.5*DARK)); x.lineWidth = Math.max(2,0.03*s);
    x.beginPath(); x.moveTo(bx,by); x.lineTo(bx+sw,by-s); x.stroke();
    x.fillStyle = rgba(shade(mixc(GROUND, ACCENT, 0.25),DARK), 0.92);
    x.beginPath(); x.arc(bx+sw, by-s, 0.22*s, 0, 6.2832); x.fill();
  }
  // cast
  const baseY = horizon + (H-horizon)*0.62;
  cast.forEach((ch, i)=>{
    const span = 0.34, x0 = ch.x0*W, x1 = (ch.x0 + ch.dir*span)*W;
    const cx = lerp(x0, x1, ease(clamp((u-0.12)/0.72,0,1)));
    fig(cx, baseY + i*H*0.03, W*0.10*ch.scale*(H/W<0.9?0.8:1), ch, t, u);
  });
  // title card: fades in, holds, fades out (motion-graphic, not subtitles); wraps and shrinks to fit the frame
  if (C.title){
    const a = Math.min(ease((t-0.35)/0.6), 1-ease((t-2.4)/0.7));
    if (a > 0.001){
      x.save(); x.globalAlpha = a;
      const maxw = W*0.86;
      let fs = Math.min(H*0.075, W*0.11), lines = [];
      for (let k=0; k<7; k++){
        lines = wrap(C.title, maxw, '700 '+fs+'px system-ui, Segoe UI, Arial, sans-serif');
        if (lines.length <= 2) break;
        fs *= 0.8;
      }
      const lh = fs*1.14, ty = H*0.20;
      x.textAlign='center'; x.textBaseline='middle';
      lines.forEach((ln, li)=>{
        const yy = ty + li*lh;
        x.fillStyle = 'rgba(0,0,0,'+(0.30*a)+')'; x.fillText(ln, W/2+2, yy+2);
        x.fillStyle = 'rgba(255,255,255,'+(0.97*a)+')'; x.fillText(ln, W/2, yy);
      });
      const rw = Math.min(maxw, W*0.52)*ease((t-0.7)/0.6);
      x.fillStyle = rgba(ACCENT, a); x.fillRect(W/2-rw/2, ty+(lines.length-1)*lh+lh*0.62, rw, Math.max(3,H*0.006));
      x.restore(); x.textAlign='start'; x.textBaseline='alphabetic';
    }
  }
  // subtle vignette for a filmic edge (kept light so palette colours stay true in the centre)
  const vg = x.createRadialGradient(W/2,H/2,H*0.3,W/2,H/2,H*0.85);
  vg.addColorStop(0,'rgba(0,0,0,0)'); vg.addColorStop(1,'rgba(0,0,0,0.28)');
  x.fillStyle=vg; x.fillRect(0,0,W,H);
  // accent progress line
  x.fillStyle = rgba(ACCENT, 0.9); x.fillRect(0, H-Math.max(3,H*0.005), W*u, Math.max(3,H*0.005));
};

window.render(0);
window.READY = true;
</script>
</body></html>
"""


def _seed(project_id: str, scene_id: str) -> int:
    return int(hashlib.sha256(f"{project_id}:{scene_id}".encode()).hexdigest(), 16) % 2_000_000_000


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
        "title": str(data.get("title") or "")[:120],
        "style": str(data.get("style") or "")[:200],
        "mood": str(data.get("mood") or "")[:80],
        "motion": str(data.get("motion") or "")[:120],
        "palette": {"sky": _color(pal.get("sky"), "#BFE3FF"), "ground": _color(pal.get("ground"), "#8ED081"),
                    "accent": _color(pal.get("accent"), "#FFB703")},
        "characters": chars,
    }


def build_page(data: dict[str, Any], width: int, height: int) -> str:
    cfg = normalize(data)
    return (_PAGE.replace("__W__", str(int(width))).replace("__H__", str(int(height)))
            .replace("/*__CFG__*/null", json.dumps(cfg, ensure_ascii=False)))
