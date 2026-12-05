"""Drawing helpers shared by scenes: easing, full-frame grids, light, texture, supersampled
shapes, and the candle (used by more than one scene)."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .config import W, H


def ease(x: float) -> float:
    """Smootherstep 0..1, clamped."""
    x = min(max(x, 0.0), 1.0)
    return x * x * x * (x * (6 * x - 15) + 10)


def ramp(t: float, a: float, b: float) -> float:
    return min(max((t - a) / (b - a), 0.0), 1.0) if b != a else float(t >= a)


def mix(a, b, u):
    return a + (b - a) * u


@lru_cache(maxsize=1)
def grid():
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    return xx, yy


def rgbf(c) -> np.ndarray:
    return np.asarray(c, np.float32) / 255.0


def radial(cx, cy, radius, squash=1.0) -> np.ndarray:
    """Soft inverse-square light falloff, (H,W,1)."""
    xx, yy = grid()
    d = np.hypot(xx - cx, (yy - cy) * squash)
    return (1.0 / (1.0 + (d / radius) ** 2))[..., None]


def gauss(cx, cy, sigma) -> np.ndarray:
    xx, yy = grid()
    return np.exp(-((xx - cx) ** 2 + (yy - cy) ** 2) / (2 * sigma * sigma))[..., None]


def vgradient(stops: list[tuple[float, tuple]]) -> np.ndarray:
    """Vertical colour gradient (H,W,3) from [(y_fraction, rgb255), ...]."""
    ys = np.linspace(0, 1, H, dtype=np.float32)
    pos = [s[0] for s in stops]
    cols = np.array([s[1] for s in stops], np.float32) / 255.0
    col = np.stack([np.interp(ys, pos, cols[:, i]) for i in range(3)], 1)
    return np.broadcast_to(col[:, None, :], (H, W, 3)).copy()


def texture(seed: int, amount=0.035, cell=6) -> np.ndarray:
    """Static plaster/paper grain, (H,W,1) around 1.0."""
    rng = np.random.default_rng(seed)
    tex = rng.normal(0, 1, (H // cell, W // cell)).astype(np.float32)
    tex = np.array(Image.fromarray(tex).resize((W, H), Image.BICUBIC))
    return (1.0 + amount * tex)[..., None]


def vignette(strength=0.45, cy=0.55) -> np.ndarray:
    xx, yy = grid()
    v = 1.0 - strength * ((xx - W / 2) ** 2 / (W / 2) ** 2 * 0.6 + (yy - H * cy) ** 2 / (H * 0.6) ** 2)
    return np.clip(v, 0.3, 1.0)[..., None]


def to_image(arr: np.ndarray) -> Image.Image:
    return Image.fromarray((np.clip(arr, 0, 1) * 255).astype(np.uint8), "RGB").convert("RGBA")


def flicker(t: float, seed: int = 0) -> float:
    p = seed % 97 * 0.13
    return (1.0 + 0.045 * math.sin(t * 11.3 + p) + 0.03 * math.sin(t * 23.7 + 1.3 + p)
            + 0.02 * math.sin(t * 37.1 + 0.4 + p))


class SS:
    """Supersampled RGBA patch: draw at 4x in local coords, then paste antialiased."""

    def __init__(self, x0: float, y0: float, w: float, h: float, k: int = 4):
        self.x0, self.y0, self.k = int(x0), int(y0), k
        self.w, self.h = max(1, int(w)), max(1, int(h))
        self.im = Image.new("RGBA", (self.w * k, self.h * k), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)

    def p(self, pts):
        k = self.k
        return [((x - self.x0) * k, (y - self.y0) * k) for x, y in pts]

    def poly(self, pts, fill):
        self.d.polygon(self.p(pts), fill=fill)

    def line(self, pts, fill, width):
        self.d.line(self.p(pts), fill=fill, width=max(1, int(width * self.k)), joint="curve")

    def ellipse(self, x0, y0, x1, y1, fill):
        k = self.k
        self.d.ellipse([(x0 - self.x0) * k, (y0 - self.y0) * k, (x1 - self.x0) * k, (y1 - self.y0) * k],
                       fill=fill)

    def paste(self, base: Image.Image, blur: float = 0.0):
        im = self.im.resize((self.w, self.h), Image.LANCZOS)
        if blur > 0:
            im = im.filter(ImageFilter.GaussianBlur(blur))
        base.alpha_composite(im, (self.x0, self.y0))


def bezier(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        u = i / n
        a, b, c, d = (1 - u) ** 3, 3 * u * (1 - u) ** 2, 3 * u * u * (1 - u), u ** 3
        out.append((a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
                    a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1]))
    return out


def draw_candle(base: Image.Image, cx: float, top: float, t: float, scale: float = 1.0,
                lit: float = 1.0, seed: int = 0, bottom: float | None = None, shade: float = 1.0):
    """Candle with a flickering flame. lit 0..1 grows the flame (0 = unlit, wick only).
    Returns the flame centre (x, y)."""
    bw = 108 * scale
    bottom = H if bottom is None else bottom
    x0 = cx - bw / 2
    patch = SS(x0 - 4, top - 16 * scale, bw + 8, bottom - top + 20 * scale, k=2)
    cols = int(bw)
    for i in range(cols):
        u = i / max(cols - 1, 1)
        sh = (0.55 + 0.45 * math.sin(math.pi * (0.15 + 0.7 * u))) * shade
        c = tuple(int(v * sh) for v in (236, 222, 200)) + (255,)
        patch.line([(x0 + i, top), (x0 + i, bottom)], c, 1.2)
    patch.ellipse(x0, top - 11 * scale, x0 + bw, top + 11 * scale,
                  tuple(int(v * shade) for v in (246, 236, 218)) + (255,))
    patch.ellipse(x0 + 28 * scale, top - 5 * scale, x0 + bw - 28 * scale, top + 5 * scale,
                  tuple(int(v * shade) for v in (228, 206, 172)) + (255,))
    patch.line([(cx, top - 2), (cx + 1, top - 20 * scale)], (40, 30, 26, 255), 3.5 * scale)
    patch.paste(base)
    fy = top - 20 * scale - 30 * scale
    if lit > 0.01:
        fl = flicker(t, seed)
        hgt = 74 * scale * lit * (0.92 + 0.4 * (fl - 1))
        sway = (3.5 * math.sin(t * 7.1 + seed) + 2 * math.sin(t * 13.3 + seed)) * scale
        fp = SS(cx - 40 * scale, top - 20 * scale - 110 * scale, 80 * scale, 112 * scale)
        by = top - 18 * scale
        for col, sc in [((255, 170, 70, 210), 1.0), ((255, 214, 130, 235), 0.74), ((255, 246, 214, 255), 0.46)]:
            pts = []
            for j in range(48):
                a = 2 * math.pi * j / 48
                yv = math.cos(a)
                wv = math.sin(a) * (0.5 + 0.5 * yv) ** 0.75 * (1 + 0.15 * yv)
                pts.append((cx + wv * 15 * scale * sc * max(lit, 0.4) + sway * (1 - yv) / 2,
                            by - (1 - yv) / 2 * hgt * sc - 8 * scale * (1 - sc)))
            fp.poly(pts, col)
        fp.paste(base)
        fy = by - hgt * 0.4
    return cx, fy
