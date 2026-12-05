// One harness scene, drawn as a film frame by the vendored render-engine (headless Chrome -> ffmpeg).
//
// The harness passes C = { program, palette, mood, motion, upper, texture, title, name, duration, seed,
// characters[...] }. `program` selects the visual grammar (flat, brush, chalk, swiss, pixel, papercut,
// neon, blueprint, halftone); each draws a designed shot in that style, from the same scene data.
//
// Deterministic: same C -> same frames, so the engine can re-render a scene after a retry. No network,
// no external fonts. Exposes window.DUR, window.render(t), window.READY, exactly as the engine expects.
const C = /*__CFG__*/null;
const cv = document.getElementById('c'), x = cv.getContext('2d');
const W = cv.width, H = cv.height;
window.DUR = C.duration;

function mulberry(a){ return function(){ a|=0; a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return ((t^t>>>14)>>>0)/4294967296; }; }
const rnd = mulberry(C.seed);
const lerp=(a,b,t)=>a+(b-a)*t;
const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
const ease=t=>{t=clamp(t,0,1);return t*t*(3-2*t);};
const easeOut=t=>1-Math.pow(1-clamp(t,0,1),3);

function hex(h){ h=(h||'#808080').replace('#',''); if(h.length===3)h=h[0]+h[0]+h[1]+h[1]+h[2]+h[2];
  return [parseInt(h.slice(0,2),16),parseInt(h.slice(2,4),16),parseInt(h.slice(4,6),16)]; }
function rgba(c,a){ return 'rgba('+(c[0]|0)+','+(c[1]|0)+','+(c[2]|0)+','+a+')'; }
function shade(c,f){ return [clamp(c[0]*f,0,255), clamp(c[1]*f,0,255), clamp(c[2]*f,0,255)]; }
function mixc(a,b,t){ return [lerp(a[0],b[0],t), lerp(a[1],b[1],t), lerp(a[2],b[2],t)]; }
function css(c){ return 'rgb('+(c[0]|0)+','+(c[1]|0)+','+(c[2]|0)+')'; }
function lum(c){ return (0.299*c[0]+0.587*c[1]+0.114*c[2])/255; }

const P = C.palette;
const SKY=hex(P.sky), GND=hex(P.ground), ACC=hex(P.accent), INK=hex(P.ink||P.ground), PAPER=hex(P.paper||'#FFFFFF');
const DARKBG = lum(SKY) < 0.5;                       // light-on-dark styles flip text and line colours
const FG = DARKBG ? (lum(INK)>0.5?INK:[240,240,240]) : (lum(INK)<0.5?INK:[20,20,20]);
const DOT = lum(SKY) < 0.5 ? 0.10 : 0.06;
const horizon = H*0.60;

// cast -----------------------------------------------------------------------------------------
const cast = (C.characters||[]).slice(0,3).map((ch,i)=>({
  name: ch.name||('Character '+(i+1)), body: hex(ch.body||'#4F46E5'), skin: hex(ch.skin||'#F2C9A0'), hair: hex(ch.hair||'#3B2A20'),
  scale: clamp(ch.scale||1,0.6,1.6), x0: 0.16+0.26*i, dir: i%2===0?1:-1 }));
if(!cast.length) cast.push({name:'', body:ACC, skin:hex('#F2C9A0'), hair:hex('#3B2A20'), scale:1, x0:0.32, dir:1});
const walker = /walk|run|travel|move|journey|explor/i.test((C.motion||''));
const sceneset = [0,1,2].map(i=>({ off: rnd()*10, amp: H*(0.035+0.02*i), base: horizon - H*0.02*(2-i),
  freq: 1.2+0.6*i, dark: i===0?1.06:i===1?0.92:0.80 }));
const clouds = [0,1,2,3,4].map(()=>({ x: rnd()*W, y: H*(0.07+0.20*rnd()), s: 0.6+rnd()*0.9, v: 0.006+0.02*rnd() }));
const trees = [0,1,2,3,4,5].map(()=>({ x: W*(0.05+0.9*rnd()), s: 0.5+rnd()*0.7, phase: rnd()*6.28 }));
const stars = DARKBG ? [0,1,2,3,4,5,6,7,8,9,10,11,12,13].map(()=>({x:rnd()*W,y:rnd()*horizon,s:0.5+rnd()})) : [];

// a low-res canvas for pixel and halftone programs (drawn small, blitted with smoothing off) -----
const LOW = 0.14;
const off = document.createElement('canvas'); off.width=Math.max(2,Math.round(W*LOW)); off.height=Math.max(2,Math.round(H*LOW));
const ox = off.getContext('2d');

function rrect(ctx,px,py,w,h,r){ ctx.beginPath(); ctx.moveTo(px+r,py); ctx.arcTo(px+w,py,px+w,py+h,r);
  ctx.arcTo(px+w,py+h,px,py+h,r); ctx.arcTo(px,py+h,px,py,r); ctx.arcTo(px,py,px+w,py,r); ctx.closePath(); }
function wrap(ctx,text,maxw,font){ ctx.font=font; const words=String(text||'').split(/\s+/), lines=[]; let cur='';
  for(const w of words){ const t=(cur?cur+' ':'')+w; if(ctx.measureText(t).width>maxw && cur){ lines.push(cur); cur=w; } else cur=t; }
  if(cur) lines.push(cur); return lines; }

function figFlat(ctx,cx,baseY,s,ch,t){
  const bob=(walker?Math.sin(t*8+cx)*0.03:Math.sin(t*1.8)*0.012)*s, y=baseY+bob, ph=walker?Math.sin(t*8+cx):0;
  const bw=0.30*s, bh=0.52*s, hd=0.24*s;
  ctx.strokeStyle=css(shade(ch.body,0.55)); ctx.lineWidth=Math.max(2,0.06*s); ctx.lineCap='round';
  for(const side of [-1,1]){ ctx.beginPath(); ctx.moveTo(cx+side*0.07*s,y); ctx.lineTo(cx+side*0.07*s+side*ph*0.06*s,y+bh*0.62); ctx.stroke(); }
  ctx.fillStyle=css(ch.body); rrect(ctx,cx-bw/2,y-bh*0.62,bw,bh*0.62,bw*0.32); ctx.fill();
  ctx.strokeStyle=css(shade(ch.body,0.85)); ctx.lineWidth=Math.max(2,0.055*s);
  for(const side of [-1,1]){ ctx.beginPath(); ctx.moveTo(cx+side*bw*0.5,y-bh*0.42); ctx.lineTo(cx+side*(bw*0.5+0.06*s),y-bh*0.06+side*ph*0.05*s); ctx.stroke(); }
  ctx.fillStyle=css(ch.skin); ctx.beginPath(); ctx.arc(cx,y-bh*0.62-hd*0.55,hd*0.55,0,6.2832); ctx.fill();
  ctx.fillStyle=css(ch.hair); ctx.beginPath(); ctx.arc(cx,y-bh*0.62-hd*0.72,hd*0.56,Math.PI*1.02,Math.PI*1.98); ctx.fill();
  ctx.fillStyle='rgba(30,30,30,0.9)'; for(const side of [-1,1]){ ctx.beginPath(); ctx.arc(cx+side*hd*0.18,y-bh*0.62-hd*0.58,hd*0.07,0,6.2832); ctx.fill(); }
}
function figStick(ctx,cx,baseY,s,ch,t){
  ctx.strokeStyle=css(ch.body); ctx.lineWidth=Math.max(3,0.05*s); ctx.lineCap='round'; ctx.lineJoin='round';
  const y=baseY+Math.sin(t*2)*0.01*s, ph=walker?Math.sin(t*8+cx):0;
  ctx.beginPath(); ctx.moveTo(cx,y-0.30*s); ctx.lineTo(cx,y-1.0*s); ctx.stroke();          // body
  ctx.beginPath(); ctx.arc(cx,y-1.14*s,0.17*s,0,6.2832); ctx.stroke();                      // head
  ctx.beginPath(); ctx.moveTo(cx,y-0.9*s); ctx.lineTo(cx-0.28*s,y-0.5*s-ph*0.05*s); ctx.moveTo(cx,y-0.9*s); ctx.lineTo(cx+0.28*s,y-0.5*s+ph*0.05*s); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(cx,y-0.30*s); ctx.lineTo(cx-0.22*s,y+0.04*s+ph*0.06*s); ctx.moveTo(cx,y-0.30*s); ctx.lineTo(cx+0.22*s,y+0.04*s-ph*0.06*s); ctx.stroke();
}
function figPixel(ctx,cx,baseY,s,ch){
  const q=4, px=Math.round(cx/q)*q, py=Math.round(baseY/q)*q, u=Math.round(0.10*s/q)*q;
  const put=(c,dx,dy,w,h)=>{ ctx.fillStyle=css(c); ctx.fillRect(px+dx,py+dy,w,h); };
  put(ch.body,-u*0.6,-u*3.4,u*1.2,u*2.2);            // torso
  put(ch.skin,-u*0.5,-u*4.6,u,u);                    // head
  put(ch.hair,-u*0.5,-u*5.1,u*1.0,u*0.5);            // hair
  put(hex('#1a1a1a'),-u*0.28,-u*4.25,u*0.18,u*0.18); // eye
  put(shade(ch.body,0.7),-u*0.6,-u*1.2,u*0.4,u*1.2); // legs
  put(shade(ch.body,0.7),u*0.2,-u*1.2,u*0.4,u*1.2);
}
function figSilhouette(ctx,cx,baseY,s,ch){
  ctx.fillStyle=rgba(shade(ch.body,0.5),0.92);
  const y=baseY, bw=0.34*s, bh=0.6*s, hd=0.26*s;
  ctx.beginPath(); ctx.arc(cx,y-bh-hd*0.4,hd*0.55,0,6.2832); ctx.fill();
  ctx.beginPath(); ctx.moveTo(cx-bw/2,y); ctx.quadraticCurveTo(cx-bw*0.6,y-bh*0.6,cx-bw*0.25,y-bh);
  ctx.lineTo(cx+bw*0.25,y-bh); ctx.quadraticCurveTo(cx+bw*0.6,y-bh*0.6,cx+bw/2,y); ctx.closePath(); ctx.fill();
}
function figOutline(ctx,cx,baseY,s,ch,glow){
  const y=baseY, bw=0.34*s, bh=0.6*s, hd=0.26*s;
  ctx.save(); ctx.strokeStyle=rgba(ch.body,1); ctx.lineWidth=Math.max(2,0.035*s); ctx.shadowColor=rgba(ch.body,0.9); ctx.shadowBlur=glow||0;
  ctx.beginPath(); ctx.arc(cx,y-bh-hd*0.4,hd*0.55,0,6.2832); ctx.stroke();
  ctx.beginPath(); ctx.moveTo(cx,y); ctx.lineTo(cx,y-bh); ctx.lineTo(cx-bw/2,y-bh*0.3); ctx.moveTo(cx,y-bh); ctx.lineTo(cx+bw/2,y-bh*0.3);
  ctx.moveTo(cx,y); ctx.lineTo(cx-bw*0.35,y+bh*0.4); ctx.moveTo(cx,y); ctx.lineTo(cx+bw*0.35,y+bh*0.4); ctx.stroke(); ctx.restore();
}
function figCutout(ctx,cx,baseY,s,ch){
  ctx.save(); ctx.shadowColor='rgba(0,0,0,0.35)'; ctx.shadowBlur=0.03*s; ctx.shadowOffsetY=0.03*s;
  const y=baseY, bw=0.34*s, bh=0.6*s, hd=0.26*s;
  ctx.fillStyle=css(PAPER);
  ctx.beginPath(); ctx.arc(cx,y-bh-hd*0.4,hd*0.55,0,6.2832); ctx.fill();
  ctx.beginPath(); ctx.moveTo(cx-bw/2,y); ctx.lineTo(cx-bw*0.25,y-bh); ctx.lineTo(cx+bw*0.25,y-bh); ctx.lineTo(cx+bw/2,y); ctx.closePath(); ctx.fill();
  ctx.restore();
  ctx.fillStyle=css(ch.body); ctx.beginPath(); ctx.arc(cx,y-bh-hd*0.4,hd*0.34,0,6.2832); ctx.fill();
}
// ---- programs ---------------------------------------------------------------------------------
function bgFlat(ctx,t,u){
  const g=ctx.createLinearGradient(0,0,0,horizon);
  g.addColorStop(0,css(mixc(SKY,hex('#ffffff'),0.18))); g.addColorStop(1,css(mixc(SKY,hex('#ffffff'),0.42)));
  ctx.fillStyle=g; ctx.fillRect(0,0,W,horizon+2);
  if(DARKBG){ ctx.fillStyle='rgba(255,255,255,0.9)';
    for(const s of stars){ ctx.globalAlpha=0.3+0.6*(0.5+0.5*Math.sin(t*2+s.x)); ctx.beginPath(); ctx.arc(s.x,s.y,s.s*1.4,0,6.2832); ctx.fill(); } ctx.globalAlpha=1; }
  const sx=W*(0.18+0.64*u), sy=horizon-H*(0.34+0.06*Math.sin(Math.PI*u));
  const halo=ctx.createRadialGradient(sx,sy,H*0.02,sx,sy,H*0.16); halo.addColorStop(0,rgba(ACC,0.5)); halo.addColorStop(1,rgba(ACC,0));
  ctx.fillStyle=halo; ctx.beginPath(); ctx.arc(sx,sy,H*0.16,0,6.2832); ctx.fill();
  ctx.fillStyle=css(mixc(ACC,hex('#ffffff'),0.25)); ctx.beginPath(); ctx.arc(sx,sy,H*0.055,0,6.2832); ctx.fill();
  for(const cl of clouds){ cl.x+=cl.v; if(cl.x>W+cl.s*W*0.12) cl.x=-cl.s*W*0.12;
    const r=H*0.05*cl.s; ctx.fillStyle=rgba(mixc(hex('#ffffff'),SKY,0.35),0.8);
    ctx.beginPath(); ctx.arc(cl.x,cl.y,r,0,6.2832); ctx.arc(cl.x+r*1.1,cl.y+r*0.2,r*0.8,0,6.2832); ctx.arc(cl.x-r*1.05,cl.y+r*0.25,r*0.7,0,6.2832); ctx.fill(); }
}
function setFlat(ctx,t){
  for(const h of sceneset){ ctx.fillStyle=css(shade(GND,h.dark));
    ctx.beginPath(); ctx.moveTo(0,H);
    for(let px=0;px<=W;px+=W/48){ const yy=h.base-Math.sin((px/W)*h.freq*6.2832+h.off+t*0.05)*h.amp-Math.cos((px/W)*h.freq*3.1)*h.amp*0.4; ctx.lineTo(px,yy); }
    ctx.lineTo(W,H); ctx.closePath(); ctx.fill(); }
  ctx.fillStyle=css(shade(GND,0.96)); ctx.fillRect(0,horizon+(H-horizon)*0.12,W,H);
  for(const tr of trees){ const s=H*0.22*tr.s, bx=tr.x, by=horizon+(H-horizon)*0.16, sw=Math.sin(t*1.6+tr.phase)*0.04*s;
    ctx.strokeStyle=css(shade(GND,0.5)); ctx.lineWidth=Math.max(2,0.03*s); ctx.beginPath(); ctx.moveTo(bx,by); ctx.lineTo(bx+sw,by-s); ctx.stroke();
    ctx.fillStyle=rgba(shade(mixc(GND,ACC,0.25),1),0.92); ctx.beginPath(); ctx.arc(bx+sw,by-s,0.22*s,0,6.2832); ctx.fill(); }
}
function drawPixel(ctx,t,u){
  ctx.fillStyle=css(mixc(SKY,hex('#000000'),0.06)); ctx.fillRect(0,0,W,horizon);
  for(const s of stars){ ctx.fillStyle=css(ACC); ctx.fillRect(Math.round(s.x/6)*6,Math.round(s.y/6)*6,6,6); }
  ctx.fillStyle=css(mixc(ACC,hex('#ffffff'),0.3)); ctx.fillRect(Math.round(W*(0.2+0.6*u)/6)*6,Math.round(H*0.18/6)*6,42,42);
  for(let i=0;i<3;i++){ ctx.fillStyle=css(shade(GND,1-0.12*i));
    const base=horizon+i*H*0.05; ctx.beginPath(); ctx.moveTo(0,H);
    for(let px=0;px<=W;px+=12){ ctx.lineTo(px, base+Math.sin(px*0.02+i)*10); } ctx.lineTo(W,H); ctx.fill(); }
  const gy=horizon+H*0.12; for(let px=0;px<W;px+=24){ ctx.fillStyle=css(shade(GND,(Math.floor(px/24)%2)?0.9:1.0)); ctx.fillRect(px,gy,24,H); }
}
function drawBrush(ctx,t,u){
  ctx.fillStyle=css(PAPER); ctx.fillRect(0,0,W,H);
  for(let i=0;i<26;i++){ const a=0.06+0.10*rnd(); ctx.fillStyle=rgba(mixc(i%2?ACC:GND,SKY,0.25+0.4*rnd()),a);
    const bx=rnd()*W, by=rnd()*H*0.75, r=H*(0.06+0.14*rnd());
    for(let k=0;k<5;k++){ ctx.beginPath(); ctx.ellipse(bx+ (rnd()-0.5)*r, by+(rnd()-0.5)*r*0.6, r*(0.5+0.5*rnd()), r*(0.35+0.4*rnd()), rnd()*3, 0, 6.2832); ctx.fill(); } }
  ctx.globalAlpha=0.85; drawGradientLine(ctx,GND,ACC,t); ctx.globalAlpha=1;
}
function drawGradientLine(ctx,c1,c2,t){
  ctx.lineWidth=H*0.09; ctx.lineCap='round';
  for(let i=0;i<3;i++){ const yy=horizon+H*(0.02+0.05*i); ctx.strokeStyle=rgba(mixc(c1,c2,0.2*i),0.5);
    ctx.beginPath(); ctx.moveTo(0,yy); for(let px=0;px<=W;px+=40){ ctx.lineTo(px, yy+Math.sin(px*0.01+t*0.1+i)*H*0.02); } ctx.stroke(); }
}
function drawChalk(ctx,t,u){
  ctx.fillStyle=css(SKY); ctx.fillRect(0,0,W,H);
  const chalk=rgba(INK,0.9);
  for(let i=0;i<3;i++){ ctx.strokeStyle=rgba(INK,0.5-0.1*i); ctx.lineWidth=Math.max(2,0.012*H);
    ctx.beginPath(); for(let px=0;px<=W;px+=14){ const yy=horizon+H*0.04*i+Math.sin(px*0.015+i*2)*H*0.02+Math.sin(px*0.07)*3; if(px===0)ctx.moveTo(px,yy); else ctx.lineTo(px,yy); } ctx.stroke(); }
  ctx.strokeStyle=chalk; ctx.lineWidth=Math.max(2,0.014*H);
  ctx.beginPath(); ctx.arc(W*0.80,H*0.22,H*0.06,0,6.2832); ctx.stroke();
  for(let i=0;i<8;i++){ ctx.beginPath(); ctx.moveTo(W*0.80,H*0.22); ctx.lineTo(W*0.80+Math.cos(i/8*6.28)*H*0.10,H*0.22+Math.sin(i/8*6.28)*H*0.10); ctx.stroke(); }
  for(const tr of trees){ const s=H*0.20*tr.s; ctx.beginPath(); ctx.moveTo(tr.x,horizon+H*0.06); ctx.lineTo(tr.x+Math.sin(t*1.5+tr.phase)*0.02*s,horizon+H*0.06-s); ctx.stroke(); }
}
function drawSwiss(ctx,t,u){
  ctx.fillStyle=css(PAPER); ctx.fillRect(0,0,W,H);
  ctx.fillStyle=css(GND); ctx.fillRect(0,0,W,H*0.34);
  ctx.fillStyle=css(ACC); ctx.fillRect(W*0.06,H*0.34-H*0.015,W*0.24,H*0.03);
  ctx.fillStyle=css(GND); ctx.beginPath(); ctx.moveTo(W*0.55,H); ctx.lineTo(W,H*0.45); ctx.lineTo(W,H); ctx.closePath(); ctx.fill();
  ctx.globalAlpha=0.10; ctx.strokeStyle=css(GND); ctx.lineWidth=1;
  for(let gx=0;gx<W;gx+=W/12){ ctx.beginPath(); ctx.moveTo(gx,0); ctx.lineTo(gx,H); ctx.stroke(); }
  for(let gy=0;gy<H;gy+=H/12){ ctx.beginPath(); ctx.moveTo(0,gy); ctx.lineTo(W,gy); ctx.stroke(); } ctx.globalAlpha=1;
}
function drawPapercut(ctx,t,u){
  const planes=[[0.9,css(mixc(SKY,hex('#ffffff'),0.15))],[0.72,css(shade(GND,1.08))],[0.6,css(shade(GND,0.92))],[0.5,css(GND)]];
  ctx.fillStyle=planes[0][1]; ctx.fillRect(0,0,W,H);
  for(let i=1;i<planes.length;i++){ ctx.save(); ctx.shadowColor='rgba(0,0,0,0.28)'; ctx.shadowBlur=H*0.012; ctx.shadowOffsetY=H*0.006;
    ctx.fillStyle=planes[i][1]; ctx.beginPath(); ctx.moveTo(0,H);
    for(let px=0;px<=W;px+=W/40){ const yy=H*planes[i][0]-Math.sin(px*0.006+i*2)*H*0.05-Math.cos(px*0.013+i)*H*0.025; ctx.lineTo(px,yy); }
    ctx.lineTo(W,H); ctx.fill(); ctx.restore(); }
}
function drawNeon(ctx,t,u){
  ctx.fillStyle=css(SKY); ctx.fillRect(0,0,W,H);
  ctx.save(); ctx.shadowColor=rgba(ACC,0.9); ctx.strokeStyle=rgba(ACC,0.95); ctx.lineWidth=Math.max(2,0.006*H);
  for(let i=0;i<4;i++){ ctx.shadowBlur=H*0.02*(1+i*0.3); ctx.beginPath();
    if(i%2===0){ ctx.arc(W*0.5,H*0.42,H*(0.12+0.07*i),0,6.2832); } else { ctx.moveTo(W*0.05,H*(0.30+0.12*i)); ctx.lineTo(W*0.95,H*(0.30+0.12*i)); }
    ctx.stroke(); }
  ctx.restore();
}
function drawBlueprint(ctx,t,u){
  ctx.fillStyle=css(SKY); ctx.fillRect(0,0,W,H);
  ctx.strokeStyle=rgba(hex('#ffffff'),0.12); ctx.lineWidth=1;
  for(let gx=0;gx<W;gx+=W/24){ ctx.beginPath(); ctx.moveTo(gx,0); ctx.lineTo(gx,H); ctx.stroke(); }
  for(let gy=0;gy<H;gy+=W/24){ ctx.beginPath(); ctx.moveTo(0,gy); ctx.lineTo(W,gy); ctx.stroke(); }
  ctx.strokeStyle=rgba(ACC,0.9); ctx.lineWidth=Math.max(2,0.004*H);
  ctx.beginPath(); ctx.moveTo(W*0.08,H*0.82); ctx.lineTo(W*0.92,H*0.82); ctx.stroke();
  for(const fx of [0.08,0.92]){ ctx.beginPath(); ctx.moveTo(W*fx,H*0.805); ctx.lineTo(W*fx,H*0.835); ctx.stroke(); }
  ctx.beginPath(); for(let px=0;px<=W;px+=W/40){ const yy=horizon-Math.sin(px*0.006)*H*0.05; if(px===0)ctx.moveTo(px,yy); else ctx.lineTo(px,yy); } ctx.stroke();
}
function drawHalftone(ctx,t,u){
  ctx.fillStyle=css(PAPER); ctx.fillRect(0,0,W,H);
  ctx.fillStyle=css(GND); ctx.fillRect(0,horizon,W,H-horizon);
  ctx.fillStyle=css(mixc(GND,ACC,0.3)); ctx.beginPath(); ctx.arc(W*(0.2+0.6*u),horizon-H*0.18,H*0.11,0,6.2832); ctx.fill();
  ctx.globalAlpha=0.85; ctx.fillStyle=css(ACC);
  for(let i=0;i<3;i++){ ctx.beginPath(); ctx.moveTo(0,horizon+H*0.03*i); for(let px=0;px<=W;px+=W/30){ ctx.lineTo(px,horizon+H*0.03*i-Math.sin(px*0.01+i)*H*0.03); } ctx.lineTo(W,horizon+H*0.09*i); ctx.lineTo(0,horizon+H*0.09*i); ctx.fill(); }
  ctx.globalAlpha=1;
}

// ---- the style engine -------------------------------------------------------------------------
const PROG = C.program || 'flat';
function camera(ctx,t,u){
  const push=1.02+0.06*ease(u);                          // every style breathes in slightly
  ctx.translate(W/2,H*0.55); ctx.scale(push,push); ctx.translate(-W/2,-H*0.55);
  if(PROG==='neon'||PROG==='hologram-hud'){ ctx.translate(Math.sin(t*1.1)*H*0.004,Math.cos(t*0.9)*H*0.004); }
}
function drawCharacters(ctx,t,u){
  const baseY=horizon+(H-horizon)*0.60;
  cast.forEach((ch,i)=>{
    const span=0.34, x0=ch.x0*W, x1=(ch.x0+ch.dir*span)*W;
    const cx=lerp(x0,x1,ease(clamp((u-0.12)/0.72,0,1)));
    const s=W*0.10*ch.scale*(H/W<0.9?0.8:1);
    if(PROG==='chalk') figStick(ctx,cx,baseY+i*H*0.03,s,ch,t);
    else if(PROG==='pixel') figPixel(ctx,cx,baseY+i*H*0.03,s,ch);
    else if(PROG==='brush') figSilhouette(ctx,cx,baseY+i*H*0.03,s,ch);
    else if(PROG==='neon') figOutline(ctx,cx,baseY+i*H*0.03,s,ch,H*0.02);
    else if(PROG==='blueprint') figOutline(ctx,cx,baseY+i*H*0.03,s,ch,0);
    else if(PROG==='papercut') figCutout(ctx,cx,baseY+i*H*0.03,s,ch);
    else figFlat(ctx,cx,baseY+i*H*0.03,s,ch,t);
  });
}
function titleFont(px){
  if(PROG==='brush') return 'italic 700 '+px+'px Georgia, "Times New Roman", serif';
  if(PROG==='chalk')  return px+'px "Comic Sans MS", "Segoe Print", cursive';
  if(PROG==='blueprint') return '600 '+px+'px "Courier New", monospace';
  if(PROG==='halftone') return '900 '+px+'px Impact, "Arial Black", sans-serif';
  return '800 '+px+'px Helvetica, Arial, sans-serif';
}
function drawTitle(ctx,t){
  if(!C.title) return;
  const a=Math.min(ease((t-0.35)/0.6),1-ease((t-2.4)/0.7));
  if(a<=0.001) return;
  ctx.save(); ctx.globalAlpha=a;
  let fs=Math.min(H*0.082,W*0.12), lines=[];
  for(let k=0;k<7;k++){ lines=wrap(ctx,C.title,W*0.84,titleFont(fs)); if(lines.length<=2) break; fs*=0.8; }
  const text=(C.upper && PROG!=='brush' && PROG!=='chalk') ? lines.map(l=>l.toUpperCase()) : lines;
  const lh=fs*1.12, ty=PROG==='swiss'?H*0.44:PROG==='blueprint'?H*0.40:H*0.19;
  ctx.textAlign='center'; ctx.textBaseline='middle'; ctx.font=titleFont(fs);
  text.forEach((ln,li)=>{ const yy=ty+li*lh;
    if(PROG==='neon'){ ctx.shadowColor=rgba(ACC,0.9); ctx.shadowBlur=H*0.03; ctx.fillStyle=rgba(FG,1); ctx.fillText(ln,W/2,yy); ctx.shadowBlur=0; }
    else if(PROG==='chalk'){ ctx.fillStyle=rgba(INK,0.85); ctx.fillText(ln,W/2+2,yy+2); ctx.fillStyle=rgba(INK,0.95); ctx.fillText(ln,W/2,yy); }
    else if(PROG==='blueprint'){ ctx.fillStyle=rgba(ACC,0.95); ctx.fillText(ln,W/2,yy); }
    else if(PROG==='papercut'){ ctx.fillStyle='rgba(0,0,0,0.25)'; ctx.fillText(ln,W/2+3,yy+3); ctx.fillStyle=rgba(FG,1); ctx.fillText(ln,W/2,yy); }
    else { ctx.fillStyle='rgba(0,0,0,'+(0.28)+')'; ctx.fillText(ln,W/2+2,yy+2); ctx.fillStyle=rgba(FG,0.97); ctx.fillText(ln,W/2,yy); }
  });
  const rw=Math.min(W*0.52,W*0.84)*ease((t-0.7)/0.6);
  ctx.fillStyle=rgba(ACC,a); ctx.fillRect(W/2-rw/2, ty+(text.length-1)*lh+lh*0.64, rw, Math.max(3,H*0.006));
  ctx.restore();
}
function lowerThird(ctx,t,u){
  const names=cast.map(c=>c.name).filter(Boolean);
  if(!names.length) return;
  const a=Math.min(ease((t-1.0)/0.5),1-ease((t-3.4)/0.7));
  if(a<=0.001) return;
  ctx.save(); ctx.globalAlpha=a; ctx.textAlign='left'; ctx.textBaseline='middle';
  const fs=Math.min(H*0.026,W*0.05); ctx.font='600 '+fs+'px Helvetica, Arial, sans-serif';
  const label=names.join('  ·  '); const w=ctx.measureText(label).width+fs*1.2, bx=W*0.06, by=H*0.88;
  ctx.fillStyle=rgba(ACC,0.85*a); ctx.fillRect(bx,by-fs*0.85,Math.max(4,H*0.006),fs*1.7);
  ctx.fillStyle='rgba(0,0,0,0.35)'; ctx.fillRect(bx+H*0.006,by-fs*0.8,w,fs*1.6);
  ctx.fillStyle=rgba(DARKBG?[255,255,255]:[255,255,255],0.95); ctx.fillText(label,bx+H*0.006+fs*0.5,by);
  ctx.restore();
}
function post(ctx){
  if(C.texture==='paper'){ ctx.globalAlpha=0.05; ctx.strokeStyle='#000';
    for(let gy=0;gy<H;gy+=4){ ctx.beginPath(); ctx.moveTo(0,gy); ctx.lineTo(W,gy); ctx.stroke(); } ctx.globalAlpha=1; }
  if(C.texture==='scanlines'){ ctx.globalAlpha=0.16; ctx.fillStyle='#000';
    for(let gy=0;gy<H;gy+=4){ ctx.fillRect(0,gy,W,1.5); } ctx.globalAlpha=1; }
  if(C.texture==='halftone'){ ctx.globalAlpha=0.10; ctx.fillStyle='#000';
    for(let gy=0;gy<H;gy+=6){ for(let gx=(gy/6%2)*3;gx<W;gx+=6){ ctx.beginPath(); ctx.arc(gx,gy,1.4,0,6.2832); ctx.fill(); } } ctx.globalAlpha=1; }
  if(C.texture==='grid'){ ctx.globalAlpha=DOT; ctx.strokeStyle=css(FG); ctx.lineWidth=1;
    for(let gx=0;gx<W;gx+=W/48){ ctx.beginPath(); ctx.moveTo(gx,0); ctx.lineTo(gx,H); ctx.stroke(); }
    for(let gy=0;gy<H;gy+=W/48){ ctx.beginPath(); ctx.moveTo(0,gy); ctx.lineTo(W,gy); ctx.stroke(); } ctx.globalAlpha=1; }
  const vg=ctx.createRadialGradient(W/2,H/2,H*0.32,W/2,H/2,H*0.88);
  vg.addColorStop(0,'rgba(0,0,0,0)'); vg.addColorStop(1,'rgba(0,0,0,'+(DARKBG?0.42:0.22)+')');
  ctx.fillStyle=vg; ctx.fillRect(0,0,W,H);
}

const BG={flat:bgFlat,brush:drawBrush,chalk:drawChalk,swiss:drawSwiss,papercut:drawPapercut,neon:drawNeon,blueprint:drawBlueprint,halftone:drawHalftone};
window.render=function(t){
  const u=clamp(t/C.duration,0,1);
  if(PROG==='pixel'){
    ox.setTransform(off.width/W,0,0,off.height/H,0,0);   // draw in full-res coords, downscale
    ox.clearRect(0,0,W,H); drawPixel(ox,t,u); camera(ox,t,u);
    x.imageSmoothingEnabled=false; x.clearRect(0,0,W,H); x.drawImage(off,0,0,W,H);
    x.setTransform(1,0,0,1,0,0);
    camera(x,t,u); drawCharacters(x,t,u); drawTitle(x,t); lowerThird(x,t,u);   // cast stays crisp
  } else {
    (BG[PROG]||bgFlat)(x,t,u); setFlatMaybe(x,t,u);
    camera(x,t,u); drawCharacters(x,t,u); drawTitle(x,t); lowerThird(x,t,u);
  }
  post(x);
  x.fillStyle=rgba(ACC,0.9); x.fillRect(0,H-Math.max(3,H*0.005),W*u,Math.max(3,H*0.005));
};
function setFlatMaybe(ctx,t,u){
  // a horizon set for the styles that compose sky+land; textural styles drew their own scene above.
  if(PROG==='flat' || PROG==='halftone') setFlat(ctx,t);
}

window.render(0);
window.READY=true;
