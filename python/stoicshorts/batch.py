"""Pick quotes, split work across machines (shards) and processes, keep a manifest."""
from __future__ import annotations

import csv
import json
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

from .config import Config, load_config
from .quotes import Quote, load_quotes
import shutil

from .render import Result, cache_key, render_quote
from .scenes import choose_scene


def select(quotes: list[Quote], cfg: Config, ids=None, themes=None, scenes=None,
           philosophers=None, include_us_only=False, limit=None, shard=None) -> list[Quote]:
    out = []
    for q in quotes:
        if not q.enabled:
            continue
        if ids and q.id not in ids:
            continue
        if cfg.uk_eu_safe_only and not include_us_only and q.uk_eu_safe != "Yes" and not ids:
            continue
        if themes and not set(themes) & set(q.themes):
            continue
        if philosophers and not any(p.lower() in q.philosopher.lower() for p in philosophers):
            continue
        if scenes and choose_scene(q, cfg.themes) not in scenes:
            continue
        out.append(q)
    if shard:
        # by id hash, not position, so adding cards never moves old ones to another shard
        # (each CI shard keeps its own cache of finished videos)
        i, n = shard
        out = [q for q in out if q.seed() % n == i]
    if limit:
        out = out[:limit]
    return out


def is_current(q: Quote, cfg: Config, out_dir: Path) -> bool:
    meta = out_dir / f"{q.id}.json"
    if not (meta.exists() and (out_dir / f"{q.id}.mp4").exists()):
        return False
    try:
        return json.loads(meta.read_text()).get("key") == cache_key(q, choose_scene(q, cfg.themes), cfg)
    except (json.JSONDecodeError, OSError):
        return False


def only_new(quotes: list[Quote], cfg: Config, out_dir: Path, n: int) -> list[Quote]:
    """The first n selected cards that are not already rendered and up to date."""
    return [q for q in quotes if not is_current(q, cfg, out_dir)][:n]


def export_new(results: list[Result], out_dir: Path, dest: Path) -> int:
    """Copy just this run's fresh videos (+ cover, caption, record) to dest for upload."""
    dest.mkdir(parents=True, exist_ok=True)
    n = 0
    for r in results:
        if r.status != "rendered":
            continue
        for ext in ("mp4", "jpg", "txt", "json"):
            src = out_dir / f"{r.id}.{ext}"
            if src.exists():
                shutil.copy2(src, dest / src.name)
        n += 1
    write_manifest(dest)
    return n


def _work(args):
    qrow, cfg_path, out_dir, force = args
    cfg = load_config(cfg_path)
    return render_quote(Quote(**qrow), cfg, Path(out_dir), force=force, threads=1)


def run_batch(quotes: list[Quote], cfg: Config, out_dir: Path, jobs: int = 0, force=False,
              log=print) -> list[Result]:
    jobs = jobs or max(1, (os.cpu_count() or 2))
    out_dir.mkdir(parents=True, exist_ok=True)
    rows = [{k: getattr(q, k) for k in Quote.__dataclass_fields__} for q in quotes]
    args = [(r, str(cfg.path) if cfg.path else None, str(out_dir), force) for r in rows]
    results: list[Result] = []
    t0 = time.time()
    log(f"Rendering {len(args)} video(s) with {jobs} worker(s) into {out_dir}")
    if jobs == 1:
        it = (_work(a) for a in args)
        for k, r in enumerate(it, 1):
            results.append(r)
            _report(log, k, len(args), r)
    else:
        with ProcessPoolExecutor(max_workers=jobs) as ex:
            futs = [ex.submit(_work, a) for a in args]
            for k, f in enumerate(as_completed(futs), 1):
                r = f.result()
                results.append(r)
                _report(log, k, len(args), r)
    write_manifest(out_dir)
    done = sum(r.status == "rendered" for r in results)
    cached = sum(r.status == "cached" for r in results)
    failed = [r for r in results if r.status == "failed"]
    log(f"Done in {time.time() - t0:.0f}s: {done} rendered, {cached} already up to date, {len(failed)} failed")
    for r in failed:
        log(f"  FAILED {r.id}: {r.error}")
    return results


def _report(log, k, n, r: Result):
    extra = f" ({r.seconds:.0f}s)" if r.status == "rendered" else (f" — {r.error}" if r.error else "")
    log(f"[{k}/{n}] {r.status:8s} {r.id:14s} {r.scene}{extra}")


def write_manifest(out_dir: Path) -> Path:
    """One row per finished video in out_dir, for scheduling posts or uploading in bulk."""
    rows = []
    for meta in sorted(out_dir.glob("*.json")):
        try:
            m = json.loads(meta.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            continue
        if not (out_dir / f"{m['id']}.mp4").exists():
            continue
        rows.append({"id": m["id"], "video": f"{m['id']}.mp4", "cover": f"{m['id']}.jpg",
                     "caption_file": f"{m['id']}.txt", "scene": m["scene"], "seconds": m["seconds"],
                     "philosopher": m["philosopher"], "work": m["work"], "citation": m["citation"],
                     "themes": " ".join(m["themes"]), "uk_eu_safe": m["uk_eu_safe"], "text": m["text"]})
    path = out_dir / "manifest.csv"
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]) if rows else ["id"])
        w.writeheader()
        w.writerows(rows)
    return path
