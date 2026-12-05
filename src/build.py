"""Assemble ../index.html: fonts, the MP4 writer, the zip writer, the cards and the app, in one file.

    cd src && npm install && python3 build.py

The cards come from ../quotes/quotes.csv (refresh it from the content sheet with the Python
tool: `stoic-shorts import .../cards.csv`, or load a CSV in the page itself).
"""
import base64
import csv
import json
import pathlib

root = pathlib.Path(__file__).parent
nm = root / "node_modules"
fs = nm / "@fontsource"
faces = [
    ("EB Garamond", 500, "normal", "eb-garamond/files/eb-garamond-latin-500-normal.woff2"),
    ("EB Garamond", 500, "italic", "eb-garamond/files/eb-garamond-latin-500-italic.woff2"),
    ("EB Garamond", 400, "normal", "eb-garamond/files/eb-garamond-latin-400-normal.woff2"),
    ("Cinzel", 600, "normal", "cinzel/files/cinzel-latin-600-normal.woff2"),
    ("Cinzel", 700, "normal", "cinzel/files/cinzel-latin-700-normal.woff2"),
    ("Instrument Sans", 400, "normal", "instrument-sans/files/instrument-sans-latin-400-normal.woff2"),
    ("Instrument Sans", 600, "normal", "instrument-sans/files/instrument-sans-latin-600-normal.woff2"),
]
css = "".join(
    f"@font-face{{font-family:'{n}';font-weight:{w};font-style:{s};font-display:block;"
    f"src:url(data:font/woff2;base64,{base64.b64encode((fs / p).read_bytes()).decode()}) format('woff2')}}\n"
    for n, w, s, p in faces)


def script(p: pathlib.Path) -> str:
    return p.read_text(encoding="utf-8").replace("</script", "<\\/script")


cards = []
with open(root.parent / "quotes" / "quotes.csv", newline="", encoding="utf-8") as f:
    for r in csv.DictReader(f):
        cards.append({
            "id": r["id"], "text": r["text"], "split": r.get("split", ""), "philosopher": r["philosopher"],
            "philosopher_short": r.get("philosopher_short") or r["philosopher"], "work_code": r["work_code"],
            "citation": r["citation"], "translator": r["translator"], "reported_by": r.get("reported_by", ""),
            "themes": r["themes"].split(), "uk": r.get("uk_eu_safe", "Yes"), "scene": r.get("scene", ""),
            "enabled": r.get("enabled", "yes").lower() not in ("no", "0", "false", "n"),
        })

app = "\n".join(script(root / n) for n in ("engine.js", "scenes.js", "app.js"))
html = (root / "shell.html").read_text(encoding="utf-8")
html = html.replace("/*FONTS*/", css)
html = html.replace("/*MUXER*/", script(nm / "mp4-muxer/build/mp4-muxer.js"))
html = html.replace("/*FFLATE*/", script(nm / "fflate/umd/index.js"))
html = html.replace("/*CARDS*/", json.dumps(cards, ensure_ascii=False).replace("</", "<\\/"))
html = html.replace("/*APP*/", app)
(root.parent / "index.html").write_text(html, encoding="utf-8")
print(f"index.html: {len(html) // 1024} KB, {len(cards)} cards")
