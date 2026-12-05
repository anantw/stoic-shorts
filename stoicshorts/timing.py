"""Film clock. Every scene schedules its change to land at t_turn, when the turn line appears."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Timing:
    dur: float      # total seconds
    fps: int
    t_text: float   # set-up line starts
    t_turn: float   # the scene's change completes; turn line appears
    t_end: float    # end card

    @property
    def frames(self) -> int:
        return int(round(self.dur * self.fps))


def timing_for(words: int, fps: int = 30, lo: float = 10.0, hi: float = 15.0) -> Timing:
    # ~3 words a second of comfortable reading, plus room for the change and the end card
    dur = round(min(max(5.0 + 0.36 * words, lo), hi), 1)
    t_turn = round(0.6 * dur, 2)
    return Timing(dur=dur, fps=fps, t_text=1.0, t_turn=t_turn, t_end=round(dur - 2.0, 2))
