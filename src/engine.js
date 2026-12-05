/* ================= engine: shared helpers, timing, quotes, text, sound kit ================= */
'use strict';
const W = 1080, H = 1920, FPS = 30, SR = 48000;
const clamp = (x, a, b) => Math.min(Math.max(x, a), b);
const ease = x => { x = clamp(x, 0, 1); return x * x * x * (x * (6 * x - 15) + 10); };
const ramp = (t, a, b) => (b === a ? (t >= a ? 1 : 0) : clamp((t - a) / (b - a), 0, 1));
const mix = (a, b, u) => a + (b - a) * u;
const TAU = Math.PI * 2;

/* Stable per-card randomness: FNV-1a hash of the id seeds a small PRNG. */
function hashStr(s) { let h = 2166136261 >>> 0; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619) >>> 0; } return h >>> 0; }
function rngOf(seed) {
  let a = seed >>> 0;
  const next = () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  return { next, u: (lo, hi) => lo + (hi - lo) * next(), n: () => { const u = Math.max(next(), 1e-9), v = next(); return Math.sqrt(-2 * Math.log(u)) * Math.cos(TAU * v); }, pick: arr => arr[Math.floor(next() * arr.length)] };
}

/* ---------- timing: every scene lands its change at tTurn, when the turn line appears ---------- */
function timingFor(words, lo = 10, hi = 15) {
  const dur = Math.round(clamp(5.0 + 0.36 * words, lo, hi) * 10) / 10;
  const tTurn = Math.round(0.6 * dur * 100) / 100;
  return { dur, tText: 1.0, tTurn, tEnd: Math.round((dur - 2.0) * 100) / 100, frames: Math.round(dur * FPS) };
}

/* ---------- quotes ---------- */
const WORKS = {
  med: ['Meditations', 'Meditations'], ep: ['Letters to Lucilius', 'Letters'], ira: ['On Anger', 'On Anger'],
  prov: ['On Providence', 'On Providence'], const: ['On Firmness', 'On Firmness'], brev: ['On the Shortness of Life', 'Shortness of Life'],
  tranq: ['On Tranquillity of Mind', 'On Tranquillity'], disc: ['Discourses', 'Discourses'], ench: ['Enchiridion', 'Enchiridion'],
  dl: ['Lives of the Eminent Philosophers', 'Lives'], hymn: ['Hymn to Zeus', 'Hymn to Zeus'], off: ['On Duties', 'On Duties'],
  fin: ['On Ends', 'On Ends'], pcato: ['Life of Cato the Younger', 'Life of Cato'],
};
const workOf = c => WORKS[c.work_code] || [c.work_code || '', c.work_code || ''];
function kickerOf(c) {
  let src = `${workOf(c)[1]} ${c.citation || ''}`.trim();
  if (c.reported_by) src = `in ${c.reported_by}, ${src}`;
  return `${c.philosopher_short || c.philosopher}  ·  ${src}`.toUpperCase();
}
function attributionOf(c) {
  let src = `${workOf(c)[0]} ${c.citation || ''}`.trim();
  if (c.reported_by) src = `${c.reported_by}, ${src}`;
  return `— ${c.philosopher}, ${src}` + (c.translator ? ` (after ${c.translator})` : '');
}
/* (setup, turn): the turn line is what the scene's change answers — the last sentence, or the
   last clause of a single sentence. An empty turn shows the quote all at once. */
function splitQuote(text) {
  text = String(text || '').split(/\s+/).join(' ').trim();
  if (text.includes('|')) { const i = text.indexOf('|'); return [text.slice(0, i).trim(), text.slice(i + 1).trim()]; }
  const sents = text.split(/(?<=[.!?…][’”'"]?)\s+(?=[A-Z‘“"'(])/).filter(Boolean);
  if (sents.length >= 2) return [sents.slice(0, -1).join(' ').trim(), sents[sents.length - 1].trim()];
  const n = text.length; let best = -1;
  for (const m of text.matchAll(/[,;:—–]\s/g)) { const e = m.index + m[0].length; if (e >= 0.35 * n && e <= 0.8 * n) best = e; }
  if (best > 0) return [text.slice(0, best).trim(), text.slice(best).trim()];
  for (const w of [' but ', ' instead of ', ' unless ', ' as long as ', ' not ', ' than ', ' and ']) {
    const i = text.lastIndexOf(w, Math.floor(0.8 * n));
    if (i > 0.3 * n) return [text.slice(0, i).trim(), text.slice(i).trim()];
  }
  return [text, ''];
}

/* Scene choice: first theme's scenes count double, later themes add variety; stable per id. */
const THEME_SCENES = {
  fear: ['moth'], adversity: ['waves'], time: ['hourglass'], anger: ['moonpond'], habit: ['sprout'],
  others: ['candles'], duty: ['sunrise'], control: ['sail'], simplicity: ['moonpond', 'sunrise'],
  default: ['sunrise', 'moth', 'waves'],
};
function chooseScene(c, scenes) {
  if (c.scene && scenes[c.scene]) return c.scene;
  let pool = [];
  (c.themes || []).forEach((th, i) => (THEME_SCENES[th] || []).forEach(s => { if (scenes[s]) { pool.push(s); if (i === 0) pool.push(s); } }));
  if (!pool.length) pool = THEME_SCENES.default.filter(s => scenes[s]);
  return pool[hashStr(c.id) % pool.length];
}

/* ---------- drawing helpers ---------- */
const rgb = (c, k = 1, a = 1) => `rgba(${Math.round(clamp(c[0] * k, 0, 255))},${Math.round(clamp(c[1] * k, 0, 255))},${Math.round(clamp(c[2] * k, 0, 255))},${a})`;
const hexRgb = h => { h = String(h).replace('#', ''); return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16)); };
function canvas(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return c; }

/* Additive light with inverse-square falloff 1/(1+(d/r)^2), squashed vertically by `squash`. */
function light(ctx, cx, cy, r, col, k = 1, squash = 1) {
  const R = r * 7, g = ctx.createRadialGradient(0, 0, 0, 0, 0, R);
  for (const d of [0, 0.15, 0.3, 0.5, 0.75, 1, 1.4, 2, 2.8, 4, 5.5, 7]) { const v = k / (1 + d * d) - k / 50; g.addColorStop(d / 7, rgb(col, Math.max(v, 0))); }
  ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.translate(cx, cy); ctx.scale(1, 1 / squash);
  ctx.fillStyle = g; ctx.fillRect(-R, -R, 2 * R, 2 * R); ctx.restore();
}
function glow(ctx, cx, cy, sigma, col, k = 1) {
  const R = sigma * 3, g = ctx.createRadialGradient(cx, cy, 0, cx, cy, R);
  for (let i = 0; i <= 6; i++) { const d = i / 6 * 3; g.addColorStop(i / 6, rgb(col, k * Math.exp(-d * d / 2))); }
  ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.fillStyle = g; ctx.fillRect(cx - R, cy - R, 2 * R, 2 * R); ctx.restore();
}
function vgrad(ctx, stops, y0 = 0, y1 = H) {
  const g = ctx.createLinearGradient(0, y0, 0, y1);
  stops.forEach(([p, c, a]) => g.addColorStop(p, rgb(c, 1, a === undefined ? 1 : a))); return g;
}
const GRAIN = {};
function grain(seed) {   // static plaster/paper grain, drawn as an overlay
  if (GRAIN[seed]) return GRAIN[seed];
  const c = canvas(360, 640), x = c.getContext('2d'), im = x.createImageData(360, 640), r = rngOf(seed);
  for (let i = 0; i < im.data.length; i += 4) { const v = 128 + r.n() * 24; im.data[i] = im.data[i + 1] = im.data[i + 2] = clamp(v, 0, 255); im.data[i + 3] = 255; }
  x.putImageData(im, 0, 0); return (GRAIN[seed] = c);
}
function texture(ctx, seed, amount = 0.5) {
  ctx.save(); ctx.globalCompositeOperation = 'overlay'; ctx.globalAlpha = amount; ctx.imageSmoothingEnabled = true;
  ctx.drawImage(grain(seed), 0, 0, W, H); ctx.restore();
}
function vignette(ctx, strength = 0.45, cy = 0.55) {
  // v = 1 - strength * ((dx / 697)^2 + (dy / 0.6H)^2), floor 0.3: an elliptical multiply
  const ax = (W / 2) / Math.sqrt(0.6), ay = 0.6 * H, R = 1.6;
  ctx.save(); ctx.globalCompositeOperation = 'multiply'; ctx.translate(W / 2, H * cy); ctx.scale(ax, ay);
  const g = ctx.createRadialGradient(0, 0, 0, 0, 0, R);
  for (let i = 0; i <= 10; i++) { const u = i / 10 * R, v = Math.round(clamp(1 - strength * u * u, 0.3, 1) * 255); g.addColorStop(i / 10, `rgb(${v},${v},${v})`); }
  ctx.fillStyle = g; ctx.fillRect(-R, -R, 2 * R, 2 * R); ctx.restore();
}
function fadeIn(ctx, t) { const k = 0.15 + 0.85 * ease(ramp(t, 0, 0.6)); if (k < 1) { ctx.fillStyle = `rgba(0,0,0,${1 - k})`; ctx.fillRect(0, 0, W, H); } }
function poly(ctx, pts, fill) { ctx.beginPath(); pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.closePath(); ctx.fillStyle = fill; ctx.fill(); }
function line(ctx, pts, stroke, w) { ctx.beginPath(); pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y))); ctx.strokeStyle = stroke; ctx.lineWidth = w; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.stroke(); }
function disc(ctx, x, y, r, fill) { ctx.beginPath(); ctx.arc(x, y, Math.max(r, 0.1), 0, TAU); ctx.fillStyle = fill; ctx.fill(); }
function oval(ctx, x0, y0, x1, y1, fill) { ctx.beginPath(); ctx.ellipse((x0 + x1) / 2, (y0 + y1) / 2, Math.abs(x1 - x0) / 2, Math.abs(y1 - y0) / 2, 0, 0, TAU); ctx.fillStyle = fill; ctx.fill(); }
function bezier(p0, p1, p2, p3, n = 24) {
  const out = []; for (let i = 0; i <= n; i++) { const u = i / n, a = (1 - u) ** 3, b = 3 * u * (1 - u) ** 2, c = 3 * u * u * (1 - u), d = u ** 3;
    out.push([a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0], a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]]); } return out;
}
const flicker = (t, s = 0) => { const p = (s % 97) * 0.13; return 1 + 0.045 * Math.sin(t * 11.3 + p) + 0.03 * Math.sin(t * 23.7 + 1.3 + p) + 0.02 * Math.sin(t * 37.1 + 0.4 + p); };
const HAS_FILTER = (() => { try { const c = canvas(2, 2).getContext('2d'); c.filter = 'blur(2px)'; return c.filter === 'blur(2px)'; } catch (e) { return false; } })();

/* Candle with flickering flame; lit 0..1 grows the flame. Returns the flame position. */
function drawCandle(ctx, cx, top, t, scale = 1, lit = 1, seed = 0, bottom = H, shade = 1) {
  const bw = 108 * scale, x0 = cx - bw / 2;
  const g = ctx.createLinearGradient(x0, 0, x0 + bw, 0);
  for (let i = 0; i <= 8; i++) { const u = i / 8, sh = (0.55 + 0.45 * Math.sin(Math.PI * (0.15 + 0.7 * u))) * shade; g.addColorStop(u, rgb([236, 222, 200], sh)); }
  ctx.fillStyle = g; ctx.fillRect(x0, top, bw, bottom - top);
  oval(ctx, x0, top - 11 * scale, x0 + bw, top + 11 * scale, rgb([246, 236, 218], shade));
  oval(ctx, x0 + 28 * scale, top - 5 * scale, x0 + bw - 28 * scale, top + 5 * scale, rgb([228, 206, 172], shade));
  line(ctx, [[cx, top - 2], [cx + 1, top - 20 * scale]], 'rgb(40,30,26)', 3.5 * scale);
  let fy = top - 50 * scale;
  if (lit > 0.01) {
    const fl = flicker(t, seed), hgt = 74 * scale * lit * (0.92 + 0.4 * (fl - 1));
    const sway = (3.5 * Math.sin(t * 7.1 + seed) + 2 * Math.sin(t * 13.3 + seed)) * scale, by = top - 18 * scale;
    [[[255, 170, 70], 0.82, 1.0], [[255, 214, 130], 0.92, 0.74], [[255, 246, 214], 1, 0.46]].forEach(([col, a, sc]) => {
      const pts = [];
      for (let j = 0; j < 48; j++) { const an = TAU * j / 48, yv = Math.cos(an), wv = Math.sin(an) * Math.pow(0.5 + 0.5 * yv, 0.75) * (1 + 0.15 * yv);
        pts.push([cx + wv * 15 * scale * sc * Math.max(lit, 0.4) + sway * (1 - yv) / 2, by - (1 - yv) / 2 * hgt * sc - 8 * scale * (1 - sc)]); }
      poly(ctx, pts, rgb(col, 1, a));
    });
    fy = by - hgt * 0.4;
  }
  return [cx, fy];
}

/* ---------- on-screen text ---------- */
const TOP = 250, MAX_W = 900, MAX_QUOTE_H = 470;   // Reels/TikTok UI covers the top ~250 and bottom ~270 px
function wrapText(ctx, text, width) {
  const words = text.split(' ').filter(Boolean), lines = []; let cur = '';
  for (const w of words) { const tr = (cur + ' ' + w).trim(); if (ctx.measureText(tr).width <= width || !cur) cur = tr; else { lines.push(cur); cur = w; } }
  if (cur) lines.push(cur);
  if (lines.length >= 2 && lines[lines.length - 1].split(' ').length === 1 && lines[lines.length - 2].split(' ').length > 2) {
    const p = lines[lines.length - 2].split(' '); lines[lines.length - 2] = p.slice(0, -1).join(' '); lines[lines.length - 1] = p[p.length - 1] + ' ' + lines[lines.length - 1];
  }
  return lines;
}
function spaced(ctx, s, x, y, tracking) {   // letter-spaced, centred on x
  const ws = [...s].map(ch => ctx.measureText(ch).width), tw = ws.reduce((a, b) => a + b, 0) + tracking * (s.length - 1);
  let px = x - tw / 2; [...s].forEach((ch, i) => { ctx.fillText(ch, px, y); px += ws[i] + tracking; });
}
class TextTrack {
  constructor(card, tm, cfg) {
    this.tm = tm; this.cfg = cfg; this.kicker = kickerOf(card);
    const m = canvas(4, 4).getContext('2d'); const [setup, turn] = splitQuote(card.split || card.text);
    this.ks = 36; for (; this.ks > 22; this.ks -= 2) { m.font = `600 ${this.ks}px Cinzel`; const tr = this.ks >= 30 ? 6 : 4; if (m.measureText(this.kicker).width + tr * this.kicker.length <= MAX_W) break; }
    let size = 92, sl = [], tl = [], lh = 0;
    for (; size > 50; size -= 4) {
      m.font = `500 ${size}px 'EB Garamond'`; sl = setup ? wrapText(m, setup, MAX_W) : [];
      m.font = `italic 500 ${size}px 'EB Garamond'`; tl = turn ? wrapText(m, turn, MAX_W) : [];
      lh = size * 1.18; if ((sl.length + tl.length) * lh + (tl.length ? 14 : 0) <= MAX_QUOTE_H) break;
    }
    this.size = size; this.lh = lh; this.sl = sl; this.tl = tl;
    this.bottom = TOP + 80 + (sl.length + tl.length) * lh + (tl.length ? 14 : 0);
  }
  draw(ctx, t) {
    const tm = this.tm, cfg = this.cfg, cream = hexRgb(cfg.cream), accent = hexRgb(cfg.accent);
    const f = (t0, d = 0.7) => ease(ramp(t, t0, t0 + d));
    ctx.save(); ctx.textAlign = 'left'; ctx.textBaseline = 'alphabetic';
    ctx.shadowColor = 'rgba(14,12,30,0.65)'; ctx.shadowBlur = 22;
    const put = (a, fn) => { if (a <= 0.001) return; ctx.globalAlpha = a; fn(); };
    put(f(0.5), () => { ctx.font = `600 ${this.ks}px Cinzel`; ctx.fillStyle = rgb(accent); spaced(ctx, this.kicker, W / 2, TOP + this.ks, this.ks >= 30 ? 6 : 4); });
    let y = TOP + 80 + this.size;
    ctx.textAlign = 'center';
    this.sl.forEach((ln, i) => { const a = f(tm.tText + 0.45 * i, 0.8); put(a, () => { ctx.font = `500 ${this.size}px 'EB Garamond'`; ctx.fillStyle = rgb(cream); ctx.fillText(ln, W / 2, y + 12 * (1 - a)); }); y += this.lh; });
    y += 14;
    this.tl.forEach((ln, i) => { const a = f(tm.tTurn + 0.2 + 0.35 * i, 0.9); put(a, () => { ctx.font = `italic 500 ${this.size}px 'EB Garamond'`; ctx.fillStyle = rgb(cream); ctx.fillText(ln, W / 2, y + 12 * (1 - a)); }); y += this.lh; });
    if (cfg.endCard && cfg.brand) {
      const ey = this.bottom + 34;
      put(f(tm.tEnd, 0.8), () => { ctx.font = `700 30px Cinzel`; ctx.fillStyle = rgb(cream); ctx.shadowBlur = 16; spaced(ctx, cfg.brand, W / 2, ey + 30, 10); });
      if (cfg.tagline) put(f(tm.tEnd + 0.3, 0.8), () => { ctx.font = `italic 500 38px 'EB Garamond'`; ctx.fillStyle = rgb(cream); ctx.textAlign = 'center'; ctx.fillText(cfg.tagline, W / 2, ey + 84); });
    }
    ctx.restore();
  }
}

/* ---------- sound kit (Web Audio, rendered offline; every score is synthesised) ---------- */
class Kit {
  constructor(dur, seed) {
    this.dur = dur; this.r = rngOf(seed ^ 0x5bd1e995);
    this.oc = new OfflineAudioContext(2, Math.ceil(dur * SR), SR);
    this.bus = this.oc.createGain(); this.bus.connect(this.oc.destination);
    this.root = this.r.pick([110, 116.54, 123.47, 130.81, 146.83]);
    const n = SR * 4, b = this.oc.createBuffer(1, n, SR), d = b.getChannelData(0);
    for (let i = 0; i < n; i++) d[i] = this.r.n() * 0.5;
    this.noiseBuf = b;
  }
  /* gain automation from a function of time, sampled at `rate` Hz */
  curve(param, fn, rate = 200) {
    const n = Math.max(2, Math.ceil(this.dur * rate)), c = new Float32Array(n);
    for (let i = 0; i < n; i++) c[i] = fn(i / rate);
    param.setValueAtTime(c[0], 0); param.setValueCurveAtTime(c, 0, this.dur - 0.001);
  }
  out(pan = null) {   // a destination for a layer; pan(t) makes it drift between the speakers
    if (!pan) return this.bus;
    const p = this.oc.createStereoPanner(); this.curve(p.pan, pan, 60); p.connect(this.bus); return p;
  }
  env(a, b, c, d) { return t => { const up = clamp((t - a) / Math.max(b - a, 1e-6), 0, 1), dn = clamp((d - t) / Math.max(d - c, 1e-6), 0, 1), e = up * dn; return e * e * (3 - 2 * e); }; }
  noise(lo, hi, amp, dest = this.bus, rate = 200) {
    const s = this.oc.createBufferSource(); s.buffer = this.noiseBuf; s.loop = true; s.loopStart = this.r.u(0, 3);
    let node = s;
    if (lo > 0) { const f = this.oc.createBiquadFilter(); f.type = 'highpass'; f.frequency.value = lo; f.Q.value = 0.5; node.connect(f); node = f; const f2 = this.oc.createBiquadFilter(); f2.type = 'highpass'; f2.frequency.value = lo; f2.Q.value = 0.5; node.connect(f2); node = f2; }
    if (hi > 0) { const f = this.oc.createBiquadFilter(); f.type = 'lowpass'; f.frequency.value = hi; f.Q.value = 0.5; node.connect(f); node = f; const f2 = this.oc.createBiquadFilter(); f2.type = 'lowpass'; f2.frequency.value = hi; f2.Q.value = 0.5; node.connect(f2); node = f2; }
    const g = this.oc.createGain(); node.connect(g); g.connect(dest);
    if (typeof amp === 'function') this.curve(g.gain, amp, rate); else g.gain.value = amp;
    s.start(0, s.loopStart); return g;
  }
  tone(f, amp, dest = this.bus, type = 'sine', detune = 0) {
    const o = this.oc.createOscillator(); o.type = type; o.frequency.value = f; o.detune.value = detune;
    const g = this.oc.createGain(); o.connect(g); g.connect(dest);
    if (typeof amp === 'function') this.curve(g.gain, amp); else g.gain.value = amp;
    o.start(0); return g;
  }
  bell(t0, f, amp = 0.2, decay = 2.6, dest = this.bus) {
    if (t0 >= this.dur) return;
    [[1, 1], [2.0, 0.35], [2.76, 0.18], [5.4, 0.06]].forEach(([m, a]) => {
      const o = this.oc.createOscillator(); o.frequency.value = f * m; const g = this.oc.createGain();
      g.gain.setValueAtTime(0, 0); g.gain.setValueAtTime(0, t0); g.gain.linearRampToValueAtTime(amp * a, t0 + 0.006);
      g.gain.setTargetAtTime(0, t0 + 0.006, decay / (1 + m * 0.6)); o.connect(g); g.connect(dest); o.start(0);
    });
  }
  pluck(t0, f, amp = 0.15, decay = 0.35, dest = this.bus) {
    if (t0 >= this.dur) return;
    [[1, 1], [2, 0.3]].forEach(([m, a]) => { const o = this.oc.createOscillator(); o.frequency.value = f * m; const g = this.oc.createGain();
      g.gain.setValueAtTime(0, 0); g.gain.setValueAtTime(0, t0); g.gain.linearRampToValueAtTime(amp * a, t0 + 0.003); g.gain.setTargetAtTime(0, t0 + 0.003, decay); o.connect(g); g.connect(dest); o.start(0); });
  }
  drop(t0, f = 1400, amp = 0.12, dest = this.bus) {   // water drop: a short sine gliding down
    if (t0 >= this.dur) return;
    const o = this.oc.createOscillator(); o.frequency.setValueAtTime(f, 0); o.frequency.setValueAtTime(f, t0); o.frequency.exponentialRampToValueAtTime(f * 0.45, t0 + 0.12);
    const g = this.oc.createGain(); g.gain.setValueAtTime(0, 0); g.gain.setValueAtTime(0, t0); g.gain.linearRampToValueAtTime(amp, t0 + 0.002); g.gain.setTargetAtTime(0, t0 + 0.002, 0.06);
    o.connect(g); g.connect(dest); o.start(0);
  }
  drone(amp, env = null) {
    const r = this.root / 2, e = env || (() => 1);
    this.tone(r, t => amp * e(t)); this.tone(r * 1.5, t => 0.6 * amp * e(t)); this.tone(r * 2.007, t => 0.35 * amp * e(t));
  }
  pad(amp, env = null, bright = 1) {
    const r = this.root, e = env || (() => 1);
    [[1, 1], [1.25, 0.7], [1.5, 0.8], [2, 0.45 * bright]].forEach(([m, a]) => { this.tone(r * m, t => amp * a * 0.5 * e(t)); this.tone(r * m, t => amp * a * 0.5 * e(t), this.bus, 'sine', 5); });
  }
  burst(t0, len, lo, hi, amp, dest = this.bus) {   // shaped noise hit: splash, crash, whoosh
    if (t0 >= this.dur) return;
    const e = this.env(t0, t0 + len * 0.15, t0 + len * 0.3, t0 + len);
    this.noise(lo, hi, t => amp * e(t), dest, 400);
  }
  room(amp = 0.05) { this.noise(0, 400, amp * 1.6); }
  notes() { const r = this.root * 4; return [r, r * 9 / 8, r * 5 / 4, r * 3 / 2, r * 5 / 3, r * 2]; }

  async render() {
    const d = this.dur;   // fade in and out on the whole mix
    this.bus.gain.setValueAtTime(0, 0); this.bus.gain.linearRampToValueAtTime(1, 0.5);
    this.bus.gain.setValueAtTime(1, d - 0.6); this.bus.gain.linearRampToValueAtTime(0, d);
    const buf = await this.oc.startRendering();
    normalise(buf, -14);
    return buf;
  }
}

/* Integrated loudness (ITU-R BS.1770, K-weighted, gated), then gain to the target and a soft
   ceiling at -1.5 dBFS so every film sits at the same level on Reels/Shorts/TikTok. */
function loudness(buf) {
  const chans = [...Array(buf.numberOfChannels)].map((_, c) => buf.getChannelData(c)), n = buf.length;
  const kw = x => { // two biquads at 48 kHz: high shelf then high-pass
    const out = new Float32Array(n);
    const bq = (inp, b0, b1, b2, a1, a2) => { const o = new Float32Array(n); let x1 = 0, x2 = 0, y1 = 0, y2 = 0; for (let i = 0; i < n; i++) { const x0 = inp[i], y0 = b0 * x0 + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2; x2 = x1; x1 = x0; y2 = y1; y1 = y0; o[i] = y0; } return o; };
    const s = bq(x, 1.53512485958697, -2.69169618940638, 1.19839281085285, -1.69065929318241, 0.73248077421585);
    out.set(bq(s, 1, -2, 1, -1.99004745483398, 0.99007225036621)); return out;
  };
  const k = chans.map(kw), blk = Math.round(0.4 * SR), hop = Math.round(0.1 * SR), z = [];
  for (let s = 0; s + blk <= n; s += hop) { let sum = 0; for (const ch of k) { let e = 0; for (let i = s; i < s + blk; i++) e += ch[i] * ch[i]; sum += e / blk; } z.push(sum); }
  const L = v => -0.691 + 10 * Math.log10(v + 1e-12);
  let g = z.filter(v => L(v) > -70); if (!g.length) return -70;
  const rel = L(g.reduce((a, b) => a + b, 0) / g.length) - 10;
  g = g.filter(v => L(v) > rel); return L(g.reduce((a, b) => a + b, 0) / g.length);
}
function normalise(buf, target) {
  const lu = loudness(buf), gain = Math.pow(10, (target - lu) / 20), ceil = Math.pow(10, -1.5 / 20), knee = 0.6 * ceil;
  for (let c = 0; c < buf.numberOfChannels; c++) {
    const d = buf.getChannelData(c);
    for (let i = 0; i < d.length; i++) { let v = d[i] * gain; const a = Math.abs(v); if (a > knee) v = Math.sign(v) * (knee + (ceil - knee) * Math.tanh((a - knee) / (ceil - knee))); d[i] = v; }
  }
  return lu;
}
