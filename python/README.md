# stoic-shorts (command line)

The web tool at the top of this repository is the main way to make videos. This folder is the same
idea as a Python command-line renderer, for headless batches on a server or in GitHub Actions.
Run the commands below from this `python/` folder.

Animated 10–15 second Stoic quote videos for Reels, Shorts and TikTok, rendered in bulk from a
CSV. Each video is a small film about one change that answers the quote: a moth's huge shadow
shrinks to a moth, a storm breaks on a headland and calms, a seed grows drop by drop. The quote
appears in two beats: the set-up line first, then the turn line at the moment the scene's change
lands. Everything (picture and sound) is generated, so there is nothing to license.

Output per card: `ID.mp4` (1080×1920, 30 fps, H.264 + AAC, loudness-normalised to −14 LUFS),
`ID.jpg` (cover frame), `ID.txt` (caption with citation, call to action and hashtags) and
`ID.json` (record), plus `manifest.csv` listing every finished video.

## Quick start

```bash
brew install ffmpeg            # or: sudo apt install ffmpeg
pip install -e .
stoic-shorts list              # what would render, by scene and theme
stoic-shorts preview ench-8    # contact sheet of frames in out/, no encoding (2 s)
stoic-shorts render ench-8     # one video into out/
stoic-shorts batch             # every card not yet rendered, all CPU cores
```

Re-running `batch` only renders cards that are new or changed (text, scene, settings or code).
Useful options:

| Option | What it does |
| --- | --- |
| `--theme fear anger` | only cards with these themes |
| `--id ench-8 med-2-1` | only these cards |
| `--philosopher Seneca` | only this philosopher |
| `--max-new 20` | render at most 20 cards that are not done yet |
| `--export-new new/` | also copy just this run's new videos into `new/` |
| `--shard 0/4` | this machine's quarter of the work |
| `--include-us-only` | also include translations still in copyright in the UK/EU (see below) |
| `-j 4` | parallel renders (default: CPU count) |
| `--force` | re-render even if up to date |

Each video takes about 75 s per CPU core: 300 videos are about 1.5 hours on an 8-core Mac,
or about 25 minutes on GitHub Actions with 4 machines (measured: 10 videos in 3 minutes per machine).

## Automated in GitHub Actions

`.github/workflows/render.yml` renders in the cloud and keeps finished videos in the Actions cache,
so each run only renders what is new.

- **Push a change to `quotes/` or `stoic_shorts.toml`**: up to 40 new or changed videos render on their own.
- **By hand**: Actions → Render videos → Run workflow. `max_new` 0 renders every remaining card;
  you can filter by theme or ids, choose up to 10 parallel machines, and tick *release* to attach
  the videos to a GitHub Release (release files don't count against artifact storage).
- **Download**: the run's page → Artifacts → `stoic-shorts-videos` (kept 14 days).
- **Daily drip**: uncomment the `schedule` block for a set number of new videos every morning.

Private repos on the free plan get 2,000 Actions minutes a month; all 294 cards use roughly 100.

## Content

`../quotes/quotes.csv` is a snapshot of the Approved cards from the BeVirtus content sheet
(`stoic-repo/content/source/cards.csv`). The on-screen text is the card's `widget_excerpt`
(the modernised short version, at most 140 characters). Refresh after the sheet changes:

```bash
stoic-shorts import ../../stoic-repo/content/source/cards.csv
```

Import keeps your edits in three extra columns:

- `split`: the quote with one `|` where the turn line should start, when the automatic split
  (last sentence, or last clause) isn't the best beat.
- `scene`: force a scene for that card.
- `enabled`: `no` to skip a card.

You can also add rows by hand. Only `id` and `text` are required, but keep the citation fields
filled in: every video names its source, and a misattributed quote is worse than none.

**UK/EU copyright.** Gummere (Seneca's Letters, died 1969) and Basore (died 1959) are public domain
in the US but not yet in life-plus-70 countries. Social posts reach everywhere, so by default only
cards marked `uk_eu_safe = Yes` render (294 of 373). Change `uk_eu_safe_only` in `stoic_shorts.toml`
or pass `--include-us-only` to include the rest. This is a cautious default, not legal advice.

## Scenes

| Scene | Change | Themes |
| --- | --- | --- |
| moth | a moth's monstrous candle-shadow shrinks into a small moth | fear |
| waves | storm waves break on a headland; the sea calms, the moon comes out | adversity |
| hourglass | the sand runs out; the hourglass is turned and runs again | time |
| moonpond | a thrown stone shatters the moon's reflection; it settles whole | anger, simplicity |
| sprout | one drop a day; the seed grows and flowers | habit |
| candles | one candle lights the next until the room is full of light | others |
| sunrise | the sun clears a dark ridge; birds set out | duty, simplicity |
| sail | a stalled boat turns its sail to the wind and glides | control |

A card picks among the scenes for all its themes, with its first theme weighted most. The pick is
stable per card id. Edit `[themes]` in `stoic_shorts.toml` to change the mapping. Positions,
timing details and the musical key vary per card, so two cards on one scene still differ.

### Adding a scene

Create `stoicshorts/scenes/NAME.py` with a `Scene` subclass (see `scenes/base.py` for the rules:
draw 1080×1920, keep the action below y ≈ 820 so the quote band stays clear, land the change at
`self.turn`), register it in `scenes/__init__.py`, and map it to themes in `stoic_shorts.toml`.
`stoic-shorts preview ID --as-scene NAME` shows it in seconds.

## Brand and settings

`stoic_shorts.toml` holds the palette (the BeVirtus paper theme), the end-card wordmark and
tagline (or `end_card = false`), duration bounds, loudness target, caption call to action and
hashtags per philosopher and theme. Fonts are EB Garamond and Cinzel (SIL Open Font License,
in `assets/fonts`).

## Tests

```bash
python -m unittest discover -s tests -v
```
