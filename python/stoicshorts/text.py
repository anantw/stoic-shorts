"""On-screen text: kicker (who/where), the quote in two beats, and the end card.
Layout fits any quote of up to ~30 words into the top band, which scenes keep clear."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .config import FONT_DIR, W, H
from .gfx import ease, ramp

TOP = 250            # Instagram/TikTok cover the top ~250 px and bottom ~270 px with UI
MAX_W = 900
MAX_QUOTE_H = 470    # quote block must end by ~TOP+90+470 = 810; scenes act below that


@lru_cache(maxsize=None)
def font(name: str, size: int, wght: int | None = None) -> ImageFont.FreeTypeFont:
    f = ImageFont.truetype(str(FONT_DIR / name), size)
    if wght is not None:
        try:
            f.set_variation_by_axes([wght])
        except Exception:  # static font file: no weight axis, the file's own weight is fine
            pass
    return f


def wrap(text: str, fnt, width: int) -> list[str]:
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if d.textlength(trial, font=fnt) <= width or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    # avoid a single orphan word on the last line when it can be balanced
    if len(lines) >= 2 and len(lines[-1].split()) == 1 and len(lines[-2].split()) > 2:
        prev = lines[-2].split()
        lines[-2], lines[-1] = " ".join(prev[:-1]), f"{prev[-1]} {lines[-1]}"
    return lines


@dataclass
class Layer:
    img: Image.Image
    x: int
    y: int


def render_lines(lines, y, fnt, fill, tracking=0, halo=0.6) -> tuple[Layer, int]:
    """Centred lines on one RGBA layer with a soft dark halo so cream text holds over light.
    Returns the layer and the y just below it."""
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    asc, desc = fnt.getmetrics()
    lh = int((asc + desc) * 1.02)
    for line in lines:
        if tracking:
            ws = [d.textlength(ch, font=fnt) for ch in line]
            x = (W - (sum(ws) + tracking * (len(line) - 1))) / 2
            for ch, wd in zip(line, ws):
                d.text((x, y), ch, font=fnt, fill=fill)
                x += wd + tracking
        else:
            d.text(((W - d.textlength(line, font=fnt)) / 2, y), line, font=fnt, fill=fill)
        y += lh
    if halo:
        a = lay.split()[3].filter(ImageFilter.GaussianBlur(10))
        hl = Image.new("RGBA", (W, H), (14, 12, 30, 0))
        hl.putalpha(a.point(lambda v: min(255, int(v * halo))))
        hl.alpha_composite(lay)
        lay = hl
    box = lay.getbbox() or (0, 0, 1, 1)
    return Layer(lay.crop(box), box[0], box[1]), y


class TextTrack:
    """Builds every text layer once, then composites them per frame by time."""

    def __init__(self, quote, timing, cfg):
        cream, accent = cfg.cream + (255,), cfg.accent + (255,)
        setup, turn = quote.parts()
        self.timing = timing
        # kicker: shrink until it fits one line
        ks = 36
        while ks > 22:
            kf = font("Cinzel[wght].ttf", ks, 600)
            d = ImageDraw.Draw(Image.new("L", (1, 1)))
            if d.textlength(quote.kicker, font=kf) + 6 * len(quote.kicker) <= MAX_W:
                break
            ks -= 2
        self.kicker, _ = render_lines([quote.kicker], TOP, kf, accent, tracking=6 if ks >= 30 else 4)
        # quote: largest size whose wrapped set-up + turn fit the band
        for size in range(92, 50, -4):
            fr = font("EBGaramond[wght].ttf", size, 460)
            fi = font("EBGaramond-Italic[wght].ttf", size, 460)
            sl = wrap(setup, fr, MAX_W) if setup else []
            tl = wrap(turn, fi, MAX_W) if turn else []
            asc, desc = fr.getmetrics()
            lh = (asc + desc) * 1.02
            if (len(sl) + len(tl)) * lh + (14 if tl else 0) <= MAX_QUOTE_H:
                break
        self.size = size
        y = TOP + 80
        self.setup_lines = []
        for line in sl:
            lay, y = render_lines([line], y, fr, cream)
            self.setup_lines.append(lay)
        y += 14
        self.turn_lines = []
        for line in tl:
            lay, y = render_lines([line], y, fi, cream)
            self.turn_lines.append(lay)
        self.bottom = y
        self.end = []
        if cfg.end_card and cfg.brand_name:
            mf = font("Cinzel[wght].ttf", 30, 700)
            sf = font("EBGaramond-Italic[wght].ttf", 38, 520)
            ey = self.bottom + 34          # under the quote: scenes keep this band clear
            m, ey = render_lines([cfg.brand_name], ey, mf, cream, tracking=10, halo=0.85)
            self.end.append(m)
            if cfg.tagline:
                s, _ = render_lines([cfg.tagline], ey + 4, sf, cream, halo=1.0)
                self.end.append(s)

    @staticmethod
    def _put(base, lay: Layer, alpha, dy=0.0):
        if alpha <= 0.001:
            return
        img = lay.img
        if alpha < 0.999:
            img = img.copy()
            img.putalpha(img.split()[3].point(lambda v: int(v * alpha)))
        base.alpha_composite(img, (lay.x, int(lay.y + dy)))

    def draw(self, base: Image.Image, t: float):
        tm = self.timing
        f = lambda t0, d=0.7: ease(ramp(t, t0, t0 + d))
        self._put(base, self.kicker, f(0.5))
        for i, lay in enumerate(self.setup_lines):
            a = f(tm.t_text + 0.45 * i, 0.8)
            self._put(base, lay, a, 12 * (1 - a))
        for i, lay in enumerate(self.turn_lines):
            a = f(tm.t_turn + 0.2 + 0.35 * i, 0.9)
            self._put(base, lay, a, 12 * (1 - a))
        for i, lay in enumerate(self.end):
            self._put(base, lay, f(tm.t_end + 0.3 * i, 0.8))
