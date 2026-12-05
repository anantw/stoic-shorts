"""Scene contract.

A scene is one small film about one change: something happens, and the change lands at
`timing.t_turn`, the moment the quote's turn line appears. Scenes draw everything except
text, and keep their action below y ~ 820 so the quote band (top) stays readable.
`seed` varies details (positions, timings, key) so two cards on one scene still differ.
"""
from __future__ import annotations

import numpy as np
from PIL import Image

from ..audio import Kit
from ..timing import Timing


class Scene:
    name = "base"
    description = ""

    def __init__(self, timing: Timing, seed: int, cfg):
        self.tm = timing
        self.seed = seed
        self.cfg = cfg
        self.rng = np.random.default_rng(seed)
        self.setup()

    def setup(self) -> None:
        """Precompute static layers."""

    def frame(self, t: float) -> Image.Image:
        """Full 1080x1920 RGBA picture at time t (no text)."""
        raise NotImplementedError

    def sound(self, kit: Kit) -> np.ndarray:
        """Stereo float array (n, 2), already mastered with kit.master()."""
        raise NotImplementedError

    # helpers shared by scenes
    @property
    def turn(self) -> float:
        return self.tm.t_turn

    @property
    def dur(self) -> float:
        return self.tm.dur
