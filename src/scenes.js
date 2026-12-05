/* ================= scenes =================
   A scene is one small film about one change, which lands at this.turn (when the quote's turn
   line appears). Scenes draw everything except text, on a 1080 x 1920 canvas, and keep their
   action below y ~ 820 so the quote band at the top stays readable. The seed varies details
   (positions, timings, musical key) so two cards on the same scene still differ. */
'use strict';
class Scene {
  constructor(tm, seed, cfg) { this.tm = tm; this.seed = seed; this.cfg = cfg; this.r = rngOf(seed); this.setup(); }
  setup() {}
  get turn() { return this.tm.tTurn; }
  get dur() { return this.tm.dur; }
  wall(ctx, k = 0.55) { const n = hexRgb(this.cfg.navy); ctx.globalCompositeOperation = 'source-over'; ctx.fillStyle = rgb(n, k); ctx.fillRect(0, 0, W, H); }
  endBells(kit, f, amp = 0.18) { const n = kit.notes(); kit.bell(this.turn, f || n[3], amp); kit.bell(this.tm.tEnd, n[0] / 2, 0.09, 3.2); }
}
const WARM = [255, 184, 107];
function lerpStops(stops, p) {
  for (let i = 1; i < stops.length; i++) if (p <= stops[i][0]) { const [p0, c0] = stops[i - 1], [p1, c1] = stops[i], u = (p - p0) / Math.max(p1 - p0, 1e-6); return c0.map((v, k) => v + (c1[k] - v) * u); }
  return stops[stops.length - 1][1];
}
function skyFill(ctx, stops, k = 1, alphaFn = null) {
  const g = ctx.createLinearGradient(0, 0, 0, H);
  for (let i = 0; i <= 40; i++) { const p = i / 40; g.addColorStop(p, rgb(lerpStops(stops, p), k, alphaFn ? clamp(alphaFn(p * H), 0, 1) : 1)); }
  ctx.fillStyle = g; ctx.fillRect(0, 0, W, H);
}

/* ---------------- fear: moth ---------------- */
const FORE = [[0, -8], [14, -20], [34, -30], [50, -31], [54, -24], [46, -12], [26, 0], [4, 2]];
const HIND = [[2, 0], [20, 2], [36, 12], [34, 26], [20, 34], [8, 28], [2, 14]];
function mothPolys(cx, cy, s, flap, rot = 0) {
  const cr = Math.cos(rot), sr = Math.sin(rot);
  const tf = (pts, side) => pts.map(([x, y]) => [cx + s * (x * flap * side * cr - y * sr), cy + s * (x * flap * side * sr + y * cr)]);
  return { wings: [tf(FORE, 1), tf(FORE, -1), tf(HIND, 1), tf(HIND, -1)],
    inner: [1, -1].map(sd => tf(FORE.map(([x, y]) => [x * 0.62 + 3, y * 0.62 - 3]), sd)),
    body: tf([[-4.5, -16], [4.5, -16], [5.5, 4], [3.5, 24], [0, 30], [-3.5, 24], [-5.5, 4]], 1),
    ant: [tf([[-2, -16], [-9, -30], [-16, -38]], 1), tf([[2, -16], [9, -30], [16, -38]], 1)] };
}
class Moth extends Scene {
  static get title() { return 'Moth'; }
  static get about() { return "a moth's huge candle-shadow shrinks into a small moth on the wall"; }
  setup() {
    this.LX = 540; this.LY = 1548; this.land = [this.r.u(500, 590), this.r.u(1010, 1100)]; this.phase = this.r.u(0, 6.28);
    this.fly0 = this.turn - 2.6; this.fly1 = this.turn;
    this.lightC = canvas(W, H); this.shC = canvas(W / 4, H / 4);
  }
  state(t) {
    const w = TAU * 0.55, LX = this.LX, LY = this.LY;
    const ox = LX + 16 * Math.sin(w * t + this.phase), oy = LY - 100 + 12 * Math.cos(w * t * 1.3 + this.phase);
    const zo = 0.872 + 0.018 * Math.sin(w * t * 0.9 + 0.6), f = 0.5 + 0.5 * Math.abs(Math.sin(TAU * 4.6 * t));
    const u = ease(ramp(t, this.fly0, this.fly1)), lift = Math.sin(Math.PI * u) * 70;
    const px = ox + (this.land[0] - ox) * u + Math.sin(Math.PI * u) * 40, py = oy + (this.land[1] - oy) * u - lift;
    const settle = ease(ramp(t, this.fly1 - 0.35, this.fly1 + 0.6));
    let flap = (0.25 + 0.75 * f) * (1 - settle) + settle;
    if (t > this.fly1 + 0.6) { const tw = this.fly1 + 2.1; flap = 1 - 0.18 * Math.max(0, Math.sin(Math.PI * ramp(t, tw, tw + 0.6))); }
    return [px, py, zo * (1 - u), flap, 0.12 * Math.sin(w * t) * (1 - u) - 0.08 * u];
  }
  drawMoth(ctx, P, light) {
    const c = (col, m = 1) => rgb(col, light * m);
    P.wings.slice(2).forEach(p => poly(ctx, p, c([214, 176, 128], 0.9)));
    P.wings.slice(0, 2).forEach(p => poly(ctx, p, c([214, 176, 128])));
    P.inner.forEach(p => poly(ctx, p, c([176, 132, 88])));
    poly(ctx, P.body, c([92, 66, 44]));
    P.ant.forEach(a => line(ctx, a, c([92, 66, 44]), 2));
  }
  draw(ctx, t) {
    const fl = flicker(t, this.seed), [mx, my, z, flap, rot] = this.state(t), LX = this.LX, LY = this.LY;
    const zs = Math.max(z, 0.012), k = 1 / (1 - zs), sx = LX + k * (mx - LX), sy = LY + k * (my - LY);
    const blur = Math.max(3.2, 2.6 * zs / (1 - zs));   // penumbra grows with distance from the wall
    this.wall(ctx);
    // candlelight, with the moth's shadow cut out of it
    const lc = this.lightC.getContext('2d'); lc.globalCompositeOperation = 'source-over'; lc.clearRect(0, 0, W, H);
    lc.fillStyle = '#000'; lc.fillRect(0, 0, W, H); light(lc, LX, LY, 640, WARM, fl, 0.92);
    const sc = this.shC.getContext('2d'); sc.clearRect(0, 0, W / 4, H / 4); sc.save();
    if (HAS_FILTER) sc.filter = `blur(${blur / 4}px)`;
    const P = mothPolys(sx / 4, sy / 4, k / 4, flap, rot);
    P.wings.forEach(p => poly(sc, p, '#000')); poly(sc, P.body, '#000'); P.ant.forEach(a => line(sc, a, '#000', Math.max(1, 1.8 * k / 4)));
    sc.restore();
    lc.save(); lc.globalCompositeOperation = 'destination-out'; lc.globalAlpha = 0.93; lc.imageSmoothingQuality = 'high';
    lc.drawImage(this.shC, 0, 0, W, H); lc.restore();
    ctx.save(); ctx.globalCompositeOperation = 'lighter'; ctx.drawImage(this.lightC, 0, 0); ctx.restore();
    texture(ctx, this.seed, 0.45); vignette(ctx);
    glow(ctx, LX, LY - 10, 55, [255, 191, 115], 0.55 * fl); glow(ctx, LX, LY, 170, [255, 191, 115], 0.19 * fl);
    fadeIn(ctx, t);
    drawCandle(ctx, 540, 1606, t, 1, 1, this.seed);
    const d = Math.hypot(mx - LX, (my - LY) * 0.92), pool = 1 / (1 + (d / 640) ** 2);
    this.drawMoth(ctx, mothPolys(mx, my, 1 + 0.32 * z, flap, rot), clamp(0.5 + 1.1 * pool * fl, 0.4, 1.15));
  }
  sound(kit) {
    const T = this.turn, f0 = this.fly0, f1 = this.fly1;
    kit.room(0.05);
    kit.drone(0.14, t => clamp(t / f0, 0, 1) * (1 - 0.65 * clamp((t - f0 - 0.8) / 2.4, 0, 1)));
    const e = kit.env(0.2, 0.9, T - 0.4, T + 0.05);
    kit.noise(900, 5000, t => { const u = ease(ramp(t, f0, f1)); return Math.abs(Math.sin(TAU * 4.6 * t)) ** 3 * (1 - u) * e(t) * 0.32; }, kit.out(t => 0.25 * Math.sin(TAU * 0.21 * t)), 400);
    for (let i = 0; i < 12; i++) kit.burst(kit.r.u(0.3, this.dur - 0.5), 0.012, 1500, 8000, 0.06);
    const n = kit.notes(); kit.bell(T, n[3], 0.2); kit.bell(T + 0.03, n[5] * 1.5, 0.07); kit.bell(this.tm.tEnd, n[0] / 2, 0.1, 3.2);
  }
}

/* ---------------- adversity: waves ---------------- */
class Waves extends Scene {
  static get title() { return 'Waves'; }
  static get about() { return 'storm waves break on a headland that stands; the sea calms'; }
  setup() {
    const r = this.r; this.HZ = 1240; this.moon = [r.u(330, 470), r.u(930, 1000)];
    this.phi = [0, 1, 2, 3].map(() => r.u(0, 6.28));
    const px = r.u(680, 760);
    this.rock = [[px - 120, H], [px - 105, 1250], [px - 70, 1170], [px - 40, 1120], [px - 10, 1060], [px + 30, 1010], [px + 70, 985], [px + 120, 1000], [px + 170, 960], [px + 230, 990], [W + 10, 1020], [W + 10, H]];
    this.faceX = px - 95; this.crashes = [];
    for (let t = 0.9; t < this.turn - 1.0; t += 1.55) this.crashes.push(t);
    this.spray = this.crashes.map(() => [...Array(220)].map(() => [r.n(), r.n(), r.n(), r.n()]));
    this.rowPhase = new Float32Array(H).map(() => r.u(0, 6.28)); this.rowSpeed = new Float32Array(H).map(() => r.u(1, 3));
  }
  calm(t) { return ease(ramp(t, this.turn - 2.6, this.turn)); }
  surface(t) {
    const a = 1 - 0.88 * this.calm(t), pts = [], p = this.phi;
    for (let x = 0; x <= W; x += 6) {
      let s = 58 * Math.sin(0.010 * x - 2.0 * t + p[0]) + 30 * Math.sin(0.024 * x - 3.1 * t + p[1]) + 12 * Math.sin(0.058 * x - 5.0 * t + p[2]);
      for (const tc of this.crashes) { const k = t - tc; if (k > -0.5 && k < 0.9) s -= Math.exp(-(((k - 0.05) / 0.25) ** 2)) * 230 * Math.exp(-(((x - this.faceX + 40) / 140) ** 2)); }
      pts.push([x, this.HZ + 10 + s * a]);
    }
    return pts;
  }
  draw(ctx, t) {
    const c = this.calm(t), storm = 1 - c, HZ = this.HZ, [mx, my] = this.moon;
    skyFill(ctx, [[0, [12, 11, 28]], [0.45, [24, 21, 48]], [0.62, [52, 40, 66]], [0.66, [84, 58, 70]], [1, [84, 58, 70]]], 0.85 + 0.3 * c);
    glow(ctx, mx, my, 110, [242, 230, 204], 0.45 * (0.45 + 0.4 * c)); glow(ctx, mx, my, 34, [242, 230, 204], 0.45 * (0.45 + 0.4 * c));
    const surf = this.surface(t), path = new Path2D();
    path.moveTo(0, H); surf.forEach(([x, y]) => path.lineTo(x, y)); path.lineTo(W, H); path.closePath();
    const g = ctx.createLinearGradient(0, HZ - 80, 0, H); g.addColorStop(0, 'rgb(16,18,38)'); g.addColorStop(1, 'rgb(6,7,18)');
    ctx.fillStyle = g; ctx.fill(path);
    ctx.save(); ctx.clip(path);
    // crest lines travelling toward the viewer with the swell
    const ca = (0.55 * storm + 0.12) * 0.3;
    for (let k = 0; k < 10; k++) {
      const pts = surf.map(([x, y]) => [x, y + (Math.PI / 2 + TAU * k + (2.2 * t) % TAU - 1.5 * Math.sin(0.008 * x + this.phi[3])) / 0.045]);
      const depth = clamp((pts[90][1] - HZ) / (H - HZ), 0, 1);
      line(ctx, pts, `rgba(200,205,225,${ca * (1 - depth)})`, 9);
    }
    // moon path: short horizontal glints, one random phase per row (no moire)
    for (let y = HZ - 200; y < H; y += 5) {
      const depth = clamp((y - HZ) / (H - HZ), 0, 1), width = 50 + 150 * storm + (y - HZ) * 0.12, ph = this.rowPhase[y], sp = this.rowSpeed[y];
      for (let x = mx - 2.2 * width; x < mx + 2.2 * width; x += 9) {
        const gl = (0.5 + 0.5 * Math.sin(ph + x * 0.045 + t * sp)) ** 4, a = Math.exp(-(((x - mx) / width) ** 2)) * gl * (0.12 + 0.55 * c) * (1 - 0.5 * depth);
        if (a > 0.02) { ctx.fillStyle = `rgba(242,230,191,${a})`; ctx.fillRect(x - 5, y, 10, 2.5); }
      }
    }
    ctx.restore();
    // foam along the surface
    const fp = new Path2D(); surf.forEach(([x, y], i) => (i ? fp.lineTo(x, y) : fp.moveTo(x, y)));
    ctx.save(); ctx.lineJoin = 'round'; ctx.strokeStyle = `rgba(209,214,230,${0.35 * storm + 0.06})`; ctx.lineWidth = 6 + 18 * storm; ctx.stroke(fp);
    ctx.strokeStyle = `rgba(225,228,240,${0.7 * storm + 0.15})`; ctx.lineWidth = 3 + 3 * storm; ctx.stroke(fp); ctx.restore();
    fadeIn(ctx, t);
    disc(ctx, mx, my, 26, `rgba(246,236,214,${(130 + 125 * c) / 255})`);
    poly(ctx, this.rock, 'rgb(18,16,32)');
    line(ctx, this.rock.slice(1, 7).map(([x, y]) => [x + 4, y + 3]), `rgba(130,116,140,${(140 + 100 * c) / 255})`, 3);
    // spray thrown up the face, falling back under gravity
    this.crashes.forEach((tc, i) => {
      const k = t - tc; if (k <= 0 || k >= 1.8) return;
      const strength = 1 - 0.88 * this.calm(tc), a = Math.max(0, 1 - k / 1.8);
      ctx.fillStyle = `rgba(232,234,242,${0.9 * a})`;
      for (const [p0, p1, p2, p3] of this.spray[i]) {
        const x = this.faceX + 14 * p2 + (-90 - 220 * Math.abs(p0)) * k, y = HZ - 20 - (520 + 420 * Math.abs(p1)) * strength * k + 500 * k * k;
        if (y < HZ + 40) { ctx.beginPath(); ctx.arc(x, y, 2.6 + 2.4 * Math.abs(p3), 0, TAU); ctx.fill(); }
      }
    });
  }
  sound(kit) {
    const T = this.turn, calm = t => { const u = clamp((t - (T - 2.6)) / 2.6, 0, 1); return u * u * (3 - 2 * u); };
    const side = kit.out(t => 0.3 * Math.sin(TAU * 0.21 * t));
    kit.noise(70, 1400, t => (0.6 + 0.4 * Math.sin(TAU * t / 1.55 - 1)) * (0.30 - 0.2 * calm(t)), side);
    this.crashes.forEach(tc => kit.burst(tc, 1.1, 250, 6000, 0.32 * (1 - calm(tc)), side));
    kit.drone(0.10, t => 1 - 0.5 * calm(t));
    kit.pad(0.07, kit.env(T - 0.3, T + 1.2, this.dur - 1, this.dur));
    this.endBells(kit, kit.notes()[2]);
  }
}

/* ---------------- time: hourglass ---------------- */
class Hourglass extends Scene {
  static get title() { return 'Hourglass'; }
  static get about() { return 'sand runs out; the hourglass turns over and runs again'; }
  setup() {
    this.CX = 540; this.CY = 1230; this.HALF = 270; this.MAXW = 138; this.NECK = 9;
    this.emptyAt = this.turn - 0.9; this.flip0 = this.turn - 0.75; this.flip1 = this.turn + 0.35;
    this.start = this.r.u(0.62, 0.78); this.tableY = this.CY + this.HALF + 46;
  }
  hw(u) { const a = Math.abs(u); if (a < 0.62) { const s = a / 0.62; return this.NECK + (this.MAXW - this.NECK) * Math.pow(s * s * (3 - 2 * s), 0.85); } if (a < 0.92) return this.MAXW; return this.MAXW - (a - 0.92) / 0.08 * 22; }
  state(t) {
    if (t < this.emptyAt) { const f = this.start * (1 - t / this.emptyAt); return [f, 1 - f, 0, true]; }
    if (t < this.flip1) return [0, 1, 180 * ease(ramp(t, this.flip0, this.flip1)), false];
    const k = Math.min((t - this.flip1 - 0.25) / 9, 1), f = 1 - Math.max(k, 0); return [f, 1 - f, 0, t > this.flip1 + 0.25];
  }
  glass(ctx, top, bottom, running) {   // drawn around (0, 0) = the neck
    const H2 = this.HALF, hw = u => this.hw(u), sand = 'rgb(222,178,110)';
    if (top > 0.002) {
      const yt = -H2 * 0.86 * Math.pow(top, 0.7), pts = [];
      for (let i = 0; i <= 40; i++) { const u = yt / H2 * (1 - i / 40); pts.push([hw(u) - 3, u * H2]); }
      const ctr = [[-(hw(yt / H2) - 3), yt], [0, yt + 10 * running], [hw(yt / H2) - 3, yt]];
      poly(ctx, [...ctr, ...pts.slice(1), ...pts.slice().reverse().map(([x, y]) => [-x, y]).slice(0, -1)], sand);
    }
    if (bottom > 0.002) {
      const hb = H2 * 0.8 * Math.pow(bottom, 0.75), base = H2 * 0.97, cone = 34 * Math.min(1, bottom * 3), us = [];
      for (let i = 0; i <= 40; i++) us.push(((base - hb) + hb * i / 40) / H2);
      const wt = hw(us[0]) - 3;
      poly(ctx, [[-wt, base - hb + cone * 0.3], [0, base - hb - cone * 0.7], [wt, base - hb + cone * 0.3], ...us.map(u => [hw(u) - 3, u * H2]), ...us.slice().reverse().map(u => [-(hw(u) - 3), u * H2])], sand);
      if (running) line(ctx, [[0, 4], [0, base - hb - cone * 0.7]], sand, 3.2);
    }
    for (const sd of [-1, 1]) { const pts = []; for (let i = 0; i <= 80; i++) { const u = -1 + 2 * i / 80; pts.push([sd * hw(u), u * H2]); } line(ctx, pts, 'rgba(236,228,214,0.6)', 3.2); }
    for (const [a, b, al] of [[-0.88, -0.55, 0.35], [0.55, 0.88, 0.27]]) { const pts = []; for (let i = 0; i <= 12; i++) { const u = a + (b - a) * i / 12; pts.push([-hw(u) * 0.62, u * H2]); } line(ctx, pts, `rgba(255,250,240,${al})`, 7); }
    const wood = 'rgb(74,48,34)', hi = 'rgb(120,84,58)';
    for (const sy of [-1, 1]) { const y = sy * (H2 + 16); ctx.fillStyle = wood; ctx.fillRect(-190, y - 16, 380, 32); line(ctx, [[-186, y - 13 * sy], [186, y - 13 * sy]], hi, 3); }
    for (const px of [-170, 170]) { line(ctx, [[px, -H2], [px, H2]], wood, 12); line(ctx, [[px - 3, -H2], [px - 3, H2]], hi, 3); }
  }
  draw(ctx, t) {
    const [top, bottom, ang, running] = this.state(t), lamp = 1 + 0.12 * ease(ramp(t, this.turn, this.turn + 1));
    this.wall(ctx, 0.5); light(ctx, this.CX, this.CY - 60, 520, [255, 194, 122], lamp, 0.9);
    texture(ctx, this.seed, 0.4); vignette(ctx, 0.5, 0.62); fadeIn(ctx, t);
    ctx.fillStyle = 'rgb(34,24,26)'; ctx.fillRect(0, this.tableY, W, H - this.tableY); line(ctx, [[0, this.tableY + 1], [W, this.tableY + 1]], 'rgb(96,70,56)', 3);
    const lift = Math.sin(Math.PI * ramp(t, this.flip0, this.flip1));
    ctx.save(); if (HAS_FILTER) ctx.filter = 'blur(6px)'; oval(ctx, this.CX - 200 + lift * 40, this.tableY - 8, this.CX + 200 - lift * 40, this.tableY + 14, `rgba(0,0,0,${(120 - lift * 40) / 255})`); ctx.restore();
    ctx.save(); ctx.translate(this.CX, this.CY - lift * 60); ctx.rotate(ang * Math.PI / 180); this.glass(ctx, top, bottom, running); ctx.restore();
  }
  sound(kit) {
    const T = this.turn, r1 = kit.env(0.3, 0.8, this.emptyAt - 0.4, this.emptyAt), r2 = kit.env(this.flip1 + 0.25, this.flip1 + 1, this.dur - 1, this.dur);
    kit.noise(3500, 9000, t => (r1(t) + 0.6 * r2(t)) * 0.07, kit.out(t => 0.2 * Math.sin(TAU * 0.3 * t)));
    kit.room(0.045); kit.burst(this.flip0, this.flip1 - this.flip0, 200, 2500, 0.12);
    kit.pluck(this.flip1, 140, 0.25, 0.08); kit.burst(this.flip1, 0.06, 300, 2000, 0.12);
    kit.drone(0.08, kit.env(0, 2, T - 0.5, T + 0.5)); kit.pad(0.07, kit.env(T, T + 1.5, this.dur - 1, this.dur));
    const n = kit.notes(); kit.bell(T + 0.1, n[4], 0.16); kit.bell(this.tm.tEnd, n[0] / 2, 0.09, 3.2);
  }
}

/* ---------------- anger / stillness: moon pond ---------------- */
class Moonpond extends Scene {
  static get title() { return 'Moon pond'; }
  static get about() { return "a thrown stone shatters the moon's reflection; the water stills and it is whole"; }
  setup() {
    const r = this.r, HZ = this.HZ = 1190; this.moon = [r.u(430, 650), r.u(975, 1030)];
    const sky = canvas(W, HZ), s = sky.getContext('2d');
    skyFill(s, [[0, [10, 10, 26]], [0.5, [22, 22, 50]], [0.62, [40, 38, 70]], [1, [40, 38, 70]]]);
    glow(s, this.moon[0], this.moon[1], 140, [230, 230, 217], 0.35); glow(s, this.moon[0], this.moon[1], 46, [230, 230, 217], 0.5);
    for (let i = 0; i < 70; i++) { const x = r.u(0, W), y = r.u(820, HZ - 40); if (Math.hypot(x - this.moon[0], y - this.moon[1]) > 120) disc(s, x, y, 1.3, `rgba(255,250,235,${r.u(0.25, 0.7)})`); }
    disc(s, this.moon[0], this.moon[1], 32, 'rgb(248,240,220)');
    const a = r.u(0, 6), b = r.u(0, 6), tl = [[0, HZ + 2]]; let jag = 0;
    for (let x = 0; x <= W; x += 4) { jag = (jag + Math.abs(r.n())) % 9; tl.push([x, HZ - 26 - 22 * Math.sin(x * 0.011 + a) - 14 * Math.sin(x * 0.037 + b) - jag * 1.5]); }
    tl.push([W, HZ + 2]); poly(s, tl, 'rgb(8,8,18)');
    this.sky = sky;
    // half-resolution reflection source: rows above the horizon, mirrored, cooler
    this.ww = W / 2; this.wh = (H - HZ) / 2;
    const half = canvas(W / 2, HZ / 2), hc = half.getContext('2d'); hc.drawImage(sky, 0, 0, W / 2, HZ / 2);
    this.src = hc.getImageData(0, 0, W / 2, HZ / 2).data; this.srcH = HZ / 2;
    this.water = canvas(this.ww, this.wh); this.wctx = this.water.getContext('2d'); this.img = this.wctx.createImageData(this.ww, this.wh);
    this.tDrop = 1.7; this.impact = [r.u(this.moon[0] - 90, this.moon[0] + 90), r.u(1385, 1450)];
    this.splash = [...Array(60)].map(() => [r.n(), r.n(), r.n()]);
  }
  amp(t) { if (t < this.tDrop) return 0; const k = t - this.tDrop; return Math.exp(-k / ((this.turn - this.tDrop) / 2.2)) * (1 - ease(ramp(t, this.turn - 1.2, this.turn))); }
  draw(ctx, t) {
    const A = this.amp(t), [ix, iy] = this.impact, k = Math.max(t - this.tDrop, 0), HZ = this.HZ, front = 520 * k + 30;
    ctx.drawImage(this.sky, 0, 0);
    const d = this.img.data, src = this.src, sw = this.ww, sh = this.srcH;
    for (let j = 0; j < this.wh; j++) {
      const y = HZ + 2 * j, depth = (y - HZ) / (H - HZ), fade = 0.95 - 0.5 * depth, calm = 1.4 * Math.sin(y * 0.06 + t * 1.7) * Math.exp(-(y - HZ) / 500), ry = (y - iy) * 3.4;
      for (let i = 0; i < sw; i++) {
        const x = 2 * i; let dx = calm, dy = 0, ring = 0;
        if (A > 0.002) { const rr = Math.hypot(x - ix, ry); if (rr < front) { ring = Math.sin(0.075 * rr - 9 * k) * Math.exp(-rr / 700) * clamp((front - rr) / 60, 0, 1); dx += A * 34 * ring; dy = A * 46 * ring; } }
        const sx = clamp(((x + dx) / 2) | 0, 0, sw - 1), sy = clamp(sh - 1 - (((y - HZ + dy) / 2) | 0), 0, sh - 1), si = (sy * sw + sx) * 4, o = (j * sw + i) * 4;
        const hl = A * 0.18 * Math.max(ring, 0) * 255;
        d[o] = src[si] * 0.85 * fade + hl * 0.8; d[o + 1] = src[si + 1] * 0.88 * fade + hl * 0.8; d[o + 2] = src[si + 2] * 0.98 * fade + hl * 0.9; d[o + 3] = 255;
      }
    }
    this.wctx.putImageData(this.img, 0, 0);
    ctx.imageSmoothingEnabled = true; ctx.drawImage(this.water, 0, HZ, W, H - HZ);
    ctx.fillStyle = 'rgba(0,0,0,0.4)'; ctx.fillRect(0, HZ, W, 2);
    fadeIn(ctx, t);
    if (t > this.tDrop - 0.45 && t < this.tDrop) {
      const u = ramp(t, this.tDrop - 0.45, this.tDrop); oval(ctx, ix - 160 + 160 * u - 8, 830 + (iy - 830) * u * u - 6, ix - 160 + 160 * u + 8, 830 + (iy - 830) * u * u + 6, 'rgb(24,22,30)');
    }
    if (t >= this.tDrop && t < this.tDrop + 0.9) {
      const kk = t - this.tDrop; ctx.fillStyle = `rgba(210,214,230,${0.86 * (1 - kk / 0.9)})`;
      for (const [a, b, c] of this.splash) { const x = ix + a * 88 * kk, y = iy - (220 + 120 * Math.abs(b)) * kk + 700 * kk * kk; if (y < iy) { ctx.beginPath(); ctx.arc(x, y, 2 + Math.abs(c), 0, TAU); ctx.fill(); } }
    }
  }
  sound(kit) {
    const T = this.turn, td = this.tDrop;
    kit.tone(4300, t => (Math.sin(TAU * 22 * t) > 0.6 && Math.sin(TAU * 0.9 * t + 1) > 0.2 ? 0.02 : 0), kit.out(() => 0.5));
    kit.room(0.04); kit.burst(td, 0.5, 300, 6000, 0.35); kit.drop(td, 900, 0.2);
    const e = kit.env(td, td + 0.2, td + 0.6, T);
    kit.noise(150, 1500, t => (Math.sin(TAU * 2.2 * t) * 0.5 + 0.5) * e(t) * 0.12, kit.out(t => -0.3 * Math.sin(TAU * 0.3 * t)));
    kit.drone(0.08, kit.env(td, td + 0.4, T - 1, T)); kit.pad(0.07, kit.env(T - 0.5, T + 1.2, this.dur - 1, this.dur));
    this.endBells(kit);
  }
}

/* ---------------- habit: sprout ---------------- */
class Sprout extends Scene {
  static get title() { return 'Sprout'; }
  static get about() { return 'drop by drop a seed grows into a flowering plant'; }
  setup() {
    this.SOIL = 1560; this.cx = this.r.u(500, 580); this.sway = this.r.u(0, 6.28); this.lean = this.r.u(-0.12, 0.12);
    this.drops = [...Array(6)].map((_, i) => 1.1 + (this.turn - 0.9 - 1.1) * i / 5);
  }
  growth(t) { return this.drops.reduce((g, td) => g + ease(ramp(t, td + 0.05, td + 0.7)) / this.drops.length, 0); }
  plant(ctx, t, g) {
    const cx = this.cx, base = this.SOIL, hgt = 30 + 430 * g, sw = Math.sin(t * 1.3 + this.sway) * 10 * g;
    const top = [cx + this.lean * hgt + sw, base - hgt];
    const stem = bezier([cx, base], [cx, base - hgt * 0.4], [top[0] - this.lean * hgt * 0.3, base - hgt * 0.7], top, 30);
    const green = 'rgb(110,150,92)', dark = 'rgb(70,104,64)';
    line(ctx, stem, dark, 8 * (0.5 + 0.5 * g)); line(ctx, stem, green, 5 * (0.5 + 0.5 * g));
    [[0.12, 0.25, 70], [0.4, 0.5, 92], [0.68, 0.72, 78]].forEach(([th, at, size], i) => {
      const k = ease(ramp(g, th, th + 0.22)); if (k <= 0) return; const p = stem[Math.round(at * 30)];
      for (const side of [-1, 1]) {
        const L = size * k, ang = (side > 0 ? 0.55 : Math.PI - 0.55) + 0.25 * (1 - k) * side + 0.06 * Math.sin(t * 1.6 + i + side);
        const tip = [p[0] + Math.cos(ang) * L, p[1] - Math.sin(ang) * L * 0.75], mid = [(p[0] + tip[0]) / 2, (p[1] + tip[1]) / 2];
        let nx = -(tip[1] - p[1]), ny = tip[0] - p[0]; const nl = Math.hypot(nx, ny) || 1, wv = 0.32 * L; nx /= nl; ny /= nl;
        const c1 = [mid[0] + nx * wv, mid[1] + ny * wv], c2 = [mid[0] - nx * wv, mid[1] - ny * wv];
        poly(ctx, [...bezier(p, c1, c1, tip, 12), ...bezier(tip, c2, c2, p, 12)], side > 0 ? green : 'rgb(100,140,84)');
        line(ctx, [p, tip], dark, 1.5);
      }
    });
    const b = ease(ramp(t, this.turn - 0.5, this.turn + 0.5)), bud = ease(ramp(g, 0.85, 1)), [x, y] = top;
    if (bud > 0) {
      if (b > 0) {
        const col = rgb(hexRgb(this.cfg.accent));
        for (let j = 0; j < 6; j++) { const a = j / 6 * TAU + 0.3 + Math.sin(t) * 0.04, L = 10 + 34 * b; disc(ctx, x + Math.cos(a) * L * 0.6, y + Math.sin(a) * L * 0.6 - 4, L * 0.45, col); }
        oval(ctx, x - 9 - 4 * b, y - 13 - 4 * b, x + 9 + 4 * b, y + 5 + 4 * b, 'rgb(240,200,110)');
      } else { const rr = 12 * bud; oval(ctx, x - rr * 0.7, y - rr * 1.3, x + rr * 0.7, y + rr * 0.3, 'rgb(150,110,80)'); }
    }
  }
  draw(ctx, t) {
    const g = this.growth(t), warm = 0.55 + 0.5 * g + 0.25 * ease(ramp(t, this.turn - 0.5, this.turn + 0.8)), S = this.SOIL, cx = this.cx;
    skyFill(ctx, [[0, [14, 13, 30]], [0.55, [30, 26, 52]], [0.8, [48, 36, 54]], [1, [48, 36, 54]]]);
    light(ctx, cx, S - 380, 600, [255, 199, 128], 0.55 * warm, 0.9);
    texture(ctx, this.seed, 0.4); vignette(ctx, 0.45, 0.6); fadeIn(ctx, t);
    const mound = [[0, S + 40]]; for (let x = 0; x <= W; x += 30) mound.push([x, S + 30 * ((x - cx) / 540) ** 2 - 6]); mound.push([W, S + 40], [W, H], [0, H]);
    poly(ctx, mound, 'rgb(52,36,30)');
    const wet = this.drops.reduce((s, td) => s + (t > td ? Math.exp(-(t - td) / 1.2) : 0), 0);
    oval(ctx, cx - 70, S - 10, cx + 70, S + 16, `rgba(34,22,20,${Math.min(1, 0.55 * wet)})`);
    this.plant(ctx, t, g);
    for (const td of this.drops) {
      if (t > td - 0.55 && t < td) {
        const u = ramp(t, td - 0.55, td), y = 840 + (S - 840) * u * u, x = cx + 26, pts = [[x, y - 26]];
        for (let i = 0; i < 16; i++) { const a = -0.4 + (Math.PI + 0.8) * i / 15; pts.push([x + 9 * Math.cos(a), y + 9 * Math.sin(a)]); }
        poly(ctx, pts, 'rgba(190,214,236,0.9)');
      }
      if (t >= td && t < td + 0.35) {
        const k = ramp(t, td, td + 0.35); ctx.fillStyle = `rgba(190,214,236,${0.86 * (1 - k)})`;
        for (let j = 0; j < 6; j++) { const a = Math.PI * (0.15 + 0.7 * j / 5); ctx.beginPath(); ctx.arc(cx + 26 + Math.cos(a) * 40 * k, S - 6 - Math.sin(a) * 34 * k + 60 * k * k, 3, 0, TAU); ctx.fill(); }
      }
    }
  }
  sound(kit) {
    const T = this.turn, n = kit.notes(), side = kit.out(t => 0.25 * Math.sin(TAU * 0.25 * t));
    this.drops.forEach((td, i) => { kit.drop(td, 1500 + 120 * i, 0.16, side); kit.pluck(td + 0.02, n[i % n.length], 0.07, 0.6, side); });
    kit.room(0.04);
    const d0 = this.drops[0], e1 = kit.env(T, T + 1, this.dur - 1, this.dur), e2 = kit.env(0.5, 2, this.dur - 1, this.dur);
    kit.pad(0.08, t => (clamp((t - d0) / (T - d0), 0, 1) * 0.6 + 0.4 * e1(t)) * e2(t));
    kit.bell(T, n[5], 0.16); kit.bell(T + 0.12, n[3], 0.1); kit.bell(this.tm.tEnd, n[0] / 2, 0.09, 3.2);
  }
}

/* ---------------- others: candles ---------------- */
class Candles extends Scene {
  static get title() { return 'Candles'; }
  static get about() { return 'one candle lights the next until the room is full of light'; }
  setup() {
    const r = this.r, xs = [540, 372, 708, 214, 866];
    this.c = xs.map((x, i) => { const back = i >= 3, mid = i === 1 || i === 2, scale = back ? 0.72 : mid ? 0.86 : 1;
      return { x: x + r.u(-12, 12), top: (back ? 1470 : mid ? 1520 : 1590) + r.u(-18, 18), scale, bottom: back ? 1700 : mid ? 1800 : H }; });
    this.lightAt = { 0: -1 }; this.embers = []; const src = { 1: 0, 2: 0, 3: 1, 4: 2 };
    [1, 2, 3, 4].forEach((i, k) => { const tl = 1.6 + (this.turn - 0.25 - 1.6) * k / 3; this.lightAt[i] = tl; this.embers.push([src[i], i, tl - 0.55, tl]); });
    this.flames = this.c.map(c => [c.x, c.top - 50 * c.scale]);
  }
  lit(i, t) { return ease(ramp(t, this.lightAt[i], this.lightAt[i] + 0.35)); }
  draw(ctx, t) {
    this.wall(ctx, 0.5);
    const lits = this.c.map((_, i) => this.lit(i, t));
    lits.forEach((l, i) => { if (l > 0) { const f = flicker(t, this.seed + i); light(ctx, this.flames[i][0], this.flames[i][1], 520 * this.c[i].scale, WARM, 0.34 * l * f, 0.9); } });
    texture(ctx, this.seed, 0.45); vignette(ctx, 0.5, 0.62);
    lits.forEach((l, i) => { if (l > 0) glow(ctx, this.flames[i][0], this.flames[i][1], 50 * this.c[i].scale, [255, 191, 115], 0.5 * l * flicker(t, this.seed + i)); });
    fadeIn(ctx, t);
    ctx.fillStyle = 'rgb(26,20,26)'; ctx.fillRect(0, 1700, W, H - 1700);
    const count = lits.reduce((a, b) => a + b, 0);
    for (const i of [3, 4, 1, 2, 0]) { const c = this.c[i]; drawCandle(ctx, c.x, c.top, t, c.scale, lits[i], this.seed + i, c.bottom, clamp(0.6 + 0.1 * count + 0.2 * lits[i], 0.55, 1)); }
    for (const [a, b, t0, t1] of this.embers) {
      if (t <= t0 || t >= t1) continue;
      const u = ease(ramp(t, t0, t1)), [ax, ay] = this.flames[a], [bx, by] = this.flames[b], x = ax + (bx - ax) * u, y = ay + (by - ay) * u - Math.sin(Math.PI * u) * 90;
      glow(ctx, x, y, 12, [255, 190, 100], 0.6); disc(ctx, x, y, 5, 'rgb(255,236,190)');
    }
  }
  sound(kit) {
    const T = this.turn, n = kit.notes(), side = kit.out(t => 0.3 * Math.sin(TAU * 0.2 * t));
    this.embers.forEach(([a, b, t0, t1], k) => { kit.burst(t1 - 0.05, 0.4, 500, 3500, 0.10, side); kit.pluck(t1, n[Math.min(k + 1, 5)], 0.09, 0.9, side); });
    kit.room(0.045);
    const e = kit.env(0.4, 1.5, this.dur - 1, this.dur), lit = Object.values(this.lightAt).filter(v => v > 0);
    kit.pad(0.05, t => (0.3 + lit.reduce((s, v) => s + clamp((t - v) / 0.4, 0, 1), 0) / 4) * e(t));
    this.endBells(kit, null, 0.16);
  }
}

/* ---------------- duty: sunrise ---------------- */
class Sunrise extends Scene {
  static get title() { return 'Sunrise'; }
  static get about() { return 'the sun clears a dark ridge; birds set out'; }
  setup() {
    const r = this.r, RG = this.RIDGE = 1330; this.sx = r.u(430, 650);
    this.hills = [[RG - 60, 40, [58, 44, 66]], [RG, 55, [34, 26, 44]], [RG + 110, 70, [16, 13, 24]]].map(([b, a, col]) => {
      const p = [r.u(0, 6.28), r.u(0, 6.28), r.u(0, 6.28)], ys = [];
      for (let x = 0; x <= W; x += 6) ys.push([x, b - a * (0.6 * Math.sin(x * 0.004 + p[0]) + 0.3 * Math.sin(x * 0.011 + p[1]) + 0.1 * Math.sin(x * 0.03 + p[2]))]);
      return [ys, col];
    });
    this.treeX = r.next() < 0.5 ? r.u(150, 330) : r.u(760, 930);
    const fr = this.hills[2][0]; this.treeY = fr[Math.round(this.treeX / 6)][1];
    this.stars = [...Array(60)].map(() => [r.u(0, W), r.u(800, RG - 150), r.u(0.3, 0.8)]);
    this.birds = [...Array(3)].map(() => [r.u(-0.3, 0.3), r.u(0, 6.28), r.u(0.85, 1.15)]);
  }
  draw(ctx, t) {
    const k = ease(ramp(t, 0.6, this.turn + 0.8)), up = ease(ramp(t, this.turn - 1.2, this.turn + 0.4));
    const sy = mix(this.RIDGE + 110, this.RIDGE - 190, ease(ramp(t, this.turn - 2.4, this.turn + 1.2)));
    skyFill(ctx, [[0, [10, 10, 26]], [0.5, [20, 20, 46]], [0.68, [40, 34, 62]], [0.72, [52, 40, 64]], [1, [52, 40, 64]]]);
    skyFill(ctx, [[0, [18, 16, 40]], [0.42, [46, 36, 72]], [0.58, [150, 90, 86]], [0.68, [236, 150, 92]], [0.72, [250, 190, 120]], [1, [250, 190, 120]]], 1, y => k * clamp((y - 700) / 500, 0, 1));
    glow(ctx, this.sx, sy, 260, [255, 204, 140], 0.25 + 0.5 * up);
    fadeIn(ctx, t);
    for (const [x, y, b] of this.stars) { const a = b * (1 - k); if (a > 0.03) disc(ctx, x, y, 1.4, `rgba(255,250,235,${a})`); }
    ctx.save(); ctx.shadowColor = 'rgba(255,226,170,0.8)'; ctx.shadowBlur = 24; disc(ctx, this.sx, sy, 70, 'rgb(255,226,170)'); ctx.restore();
    this.hills.forEach(([ys, col], i) => {
      const lift = 0.25 * k * (2 - i) / 2; poly(ctx, [[0, H], ...ys, [W, H]], rgb(col, 1 + lift * 2));
      if (up > 0 && i < 2) line(ctx, ys.map(([x, y]) => [x, y + 2]), `rgba(255,200,140,${0.43 * up * (1 - i * 0.5)})`, 3);
    });
    const tx = this.treeX, ty = this.treeY, dark = 'rgb(12,10,18)';
    line(ctx, [[tx, ty + 4], [tx + 4, ty - 120], [tx - 2, ty - 170]], dark, 9);
    for (const [dx, dy, rr] of [[-40, -170, 48], [30, -190, 54], [-5, -230, 50], [45, -140, 34], [-55, -130, 30], [10, -150, 40], [-30, -210, 36]]) disc(ctx, tx + dx, ty + dy, rr, dark);
    if (t > this.turn) this.birds.forEach(([dy, ph, sp], i) => {
      const u = (t - this.turn) * 90 * sp, x = this.sx - 60 + u * 1.6 + i * 48, y = this.RIDGE - 260 - u * 0.5 + dy * 80 + i * 22, f = Math.sin(t * 11 * sp + ph) * 9;
      line(ctx, [[x - 12, y - f], [x, y], [x + 12, y - f]], 'rgb(24,18,30)', 2.6);
    });
  }
  sound(kit) {
    const T = this.turn, n = kit.notes();
    kit.noise(200, 1200, t => (0.5 + 0.5 * Math.sin(TAU * 0.18 * t)) * 0.06, kit.out(t => 0.4 * Math.sin(TAU * 0.13 * t)));
    const e = kit.env(0, 0.1, this.dur - 1, this.dur);
    kit.pad(0.09, t => Math.pow(clamp((t - 0.5) / (T - 0.5), 0, 1), 1.5) * e(t));
    kit.drone(0.07, kit.env(0, 1.5, T - 0.5, T + 1.5));
    const birds = kit.out(() => 0.35);
    for (let i = 0; i < 7; i++) {
      const tb = T + 0.4 + i * kit.r.u(0.25, 0.5); if (tb > this.dur - 0.6) break;
      const o = kit.oc.createOscillator(), g = kit.oc.createGain(); o.frequency.setValueAtTime(3200, 0);
      for (let j = 0; j < 8; j++) o.frequency.setValueAtTime(3200 + 1400 * Math.sin(TAU * 9 * j / 60), tb + j / 60);
      g.gain.setValueAtTime(0, 0); g.gain.setValueAtTime(0, tb); g.gain.linearRampToValueAtTime(0.05, tb + 0.004); g.gain.setTargetAtTime(0, tb + 0.004, 0.07);
      o.connect(g); g.connect(birds); o.start(0);
    }
    kit.bell(T, n[4], 0.16); kit.bell(this.tm.tEnd, n[0] / 2, 0.09, 3.2);
  }
}

/* ---------------- control: sail ---------------- */
class Sail extends Scene {
  static get title() { return 'Sail'; }
  static get about() { return 'a stalled boat trims its sail, the sail fills, and it glides away'; }
  setup() {
    const r = this.r; this.HZ = 1240; this.sun = [r.u(700, 860), this.HZ - 30];
    this.trim0 = this.turn - 2.2; this.trim1 = this.turn - 1; this.x0 = r.u(300, 360);
    this.gusts = [...Array(14)].map(() => [r.next(), r.next(), r.next()]);
    this.rowPhase = new Float32Array(H).map(() => r.u(0, 6.28)); this.rowSpeed = new Float32Array(H).map(() => r.u(0.8, 2.4));
  }
  boatX(t) { if (t < this.trim1) return this.x0 + 6 * Math.sin(t * 1.3); const k = t - this.trim1; return this.x0 + 6 * Math.sin(this.trim1 * 1.3) + 44 * k * k / (1 + 0.5 * k); }
  draw(ctx, t) {
    const trim = ease(ramp(t, this.trim0, this.trim1)), HZ = this.HZ, [sx] = this.sun;
    skyFill(ctx, [[0, [12, 11, 30]], [0.45, [26, 22, 52]], [0.6, [74, 52, 78]], [0.645, [150, 90, 80]], [1, [150, 90, 80]]]);
    glow(ctx, sx, this.sun[1], 160, [255, 178, 115], 0.45);
    const g = ctx.createLinearGradient(0, HZ, 0, H); g.addColorStop(0, 'rgb(22,20,44)'); g.addColorStop(1, 'rgb(8,8,20)'); ctx.fillStyle = g; ctx.fillRect(0, HZ, W, H - HZ);
    for (let y = HZ + 2; y < H; y += 5) {
      const depth = (y - HZ) / (H - HZ), width = 60 + (y - HZ) * 0.3, ph = this.rowPhase[y], sp = this.rowSpeed[y];
      for (let x = sx - 2.2 * width; x < sx + 2.2 * width; x += 9) {
        const a = Math.exp(-(((x - sx) / width) ** 2)) * (0.5 + 0.5 * Math.sin(ph + x * 0.04 + t * sp)) ** 4 * 0.6 * (1 - 0.6 * depth);
        if (a > 0.02) { ctx.fillStyle = `rgba(255,184,115,${a})`; ctx.fillRect(x - 5, y, 10, 2.5); }
      }
    }
    fadeIn(ctx, t);
    for (const [a, b, c] of this.gusts) { const x = ((a * W + t * (260 + 140 * b)) % (W + 400)) - 200, y = 900 + c * 420; line(ctx, [[x, y], [x + 90 + 60 * b, y - 4]], 'rgba(230,220,230,0.2)', 2); }
    const bx = this.boatX(t), roll = Math.sin(t * 1.9) * (0.06 * (1 - trim) + 0.02) - 0.07 * trim, by = HZ + 120 + Math.sin(t * 1.9 + 0.8) * 5;
    const cr = Math.cos(roll), sr = Math.sin(roll), R = (x, y) => [bx + x * cr - y * sr, by + x * sr + y * cr];
    if (t > this.trim1) { const k = Math.min(1, (t - this.trim1) / 1.5); for (let j = 0; j < 4; j++) { const L = (60 + 50 * j) * k; line(ctx, [R(-120 - L, 18 + j * 5), R(-110, 14)], `rgba(200,190,210,${(90 - 18 * j) / 255})`, 2); } }
    poly(ctx, [R(-120, 0), R(120, 0), R(92, 34), R(-96, 34)], 'rgb(20,16,26)');
    line(ctx, [R(-120, 0), R(120, 0)], 'rgb(90,70,70)', 3); line(ctx, [R(0, 0), R(0, -330)], 'rgb(30,24,30)', 6);
    const flap = (Math.sin(t * 14) * 26 + Math.sin(t * 23) * 9) * (1 - trim), swing = mix(-0.55, 0, trim), foot = 150 * Math.cos(swing), belly = mix(flap, 46, trim), pts = [];
    for (let i = 0; i <= 20; i++) { const u = i / 20, bulge = belly * Math.sin(Math.PI * u) * (1 - u * 0.3); pts.push(R(foot * u + bulge * 0.6, -320 * (1 - u) - 12 + Math.abs(bulge) * 0.1)); }
    const sh = mix(196, 236, trim); poly(ctx, [R(0, -322), ...pts, R(0, -12)], rgb([sh, sh * 0.95, sh * 0.88]));
    line(ctx, [R(0, -12), R(foot, -12)], 'rgb(40,30,34)', 4);
    ctx.save(); if (HAS_FILTER) ctx.filter = 'blur(3px)'; poly(ctx, [[bx - 110, by + 36], [bx + 110, by + 36], [bx + 80, by + 70], [bx - 80, by + 70]], 'rgba(10,8,16,0.47)'); ctx.restore();
  }
  sound(kit) {
    const T = this.turn, trim = t => clamp((t - this.trim0) / (this.trim1 - this.trim0), 0, 1), side = kit.out(t => 0.3 * Math.sin(TAU * 0.17 * t));
    kit.noise(250, 2500, t => (0.55 + 0.45 * Math.sin(TAU * 0.35 * t + 1)) * 0.12, side);
    kit.noise(600, 4000, t => Math.abs(Math.sin(TAU * 7 * t)) ** 4 * (1 - trim(t)) * 0.18, side, 400);
    kit.burst(this.trim1 - 0.1, 0.5, 60, 600, 0.35);
    const e = kit.env(this.trim1, this.trim1 + 1.5, this.dur - 1, this.dur); kit.noise(300, 3000, t => e(t) * 0.07, side);
    kit.drone(0.07, kit.env(0, 1.5, this.trim1, T + 0.5)); kit.pad(0.07, kit.env(T - 0.3, T + 1.2, this.dur - 1, this.dur));
    this.endBells(kit, null, 0.16);
  }
}

const SCENES = { moth: Moth, waves: Waves, hourglass: Hourglass, moonpond: Moonpond, sprout: Sprout, candles: Candles, sunrise: Sunrise, sail: Sail };

/* One quote's film: draws any frame and renders its score. */
class Film {
  constructor(card, cfg, sceneName) {
    this.card = card; this.cfg = cfg; this.sceneName = sceneName || chooseScene(card, SCENES);
    const words = String(card.split || card.text).replace(/\|/g, ' ').split(/\s+/).filter(Boolean).length;
    this.tm = timingFor(words, cfg.minSec || 10, cfg.maxSec || 15);
    this.scene = new SCENES[this.sceneName](this.tm, hashStr(card.id), cfg);
    this.text = new TextTrack(card, this.tm, cfg);
  }
  frame(ctx, t) {
    ctx.save(); ctx.globalAlpha = 1; ctx.globalCompositeOperation = 'source-over';
    this.scene.draw(ctx, t); ctx.restore();
    ctx.save(); this.text.draw(ctx, t); ctx.restore();
    const end = ramp(t, this.tm.dur - 0.45, this.tm.dur);
    if (end > 0) { ctx.fillStyle = `rgba(0,0,0,${ease(end) * 0.85})`; ctx.fillRect(0, 0, W, H); }
  }
  async sound() { const kit = new Kit(this.tm.dur, hashStr(this.card.id)); this.scene.sound(kit); return kit.render(); }
}
