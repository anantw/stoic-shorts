"""Render one quote to a finished, checked video plus its cover, caption and record."""
from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import tempfile
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PIL import Image

from . import __version__
from .audio import Kit, write_wav
from .config import FONT_DIR, PKG_DIR, W, H, Config
from .gfx import ease, ramp
from .quotes import Quote
from .scenes import SCENES, choose_scene
from .text import TextTrack
from .timing import timing_for


@lru_cache(maxsize=1)
def code_hash() -> str:
    """Any change to drawing code or fonts invalidates cached renders."""
    h = hashlib.sha1(__version__.encode())
    for p in sorted(PKG_DIR.rglob("*.py")) + sorted(FONT_DIR.glob("*.ttf")):
        h.update(p.read_bytes())
    return h.hexdigest()[:10]


def cache_key(q: Quote, scene: str, cfg: Config) -> str:
    blob = json.dumps([q.to_row(), scene, cfg.render_fingerprint(), code_hash()], sort_keys=True)
    return hashlib.sha1(blob.encode()).hexdigest()[:16]


class Film:
    """Everything needed to draw any frame and the score of one quote's film."""

    def __init__(self, q: Quote, cfg: Config, scene_name: str | None = None):
        self.q, self.cfg = q, cfg
        self.scene_name = scene_name or choose_scene(q, cfg.themes)
        words = len(q.text.replace("|", " ").split())
        self.timing = timing_for(words, cfg.fps, cfg.min_seconds, cfg.max_seconds)
        self.scene = SCENES[self.scene_name](self.timing, q.seed(), cfg)
        self.text = TextTrack(q, self.timing, cfg)

    def frame(self, t: float) -> Image.Image:
        img = self.scene.frame(t)
        self.text.draw(img, t)
        end = ramp(t, self.timing.dur - 0.45, self.timing.dur)
        if end > 0:
            img.alpha_composite(Image.new("RGBA", (W, H), (0, 0, 0, int(255 * ease(end) * 0.85))))
        return img.convert("RGB")

    def sound(self):
        return self.scene.sound(Kit(self.timing.dur, self.q.seed()))


@dataclass
class Result:
    id: str
    scene: str
    path: Path
    status: str           # rendered | cached | failed
    seconds: float = 0.0
    error: str = ""


def caption_text(q: Quote, cfg: Config) -> str:
    cap = cfg.captions
    tags = list(cap.get("base_tags", []))
    tags += cap.get("philosopher_tags", {}).get(q.philosopher, [])
    for th in q.themes:
        tags += cap.get("theme_tags", {}).get(th, [])
    seen, uniq = set(), []
    for tg in tags:
        if tg.lower() not in seen:
            seen.add(tg.lower())
            uniq.append(tg)
    body = q.text.replace("|", " ")
    parts = [f"“{' '.join(body.split())}”", q.attribution, ""]
    if cap.get("cta"):
        parts += [cap["cta"], ""]
    parts.append(" ".join(uniq))
    return "\n".join(parts) + "\n"


def _run(cmd: list[str], **kw) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def _loudnorm_args(wav: Path, target: float) -> str:
    """Two-pass loudnorm: measure, then apply one linear gain so every film sits at the same
    loudness without pumping."""
    r = _run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af",
              f"loudnorm=I={target}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"])
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S)
    if not m:
        return f"loudnorm=I={target}:TP=-1.5:LRA=11"
    j = json.loads(m.group(0))
    return (f"loudnorm=I={target}:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
            f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:"
            f"offset={j['target_offset']}:linear=true")


def verify(path: Path, dur: float) -> str:
    """Return '' if the file decodes in full at the right length with audio; else a reason."""
    r = _run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type:format=duration",
              "-of", "json", str(path)])
    if r.returncode:
        return f"ffprobe failed: {r.stderr.strip()[:200]}"
    j = json.loads(r.stdout)
    kinds = sorted(s["codec_type"] for s in j.get("streams", []))
    if kinds != ["audio", "video"]:
        return f"streams are {kinds}"
    got = float(j["format"]["duration"])
    if abs(got - dur) > 0.1:
        return f"duration {got:.2f}s, expected {dur:.2f}s"
    r = _run(["ffmpeg", "-v", "error", "-xerror", "-i", str(path), "-map", "0:v:0", "-map", "0:a:0",
              "-f", "null", "-"])
    if r.returncode or r.stderr.strip():
        return f"decode errors: {r.stderr.strip()[:200]}"
    return ""


def render_quote(q: Quote, cfg: Config, out_dir: Path, scene_name: str | None = None,
                 force: bool = False, threads: int = 2) -> Result:
    t0 = time.time()
    out_dir.mkdir(parents=True, exist_ok=True)
    film_scene = scene_name or choose_scene(q, cfg.themes)
    mp4, meta = out_dir / f"{q.id}.mp4", out_dir / f"{q.id}.json"
    key = cache_key(q, film_scene, cfg)
    if not force and mp4.exists() and meta.exists():
        try:
            if json.loads(meta.read_text()).get("key") == key:
                return Result(q.id, film_scene, mp4, "cached")
        except (json.JSONDecodeError, OSError):
            pass   # unreadable record: render again
    try:
        film = Film(q, cfg, film_scene)
        tm = film.timing
        with tempfile.TemporaryDirectory(prefix="ss_") as td:
            pic, wav = Path(td) / "pic.mp4", Path(td) / "score.wav"
            p = subprocess.Popen(
                ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                 "-r", str(tm.fps), "-i", "-", "-c:v", "libx264", "-preset", "veryfast", "-crf", str(cfg.crf),
                 "-threads", str(threads), "-pix_fmt", "yuv420p", "-color_primaries", "bt709",
                 "-color_trc", "bt709", "-colorspace", "bt709", str(pic)],
                stdin=subprocess.PIPE, stderr=subprocess.PIPE)
            cover_t = min(tm.t_end + 1.3, tm.dur - 0.5)
            cover = None
            for i in range(tm.frames):
                t = i / tm.fps
                im = film.frame(t)
                if cover is None and t >= cover_t:
                    cover = im
                p.stdin.write(im.tobytes())
            p.stdin.close()
            err = p.stderr.read().decode()
            if p.wait():
                raise RuntimeError(f"video encode failed: {err[:300]}")
            write_wav(wav, film.sound())
            tmp = out_dir / f".{q.id}.tmp.mp4"
            r = _run(["ffmpeg", "-y", "-v", "error", "-i", str(pic), "-i", str(wav), "-map", "0:v:0",
                      "-map", "1:a:0", "-c:v", "copy", "-af", _loudnorm_args(wav, cfg.loudness),
                      "-ar", "48000", "-c:a", "aac", "-b:a", "192k", "-t", f"{tm.dur:.3f}",
                      "-movflags", "+faststart", str(tmp)])
            if r.returncode:
                raise RuntimeError(f"mux failed: {r.stderr[:300]}")
            problem = verify(tmp, tm.dur)
            if problem:
                tmp.unlink(missing_ok=True)
                raise RuntimeError(f"check failed: {problem}")
            os.replace(tmp, mp4)
        (cover or film.frame(cover_t)).save(out_dir / f"{q.id}.jpg", quality=92)
        (out_dir / f"{q.id}.txt").write_text(caption_text(q, cfg), encoding="utf-8")
        meta.write_text(json.dumps({
            "id": q.id, "key": key, "scene": film_scene, "seconds": tm.dur,
            "philosopher": q.philosopher, "work": q.work_title, "citation": q.citation,
            "translator": q.translator, "themes": q.themes, "uk_eu_safe": q.uk_eu_safe,
            "text": q.text, "kicker": q.kicker, "rendered_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        }, ensure_ascii=False, indent=1), encoding="utf-8")
        return Result(q.id, film_scene, mp4, "rendered", time.time() - t0)
    except Exception as e:  # one bad card must not stop a batch of hundreds; it is reported
        return Result(q.id, film_scene, mp4, "failed", time.time() - t0, f"{type(e).__name__}: {e}")


def contact_sheet(q: Quote, cfg: Config, path: Path, scene_name: str | None = None, n: int = 8) -> Path:
    """Quick look without encoding: n frames across the film, side by side."""
    film = Film(q, cfg, scene_name)
    tm = film.timing
    times = [tm.dur * (i + 0.5) / n for i in range(n)]
    times[-1] = min(times[-1], tm.dur - 0.5)
    w, h = 270, 480
    sheet = Image.new("RGB", (n * (w + 8), h + 30), "white")
    from PIL import ImageDraw
    d = ImageDraw.Draw(sheet)
    for i, t in enumerate(times):
        sheet.paste(film.frame(t).resize((w, h), Image.LANCZOS), (i * (w + 8), 0))
        d.text((i * (w + 8) + 6, h + 8), f"{t:.1f}s", fill=(0, 0, 0))
    sheet.save(path)
    return path
