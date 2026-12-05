"""Time: sand runs out of an hourglass; at the last grain it is turned over and runs again.
The hour is ours only while it runs."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image

from ..config import W, H
from ..gfx import SS, ease, radial, ramp, rgbf, texture, to_image, vignette
from .base import Scene

CX, CY = 540.0, 1230.0
HALF = 270.0       # glass half-height
MAXW = 138.0
NECK = 9.0
LW, LH = 460, 760  # layer size around the hourglass (rotated as one piece)


def half_width(u: float) -> float:
    """Glass half-width at u in [-1, 1] (0 = neck)."""
    a = abs(u)
    if a < 0.62:
        s = a / 0.62
        return NECK + (MAXW - NECK) * (s * s * (3 - 2 * s)) ** 0.85
    if a < 0.92:
        return MAXW
    return MAXW - (a - 0.92) / 0.08 * 22


class Hourglass(Scene):
    name = "hourglass"
    description = "sand runs out; the hourglass turns over and runs again"

    def setup(self):
        self.pool = radial(CX, CY - 60, 520, 0.9)
        self.plaster = texture(self.seed, 0.03)
        self.vign = vignette(0.5, 0.62)
        self.ambient = rgbf(self.cfg.navy) * 0.5
        self.warm = np.array([1.0, 0.76, 0.48], np.float32)
        self.empty_at = self.turn - 0.9
        self.flip0, self.flip1 = self.turn - 0.75, self.turn + 0.35
        self.start_frac = float(self.rng.uniform(0.62, 0.78))
        # table top
        self.table_y = CY + HALF + 46
        pv = self.plaster * self.vign
        self.base_a, self.base_b = self.ambient * pv, self.warm * self.pool * pv

    def state(self, t):
        """(top_frac, bottom_frac, angle_deg, running)."""
        if t < self.empty_at:
            f = self.start_frac * (1 - t / self.empty_at)
            return f, 1 - f, 0.0, True
        if t < self.flip1:
            ang = 180.0 * ease(ramp(t, self.flip0, self.flip1))
            return 0.0, 1.0, ang, False
        k = min((t - self.flip1 - 0.25) / 9.0, 1.0)      # a slow new hour after the turn
        f = 1.0 - max(k, 0.0)
        return f, 1 - f, 0.0, t > self.flip1 + 0.25

    def layer(self, t, top, bottom, running) -> Image.Image:
        ox, oy = LW / 2, LH / 2      # local centre
        s = SS(0, 0, LW, LH)
        wood, wood_hi = (74, 48, 34, 255), (120, 84, 58, 255)
        sand = (222, 178, 110, 255)
        # sand in the top bulb: from its surface down to the neck, slightly dipped in the middle
        if top > 0.002:
            ytop = -HALF * 0.86 * (top ** 0.7)          # surface height above neck
            pts_l, pts_r = [], []
            for i in range(41):
                u = ytop / HALF + (0 - ytop / HALF) * i / 40
                w = half_width(u) - 3
                pts_r.append((ox + w, oy + u * HALF))
                pts_l.append((ox - w, oy + u * HALF))
            dip = 10 * running
            surf = [(ox - half_width(ytop / HALF) + 3, oy + ytop), (ox, oy + ytop + dip),
                    (ox + half_width(ytop / HALF) - 3, oy + ytop)]
            s.poly(surf + pts_r[1:] + pts_l[::-1][:-1], sand)
        # sand in the bottom bulb: a heap whose height grows with the amount
        if bottom > 0.002:
            hb = HALF * 0.80 * (bottom ** 0.75)
            base_y = oy + HALF * 0.97
            cone = 34 * min(1.0, bottom * 3)
            pts = []
            for i in range(41):
                u = (base_y - hb - oy) / HALF + ((base_y - oy) / HALF - (base_y - hb - oy) / HALF) * i / 40
                pts.append(u)
            right = [(ox + half_width(u) - 3, oy + u * HALF) for u in pts]
            left = [(ox - half_width(u) + 3, oy + u * HALF) for u in pts[::-1]]
            wtop = half_width(pts[0]) - 3
            top_edge = [(ox - wtop, base_y - hb + cone * 0.3), (ox, base_y - hb - cone * 0.7),
                        (ox + wtop, base_y - hb + cone * 0.3)]
            s.poly(top_edge + right + left, sand)
            if running:
                s.line([(ox, oy + 4), (ox, base_y - hb - cone * 0.7)], sand, 3.2)
        # glass outline and a highlight
        for side in (-1, 1):
            pts = [(ox + side * half_width(u), oy + u * HALF) for u in np.linspace(-1, 1, 81)]
            s.line(pts, (236, 228, 214, 150), 3.2)
        hl = [(ox - half_width(u) * 0.62, oy + u * HALF) for u in np.linspace(-0.88, -0.55, 12)]
        s.line(hl, (255, 250, 240, 90), 7)
        hl = [(ox - half_width(u) * 0.62, oy + u * HALF) for u in np.linspace(0.55, 0.88, 12)]
        s.line(hl, (255, 250, 240, 70), 7)
        # frame: two caps and three posts
        for sy in (-1, 1):
            y = oy + sy * (HALF + 16)
            s.poly([(ox - 190, y - 16), (ox + 190, y - 16), (ox + 190, y + 16), (ox - 190, y + 16)], wood)
            s.line([(ox - 186, y - 13 * sy), (ox + 186, y - 13 * sy)], wood_hi, 3)
        for px in (-170, 170):
            s.line([(ox + px, oy - HALF), (ox + px, oy + HALF)], wood, 12)
            s.line([(ox + px - 3, oy - HALF), (ox + px - 3, oy + HALF)], wood_hi, 3)
        return s.im.resize((LW, LH), Image.LANCZOS)

    def frame(self, t):
        top, bottom, ang, running = self.state(t)
        # the lamp warms slightly once the hour begins again
        lamp = 1.0 + 0.12 * ease(ramp(t, self.turn, self.turn + 1.0))
        wall = self.base_a + self.base_b * lamp
        wall *= 0.15 + 0.85 * ease(ramp(t, 0.0, 0.6))
        im = to_image(wall)
        # table
        tb = SS(0, self.table_y, W, H - self.table_y, k=1)
        tb.poly([(0, self.table_y), (W, self.table_y), (W, H), (0, H)], (34, 24, 26, 255))
        tb.line([(0, self.table_y + 1), (W, self.table_y + 1)], (96, 70, 56, 255), 3)
        tb.paste(im)
        # soft contact shadow under the glass
        sh = SS(CX - 230, self.table_y - 20, 460, 60)
        lift = math.sin(math.pi * ramp(t, self.flip0, self.flip1)) * 40
        sh.ellipse(CX - 200 + lift, self.table_y - 8, CX + 200 - lift, self.table_y + 14, (0, 0, 0, int(120 - lift)))
        sh.paste(im, blur=6)
        lay = self.layer(t, top, bottom, running)
        if ang:
            lay = lay.rotate(-ang, resample=Image.BICUBIC, expand=False)
        y_off = -math.sin(math.pi * ramp(t, self.flip0, self.flip1)) * 60   # lifted while turning
        im.alpha_composite(lay, (int(CX - LW / 2), int(CY - LH / 2 + y_off)))
        return im

    def sound(self, kit):
        t, T = kit.t, self.turn
        run1 = kit.env(0.3, 0.8, self.empty_at - 0.4, self.empty_at)
        run2 = kit.env(self.flip1 + 0.25, self.flip1 + 1.0, self.dur - 1, self.dur) * 0.6
        hiss = kit.band(kit.noise(), 3500, 9000) * (run1 + run2) * 0.07
        room = kit.room(0.045)
        swoosh = kit.burst(self.flip0, self.flip1 - self.flip0, 200, 2500, 0.12)
        knock = kit.pluck(self.flip1, 140, 0.25, 0.08) + kit.burst(self.flip1, 0.06, 300, 2000, 0.12)
        n = kit.chord_notes()
        drone = kit.drone(0.08, kit.env(0, 2, T - 0.5, T + 0.5))
        pad = kit.pad(0.07, kit.env(T, T + 1.5, self.dur - 1, self.dur))
        chime = kit.bell(T + 0.1, n[4], 0.16) + kit.bell(self.tm.t_end, n[0] / 2, 0.09, 3.2)
        return kit.master(room + swoosh + knock + drone + pad + chime, hiss)
