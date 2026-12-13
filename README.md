# Covenant Coherence Lectionary — Daily Readings

A quiet, static website that shows the readings of the Covenant Coherence Lectionary (CCL) for any day of its
first three-year cycle (Sun 27 Sep 2026 – Sat 22 Sep 2029), with the full Scripture text underneath each citation.

Live site: https://ccl-daily.netlify.app

The site serves **CCL v2** at its root. v2 was published as a draft at `/v2/` from 2026-12-10 and became the
primary edition on 2026-12-11. The earlier edition (v1) is preserved in git history and under the tag `v1-final`.
Old `/v2/...` links (from earlier drafts and previews) redirect to the same page at the root (`site/_redirects`).

* Plain HTML, CSS and vanilla JavaScript; no framework and no runtime API.
* “Today” is the visitor's own local date (computed in the browser). From 4 PM local time the Evening tab opens by default.
* Each day is a small JSON file (`site/data/days/YYYY-MM-DD.json`), so a phone only downloads the day it is showing.
* Links are shareable: `?date=2026-12-08&office=evening`.
* Feast pages: `/feasts/` (15 pages, linked from the home page and from the optional-observance notes).

## Layout

| Path | What |
|---|---|
| `site/` | The deployable site (`index.html`, `style.css`, `app.js`, `data/`, `feasts/`, `_redirects`) |
| `site/data/index.json` | Date range and year boundaries |
| `site/data/days/*.json` | One file per day: liturgical day, offices and readings with pre-rendered WEBU text, optional observances |
| `site/feasts/*.html` | Feast pages rendered from `data/lectionary-v2/feasts/*.md` |
| `site/_redirects` | `/v2` and `/v2/*` → `/` and `/:splat` (301, forced) |
| `data/lectionary-v2/` | Copies of the CCL v2 data the site is built from |
| `data/ashrei_overrides.json` | The 8 *ashrei* verses shown with “Blessed” instead of “Happy” |
| `reports/ashrei.txt` | *Ashrei* overrides applied in the last build |
| `data/lectionary/` | The v1 data (kept for reference; no longer built) |
| `scripts/build.py` | Builds the site (calls `scripts/build_v2.py`) |
| `scripts/build_v2.py` | Builds `site/data/` and `site/feasts/` from `data/lectionary-v2/` and the WEBU USFM |
| `reports/coverage-v2.txt` | Citation coverage from the last build |
| `netlify.toml` | Netlify config (publish `site/`, no build step) |
| `docs/V2.md` | How the v2 data is mapped to the pages, and open data questions |

## What each day shows

* **Weekdays (Mon–Fri):** Morning Prayer and Evening Prayer. Order: First Testament, first psalm, New Testament,
  the echo passage if there is one, second psalm or canticle, Proverbs.
* **Saturday:** Morning is “Readings for the Day” in the same order. Evening is “Principal Service (Vespers)”,
  the coming Sunday's set.
* **Sunday:** Morning is the Principal Service: First Testament, Proper Psalm, Epistle, Canticle, Gospel.
  Evening is Compline (the Evening tab is labelled “Compline”).
* **Optional observances** are shown folded away and never replace the appointed readings.

## Scripture text

**World English Bible (Updated)** — eBible.org, `engwebu`.

* Source page: https://ebible.org/find/details.php?id=engwebu
* Download used: https://ebible.org/Scriptures/engwebu_usfm.zip (USFM)
* Status: **public domain.** “World English Bible” is a trademark of eBible.org.
* Books bundled: the 66 books plus 1 and 2 Maccabees, because the lectionary cites them.
* Versification: the CCL uses KJV versification. Acts 15:34 (a WEB footnote) and Romans 16:25–27
  (printed at Romans 14:24–26 in the WEB) are handled explicitly.
* Part-verses (e.g. `31b`) are shown as whole verses; the citation keeps the a/b.

## Rebuild

```sh
python3 scripts/build.py     # downloads the WEBU USFM into src/ on first run; feast pages need: pip install markdown
```

To pick up new lectionary data, copy the updated v2 files into `data/lectionary-v2/` and rebuild. The build fails
(non-zero exit) if any citation does not resolve; see `reports/coverage-v2.txt`. Then commit and redeploy
(the site is the static `site/` folder).

## *Ashrei* wording

Since 2026-12-13 the site uses “Blessed”/“blessed” where the World English Bible (Updated) has “Happy”/“happy”
for Hebrew *ashrei*, in 8 verses (9 words): Deuteronomy 33:29, Job 5:17, Psalm 127:5, Psalm 128:2, Psalm 144:15,
Psalm 146:5, Proverbs 3:13 and Ecclesiastes 10:17. The list is `data/ashrei_overrides.json`; `scripts/build_v2.py`
applies it when the Bible text is loaded and stops if any verse does not match. The result of the last build is in
`reports/ashrei.txt`. All other verses keep the World English Bible (Updated) wording.
