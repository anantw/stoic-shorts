"""Others: one candle lights the next, and that one the next. Each loses nothing; the room
fills with light."""
from __future__ import annotations

import math

import numpy as np

from ..config import W, H
from ..gfx import SS, draw_candle, ease, flicker, gauss, radial, ramp, rgbf, texture, to_image, vignette
from .base import Scene


class Candles(Scene):
    name = "candles"
    description = "one candle lights the next until the room is full of light"

    def setup(self):
        r = self.rng
        # five candles; back ones higher and smaller. Lighting spreads from the first.
        xs = [540, 372, 708, 214, 866]
        self.c = []
        for i, x in enumerate(xs):
            back = i in (3, 4)
            mid = i in (1, 2)
            scale = 0.72 if back else (0.86 if mid else 1.0)
            top = (1470 if back else 1520 if mid else 1590) + float(r.uniform(-18, 18))
            bottom = 1700 if back else 1800 if mid else H
            self.c.append(dict(x=x + float(r.uniform(-12, 12)), top=top, scale=scale, bottom=bottom))
        self.order = [0, 1, 2, 3, 4]
        steps = len(self.order) - 1
        self.light_at = {0: -1.0}
        times = np.linspace(1.6, self.turn - 0.25, steps)
        self.embers = []
        src_of = {1: 0, 2: 0, 3: 1, 4: 2}
        for i, tl in zip(self.order[1:], times):
            self.light_at[i] = float(tl)
            self.embers.append((src_of[i], i, float(tl) - 0.55, float(tl)))
        self.flames = {i: (c["x"], c["top"] - 50 * c["scale"]) for i, c in enumerate(self.c)}
        self.pools = {i: radial(fx, fy, 520 * self.c[i]["scale"], 0.9) for i, (fx, fy) in self.flames.items()}
        self.glows = {i: gauss(fx, fy, 50 * self.c[i]["scale"]) for i, (fx, fy) in self.flames.items()}
        self.tex = texture(self.seed)
        self.vign = vignette(0.5, 0.62)
        self.ambient = rgbf(self.cfg.navy) * 0.5
        self.warm = np.array([1.0, 0.72, 0.42], np.float32)
        tv = self.tex * self.vign
        self.base_a = self.ambient * tv
        self.pools = {i: p * self.warm * tv for i, p in self.pools.items()}

    def lit(self, i, t):
        return ease(ramp(t, self.light_at[i], self.light_at[i] + 0.35))

    def frame(self, t):
        light = 0
        glow = 0
        for i in range(len(self.c)):
            l = self.lit(i, t)
            if l > 0:
                f = flicker(t, self.seed + i)
                light = light + self.pools[i] * (0.5 * l * f)
                glow = glow + self.glows[i] * (0.5 * l * f)
        wall = self.base_a + light + np.array([1.0, 0.75, 0.45], np.float32) * glow
        wall = 1.0 - np.exp(-1.35 * wall)      # soft shoulder: five flames brighten, never blow out
        wall *= 0.15 + 0.85 * ease(ramp(t, 0.0, 0.6))
        im = to_image(wall)
        # table edge
        tb = SS(0, 1700, W, H - 1700, k=1)
        tb.poly([(0, 1700), (W, 1700), (W, H), (0, H)], (26, 20, 26, 255))
        tb.paste(im)
        for i in (3, 4, 1, 2, 0):          # back to front
            c = self.c[i]
            shade = 0.55 + 0.45 * min(1.0, float(self.pools[0][int(c["top"]), int(c["x"]), 0]) * 2 + 0.2 * self.lit(i, t))
            draw_candle(im, c["x"], c["top"], t, c["scale"], self.lit(i, t), self.seed + i, c["bottom"], shade)
        # embers travelling along an arc from flame to wick
        for a, b, t0, t1 in self.embers:
            if t0 < t < t1:
                u = ease(ramp(t, t0, t1))
                (ax, ay), (bx, by) = self.flames[a], self.flames[b]
                x = ax + (bx - ax) * u
                y = ay + (by - ay) * u - math.sin(math.pi * u) * 90
                e = SS(x - 24, y - 24, 48, 48)
                e.ellipse(x - 14, y - 14, x + 14, y + 14, (255, 190, 100, 70))
                e.ellipse(x - 5, y - 5, x + 5, y + 5, (255, 236, 190, 255))
                e.paste(im, blur=1.0)
        return im

    def sound(self, kit):
        t, T = kit.t, self.turn
        n = kit.chord_notes()
        ign = 0
        for k, (a, b, t0, t1) in enumerate(self.embers):
            ign = ign + kit.burst(t1 - 0.05, 0.4, 500, 3500, 0.10) + kit.pluck(t1, n[min(k + 1, 5)], 0.09, 0.9)
        room = kit.room(0.045)
        count = sum(np.clip((t - self.light_at[i]) / 0.4, 0, 1) for i in self.light_at if self.light_at[i] > 0)
        pad = kit.pad(0.05, (0.3 + count / 4) * kit.env(0.4, 1.5, self.dur - 1, self.dur))
        chime = kit.bell(T, n[3], 0.16) + kit.bell(self.tm.t_end, n[0] / 2, 0.09, 3.2)
        return kit.master(room + pad + chime, ign)
