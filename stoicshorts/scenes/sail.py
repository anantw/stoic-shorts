"""Control: a small boat sits stalled, its sail flapping uselessly against the wind. The
sailor can't change the wind, only the sail; the sail is turned, it fills, and the boat goes."""
from __future__ import annotations

import math

import numpy as np

from ..config import W, H
from ..gfx import SS, ease, gauss, grid, mix, ramp, rgbf, to_image, vgradient
from .base import Scene

HORIZON = 1240.0


class Sail(Scene):
    name = "sail"
    description = "a stalled boat trims its sail, the sail fills, and it glides away"

    def setup(self):
        r = self.rng
        self.sky = vgradient([(0.0, (12, 11, 30)), (0.45, (26, 22, 52)), (0.6, (74, 52, 78)), (0.645, (150, 90, 80))])
        self.sun = (float(r.uniform(700, 860)), HORIZON - 30)
        self.sky = self.sky + np.array([1.0, 0.7, 0.45], np.float32) * gauss(*self.sun, 160) * 0.45
        xx, yy = grid()
        self.xx, self.yy = xx, yy
        self.depth = np.clip((yy - HORIZON) / (H - HORIZON), 0, 1)[..., None]
        self.trim0, self.trim1 = self.turn - 2.2, self.turn - 1.0
        self.x0 = float(r.uniform(300, 360))
        self.gusts = r.uniform(0, 1, (14, 3))
        self.row_phase = r.uniform(0, 6.28, H)
        self.row_speed = r.uniform(0.8, 2.4, H)

    def boat_x(self, t):
        # stalled until trimmed, then accelerates to a steady glide
        if t < self.trim1:
            return self.x0 + 6 * math.sin(t * 1.3)
        k = t - self.trim1
        return self.x0 + 6 * math.sin(self.trim1 * 1.3) + 44 * k * k / (1 + 0.5 * k)

    def frame(self, t):
        trim = ease(ramp(t, self.trim0, self.trim1))
        img = self.sky.copy()
        y0 = int(HORIZON) + 1
        yy, xx, depth = self.yy[y0:], self.xx[y0:], self.depth[y0:]
        water = rgbf((22, 20, 44)) * (1 - depth) + rgbf((8, 8, 20)) * depth
        glint = (0.5 + 0.5 * np.sin(self.row_phase[y0:, None] + xx * 0.04 + t * self.row_speed[y0:, None])) ** 4
        width = 60 + (yy - HORIZON) * 0.3
        path = np.exp(-((xx - self.sun[0]) / width) ** 2) * glint
        water = water + np.array([1.0, 0.72, 0.45], np.float32) * path[..., None] * 0.6 * (1 - 0.6 * depth)
        img[y0:] = water
        img *= 0.15 + 0.85 * ease(ramp(t, 0.0, 0.6))
        im = to_image(img)
        # wind: streaks drifting left to right, always from the same quarter
        wd = SS(0, 850, W, 600, k=2)
        for a, b, c in self.gusts:
            x = ((a * W + t * (260 + 140 * b)) % (W + 400)) - 200
            y = 900 + c * 420
            wd.line([(x, y), (x + 90 + 60 * b, y - 4)], (230, 220, 230, 50), 2)
        wd.paste(im)
        bx = self.boat_x(t)
        roll = math.sin(t * 1.9) * (0.06 * (1 - trim) + 0.02) - 0.07 * trim
        by = HORIZON + 120 + math.sin(t * 1.9 + 0.8) * 5
        cr, sr = math.cos(roll), math.sin(roll)
        rot = lambda x, y: (bx + x * cr - y * sr, by + x * sr + y * cr)
        b = SS(bx - 260, by - 420, 520, 520)
        # wake behind the moving boat
        if t > self.trim1:
            k = min(1.0, (t - self.trim1) / 1.5)
            for j in range(4):
                L = (60 + 50 * j) * k
                b.line([rot(-120 - L, 18 + j * 5), rot(-110, 14)], (200, 190, 210, int(90 - 18 * j)), 2)
        hull = [rot(-120, 0), rot(120, 0), rot(92, 34), rot(-96, 34)]
        b.poly(hull, (20, 16, 26, 255))
        b.line([rot(-120, 0), rot(120, 0)], (90, 70, 70, 255), 3)
        mast_top = rot(0, -330)
        b.line([rot(0, 0), mast_top], (30, 24, 30, 255), 6)
        # sail: luffing (flapping, slack) before the trim, a full curve after
        flap = math.sin(t * 14) * 26 * (1 - trim) + math.sin(t * 23) * 9 * (1 - trim)
        swing = mix(-0.55, 0.0, trim)                     # boom angle relative to the hull
        foot = (150 * math.cos(swing), 0)
        belly = mix(flap, 46, trim)
        pts = []
        for i in range(21):
            u = i / 20
            x = foot[0] * u
            y = -320 * (1 - u) - 12
            bulge = belly * math.sin(math.pi * u) * (1 - u * 0.3)
            pts.append(rot(x + bulge * 0.6, y + abs(bulge) * 0.1))
        sail = [rot(0, -322)] + pts + [rot(0, -12)]
        shade = int(mix(196, 236, trim))
        b.poly(sail, (shade, int(shade * 0.95), int(shade * 0.88), 255))
        b.line([rot(0, -12), rot(foot[0], -12)], (40, 30, 34, 255), 4)
        b.paste(im)
        # reflection of the hull
        rf = SS(bx - 160, by + 30, 320, 70)
        rf.poly([(bx - 110, by + 36), (bx + 110, by + 36), (bx + 80, by + 70), (bx - 80, by + 70)], (10, 8, 16, 120))
        rf.paste(im, blur=3)
        return im

    def sound(self, kit):
        t, T = kit.t, self.turn
        n = kit.chord_notes()
        wind = kit.band(kit.noise(), 250, 2500) * (0.55 + 0.45 * np.sin(2 * np.pi * 0.35 * t + 1)) * 0.12
        trim = np.clip((t - self.trim0) / (self.trim1 - self.trim0), 0, 1)
        flapping = kit.band(kit.noise(), 600, 4000) * (np.abs(np.sin(2 * np.pi * 7 * t)) ** 4) * (1 - trim) * 0.18
        fill = kit.burst(self.trim1 - 0.1, 0.5, 60, 600, 0.35)
        glide = kit.band(kit.noise(), 300, 3000) * kit.env(self.trim1, self.trim1 + 1.5, self.dur - 1, self.dur) * 0.07
        drone = kit.drone(0.07, kit.env(0, 1.5, self.trim1, T + 0.5))
        pad = kit.pad(0.07, kit.env(T - 0.3, T + 1.2, self.dur - 1, self.dur))
        chime = kit.bell(T, n[3], 0.16) + kit.bell(self.tm.t_end, n[0] / 2, 0.09, 3.2)
        return kit.master(drone + pad + chime + fill, wind + flapping + glide)
