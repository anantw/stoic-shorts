"""Sound kit: every score is synthesised from these pieces, so there is no music licensing.
Filters work in the frequency domain (numpy only); films are short, so that is cheap."""
from __future__ import annotations

import wave

import numpy as np

SR = 48000


class Kit:
    def __init__(self, dur: float, seed: int):
        self.dur = dur
        self.n = int(SR * dur)
        self.t = np.arange(self.n) / SR
        self.rng = np.random.default_rng(seed)
        # one musical key per film, chosen from a few calm ones (Hz of the tonic)
        self.root = float(self.rng.choice([110.0, 116.54, 123.47, 130.81, 146.83]))

    # -- building blocks -------------------------------------------------------------
    def noise(self) -> np.ndarray:
        return self.rng.normal(0, 1, self.n)

    def band(self, x: np.ndarray, lo: float, hi: float) -> np.ndarray:
        X = np.fft.rfft(x)
        f = np.fft.rfftfreq(len(x), 1 / SR)
        g = np.ones_like(f)
        if lo > 0:
            g *= 1 / (1 + (lo / np.maximum(f, 1e-3)) ** 4)
        if hi > 0:
            g *= 1 / (1 + (f / hi) ** 4)
        y = np.fft.irfft(X * g, len(x))
        return y / (np.abs(y).max() + 1e-9)

    def env(self, a, b, c, d) -> np.ndarray:
        """0 before a, rises to 1 at b, holds, falls to 0 by d."""
        t = self.t
        up = np.clip((t - a) / max(b - a, 1e-6), 0, 1)
        dn = np.clip((d - t) / max(d - c, 1e-6), 0, 1)
        e = up * dn
        return e * e * (3 - 2 * e)

    def tone(self, f, amp=1.0, phase=0.0) -> np.ndarray:
        return amp * np.sin(2 * np.pi * f * self.t + phase)

    def bell(self, t0, f, amp=0.2, decay=2.6) -> np.ndarray:
        tt = np.clip(self.t - t0, 0, None)
        parts = [(1, 1), (2.0, .35), (2.76, .18), (5.4, .06)]
        s = sum(a * np.sin(2 * np.pi * f * m * tt) * np.exp(-tt * (1 + m * 0.6) / decay) for m, a in parts)
        return s * np.clip(tt / 0.006, 0, 1) * (self.t >= t0) * amp

    def pluck(self, t0, f, amp=0.15, decay=0.35) -> np.ndarray:
        tt = np.clip(self.t - t0, 0, None)
        s = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * np.exp(-tt / decay)
        return s * np.clip(tt / 0.003, 0, 1) * (self.t >= t0) * amp

    def drop(self, t0, f=1400, amp=0.12) -> np.ndarray:
        """Water drop: a short sine that glides down in pitch."""
        tt = np.clip(self.t - t0, 0, None)
        ph = 2 * np.pi * (f * tt - f * 0.55 * tt * tt / 0.12 * 0.5)
        return np.sin(ph) * np.exp(-tt / 0.06) * (self.t >= t0) * amp

    def burst(self, t0, length, lo, hi, amp) -> np.ndarray:
        """Shaped noise hit (splash, crash, whoosh)."""
        x = self.band(self.noise(), lo, hi)
        return x * self.env(t0, t0 + length * 0.15, t0 + length * 0.3, t0 + length) * amp

    def drone(self, amp=0.12, env=None) -> np.ndarray:
        r = self.root / 2
        s = self.tone(r) + 0.6 * self.tone(r * 1.5, phase=1.0) + 0.35 * self.tone(r * 2.007, phase=2.0)
        return s * amp * (1 if env is None else env)

    def pad(self, amp=0.08, env=None, bright=1.0) -> np.ndarray:
        """Soft major chord, detuned pairs so it breathes."""
        r = self.root
        s = 0
        for m, a in ((1, 1), (1.25, .7), (1.5, .8), (2, .45 * bright)):
            s = s + a * (self.tone(r * m) + self.tone(r * m * 1.003, phase=0.7)) / 2
        return s * amp * (1 if env is None else env)

    def room(self, amp=0.05) -> np.ndarray:
        return self.band(self.noise(), 0, 400) * amp

    def chord_notes(self) -> list[float]:
        r = self.root * 4
        return [r, r * 9 / 8, r * 5 / 4, r * 3 / 2, r * 5 / 3, r * 2]   # major pentatonic + octave

    # -- finishing -------------------------------------------------------------------
    def master(self, mono: np.ndarray, side: np.ndarray | None = None) -> np.ndarray:
        """Fade in/out and return stereo; `side` is panned slightly to give width."""
        fade = np.clip(self.t / 0.5, 0, 1) * np.clip((self.dur - self.t) / 0.6, 0, 1)
        L = mono.copy()
        R = mono.copy()
        if side is not None:
            pan = 0.5 + 0.15 * np.sin(2 * np.pi * 0.21 * self.t)
            L += side * (1 - pan) * 1.4
            R += side * pan * 1.4
        st = np.stack([L, R], 1) * fade[:, None]
        return st * (10 ** (-3.0 / 20) / (np.abs(st).max() + 1e-9))


def write_wav(path, stereo: np.ndarray):
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((np.clip(stereo, -1, 1) * 32767).astype(np.int16).tobytes())
