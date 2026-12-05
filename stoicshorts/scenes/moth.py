"""Fear: a moth circling a candle throws a monstrous shadow; it flies to the wall and the
shadow shrinks into it. What looked huge was small."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from ..config import W, H
from ..gfx import (draw_candle, ease, flicker, gauss, radial, ramp, rgbf, texture, to_image, vignette)
from .base import Scene

FORE = [(0, -8), (14, -20), (34, -30), (50, -31), (54, -24), (46, -12), (26, 0), (4, 2)]
HIND = [(2, 0), (20, 2), (36, 12), (34, 26), (20, 34), (8, 28), (2, 14)]
LX, LY = 540.0, 1548.0     # flame: the light's projection on the wall
CANDLE_TOP = 1606


def moth_polys(cx, cy, s, flap, rot=0.0):
    cr, sr = math.cos(rot), math.sin(rot)

    def tf(pts, side):
        return [(cx + s * (x * flap * side * cr - y * sr), cy + s * (x * flap * side * sr + y * cr)) for x, y in pts]

    wings = [tf(FORE, 1), tf(FORE, -1), tf(HIND, 1), tf(HIND, -1)]
    inner = [tf([(x * 0.62 + 3, y * 0.62 - 3) for x, y in FORE], sd) for sd in (1, -1)]
    body = tf([(-4.5, -16), (4.5, -16), (5.5, 4), (3.5, 24), (0, 30), (-3.5, 24), (-5.5, 4)], 1)
    ant = [tf([(-2, -16), (-9, -30), (-16, -38)], 1), tf([(2, -16), (9, -30), (16, -38)], 1)]
    return wings, inner, body, ant


class Moth(Scene):
    name = "moth"
    description = "a moth's huge candle-shadow shrinks into a small moth on the wall"

    def setup(self):
        r = self.rng
        self.land = (float(r.uniform(500, 590)), float(r.uniform(1010, 1100)))
        self.phase = float(r.uniform(0, 6.28))
        self.pool = radial(LX, LY, 640, 0.92)
        self.plaster = texture(self.seed)
        self.vign = vignette()
        self.ambient = rgbf(self.cfg.navy) * 0.55
        self.warm = np.array([1.0, 0.72, 0.42], np.float32)
        self.glow = gauss(LX, LY - 10, 55) + 0.35 * gauss(LX, LY, 170)
        self.fly0, self.fly1 = self.turn - 2.6, self.turn
        pv = self.plaster * self.vign
        self.base_a = self.ambient * pv
        self.base_b = self.warm * self.pool * pv

    def state(self, t):
        w = 2 * math.pi * 0.55
        orbit = (LX + 16 * math.sin(w * t + self.phase), LY - 100 + 12 * math.cos(w * t * 1.3 + self.phase))
        z_orbit = 0.872 + 0.018 * math.sin(w * t * 0.9 + 0.6)
        f = 0.5 + 0.5 * abs(math.sin(2 * math.pi * 4.6 * t))
        u = ease(ramp(t, self.fly0, self.fly1))
        lift = math.sin(math.pi * u) * 70
        px = orbit[0] + (self.land[0] - orbit[0]) * u + math.sin(math.pi * u) * 40
        py = orbit[1] + (self.land[1] - orbit[1]) * u - lift
        z = z_orbit * (1 - u)
        settle = ease(ramp(t, self.fly1 - 0.35, self.fly1 + 0.6))
        flap = (0.25 + 0.75 * f) * (1 - settle) + settle
        if t > self.fly1 + 0.6:
            tw = self.fly1 + 2.1
            flap = 1.0 - 0.18 * max(0.0, math.sin(math.pi * ramp(t, tw, tw + 0.6)))
        rot = 0.12 * math.sin(w * t) * (1 - u) - 0.08 * u
        return px, py, z, flap, rot

    def shadow(self, cx, cy, s, flap, rot, blur):
        q = 4
        im = Image.new("L", (W // q, H // q), 0)
        d = ImageDraw.Draw(im)
        wings, _, body, ant = moth_polys(cx / q, cy / q, s / q, flap, rot)
        for p in wings + [body]:
            d.polygon(p, fill=255)
        for a in ant:
            d.line(a, fill=255, width=max(1, int(1.8 * s / q)))
        if blur / q > 0.3:
            im = im.filter(ImageFilter.GaussianBlur(blur / q))
        return np.asarray(im.resize((W, H), Image.BILINEAR), np.float32)[..., None] / 255.0

    def draw_moth(self, base, cx, cy, s, flap, rot, light):
        k, r = 4, int(70 * s) + 8
        x0, y0 = int(cx) - r, int(cy) - r
        im = Image.new("RGBA", (2 * r * k, 2 * r * k), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        wings, inner, body, ant = moth_polys((cx - x0) * k, (cy - y0) * k, s * k, flap, rot)
        c = lambda rgb, m=1.0: tuple(int(v * light * m) for v in rgb) + (255,)
        for p in wings[2:]:
            d.polygon(p, fill=c((214, 176, 128), 0.9))
        for p in wings[:2]:
            d.polygon(p, fill=c((214, 176, 128)))
        for p in inner:
            d.polygon(p, fill=c((176, 132, 88)))
        d.polygon(body, fill=c((92, 66, 44)))
        for a in ant:
            d.line(a, fill=c((92, 66, 44)), width=max(2, int(1.6 * s * k)), joint="curve")
        base.alpha_composite(im.resize((2 * r, 2 * r), Image.LANCZOS), (x0, y0))

    def frame(self, t):
        fl = flicker(t, self.seed)
        mx, my, z, flap, rot = self.state(t)
        zs = max(z, 0.012)
        k = 1.0 / (1.0 - zs)                      # point light at distance 1 from the wall
        sx, sy = LX + k * (mx - LX), LY + k * (my - LY)
        blur = max(3.2, 2.6 * zs / (1 - zs))      # penumbra grows with distance from the wall
        sm = self.shadow(sx, sy, k, flap, rot, blur)
        wall = self.base_a + self.base_b * (fl * (1.0 - 0.93 * sm))
        wall = wall + np.array([1.0, 0.75, 0.45], np.float32) * self.glow * (0.55 * fl)
        wall *= 0.15 + 0.85 * ease(ramp(t, 0.0, 0.6))
        img = to_image(wall)
        draw_candle(img, 540, CANDLE_TOP, t, seed=self.seed)
        lm = float(np.clip(0.5 + 1.1 * self.pool[int(my), int(mx), 0] * fl, 0.4, 1.15))
        self.draw_moth(img, mx, my, 1.0 + 0.32 * z, flap, rot, lm)
        return img

    def sound(self, kit):
        t, T = kit.t, self.turn
        room = kit.room(0.05)
        u = np.clip((t - self.fly0) / (self.fly1 - self.fly0), 0, 1)
        u = u ** 3 * (u * (6 * u - 15) + 10)
        dr_env = np.clip(t / self.fly0, 0, 1) * (1 - 0.65 * np.clip((t - self.fly0 - 0.8) / 2.4, 0, 1))
        drone = kit.drone(0.14, dr_env)
        gate = np.abs(np.sin(2 * np.pi * 4.6 * t)) ** 3
        flutter = kit.band(kit.noise(), 900, 5000) * gate * (1 - u) * kit.env(0.2, 0.9, T - 0.4, T + 0.05) * 0.32
        crack = sum(kit.burst(tc, 0.012, 1500, 8000, 0.06) for tc in kit.rng.uniform(0.3, self.dur - 0.5, 12))
        n = kit.chord_notes()
        chime = kit.bell(T, n[3], 0.2) + kit.bell(T + 0.03, n[5] * 1.5, 0.07) + kit.bell(self.tm.t_end, n[0] / 2, 0.10, 3.2)
        return kit.master(room + drone + crack + chime, flutter)
