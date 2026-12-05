"""Settings from stoic_shorts.toml, with defaults so a missing key never breaks a batch."""
from __future__ import annotations

import hashlib
import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent
ROOT = PKG_DIR.parent
FONT_DIR = ROOT / "assets" / "fonts"

# Scenes are drawn for a 9:16 phone frame; every coordinate in scenes/ assumes this size.
W, H = 1080, 1920


def hex_rgb(h: str) -> tuple[int, int, int]:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]


@dataclass
class Config:
    raw: dict = field(default_factory=dict)
    path: Path | None = None

    def get(self, section: str, key: str, default=None):
        return self.raw.get(section, {}).get(key, default)

    # brand
    @property
    def navy(self): return hex_rgb(self.get("brand", "navy", "#1E1B3A"))
    @property
    def cream(self): return hex_rgb(self.get("brand", "cream", "#F4F1EC"))
    @property
    def accent(self): return hex_rgb(self.get("brand", "accent", "#C2552D"))
    @property
    def brand_name(self): return self.get("brand", "name", "BEVIRTUS")
    @property
    def tagline(self): return self.get("brand", "tagline", "")
    @property
    def end_card(self): return bool(self.get("brand", "end_card", True))

    # video
    @property
    def fps(self): return int(self.get("video", "fps", 30))
    @property
    def min_seconds(self): return float(self.get("video", "min_seconds", 10.0))
    @property
    def max_seconds(self): return float(self.get("video", "max_seconds", 15.0))
    @property
    def crf(self): return int(self.get("video", "crf", 18))
    @property
    def loudness(self): return float(self.get("video", "loudness_lufs", -14.0))

    # content
    @property
    def quotes_path(self) -> Path:
        p = Path(self.get("content", "quotes", "quotes/quotes.csv"))
        return p if p.is_absolute() else (self.base_dir / p)
    @property
    def text_field(self): return self.get("content", "field", "widget_excerpt")
    @property
    def uk_eu_safe_only(self): return bool(self.get("content", "uk_eu_safe_only", True))

    @property
    def themes(self) -> dict[str, list[str]]:
        return self.raw.get("themes", {"default": ["moth"]})

    @property
    def captions(self) -> dict:
        return self.raw.get("captions", {})

    @property
    def base_dir(self) -> Path:
        return self.path.parent if self.path else ROOT

    def render_fingerprint(self) -> str:
        """Settings that change pixels or sound; part of each video's cache key."""
        keep = {k: self.raw.get(k, {}) for k in ("brand", "video")}
        return hashlib.sha1(json.dumps(keep, sort_keys=True).encode()).hexdigest()[:10]


def load_config(path: str | Path | None = None) -> Config:
    p = Path(path) if path else Path.cwd() / "stoic_shorts.toml"
    if not p.exists():
        p = ROOT / "stoic_shorts.toml"
    if not p.exists():
        return Config()
    with open(p, "rb") as f:
        return Config(tomllib.load(f), p)
