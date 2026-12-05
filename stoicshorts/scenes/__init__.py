"""Scene registry and theme -> scene choice."""
from __future__ import annotations

import hashlib

from .base import Scene
from .candles import Candles
from .hourglass import Hourglass
from .moonpond import Moonpond
from .moth import Moth
from .sail import Sail
from .sprout import Sprout
from .sunrise import Sunrise
from .waves import Waves

SCENES: dict[str, type[Scene]] = {s.name: s for s in
                                  (Moth, Waves, Hourglass, Moonpond, Sprout, Candles, Sunrise, Sail)}


def choose_scene(quote, themes_map: dict[str, list[str]]) -> str:
    """Stable per card id: the first theme's scenes get double weight, later themes add
    variety. An explicit `scene` column wins."""
    if quote.scene and quote.scene in SCENES:
        return quote.scene
    pool: list[str] = []
    for i, th in enumerate(quote.themes):
        for s in themes_map.get(th, []):
            if s in SCENES:
                pool += [s] * (2 if i == 0 else 1)
    if not pool:
        pool = [s for s in themes_map.get("default", list(SCENES)) if s in SCENES] or list(SCENES)
    h = int(hashlib.sha1(quote.id.encode()).hexdigest()[:8], 16)
    return pool[h % len(pool)]
