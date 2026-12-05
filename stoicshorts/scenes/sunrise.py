"""Duty: before dawn the hills are dark; the sun clears the ridge and the day's work begins.
Birds set out."""
from __future__ import annotations

import math

import numpy as np

from ..config import W, H
from ..gfx import SS, ease, gauss, grid, mix, ramp, rgbf, to_image, vgradient
from .base import Scene

RIDGE = 1330.0


class Sunrise(Scene):
    name = "sunrise"
    description = "the sun clears a dark ridge; birds set out"

    def setup(self):
        r = self.rng
        self.sx = float(r.uniform(430, 650))
        self.night = vgradient([(0.0, (10, 10, 26)), (0.5, (20, 20, 46)), (0.68, (40, 34, 62)), (0.72, (52, 40, 64))])
        self.dawn = vgradient([(0.0, (18, 16, 40)), (0.42, (46, 36, 72)), (0.58, (150, 90, 86)),
                               (0.68, (236, 150, 92)), (0.72, (250, 190, 120))])
        x = np.arange(W)
        self.hills = []
        for i, (base, amp, col) in enumerate([(RIDGE - 60, 40, (58, 44, 66)), (RIDGE, 55, (34, 26, 44)),
                                              (RIDGE + 110, 70, (16, 13, 24))]):
            ph = r.uniform(0, 6.28, 3)
            y = base - amp * (0.6 * np.sin(x * 0.004 + ph[0]) + 0.3 * np.sin(x * 0.011 + ph[1])
                              + 0.1 * np.sin(x * 0.03 + ph[2]))
            self.hills.append((y, col))
        front = self.hills[2][0]
        self.tree_x = float(r.choice([r.uniform(150, 330), r.uniform(760, 930)]))
        self.tree_y = float(front[int(self.tree_x)])
        self.stars = [(r.uniform(0, W), r.uniform(800, RIDGE - 150), r.uniform(0.3, 0.8)) for _ in range(60)]
        self.birds = [(r.uniform(-0.3, 0.3), r.uniform(0, 6.28), r.uniform(0.85, 1.15)) for _ in range(3)]

    def dawn_k(self, t):
        return ease(ramp(t, 0.6, self.turn + 0.8))

    def sun_y(self, t):
        return mix(RIDGE + 110, RIDGE - 190, ease(ramp(t, self.turn - 2.4, self.turn + 1.2)))

    def frame(self, t):
        k = self.dawn_k(t)
        sy = self.sun_y(t)
        img = self.night * (1 - k) + self.dawn * k
        # keep the text band dark: blend dawn colour in mostly below y ~ 900
        _, yy = grid()
        band = np.clip((yy - 700) / 500, 0, 1)[..., None]
        img = self.night * (1 - band * k) + self.dawn * band * k
        up = ease(ramp(t, self.turn - 1.2, self.turn + 0.4))
        img = img + np.array([1.0, 0.8, 0.55], np.float32) * gauss(self.sx, sy, 260) * (0.25 + 0.5 * up)
        img *= 0.15 + 0.85 * ease(ramp(t, 0.0, 0.6))
        im = to_image(img)
        st = SS(0, 780, W, RIDGE - 780, k=1)
        for x, y, b in self.stars:
            a = int(255 * b * (1 - k))
            if a > 8:
                st.ellipse(x - 1.4, y - 1.4, x + 1.4, y + 1.4, (255, 250, 235, a))
        st.paste(im)
        # sun disc behind the hills
        s = SS(self.sx - 110, sy - 110, 220, 220)
        s.ellipse(self.sx - 70, sy - 70, self.sx + 70, sy + 70, (255, 226, 170, 255))
        s.paste(im, blur=1.2)
        # hills, back to front, rims lit as the sun clears
        for i, (y, col) in enumerate(self.hills):
            lift = 0.25 * k * (2 - i) / 2
            c = tuple(int(v * (1 + lift * 2)) for v in col) + (255,)
            hp = SS(0, RIDGE - 220, W, H - RIDGE + 220, k=1)
            hp.poly([(0, H)] + [(xi, float(y[xi])) for xi in range(0, W, 6)] + [(W - 1, float(y[-1])), (W, H)], c)
            if up > 0 and i < 2:
                rim = [(xi, float(y[xi]) + 2) for xi in range(0, W, 6)]
                hp.line(rim, (255, 200, 140, int(110 * up * (1 - i * 0.5))), 3)
            hp.paste(im)
        # a lone tree on the front hill
        tx, ty = self.tree_x, self.tree_y
        tr = SS(tx - 90, ty - 260, 180, 270)
        tr.line([(tx, ty + 4), (tx + 4, ty - 120), (tx - 2, ty - 170)], (12, 10, 18, 255), 9)
        for dx, dy, rr in [(-40, -170, 48), (30, -190, 54), (-5, -230, 50), (45, -140, 34), (-55, -130, 30)]:
            tr.ellipse(tx + dx - rr, ty + dy - rr, tx + dx + rr, ty + dy + rr, (12, 10, 18, 255))
        tr.paste(im)
        # birds set out after the turn
        if t > self.turn:
            bp = SS(0, 800, W, 500, k=3)
            for i, (dy, ph, sp) in enumerate(self.birds):
                u = (t - self.turn) * 90 * sp
                x = self.sx - 60 + u * 1.6 + i * 48
                y = RIDGE - 260 - u * 0.5 + dy * 80 + i * 22
                f = math.sin(t * 11 * sp + ph) * 9
                sz = 12
                bp.line([(x - sz, y - f), (x, y), (x + sz, y - f)], (24, 18, 30, 255), 2.6)
            bp.paste(im)
        return im

    def sound(self, kit):
        t, T = kit.t, self.turn
        n = kit.chord_notes()
        wind = kit.band(kit.noise(), 200, 1200) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.18 * t)) * 0.06
        swell = kit.pad(0.09, np.clip((t - 0.5) / (T - 0.5), 0, 1) ** 1.5 * kit.env(0, 0.1, self.dur - 1, self.dur))
        drone = kit.drone(0.07, kit.env(0, 1.5, T - 0.5, T + 1.5))
        birds = 0
        for k in range(7):
            tb = T + 0.4 + k * float(kit.rng.uniform(0.25, 0.5))
            if tb < self.dur - 0.6:
                tt = np.clip(t - tb, 0, None)
                f = 3200 + 1400 * np.sin(2 * np.pi * 9 * tt)
                birds = birds + np.sin(2 * np.pi * np.cumsum(f) / 48000) * np.exp(-tt / 0.07) * (t >= tb) * 0.05
        chime = kit.bell(T, n[4], 0.16) + kit.bell(self.tm.t_end, n[0] / 2, 0.09, 3.2)
        return kit.master(swell + drone + chime, wind + birds)
