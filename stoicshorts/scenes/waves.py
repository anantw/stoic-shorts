"""Adversity: storm waves break again and again on a headland; the headland stands, the sea
tires and calms, and the moon comes through."""
from __future__ import annotations

import math

import numpy as np

from ..config import W, H
from ..gfx import SS, ease, gauss, grid, ramp, rgbf, to_image, vgradient
from .base import Scene

HORIZON = 1240.0


class Waves(Scene):
    name = "waves"
    description = "storm waves break on a headland that stands; the sea calms"

    def setup(self):
        r = self.rng
        self.moon = (float(r.uniform(330, 470)), float(r.uniform(930, 1000)))
        self.sky = vgradient([(0.0, (12, 11, 28)), (0.45, (24, 21, 48)), (0.62, (52, 40, 66)),
                              (0.66, (84, 58, 70))])
        self.moon_glow = gauss(*self.moon, 110) * 0.45 + gauss(*self.moon, 34) * 0.45
        xx, yy = grid()
        self.xx, self.yy = xx, yy
        self.depth = np.clip((yy - HORIZON) / (H - HORIZON), 0, 1)[..., None]
        self.phi = r.uniform(0, 6.28, 4)
        # headland: right-hand rock rising from the sea
        px = float(r.uniform(680, 760))
        self.rock = [(px - 120, H), (px - 105, 1250), (px - 70, 1170), (px - 40, 1120), (px - 10, 1060),
                     (px + 30, 1010), (px + 70, 985), (px + 120, 1000), (px + 170, 960),
                     (px + 230, 990), (W + 10, 1020), (W + 10, H)]
        self.face_x = px - 95
        # crashes until the calm begins
        self.crashes = [t for t in np.arange(0.9, self.turn - 1.0, 1.55)]
        self.spray = [r.normal(0, 1, (220, 4)) for _ in self.crashes]
        self.row_phase = r.uniform(0, 6.28, H)
        self.row_speed = r.uniform(1.0, 3.0, H)

    def calm(self, t):
        return ease(ramp(t, self.turn - 2.6, self.turn))

    def surface(self, t):
        a = 1.0 - 0.88 * self.calm(t)
        x = self.xx[0]
        s = (58 * np.sin(0.010 * x - 2.0 * t + self.phi[0]) + 30 * np.sin(0.024 * x - 3.1 * t + self.phi[1])
             + 12 * np.sin(0.058 * x - 5.0 * t + self.phi[2]))
        # surge piling up against the rock at each crash
        for tc in self.crashes:
            k = t - tc
            if -0.5 < k < 0.9:
                bump = math.exp(-((k - 0.05) / 0.25) ** 2) * 230
                s -= bump * np.exp(-((x - self.face_x + 40) / 140) ** 2)
        return HORIZON + 10 + s * a

    def frame(self, t):
        c = self.calm(t)
        storm = 1 - c
        img = self.sky * (0.85 + 0.3 * c) + np.array([0.95, 0.9, 0.8], np.float32) * self.moon_glow * (0.45 + 0.4 * c)
        y0 = int(HORIZON - 260)                      # rows that can hold water
        surf = self.surface(t)[None, :]
        yy = self.yy[y0:]
        xx = self.xx[y0:]
        depth = self.depth[y0:]
        water = rgbf((16, 18, 38)) * (1 - depth) + rgbf((6, 7, 18)) * depth
        # travelling crest lines inside the water: rows of light that move with the swell
        rows = np.sin((yy - surf) * 0.045 - t * 2.2 + np.sin(xx * 0.008 + self.phi[3]) * 1.5)
        water = water + (np.clip(rows, 0.7, 1) - 0.7)[..., None] * (0.55 * storm + 0.12) * (1 - depth)
        # moon path: horizontal glints, one random phase per row (no diagonal moire)
        glint = (0.5 + 0.5 * np.sin(self.row_phase[y0:, None] + xx * 0.045 + t * self.row_speed[y0:, None])) ** 4
        width = 50 + 150 * storm + (yy - HORIZON) * 0.12
        path = np.exp(-((xx - self.moon[0]) / width) ** 2) * glint
        water = water + (np.array([0.95, 0.9, 0.75], np.float32) * path[..., None] * (0.12 + 0.55 * c)) * (1 - 0.5 * depth)
        below = (yy > surf)[..., None]
        dist = (yy - surf)[..., None]
        foam = np.clip(1 - dist / (6 + 10 * storm), 0, 1) * below * (0.7 * storm + 0.15)
        img[y0:] = np.where(below, water, img[y0:]) + foam * np.array([0.82, 0.84, 0.9], np.float32)
        img *= 0.15 + 0.85 * ease(ramp(t, 0.0, 0.6))
        im = to_image(img)
        d = SS(self.moon[0] - 40, self.moon[1] - 40, 80, 80)
        d.ellipse(self.moon[0] - 26, self.moon[1] - 26, self.moon[0] + 26, self.moon[1] + 26,
                  (246, 236, 214, int(130 + 125 * c)))
        d.paste(im)
        # headland with a moonlit rim
        rk = SS(self.rock[0][0] - 10, 940, W - self.rock[0][0] + 20, H - 940, k=2)
        rk.poly(self.rock, (18, 16, 32, 255))
        rk.line([(x + 4, y + 3) for x, y in self.rock[1:7]], (130, 116, 140, int(140 + 100 * c)), 3)
        rk.paste(im)
        # spray: thrown up the face, falling back under gravity
        sp = SS(0, 560, W, 760, k=2)
        for tc, pr in zip(self.crashes, self.spray):
            k = t - tc
            if 0 < k < 1.8:
                strength = 1.0 - 0.88 * self.calm(tc)
                vx = -90 - 220 * np.abs(pr[:, 0])
                vy = -(520 + 420 * np.abs(pr[:, 1])) * strength
                x = self.face_x + 14 * pr[:, 2] + vx * k
                y = HORIZON - 20 + vy * k + 0.5 * 1000 * k * k
                a = max(0.0, 1 - k / 1.8)
                for xi, yi, si in zip(x, y, pr[:, 3]):
                    if yi < HORIZON + 40:
                        rr = 2.6 + 2.4 * abs(si)
                        sp.ellipse(xi - rr, yi - rr, xi + rr, yi + rr, (232, 234, 242, int(230 * a)))
        sp.paste(im, blur=0.8)
        return im

    def sound(self, kit):
        t, T = kit.t, self.turn
        calm = np.clip((t - (T - 2.6)) / 2.6, 0, 1)
        calm = calm * calm * (3 - 2 * calm)
        swell = 0.6 + 0.4 * np.sin(2 * np.pi * t / 1.55 - 1.0)
        sea = kit.band(kit.noise(), 70, 1400) * swell * (0.30 - 0.2 * calm)
        crash = sum(kit.burst(tc, 1.1, 250, 6000, 0.32 * (1 - calm[int(tc * 48000)])) for tc in self.crashes)
        drone = kit.drone(0.10, 1 - 0.5 * calm)
        n = kit.chord_notes()
        pad = kit.pad(0.07, kit.env(T - 0.3, T + 1.2, self.dur - 1, self.dur))
        chime = kit.bell(T, n[2], 0.18) + kit.bell(self.tm.t_end, n[0] / 2, 0.09, 3.2)
        return kit.master(drone + pad + chime, sea + crash)
