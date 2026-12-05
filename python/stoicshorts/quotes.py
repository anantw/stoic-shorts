"""Quotes: loading, importing from the BeVirtus content sheet, and splitting into the
set-up line (shown early) and the turn line (revealed when the scene's change lands)."""
from __future__ import annotations

import csv
import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

# Same table as stoic-repo content/pipeline/build_pack.py WORKS, with a short form for the
# on-screen kicker (the caption carries the full title).
WORKS = {
    "med": ("Meditations", "Meditations"),
    "ep": ("Letters to Lucilius", "Letters"),
    "ira": ("On Anger", "On Anger"),
    "prov": ("On Providence", "On Providence"),
    "const": ("On Firmness", "On Firmness"),
    "brev": ("On the Shortness of Life", "Shortness of Life"),
    "tranq": ("On Tranquillity of Mind", "On Tranquillity"),
    "disc": ("Discourses", "Discourses"),
    "ench": ("Enchiridion", "Enchiridion"),
    "dl": ("Lives of the Eminent Philosophers", "Lives"),
    "hymn": ("Hymn to Zeus", "Hymn to Zeus"),
    "off": ("On Duties", "On Duties"),
    "fin": ("On Ends", "On Ends"),
    "pcato": ("Life of Cato the Younger", "Life of Cato"),
}

COLUMNS = ["id", "philosopher", "philosopher_short", "work_code", "citation", "translator",
           "reported_by", "text", "split", "themes", "uk_eu_safe", "scene", "enabled"]


@dataclass
class Quote:
    id: str
    text: str
    philosopher: str
    philosopher_short: str = ""
    work_code: str = ""
    citation: str = ""
    translator: str = ""
    reported_by: str = ""
    split: str = ""            # optional: the text with one "|" where the turn line starts
    themes: list[str] = field(default_factory=list)
    uk_eu_safe: str = "Yes"
    scene: str = ""            # optional: force a scene
    enabled: bool = True

    @property
    def work_title(self) -> str:
        return WORKS.get(self.work_code, (self.work_code, self.work_code))[0]

    @property
    def work_short(self) -> str:
        return WORKS.get(self.work_code, (self.work_code, self.work_code))[1]

    @property
    def kicker(self) -> str:
        who = self.philosopher_short or self.philosopher
        src = f"{self.work_short} {self.citation}".strip()
        if self.reported_by:
            src = f"in {self.reported_by}, {src}"
        return f"{who}  ·  {src}".upper()

    @property
    def attribution(self) -> str:
        src = f"{self.work_title} {self.citation}".strip()
        if self.reported_by:
            src = f"{self.reported_by}, {src}"
        tr = f" (after {self.translator})" if self.translator else ""
        return f"— {self.philosopher}, {src}{tr}"

    def seed(self) -> int:
        return int(hashlib.sha1(self.id.encode()).hexdigest()[:8], 16)

    def parts(self) -> tuple[str, str]:
        return split_quote(self.split or self.text)

    def to_row(self) -> dict:
        return {"id": self.id, "philosopher": self.philosopher,
                "philosopher_short": self.philosopher_short, "work_code": self.work_code,
                "citation": self.citation, "translator": self.translator,
                "reported_by": self.reported_by, "text": self.text, "split": self.split,
                "themes": " ".join(self.themes), "uk_eu_safe": self.uk_eu_safe,
                "scene": self.scene, "enabled": "yes" if self.enabled else "no"}


_SENT = re.compile(r"(?:(?<=[.!?…])|(?<=[.!?…][’”'\"]))\s+(?=[A-Z‘“\"'(])")


def split_quote(text: str) -> tuple[str, str]:
    """Return (setup, turn). The turn line is what the scene's change answers, so it is the
    last sentence, or the last clause of a single sentence. Empty turn = show it all at once."""
    text = " ".join(text.split())
    if "|" in text:
        a, b = text.split("|", 1)
        return a.strip(), b.strip()
    sents = [s for s in _SENT.split(text) if s]
    if len(sents) >= 2:
        return " ".join(sents[:-1]).strip(), sents[-1].strip()
    # one sentence: break at the last strong pause past ~35% of its length
    n = len(text)
    best = -1
    for m in re.finditer(r"[,;:—–]\s", text):
        if 0.35 * n <= m.end() <= 0.8 * n:
            best = m.end()
    if best > 0:
        return text[:best].strip(), text[best:].strip()
    for word in (" but ", " instead of ", " unless ", " as long as ", " not ", " than ", " and "):
        i = text.rfind(word, int(0.3 * n), int(0.8 * n))
        if i > 0:
            return text[:i].strip(), text[i:].strip()
    return text, ""


def load_quotes(path: Path) -> list[Quote]:
    out = []
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if not (r.get("id") and r.get("text")):
                continue
            out.append(Quote(
                id=r["id"].strip(), text=r["text"].strip(), philosopher=r.get("philosopher", "").strip(),
                philosopher_short=r.get("philosopher_short", "").strip(),
                work_code=r.get("work_code", "").strip(), citation=r.get("citation", "").strip(),
                translator=r.get("translator", "").strip(), reported_by=r.get("reported_by", "").strip(),
                split=r.get("split", "").strip(), themes=r.get("themes", "").split(),
                uk_eu_safe=r.get("uk_eu_safe", "Yes").strip() or "Yes",
                scene=r.get("scene", "").strip(),
                enabled=r.get("enabled", "yes").strip().lower() not in ("no", "0", "false", "n")))
    return out


def save_quotes(quotes: list[Quote], path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for q in quotes:
            w.writerow(q.to_row())


def import_cards(cards_csv: Path, out_csv: Path, field_name: str = "widget_excerpt",
                 philosophers_csv: Path | None = None) -> tuple[int, int]:
    """Copy Approved cards from the BeVirtus sheet export (stoic-repo content/source/cards.csv).
    Keeps hand edits already made in out_csv (split, scene, enabled) for ids that still exist.
    Returns (imported, kept_edits)."""
    shorts = {}
    pc = philosophers_csv or cards_csv.with_name("philosophers.csv")
    if pc.exists():
        with open(pc, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                shorts[r["name"]] = r.get("short_name") or r["name"]
    previous = {q.id: q for q in load_quotes(out_csv)} if out_csv.exists() else {}
    quotes, kept = [], 0
    with open(cards_csv, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r.get("status") != "Approved":
                continue
            text = (r.get(field_name) or r.get("widget_excerpt") or "").strip()
            if not text:
                continue
            q = Quote(id=r["id"], text=text, philosopher=r["philosopher"],
                      philosopher_short=shorts.get(r["philosopher"], r["philosopher"]),
                      work_code=r["work_code"], citation=r["citation"], translator=r["translator"],
                      reported_by=r.get("reported_by", ""),
                      themes=[t for t in (r.get("theme_1"), r.get("theme_2"), r.get("theme_3")) if t],
                      uk_eu_safe=(r.get("UK/EU safe") or "Check").strip())
            old = previous.get(q.id)
            if old and (old.split or old.scene or not old.enabled):
                # a manual split only survives if the text it splits is unchanged
                if old.split and old.split.replace("|", "").split() == q.text.split():
                    q.split = old.split
                q.scene, q.enabled = old.scene, old.enabled
                kept += 1
            quotes.append(q)
    save_quotes(quotes, out_csv)
    return len(quotes), kept
