# Covenant Coherence Lectionary — Daily Readings

A quiet, static website that shows the Morning and Evening Prayer readings of the
Covenant Coherence Lectionary (CCL) for any day of its first three-year cycle
(Sun 27 Sep 2026 – Sat 22 Sep 2029), with the full Scripture text underneath each citation.

Live site: https://ccl-daily.netlify.app

* Plain HTML, CSS and vanilla JavaScript; no framework and no runtime API.
* “Today” is the visitor's own local date (computed in the browser).
* Each day is a small JSON file (`site/data/days/YYYY-MM-DD.json`, ~13 KB), so a phone
  only downloads the day it is showing.
* Links are shareable: `?date=2026-12-08&office=evening`.

## Draft v2 (`/v2/`)

A clearly marked **draft** of CCL v2 is published at https://ccl-daily.netlify.app/v2/ alongside v1 (the root,
unchanged apart from one small footer link). Every v2 page carries the banner “Draft — CCL v2, decisions pending”.
It is the same app (Morning/Evening tabs, date picker, 4 PM Evening default, visitor-local today, WEBU text under every
citation) reading `site/v2/data/`. See [`docs/V2.md`](docs/V2.md) for how v2's data is mapped, how it differs from v1,
and the open data questions. Build: `python3 scripts/build.py` also runs `scripts/build_v2.py`
(needs the `markdown` package for the feast pages; without it the committed pages are left as they are).

## Layout

| Path | What |
|---|---|
| `site/` | The deployable site (`index.html`, `style.css`, `app.js`, `data/`) |
| `site/data/index.json` | Date range and year boundaries |
| `site/data/days/*.json` | One file per day: liturgical day, morning and evening readings with pre-rendered WEBU text, optional observances |
| `data/lectionary/` | Read-only copies of the CCL data the site is built from |
| `scripts/build.py` | Builds `site/data/` from `data/lectionary/` and the WEBU USFM |
| `reports/coverage.txt` | Citation coverage from the last build |
| `netlify.toml` | Netlify config (publish `site/`, no build step) |

## Data provenance

The lectionary data was produced as the CCL “data groundwork (Cycle 1)” and is copied here
unchanged (`data/lectionary/`):

* `year1_dailies_2026-27.csv`, `year2_dailies_2027-28.csv`, `year3_dailies_2028-29.csv` — one row per day
  (364 each; 1,092 contiguous days). These drive the site.
* `calendar_2026-27.csv`, `calendar_2027-28.csv`, `calendar_2028-29.csv` — dated week calendars (kept for reference).

How the CSV columns are shown, following the dailies' own rules (“How to read a week”):

* **Sunday:** the Principal Service set (the `morning` cell, including its psalm or canticle). The
  Principal Service runs “Saturday evening into Sunday”, so the Evening tab on a Sunday repeats the set
  with a note. On **Saturdays** the Evening tab offers two options (added 2026-12-09 at Nate's request):
  - **Evening Prayer** (default): on ordinary Saturdays, the day's psalm and proverb (the dailies' table column is
    headed "Psalm · Proverbs (morning and evening)"), with a note that the lectionary appoints no evening office on
    Saturday and that the echo is read in the morning. On Holy Saturday, the Great Vigil from the `evening` column.
  - **Principal Service (Vespers)**: the coming Sunday's Principal Service set, shown in full with text.
    On the last Saturday of the dated cycle (2029-09-22) that is Year 1's Trumpets set, named by the row's
    echo target `Y1TRU`.
* **Morning (Mon–Sat):** the course reading (or the feast's own office on Christmas, Epiphany, Ash Wednesday,
  Ascension), the day's psalm and the day's proverb. On Saturday the echo is read in the morning.
* **Evening (Mon–Fri):** the echo reading (with its link phrase), then the same psalm and proverb again.
  In the Triduum the `evening` cell (the day's set / the Great Vigil) is shown in place of the echo.
* **Saturday:** no evening office (except the Great Vigil on Holy Saturday).
* **Optional observances** (Dedication on Dec 15 and its eve, Purim, the real Hebrew feast dates, Thanksgiving Day,
  etc.) come from the `optional_notes` cell. They are shown folded away as “Optional observance” and never
  replace the appointed readings; where the note lists the office readings (e.g. Dedication), their text is included.
* Weekday titles are “<Weekday> in the week of <Sunday>”, with “Reflecting on …” (Mon–Tue) or
  “Preparing for …” (Wed–Sat) from the `orientation` / `echo_target` columns.

## Scripture text

**World English Bible (Updated)** — eBible.org, `engwebu`.

* Source page: https://ebible.org/find/details.php?id=engwebu
* Download used: https://ebible.org/Scriptures/engwebu_usfm.zip (USFM; files dated 7 Dec 2026)
* Status: **public domain.** From the edition's copyright page: “The World English Bible is in the Public Domain.
  That means that it is not copyrighted. However, ‘World English Bible’ is a Trademark of eBible.org.” The text here
  is unaltered (footnotes, cross-references and Strong's tags are omitted; formatting is simplified).
  The Updated edition uses “LORD”/“GOD” where the classic WEB has “Yahweh”.
* Books bundled: the 66 books plus **1 and 2 Maccabees only**, because the lectionary cites them (the optional
  Dedication eve and day offices). No other deuterocanonical book is cited.
* Versification: the CCL uses KJV versification. Two places differ in the WEB and are handled explicitly:
  Acts 15:34 (in the WEB only as a footnote — the footnote is shown in brackets) and Romans 16:25–27
  (the WEB prints the doxology at Romans 14:24–26 — that text is shown, with a note).
* Part-verses (e.g. `31b`, `5:20b`) are shown as whole verses; the citation keeps the a/b.

## Rebuild

```sh
python3 scripts/build.py          # downloads the WEBU USFM into src/ on first run
```

To pick up new lectionary data, copy the updated CSVs into `data/lectionary/` and rebuild. The build fails
(non-zero exit) if any citation does not resolve; see `reports/coverage.txt`. Then commit and redeploy
(the site is the static `site/` folder).

Last v1 build: 5,209 / 5,209 (including the Saturday Vespers sets; unique readings are the same 4,554 as before), citations resolved (100%) across 1,092 days.
