"""stoic-shorts command line."""
from __future__ import annotations

import argparse
import collections
import sys
from pathlib import Path

from .batch import export_new, only_new, run_batch, select
from .config import load_config
from .quotes import import_cards, load_quotes
from .render import contact_sheet, render_quote
from .scenes import SCENES, choose_scene


def _shard(s: str | None):
    if not s:
        return None
    i, n = s.split("/")
    i, n = int(i), int(n)
    if not (0 <= i < n):
        raise argparse.ArgumentTypeError("--shard is INDEX/COUNT with 0 <= INDEX < COUNT")
    return i, n


def _filters(p):
    p.add_argument("--id", nargs="*", dest="ids", help="only these card ids")
    p.add_argument("--theme", nargs="*", dest="themes", help="only cards with any of these themes")
    p.add_argument("--scene", nargs="*", dest="scenes", help="only cards that map to these scenes")
    p.add_argument("--philosopher", nargs="*", dest="philosophers")
    p.add_argument("--include-us-only", action="store_true",
                   help="also include cards not public domain in the UK/EU (Gummere, Basore)")
    p.add_argument("--limit", type=int)
    p.add_argument("--shard", type=_shard, help="INDEX/COUNT: this machine's share, e.g. 0/4")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="stoic-shorts", description="Animated Stoic quote shorts, in bulk.")
    ap.add_argument("--config", help="path to stoic_shorts.toml (default: ./stoic_shorts.toml)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("import", help="refresh quotes.csv from the BeVirtus cards.csv export")
    p.add_argument("cards_csv", type=Path)

    p = sub.add_parser("list", help="show how many cards would render, by scene and theme")
    _filters(p)

    sub.add_parser("scenes", help="list scenes and the themes that use them")

    p = sub.add_parser("preview", help="contact sheet of frames (no video), for a quick look")
    p.add_argument("id")
    p.add_argument("--as-scene", dest="as_scene", choices=sorted(SCENES))
    p.add_argument("-o", "--out", type=Path)

    p = sub.add_parser("render", help="render one card")
    p.add_argument("id")
    p.add_argument("--as-scene", dest="as_scene", choices=sorted(SCENES))
    p.add_argument("-o", "--out", type=Path, default=Path("out"))
    p.add_argument("--force", action="store_true")

    p = sub.add_parser("batch", help="render every selected card that is not already up to date")
    _filters(p)
    p.add_argument("-o", "--out", type=Path, default=Path("out"))
    p.add_argument("-j", "--jobs", type=int, default=0, help="parallel renders (default: CPU count)")
    p.add_argument("--force", action="store_true", help="re-render even if up to date")
    p.add_argument("--max-new", type=int, help="render at most N cards that are not yet up to date (0 = all of them)")
    p.add_argument("--export-new", type=Path, help="also copy this run's new videos into this folder")

    a = ap.parse_args(argv)
    cfg = load_config(a.config)

    if a.cmd == "import":
        n, kept = import_cards(a.cards_csv, cfg.quotes_path, cfg.text_field)
        print(f"Imported {n} approved cards into {cfg.quotes_path} (kept manual edits on {kept})")
        return 0

    if a.cmd == "scenes":
        for name, cls in SCENES.items():
            uses = [th for th, sc in cfg.themes.items() if name in sc]
            print(f"{name:10s} {cls.description}  [themes: {', '.join(uses) or '-'}]")
        return 0

    quotes = load_quotes(cfg.quotes_path)
    by_id = {q.id: q for q in quotes}

    if a.cmd in ("preview", "render"):
        q = by_id.get(a.id)
        if not q:
            print(f"No card with id {a.id!r} in {cfg.quotes_path}", file=sys.stderr)
            return 2
        if a.cmd == "preview":
            out = a.out or Path("out") / f"{q.id}_preview.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            contact_sheet(q, cfg, out, a.as_scene)
            print(out)
            return 0
        r = render_quote(q, cfg, a.out, a.as_scene, a.force)
        print(f"{r.status}: {r.path} [{r.scene}] {r.error}")
        return 0 if r.status != "failed" else 1

    sel = select(quotes, cfg, a.ids, a.themes, a.scenes, a.philosophers, a.include_us_only,
                 a.limit, a.shard)
    if a.cmd == "list":
        sc = collections.Counter(choose_scene(q, cfg.themes) for q in sel)
        th = collections.Counter(t for q in sel for t in q.themes)
        print(f"{len(sel)} of {len(quotes)} cards selected")
        print("by scene: " + ", ".join(f"{k} {v}" for k, v in sc.most_common()))
        print("by theme: " + ", ".join(f"{k} {v}" for k, v in th.most_common()))
        return 0

    if a.max_new is not None and not a.force:
        sel = only_new(sel, cfg, a.out, a.max_new or len(sel))   # 0 = every card not yet done
    results = run_batch(sel, cfg, a.out, a.jobs, a.force)
    if a.export_new:
        n = export_new(results, a.out, a.export_new)
        print(f"Copied {n} new video(s) to {a.export_new}")
    return 1 if any(r.status == "failed" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
