"""Habit: one drop of water at a time falls on a seed. Each drop, a little growth; by the
turn the small plant flowers. Repetition becomes a life."""
from __future__ import annotations

import math

import numpy as np

from ..config import W, H
from ..gfx import SS, bezier, ease, gauss, radial, ramp, rgbf, texture, to_image, vgradient, vignette
from .base import Scene

SOIL_Y = 1560.0


class Sprout(Scene):
    name = "sprout"
    description = "drop by drop a seed grows into a flowering plant"

    def setup(self):
        r = self.rng
        self.cx = float(r.uniform(500, 580))
        self.bg = vgradient([(0.0, (14, 13, 30)), (0.55, (30, 26, 52)), (0.8, (48, 36, 54))])
        self.light = radial(self.cx, SOIL_Y - 380, 600, 0.9)
        self.tex = texture(self.seed, 0.03)
        self.vign = vignette(0.45, 0.6)
        n = 6
        self.drops = list(np.linspace(1.1, self.turn - 0.9, n))
        self.sway = float(r.uniform(0, 6.28))
        self.lean = float(r.uniform(-0.12, 0.12))
        self.bloom_col = tuple(int(v) for v in self.cfg.accent)
        tv = self.tex * self.vign
        self.base_a = self.bg * tv
        self.base_b = np.array([1.0, 0.78, 0.5], np.float32) * self.light * 0.55 * tv

    def growth(self, t):
        g = 0.0
        for td in self.drops:
            g += ease(ramp(t, td + 0.05, td + 0.7)) / len(self.drops)
        return g

    def plant(self, im, t, g):
        cx, base = self.cx, SOIL_Y
        hgt = 30 + 430 * g
        sw = math.sin(t * 1.3 + self.sway) * 10 * g
        top = (cx + self.lean * hgt + sw, base - hgt)
        stem = bezier((cx, base), (cx, base - hgt * 0.4), (top[0] - self.lean * hgt * 0.3, base - hgt * 0.7), top, 30)
        s = SS(cx - 320, base - 560, 640, 590)
        green, dark = (110, 150, 92, 255), (70, 104, 64, 255)
        s.line(stem, dark, 8 * (0.5 + 0.5 * g))
        s.line(stem, green, 5 * (0.5 + 0.5 * g))
        # leaf pairs unfold as growth passes their thresholds
        for i, (th, at, size) in enumerate([(0.12, 0.25, 70), (0.4, 0.5, 92), (0.68, 0.72, 78)]):
            k = ease(ramp(g, th, th + 0.22))
            if k <= 0:
                continue
            p = stem[int(at * 30)]
            for side in (-1, 1):
                L = size * k
                ang = (0.55 if side > 0 else math.pi - 0.55) + (0.25 * (1 - k)) * side
                ang += 0.06 * math.sin(t * 1.6 + i + side)
                tip = (p[0] + math.cos(ang) * L, p[1] - math.sin(ang) * L * 0.75)
                mid = ((p[0] + tip[0]) / 2, (p[1] + tip[1]) / 2)
                nx, ny = -(tip[1] - p[1]), tip[0] - p[0]
                nl = math.hypot(nx, ny) or 1
                wv = 0.32 * L
                c1 = (mid[0] + nx / nl * wv, mid[1] + ny / nl * wv)
                c2 = (mid[0] - nx / nl * wv, mid[1] - ny / nl * wv)
                leaf = bezier(p, c1, c1, tip, 12) + bezier(tip, c2, c2, p, 12)
                s.poly(leaf, green if side > 0 else (100, 140, 84, 255))
                s.line([p, tip], dark, 1.5)
        # the flower opens at the turn
        b = ease(ramp(t, self.turn - 0.5, self.turn + 0.5))
        bud = ease(ramp(g, 0.85, 1.0))
        if bud > 0:
            x, y = top
            rr = 12 * bud
            if b > 0:
                for j in range(6):
                    a = j / 6 * 2 * math.pi + 0.3 + math.sin(t) * 0.04
                    L = 10 + 34 * b
                    px, py = x + math.cos(a) * L * 0.6, y + math.sin(a) * L * 0.6 - 4
                    s.ellipse(px - L * 0.45, py - L * 0.45, px + L * 0.45, py + L * 0.45, self.bloom_col + (255,))
                s.ellipse(x - 9 - 4 * b, y - 13 - 4 * b, x + 9 + 4 * b, y + 5 + 4 * b, (240, 200, 110, 255))
            else:
                s.ellipse(x - rr * 0.7, y - rr * 1.3, x + rr * 0.7, y + rr * 0.3, (150, 110, 80, 255))
        s.paste(im)

    def frame(self, t):
        g = self.growth(t)
        warm = 0.55 + 0.5 * g + 0.25 * ease(ramp(t, self.turn - 0.5, self.turn + 0.8))
        img = self.base_a + self.base_b * warm
        img *= 0.15 + 0.85 * ease(ramp(t, 0.0, 0.6))
        im = to_image(img)
        # soil, darkened where it was last watered
        so = SS(0, SOIL_Y - 30, W, H - SOIL_Y + 30, k=2)
        mound = [(0, SOIL_Y + 40)] + [(x, SOIL_Y + 30 * ((x - self.cx) / 540) ** 2 - 6) for x in range(0, W + 1, 30)] + [(W, SOIL_Y + 40), (W, H), (0, H)]
        so.poly(mound, (52, 36, 30, 255))
        wet = sum(math.exp(-max(t - td, 0) / 1.2) * (t > td) for td in self.drops)
        so.ellipse(self.cx - 70, SOIL_Y - 10, self.cx + 70, SOIL_Y + 16, (34, 22, 20, int(min(255, 140 * wet))))
        so.paste(im)
        self.plant(im, t, g)
        # drops: fall from above the plant to the soil by its stem
        for td in self.drops:
            t0 = td - 0.55
            if t0 < t < td:
                u = ramp(t, t0, td)
                y = 840 + (SOIL_Y - 840) * u * u
                x = self.cx + 26
                d = SS(x - 14, y - 34, 28, 48)
                d.poly([(x, y - 26)] + [(x + 9 * math.cos(a), y + 9 * math.sin(a)) for a in np.linspace(-0.4, math.pi + 0.4, 16)],
                       (190, 214, 236, 230))
                d.paste(im)
            if td <= t < td + 0.35:
                k = ramp(t, td, td + 0.35)
                sp = SS(self.cx - 40, SOIL_Y - 50, 140, 60)
                for j in range(6):
                    a = math.pi * (0.15 + 0.7 * j / 5)
                    x = self.cx + 26 + math.cos(a) * 40 * k
                    y = SOIL_Y - 6 - math.sin(a) * 34 * k + 60 * k * k
                    sp.ellipse(x - 3, y - 3, x + 3, y + 3, (190, 214, 236, int(220 * (1 - k))))
                sp.paste(im)
        return im

    def sound(self, kit):
        t, T = kit.t, self.turn
        n = kit.chord_notes()
        plinks = sum(kit.drop(td, 1500 + 120 * i, 0.16) + kit.pluck(td + 0.02, n[i % len(n)], 0.07, 0.6)
                     for i, td in enumerate(self.drops))
        room = kit.room(0.04)
        grow = np.clip((t - self.drops[0]) / (T - self.drops[0]), 0, 1)
        pad = kit.pad(0.08, grow * 0.6 + 0.4 * kit.env(T, T + 1, self.dur - 1, self.dur), bright=1.0)
        pad *= kit.env(0.5, 2.0, self.dur - 1, self.dur)
        chime = kit.bell(T, n[5], 0.16) + kit.bell(T + 0.12, n[3], 0.1) + kit.bell(self.tm.t_end, n[0] / 2, 0.09, 3.2)
        return kit.master(room + pad + chime, plinks)
