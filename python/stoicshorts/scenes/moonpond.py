"""Anger (and stillness): a still pond holds the moon. A stone is thrown, the reflection
shatters; the water settles and the moon is whole again."""
from __future__ import annotations

import math

import numpy as np

from ..config import W, H
from ..gfx import SS, ease, gauss, grid, ramp, rgbf, to_image, vgradient
from .base import Scene

HORIZON = 1190


class Moonpond(Scene):
    name = "moonpond"
    description = "a thrown stone shatters the moon's reflection; the water stills and it is whole"

    def setup(self):
        r = self.rng
        self.moon = (float(r.uniform(430, 650)), float(r.uniform(975, 1030)))
        sky = vgradient([(0.0, (10, 10, 26)), (0.5, (22, 22, 50)), (0.62, (40, 38, 70))])
        sky += np.array([0.9, 0.9, 0.85], np.float32) * (gauss(*self.moon, 140) * 0.35 + gauss(*self.moon, 46) * 0.5)
        # stars
        for _ in range(70):
            x, y = r.uniform(0, W), r.uniform(820, HORIZON - 40)
            if math.hypot(x - self.moon[0], y - self.moon[1]) > 120:
                b = r.uniform(0.25, 0.7)
                sky[int(y), int(x)] += b
                sky[int(y), int(min(x + 1, W - 1))] += b * 0.4
        im = to_image(sky)
        d = SS(self.moon[0] - 40, self.moon[1] - 40, 80, 80)
        d.ellipse(self.moon[0] - 32, self.moon[1] - 32, self.moon[0] + 32, self.moon[1] + 32, (248, 240, 220, 255))
        d.paste(im)
        # treeline on the far shore
        x = np.arange(W)
        tl = (HORIZON - 26 - 22 * np.sin(x * 0.011 + r.uniform(0, 6)) - 14 * np.sin(x * 0.037 + r.uniform(0, 6))
              - np.abs(r.normal(0, 1, W)).cumsum() % 9 * 1.5)
        trees = SS(0, HORIZON - 120, W, 130, k=1)
        trees.poly([(0, HORIZON + 2)] + [(i, float(tl[i])) for i in range(0, W, 4)] + [(W, HORIZON + 2)],
                   (8, 8, 18, 255))
        trees.paste(im)
        self.sky = np.asarray(im.convert("RGB"), np.float32) / 255.0
        # the reflection source: rows above the horizon mirrored, darker and cooler
        self.wy = np.arange(HORIZON, H)
        src = np.clip(2 * HORIZON - self.wy, 0, HORIZON - 1)
        self.refl = self.sky[src] * np.array([0.85, 0.88, 0.98], np.float32)
        xx, yy = grid()
        self.wx = xx[HORIZON:]
        self.wyy = yy[HORIZON:]
        depth = (self.wyy - HORIZON) / (H - HORIZON)
        self.fade = (0.95 - 0.5 * depth)[..., None]
        # the throw
        self.t_drop = 1.7
        self.impact = (float(r.uniform(self.moon[0] - 90, self.moon[0] + 90)), float(r.uniform(1385, 1450)))
        self.splash = r.normal(0, 1, (60, 3))

    def amp(self, t):
        if t < self.t_drop:
            return 0.0
        k = t - self.t_drop
        a = math.exp(-k / ((self.turn - self.t_drop) / 2.2))
        return a * (1 - ease(ramp(t, self.turn - 1.2, self.turn)))

    def frame(self, t):
        A = self.amp(t)
        ix, iy = self.impact
        k = max(t - self.t_drop, 0)
        # water seen at a low angle: rings are flattened ellipses
        r = np.hypot(self.wx - ix, (self.wyy - iy) * 3.4)
        front = 520 * k + 30
        ring = np.sin(0.075 * r - 9.0 * k) * np.exp(-r / 700) * np.clip((front - r) / 60, 0, 1)
        calm = 1.4 * np.sin(self.wyy * 0.06 + t * 1.7) * np.exp(-(self.wyy - HORIZON) / 500)
        dx = calm + A * 34 * ring
        dy = A * 46 * ring
        sx = np.clip((self.wx + dx).astype(np.int32), 0, W - 1)
        sy = np.clip((self.wyy - HORIZON + dy).astype(np.int32), 0, H - HORIZON - 1)
        water = self.refl[sy, sx] * self.fade
        water += (A * 0.18 * np.clip(ring, 0, 1))[..., None] * np.array([0.8, 0.8, 0.9], np.float32)
        img = self.sky.copy()
        img[HORIZON:] = water
        img[HORIZON:HORIZON + 2] *= 0.6
        img *= 0.15 + 0.85 * ease(ramp(t, 0.0, 0.6))
        im = to_image(img)
        # the stone falling in from above, and its splash
        fall = 0.45
        if self.t_drop - fall < t < self.t_drop:
            u = ramp(t, self.t_drop - fall, self.t_drop)
            sx0 = ix - 160
            px, py = sx0 + 160 * u, 830 + (iy - 830) * u * u
            st = SS(px - 12, py - 12, 24, 24)
            st.ellipse(px - 8, py - 6, px + 8, py + 6, (24, 22, 30, 255))
            st.paste(im)
        if self.t_drop <= t < self.t_drop + 0.9:
            kk = t - self.t_drop
            sp = SS(ix - 160, iy - 220, 320, 240, k=2)
            for a, b, c in self.splash:
                x = ix + a * 40 * kk * 2.2
                y = iy - (220 + 120 * abs(b)) * kk + 0.5 * 1400 * kk * kk
                if y < iy:
                    rr = 2 + abs(c)
                    sp.ellipse(x - rr, y - rr, x + rr, y + rr, (210, 214, 230, int(220 * (1 - kk / 0.9))))
            sp.paste(im)
        return im

    def sound(self, kit):
        t, T = kit.t, self.turn
        chirp_carrier = np.sin(2 * np.pi * 4300 * t)
        gate = (np.sin(2 * np.pi * 22 * t) > 0.6) * (np.sin(2 * np.pi * 0.9 * t + 1) > 0.2)
        crickets = chirp_carrier * gate * 0.025
        night = kit.room(0.04)
        splash = kit.burst(self.t_drop, 0.5, 300, 6000, 0.35) + kit.drop(self.t_drop, 900, 0.2)
        lap = kit.band(kit.noise(), 150, 1500) * (np.sin(2 * np.pi * 2.2 * t) * 0.5 + 0.5) \
            * kit.env(self.t_drop, self.t_drop + 0.2, self.t_drop + 0.6, T) * 0.12
        n = kit.chord_notes()
        drone = kit.drone(0.08, kit.env(self.t_drop, self.t_drop + 0.4, T - 1.0, T))
        pad = kit.pad(0.07, kit.env(T - 0.5, T + 1.2, self.dur - 1, self.dur))
        chime = kit.bell(T, n[3], 0.18) + kit.bell(self.tm.t_end, n[0] / 2, 0.09, 3.2)
        return kit.master(night + splash + drone + pad + chime, crickets + lap)
