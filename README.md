# BeVirtus Stoic Shorts

A one-page tool that turns the BeVirtus content cards into animated 10–15 second Stoic quote videos
for Reels, Shorts and TikTok. Everything runs in the browser: pick a card, watch it play, export the MP4,
or tick a few hundred cards and export them all.

Open it at **https://anantw.github.io/stoic-shorts/** (Chrome or Edge on a computer).

Each video is a small film about one change that answers the quote: a moth's huge shadow shrinks to a
moth, a storm breaks on a headland and calms, a seed grows drop by drop. The quote appears in two beats:
the first part early, the second when the scene's change lands. Picture and sound are generated, so
there is nothing to license.

## Using it

1. **Cards.** All 373 approved cards from the content sheet are built in. Search, or filter by theme,
   philosopher or scene. "UK/EU-safe translations only" is on by default (see below).
2. **This card.** Edit the text on screen; put a `|` where the second beat should start. Choose a different
   scene, skip the card, or copy the post caption (citation, call to action, hashtags). Edits stay in this browser.
3. **Export.** *Export this video* downloads one MP4 (and *Save its cover* the cover frame).
   For many, tick cards and press *Export selected*. In Chrome you choose a folder and each video lands there
   with its cover (`.jpg`), caption (`.txt`) and a `manifest.csv`. Choose the same folder again to carry on after
   a break: videos already there are skipped. Other browsers download zip files of 15 videos each.

Output: 1080 × 1920, 30 fps, H.264 with AAC sound, loudness-normalised to −14 LUFS (what Reels, Shorts and
TikTok expect). About 5–15 seconds a video on a recent Mac; keep the tab open while it works.
Chrome on Linux has no AAC encoder: there the MP4 is silent and the sound is saved beside it as a WAV.

**A newer sheet.** Export the content sheet's Cards tab as CSV and press *Load cards (CSV)*. Only Approved rows
are used, and the on-screen text is the card's `widget_excerpt`. A CSV with `id` and `text` columns works too.
*Settings → Cards → Use the built-in cards* goes back.

**Settings** holds the end-card name and line (or no end card), the three colours, the caption call to action
and the hashtags on every caption.

**UK/EU copyright.** Gummere (Seneca's Letters) and Basore are public domain in the US but not yet in
life-plus-70 countries. Social posts reach everywhere, so by default only cards marked UK/EU-safe are shown
(294 of 373). Untick the box to include the rest. A cautious default, not legal advice.

## Scenes

| Scene | Change | Themes |
| --- | --- | --- |
| Moth | a moth's monstrous candle-shadow shrinks into a small moth | fear |
| Waves | storm waves break on a headland; the sea calms, the moon comes out | adversity |
| Hourglass | the sand runs out; the hourglass is turned and runs again | time |
| Moon pond | a thrown stone shatters the moon's reflection; it settles whole | anger, simplicity |
| Sprout | one drop a day; the seed grows and flowers | habit |
| Candles | one candle lights the next until the room is full of light | others |
| Sunrise | the sun clears a dark ridge; birds set out | duty, simplicity |
| Sail | a stalled boat turns its sail to the wind and glides | control |

A card picks among the scenes for its themes (first theme counts most), always the same pick for the same card.
Positions, timing details and the musical key vary per card, so two cards on one scene still differ.

## Files

| Path | What it is |
| --- | --- |
| `index.html` | The whole tool, built from `src/` with the fonts, the MP4 and zip writers and the cards inlined |
| `src/` | Source: `engine.js` (timing, text, sound), `scenes.js`, `app.js`, `shell.html`, and `build.py`, which assembles `index.html` |
| `quotes/quotes.csv` | The built-in cards (from the content sheet) |
| `python/` | The same scenes as a command-line renderer for headless batches and GitHub Actions; see `python/README.md` |

To rebuild after changing `src/` or the cards: `cd src && npm install && python3 build.py`.
To refresh the built-in cards from the sheet: `cd python && pip install -e . && stoic-shorts import ../../stoic-repo/content/source/cards.csv`, then rebuild.

## Third-party work

- mp4-muxer — MIT, Vanilagy.
- fflate — MIT, 101arrowz.
- EB Garamond, Cinzel, Instrument Sans — SIL Open Font License 1.1 (via Fontsource).
