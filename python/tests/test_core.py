"""Fast checks (no video encoding): quote splitting, scene choice, timing, text fit, and
that every scene draws a sane frame and a sane score."""
import unittest
from pathlib import Path

import numpy as np

from stoicshorts.audio import Kit
from stoicshorts.config import load_config
from stoicshorts.quotes import Quote, load_quotes, split_quote
from stoicshorts.render import Film, caption_text
from stoicshorts.scenes import SCENES, choose_scene
from stoicshorts.text import MAX_QUOTE_H, TOP
from stoicshorts.timing import timing_for

ROOT = Path(__file__).resolve().parents[1]
CFG = load_config(ROOT / "stoic_shorts.toml")


def q(text, themes=("fear",), id="t-1", **kw):
    return Quote(id=id, text=text, philosopher="Seneca", philosopher_short="Seneca",
                 work_code="ep", citation="13.4", translator="Gummere 1917-25", themes=list(themes), **kw)


class Splitting(unittest.TestCase):
    def test_two_sentences(self):
        self.assertEqual(split_quote("Some are up to us. Some are not."), ("Some are up to us.", "Some are not."))

    def test_closing_quote_mark(self):
        a, b = split_quote("We say ‘these things happen.’ Think the same when it’s yours.")
        self.assertTrue(a.endswith("happen.’"))
        self.assertEqual(b, "Think the same when it’s yours.")

    def test_single_sentence_clause(self):
        self.assertEqual(split_quote("We suffer more often in imagination than in reality."),
                         ("We suffer more often in imagination", "than in reality."))

    def test_manual_split_wins(self):
        self.assertEqual(split_quote("A b c | d e"), ("A b c", "d e"))


class Choosing(unittest.TestCase):
    def test_stable_and_mapped(self):
        a = choose_scene(q("x", ("fear",)), CFG.themes)
        self.assertEqual(a, "moth")
        self.assertEqual(a, choose_scene(q("x", ("fear",)), CFG.themes))

    def test_override_and_default(self):
        self.assertEqual(choose_scene(q("x", ("fear",), scene="sail"), CFG.themes), "sail")
        self.assertIn(choose_scene(q("x", ()), CFG.themes), SCENES)


class TimingAndText(unittest.TestCase):
    def test_timing_bounds(self):
        for words in (3, 12, 25, 60):
            tm = timing_for(words)
            self.assertTrue(10.0 <= tm.dur <= 15.0)
            self.assertLess(tm.t_text, tm.t_turn)
            self.assertLessEqual(tm.t_turn + 1.4, tm.t_end)

    def test_every_quote_fits_the_band(self):
        quotes = load_quotes(CFG.quotes_path)
        self.assertGreater(len(quotes), 100)
        for qu in quotes[::7]:
            film = Film(qu, CFG)
            self.assertLessEqual(film.text.bottom, TOP + 80 + MAX_QUOTE_H + 20, qu.id)
            self.assertGreaterEqual(film.text.size, 52, qu.id)

    def test_caption(self):
        c = caption_text(q("We suffer more often in imagination than in reality."), CFG)
        self.assertIn("— Seneca, Letters to Lucilius 13.4", c)
        self.assertIn("#seneca", c)


class Scenes(unittest.TestCase):
    def test_each_scene_draws_and_sounds(self):
        for name in SCENES:
            film = Film(q("We suffer more often in imagination than in reality.", id=f"s-{name}"), CFG, name)
            tm = film.timing
            for t in (0.1, tm.t_turn - 1.0, tm.t_turn + 0.5, tm.dur - 0.1):
                im = film.frame(t)
                self.assertEqual(im.size, (1080, 1920), name)
                arr = np.asarray(im, np.float32)
                self.assertTrue(np.isfinite(arr).all(), name)
            mid = np.asarray(film.frame(tm.t_turn), np.float32)
            self.assertGreater(mid.std(), 8.0, f"{name}: frame at turn looks blank")
            snd = film.scene.sound(Kit(tm.dur, 1))
            self.assertEqual(snd.shape[1], 2)
            self.assertTrue(np.isfinite(snd).all(), name)
            self.assertLessEqual(np.abs(snd).max(), 1.0, name)


if __name__ == "__main__":
    unittest.main()
