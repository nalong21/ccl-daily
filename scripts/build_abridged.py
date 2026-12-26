#!/usr/bin/env python3
"""Build the abridged 2027 civil-year preview from the existing daily JSON.

Reads site/data/days/*.json (World English Bible, Updated) and writes:
  site/inhabit-2027/data/index.json
  site/inhabit-2027/data/days/YYYY-MM-DD.json
  reports/abridged-2027-review.txt
  site/inhabit-2027/review.html

Covers 2027-01-01 through 2027-12-31. Dates through 2027-09-25 are lectionary
Year 1; dates from 2027-09-26 are lectionary Year 2. Readings are not shifted.

Does not modify the daily day files, the daily home page, or principal pages.
"""
from __future__ import annotations

import html as htmlmod
import json
import re
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DAY_DIR = ROOT / "site" / "data" / "days"
OUT_DIR = ROOT / "site" / "inhabit-2027"
OUT_DAYS = OUT_DIR / "data" / "days"
REVIEW_TXT = ROOT / "reports" / "abridged-2027-review.txt"
REVIEW_HTML = OUT_DIR / "review.html"

SPAN_FIRST = date(2027, 1, 1)
SPAN_LAST = date(2027, 12, 31)

GOSPEL_BOOKS = {"Matthew", "Mark", "Luke", "John"}
EPISTLE_BOOKS = {
    "Romans", "1 Corinthians", "2 Corinthians", "Galatians", "Ephesians",
    "Philippians", "Colossians", "1 Thessalonians", "2 Thessalonians",
    "1 Timothy", "2 Timothy", "Titus", "Philemon", "Hebrews", "James",
    "1 Peter", "2 Peter", "1 John", "2 John", "3 John", "Jude", "Revelation",
}
ONE_CHAPTER_BOOKS = {"Obadiah", "Philemon", "2 John", "3 John", "Jude"}

BOOKS = sorted(
    GOSPEL_BOOKS
    | EPISTLE_BOOKS
    | {
        "Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy", "Joshua",
        "Judges", "Ruth", "1 Samuel", "2 Samuel", "1 Kings", "2 Kings",
        "1 Chronicles", "2 Chronicles", "Ezra", "Nehemiah", "Esther", "Job",
        "Psalm", "Psalms", "Proverbs", "Ecclesiastes", "Song of Solomon",
        "Isaiah", "Jeremiah", "Lamentations", "Ezekiel", "Daniel", "Hosea",
        "Joel", "Amos", "Obadiah", "Jonah", "Micah", "Nahum", "Habakkuk",
        "Zephaniah", "Haggai", "Zechariah", "Malachi", "Acts",
        "1 Maccabees", "2 Maccabees",
    },
    key=len,
    reverse=True,
)

STOP = {
    "the", "a", "an", "of", "to", "and", "in", "that", "for", "is", "on",
    "with", "as", "be", "by", "from", "or", "at", "it", "his", "he", "she",
    "they", "them", "their", "this", "these", "those", "who", "whom", "which",
    "was", "were", "are", "been", "being", "i", "you", "we", "our", "your",
    "my", "me", "him", "her", "not", "no", "but", "if", "then", "so", "than",
    "into", "upon", "will", "shall", "have", "has", "had", "do", "does", "did",
    "its", "all", "when", "what", "there", "out", "up", "about",
}

VERSE_RE = re.compile(r'<sup class="v">(\d+)</sup>')
CHAP_RE = re.compile(r'<p class="chap">(.*?)</p>')
TAG_RE = re.compile(r"<[^>]+>")
TOKEN_RE = re.compile(r"[A-Za-z']+")


def daterange(first: date, last: date):
    d = first
    while d <= last:
        yield d
        d += timedelta(days=1)


def book_of(cite: str) -> str:
    cite = cite.strip()
    for b in BOOKS:
        if cite == b or cite.startswith(b + " "):
            return "Psalm" if b == "Psalms" else b
    raise ValueError(f"unknown book in citation: {cite}")


def start_chapter(cite: str) -> int | None:
    book = book_of(cite)
    if book in ONE_CHAPTER_BOOKS:
        return 1
    rest = cite[len(book):].strip()
    m = re.match(r"(\d+)", rest)
    return int(m.group(1)) if m else None


def citation_segments(cite: str) -> list[tuple[int, int | None, int | None]]:
    """Chapter and verse bounds for each semicolon-separated part of a citation."""
    book = book_of(cite)
    rest = cite[len(book):].strip().replace("–", "-").replace("—", "-")
    segments: list[tuple[int, int | None, int | None]] = []
    for part in rest.split(";"):
        part = part.strip()
        match = re.fullmatch(r"(\d+):(\d+)(?:-(\d+))?", part)
        if match:
            chapter = int(match.group(1))
            start = int(match.group(2))
            end = int(match.group(3) or start)
            segments.append((chapter, start, end))
            continue
        match = re.fullmatch(r"(\d+)", part)
        if match:
            segments.append((int(match.group(1)), None, None))
    return segments


def assign_unmarked_chapters(verses: list[dict], cite: str, html: str) -> None:
    """Daily HTML sometimes omits the chapter heading between discontinuous portions."""
    if 'class="chap"' in html or ";" not in cite or not verses:
        return
    segments = citation_segments(cite)
    if len(segments) < 2:
        return
    index = 0
    previous = None
    for verse in verses:
        while index < len(segments) - 1:
            _chapter, start, end = segments[index]
            number = verse["verse"]
            if end is not None and number > end:
                index += 1
                previous = None
                continue
            if previous is not None and number < previous:
                index += 1
                previous = None
                continue
            if start is not None and number < start and previous is None:
                index += 1
                continue
            break
        verse["chapter"] = segments[index][0]
        if verse.get("psalm") is not None:
            verse["psalm"] = segments[index][0]
        previous = verse["verse"]


def plain(html: str) -> str:
    text = TAG_RE.sub("", html)
    text = htmlmod.unescape(text)
    return re.sub(r"\s+", " ", text).strip()


def tokens(text: str) -> set[str]:
    return {w.lower() for w in TOKEN_RE.findall(text) if w.lower() not in STOP and len(w) > 2}


def _verse_slice_start(html: str, sup_pos: int) -> int:
    """Start at the paragraph tag only when this verse is the first in that paragraph."""
    if re.search(r"<p\b[^>]*>\s*$", html[:sup_pos]):
        return re.search(r"<p\b[^>]*>\s*$", html[:sup_pos]).start()
    return sup_pos


def parse_verses(html: str, cite: str) -> list[dict]:
    """Split a reading's HTML into appointed verses, keeping original markup."""
    book = book_of(cite)
    chapter = start_chapter(cite)
    psalm = chapter if book == "Psalm" else None
    markers = list(re.finditer(r'<p class="chap">(.*?)</p>|<sup class="v">(\d+)</sup>', html))
    verse_marks = [m for m in markers if m.group(2) is not None]
    verses: list[dict] = []
    for i, m in enumerate(verse_marks):
        for prev in markers:
            if prev.start() >= m.start():
                break
            if prev.group(1) is None:
                continue
            label = plain(prev.group(1))
            pm = re.match(r"Psalm\s+(\d+)", label)
            cm = re.match(r"Chapter\s+(\d+)", label)
            if pm:
                psalm = int(pm.group(1))
                chapter = psalm
            elif cm:
                chapter = int(cm.group(1))
        start = _verse_slice_start(html, m.start())
        if i + 1 < len(verse_marks):
            end = _verse_slice_start(html, verse_marks[i + 1].start())
        else:
            end = len(html)
        # Stop before a following psalm heading or superscription.
        for stop in re.finditer(r'<p class="(?:chap|d)">', html[m.end():end]):
            end = m.end() + stop.start()
            break
        frag = html[start:end]
        frag = CHAP_RE.sub("", frag).strip()
        verses.append({
            "book": book,
            "chapter": chapter,
            "psalm": psalm,
            "verse": int(m.group(2)),
            "html": frag,
            "text": plain(frag),
        })
    if book in ONE_CHAPTER_BOOKS:
        for verse in verses:
            verse["chapter"] = 1
    else:
        assign_unmarked_chapters(verses, cite, html)
    return verses


def _runs(verses: list[dict]) -> list[list[dict]]:
    runs = [[verses[0]]]
    for prev, cur in zip(verses, verses[1:]):
        same = (prev["book"] == cur["book"]
                and (prev["psalm"] or prev["chapter"]) == (cur["psalm"] or cur["chapter"])
                and cur["verse"] == prev["verse"] + 1)
        if same:
            runs[-1].append(cur)
        else:
            runs.append([cur])
    return runs


def cite_span(verses: list[dict]) -> str:
    if not verses:
        return ""
    book = verses[0]["book"]
    parts = []
    last_chapter = None
    for run in _runs(verses):
        first, last = run[0], run[-1]
        chapter = first["psalm"] or first["chapter"]
        if first["verse"] == last["verse"]:
            ref = f"{chapter}:{first['verse']}"
        elif (first["psalm"] or first["chapter"]) == (last["psalm"] or last["chapter"]):
            ref = f"{chapter}:{first['verse']}–{last['verse']}"
        else:
            ref = f"{chapter}:{first['verse']}–{last['psalm'] or last['chapter']}:{last['verse']}"
        if parts and chapter == last_chapter and "–" not in ref.split(":")[0]:
            # Same chapter, later run: omit the repeated chapter number.
            parts.append(ref.split(":", 1)[1] if ref.startswith(f"{chapter}:") else ref)
        else:
            parts.append(ref)
        last_chapter = last["psalm"] or last["chapter"]
    joined = ", ".join(parts)
    if book == "Psalm":
        return f"Psalm {joined}"
    return f"{book} {joined}"


def wrap_html(verses: list[dict]) -> str:
    parts = []
    for v in verses:
        frag = v["html"].strip()
        frag = re.sub(r"^(</p>\s*)+", "", frag)
        if not frag:
            continue
        if not frag.startswith("<p"):
            frag = '<p class="p">' + frag
        if frag.count("<p") > frag.count("</p>"):
            frag += "</p>"
        frag = re.sub(r"<p class=\"[^\"]+\"></p>", "", frag)
        if frag.strip():
            parts.append(frag)
    return "\n".join(parts)


def verse_score(verse: dict, gloss: str | None, theme: str) -> float:
    t = tokens(verse["text"])
    score = 0.0
    if gloss:
        score += 5.0 * len(t & tokens(gloss))
    score += 2.5 * len(t & tokens(theme))
    for w in ("lord", "jesus", "christ", "god", "kingdom", "covenant", "spirit"):
        if w in t:
            score += 0.4
    if verse["text"].lower().startswith("the proverbs of solomon"):
        score -= 8
    return score


def contiguous_groups(verses: list[dict]) -> list[list[dict]]:
    if not verses:
        return []
    groups = [[verses[0]]]
    for prev, cur in zip(verses, verses[1:]):
        same_unit = (prev["psalm"] or prev["chapter"]) == (cur["psalm"] or cur["chapter"])
        if same_unit and cur["verse"] == prev["verse"] + 1:
            groups[-1].append(cur)
        else:
            groups.append([cur])
    return groups


def choose_span(verses: list[dict], gloss: str | None, theme: str) -> tuple[list[dict], str | None]:
    n = len(verses)
    if n == 0:
        return [], "appointed reading had no verses"
    if n == 1:
        return verses, "appointed reading is shorter than 2 verses; kept the whole appointed reading"
    if n <= 5:
        return verses, None
    best = None
    best_score = None
    groups = contiguous_groups(verses)
    usable = [g for g in groups if len(g) >= 2]
    if not usable:
        # No contiguous pair exists; keep the whole appointed reading and note it
        # only when that whole reading is still shorter than 2 verses.
        if n < 2:
            return verses, "appointed reading is shorter than 2 verses; kept the whole appointed reading"
        return verses[:5], "appointed verses are not contiguous; kept the opening appointed verses"
    for group in usable:
        max_len = min(5, len(group))
        min_len = 2
        for length in range(min_len, max_len + 1):
            for i in range(0, len(group) - length + 1):
                window = group[i:i + length]
                score = sum(verse_score(v, gloss, theme) for v in window)
                # Prefer a 3–5 verse heart over a thin 2-verse slice.
                if length >= 3:
                    score += 1.2
                if length == 4:
                    score += 0.4
                cand = (score, length, window)
                if best is None or cand[0] > best_score[0] or (
                    cand[0] == best_score[0] and cand[1] > best_score[1]
                ):
                    best, best_score = window, cand
    return best, None


def choose_proverb(verses: list[dict], gloss: str | None, theme: str) -> tuple[list[dict], str | None]:
    if not verses:
        return [], "appointed reading had no verses"
    if len(verses) == 1:
        note = None
        if len(verses) < 2:
            note = "appointed Proverbs reading is a single verse; kept that verse"
        return verses, note
    ranked = sorted(
        verses,
        key=lambda v: (verse_score(v, gloss, theme), v["verse"]),
        reverse=True,
    )
    return [ranked[0]], None


def is_alternative(reading: dict) -> bool:
    label = (reading.get("label") or "").lower()
    return "alternative" in label or label in {"passion"}


def collect_parts(day: dict) -> list[dict]:
    rows = []
    for office_name, office in day.get("offices", {}).items():
        for part in office.get("parts", []):
            for reading in part.get("readings", []):
                rows.append({
                    "office": office_name,
                    "office_title": office.get("title"),
                    "heading": part.get("heading"),
                    "reading": reading,
                })
    return rows


def appointed_list(day: dict) -> list[dict]:
    out = []
    for row in collect_parts(day):
        r = row["reading"]
        out.append({
            "office": row["office"],
            "heading": row["heading"],
            "cite": r["cite"],
            "label": r.get("label"),
        })
    return out


def pick_first(rows: list[dict], pred) -> dict | None:
    primary = [r for r in rows if pred(r) and not is_alternative(r["reading"])]
    if primary:
        return primary[0]
    alts = [r for r in rows if pred(r)]
    return alts[0] if alts else None


def select_sections(day: dict) -> dict:
    rows = collect_parts(day)
    weekday = day["weekday"]
    notes = []
    gaps = []

    def heading_is(*names):
        return lambda row: row["heading"] in names

    # First Testament: prefer the morning / day's appointed portion.
    ft = pick_first(rows, lambda r: r["heading"] == "First Testament" and r["office"] == "morning")
    if ft is None:
        ft = pick_first(rows, heading_is("First Testament"))
        if ft:
            notes.append("First Testament taken from the evening office because morning had none.")

    # Epistle: labeled Epistle, or a weekday New Testament from an epistle book.
    ep = pick_first(rows, heading_is("Epistle"))
    if ep is None:
        ep = pick_first(
            rows,
            lambda r: r["heading"] == "New Testament" and book_of(r["reading"]["cite"]) in EPISTLE_BOOKS,
        )
    if ep is None:
        ep = pick_first(
            rows,
            lambda r: r["heading"] == "New Testament" and book_of(r["reading"]["cite"]) == "Acts",
        )
        if ep is None:
            gaps.append({
                "section": "Epistle",
                "reason": "No Epistle is appointed this day.",
            })

    # Gospel: labeled Gospel, or a New Testament from a Gospel book.
    gos = pick_first(rows, heading_is("Gospel"))
    if gos is None:
        gos = pick_first(
            rows,
            lambda r: r["heading"] == "New Testament" and book_of(r["reading"]["cite"]) in GOSPEL_BOOKS,
        )
    if gos is None:
        gaps.append({"section": "Gospel", "reason": "No Gospel is appointed this day."})
    elif gos["reading"].get("label") == "Palms":
        notes.append("Gospel excerpt is the Palms reading; the Passion Gospel is also appointed and is listed in the review.")

    # Psalm: one psalm. Prefer morning psalm belonging with the day's readings.
    psalm_note = None
    psalm_row = None
    morning_psalms = [r for r in rows if r["office"] == "morning" and r["heading"] in {"Psalm", "Proper Psalm"}]
    if weekday == "Sunday":
        psalm_row = pick_first(morning_psalms, heading_is("Proper Psalm"))
        psalm_note = "Sunday Proper Psalm of the Principal Service."
    else:
        feast = [r for r in morning_psalms if (r["reading"].get("label") or "") == "Feast psalm"]
        if feast:
            psalm_row = feast[0]
            psalm_note = (
                "Chose the morning feast psalm rather than the first morning psalm, "
                "because it belongs with this day's feast readings."
            )
        else:
            usable = [
                r for r in morning_psalms
                if (r["reading"].get("label") or "") not in {"Related psalm", "Venite (invitatory)"}
            ]
            psalm_row = usable[0] if usable else (morning_psalms[0] if morning_psalms else None)
            if psalm_row:
                psalm_note = "Morning Psalm belonging with the day's readings."
    if psalm_row is None:
        evening_psalms = [r for r in rows if r["heading"] in {"Psalm", "Proper Psalm"}]
        psalm_row = evening_psalms[0] if evening_psalms else None
        if psalm_row:
            psalm_note = "No morning Psalm; used the evening Psalm."
            notes.append(psalm_note)
    if psalm_row is None:
        gaps.append({"section": "Psalm", "reason": "No Psalm is appointed this day."})

    proverb = pick_first(rows, lambda r: r["heading"] == "Proverbs" and r["office"] == "morning")
    if proverb is None:
        proverb = pick_first(rows, heading_is("Proverbs"))
    if proverb is None:
        gaps.append({
            "section": "Proverbs",
            "reason": "No Proverbs reading is appointed this day.",
        })

    return {
        "ft": ft,
        "ep": ep,
        "gos": gos,
        "psalm": psalm_row,
        "proverb": proverb,
        "psalm_note": psalm_note,
        "notes": notes,
        "gaps": gaps,
    }


def restrict_one_psalm(verses: list[dict], cite: str) -> tuple[list[dict], str | None]:
    psalms = []
    for v in verses:
        p = v["psalm"] or v["chapter"]
        if p not in psalms:
            psalms.append(p)
    if len(psalms) <= 1:
        return verses, None
    first = psalms[0]
    kept = [v for v in verses if (v["psalm"] or v["chapter"]) == first]
    note = (
        f"Appointed reading names more than one psalm ({cite}); "
        f"kept Psalm {first} only, the first psalm of that morning reading."
    )
    return kept, note


def excerpt_section(row: dict | None, theme: str, kind: str) -> dict | None:
    if row is None:
        return None
    reading = row["reading"]
    verses = parse_verses(reading.get("html") or "", reading["cite"])
    extra_note = None
    if kind == "psalm":
        verses, extra_note = restrict_one_psalm(verses, reading["cite"])
    if kind == "proverb":
        chosen, short_note = choose_proverb(verses, reading.get("gloss"), theme)
    else:
        chosen, short_note = choose_span(verses, reading.get("gloss"), theme)
    notes = [n for n in (extra_note, short_note) if n]
    source_html = reading.get("html") or ""
    excerpt_html = wrap_html(chosen)
    # Confirm every chosen verse's plain text is present in the source reading.
    source_plain = plain(source_html)
    for v in chosen:
        if v["text"] and v["text"] not in source_plain:
            raise RuntimeError(f"excerpt text drifted from source for {reading['cite']}: {v['text'][:80]}")
    return {
        "section": (
            "Acts"
            if kind == "ep" and row["heading"] == "New Testament" and book_of(reading["cite"]) == "Acts"
            else {
                "ft": "First Testament",
                "ep": "Epistle",
                "gos": "Gospel",
                "psalm": "Psalm",
                "proverb": "Proverbs",
            }[kind]
        ),
        "office": row["office"],
        "heading": row["heading"],
        "appointed": reading["cite"],
        "appointed_label": reading.get("label"),
        "excerpt": cite_span(chosen),
        "verse_count": len(chosen),
        "html": excerpt_html,
        "notes": notes,
        "gloss": reading.get("gloss"),
    }


def theme_of(day: dict) -> str:
    bits = [day.get("title") or "", day.get("feast") or "", day.get("orientation") or ""]
    return " ".join(bits)


def build_day(day: dict) -> dict:
    selected = select_sections(day)
    theme = theme_of(day)
    excerpts = []
    for kind, key in (("ft", "ft"), ("ep", "ep"), ("gos", "gos"), ("psalm", "psalm"), ("proverb", "proverb")):
        item = excerpt_section(selected[key], theme, kind)
        if item:
            if kind == "psalm" and selected["psalm_note"]:
                item["notes"] = [selected["psalm_note"]] + item["notes"]
            excerpts.append(item)
    return {
        "date": day["date"],
        "weekday": day["weekday"],
        "year": day["year"],
        "week": day.get("week"),
        "title": day["title"],
        "feast": day.get("feast"),
        "orientation": day.get("orientation"),
        "appointed": appointed_list(day),
        "excerpts": excerpts,
        "gaps": selected["gaps"],
        "notes": selected["notes"],
    }


def validate_day(src: dict, built: dict) -> list[str]:
    errors = []
    if built["title"] != src["title"] or built["date"] != src["date"] or built["weekday"] != src["weekday"]:
        errors.append("title/date/weekday changed")
    if built["year"] != src["year"]:
        errors.append("lectionary year changed")
    by_section = {e["section"]: e for e in built["excerpts"]}
    if "Acts" in by_section and "Epistle" not in by_section:
        by_section["Epistle"] = by_section["Acts"]
    limits = {
        "First Testament": (2, 5),
        "Epistle": (2, 5),
        "Gospel": (2, 5),
        "Psalm": (2, 5),
        "Proverbs": (1, 1),
    }
    gap_sections = {g["section"] for g in built["gaps"]}
    for section, (lo, hi) in limits.items():
        if section in gap_sections:
            if section in by_section or (section == "Epistle" and "Acts" in {e["section"] for e in built["excerpts"]}):
                errors.append(f"{section} marked gap but excerpt present")
            continue
        if section not in by_section:
            errors.append(f"missing {section} without a recorded gap")
            continue
        ex = by_section[section]
        n = ex["verse_count"]
        short = any("shorter than 2 verses" in nte or "single verse" in nte for nte in ex["notes"])
        if section != "Proverbs":
            if n < lo and not short:
                errors.append(f"{section} has {n} verses without a short-reading note")
            if n > hi:
                errors.append(f"{section} has {n} verses")
        else:
            if n != 1:
                errors.append(f"Proverbs has {n} verses")
        html_verses = [int(x) for x in VERSE_RE.findall(ex["html"])]
        if html_verses and ex["verse_count"] != len(html_verses):
            errors.append(f"{section} html verse count {len(html_verses)} != {ex['verse_count']}")
        if html_verses and str(html_verses[0]) not in ex["excerpt"]:
            errors.append(f"{section} citation {ex['excerpt']} does not start with displayed verse {html_verses[0]}")
        # Excerpt citation must come from appointed citation's book.
        if book_of(ex["excerpt"]) != book_of(ex["appointed"]) and not (
            book_of(ex["appointed"]) == "Psalm" and ex["excerpt"].startswith("Psalm")
        ):
            # Psalm 15; 16 appointed, excerpt Psalm 15:...
            if not (ex["appointed"].startswith("Psalm") and ex["excerpt"].startswith("Psalm")):
                errors.append(f"{section} excerpt book differs from appointed")
    return errors


def write_review(days: list[dict]) -> None:
    lines = [
        "Abridged 2027 civil-year review",
        "Date range: 2027-01-01 through 2027-12-31",
        "Through 2027-09-25 the appointed readings are lectionary Year 1.",
        "From 2027-09-26 the appointed readings are lectionary Year 2.",
        "Each day lists the full appointed citations, then the chosen excerpt citations.",
        "Scripture text is the World English Bible (Updated), copied from the daily JSON.",
        "",
    ]
    gap_count = 0
    short_count = 0
    for day in days:
        lines.append(f"{day['date']}  {day['weekday']}  lectionary Year {day['year']}  {day['title']}")
        if day.get("feast"):
            lines.append(f"  Feast: {day['feast']}")
        lines.append("  Appointed:")
        for a in day["appointed"]:
            label = f" [{a['label']}]" if a.get("label") else ""
            lines.append(f"    {a['office']}: {a['heading']}: {a['cite']}{label}")
        lines.append("  Chosen excerpts:")
        if not day["excerpts"]:
            lines.append("    (none)")
        for ex in day["excerpts"]:
            lines.append(
                f"    {ex['section']}: {ex['excerpt']}  (from {ex['appointed']}; {ex['verse_count']} verse"
                + ("s" if ex["verse_count"] != 1 else "")
                + ")"
            )
            for n in ex["notes"]:
                lines.append(f"      note: {n}")
                if "shorter than 2" in n or "single verse" in n:
                    short_count += 1
        if day["gaps"]:
            lines.append("  Gaps:")
            for g in day["gaps"]:
                gap_count += 1
                lines.append(f"    {g['section']}: {g['reason']}")
        if day["notes"]:
            lines.append("  Day notes:")
            for n in day["notes"]:
                lines.append(f"    {n}")
        lines.append("")
    lines.append(f"Days covered: {len(days)}")
    lines.append(f"First day: {days[0]['date']}")
    lines.append(f"Last day: {days[-1]['date']}")
    lines.append(f"Recorded section gaps: {gap_count}")
    lines.append(f"Short-reading notes: {short_count}")
    REVIEW_TXT.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # HTML review for the preview site.
    body = [
        "<!doctype html><html lang='en'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        "<title>Inhabit Readings for 2027</title>",
        "<link rel='stylesheet' href='../style.css'>",
        "<link rel='stylesheet' href='inhabit-2027.css'>",
        "<script src='theme.js'></script>",
        "</head><body>",
        "<header class='masthead'><p class='series'><a href='./'>Inhabit Readings for 2027</a></p>",
        "<p class='sub'>Citation review</p></header>",
        "<main class='review'>",
        "<p class='note'>Full appointed citations and the chosen excerpt citations for each day from 1 January 2027 through 31 December 2027.</p>",
    ]
    for day in days:
        body.append(f"<section class='review-day' id='d{day['date']}'>")
        body.append(f"<h2>{htmlmod.escape(day['date'])} · {htmlmod.escape(day['weekday'])}</h2>")
        body.append(f"<p class='orient'>{htmlmod.escape(day['title'])}</p>")
        body.append("<h3>Appointed</h3><ul>")
        for a in day["appointed"]:
            label = f" [{htmlmod.escape(a['label'])}]" if a.get("label") else ""
            body.append(
                f"<li>{htmlmod.escape(a['office'])}: {htmlmod.escape(a['heading'])}: "
                f"{htmlmod.escape(a['cite'])}{label}</li>"
            )
        body.append("</ul><h3>Excerpts</h3><ul>")
        for ex in day["excerpts"]:
            body.append(
                f"<li>{htmlmod.escape(ex['section'])}: {htmlmod.escape(ex['excerpt'])} "
                f"<span class='from'>from {htmlmod.escape(ex['appointed'])}</span></li>"
            )
        body.append("</ul>")
        if day["gaps"]:
            body.append("<h3>Gaps</h3><ul>")
            for g in day["gaps"]:
                body.append(f"<li>{htmlmod.escape(g['section'])}: {htmlmod.escape(g['reason'])}</li>")
            body.append("</ul>")
        body.append(f"<p class='crumb'><a href='./?date={day['date']}'>Open this day</a></p>")
        body.append("</section>")
    body.append("</main></body></html>")
    REVIEW_HTML.write_text("\n".join(body), encoding="utf-8")


def main() -> None:
    OUT_DAYS.mkdir(parents=True, exist_ok=True)
    for old in OUT_DAYS.glob("*.json"):
        old.unlink()
    built_days = []
    errors = []
    for d in daterange(SPAN_FIRST, SPAN_LAST):
        src = json.loads((DAY_DIR / f"{d.isoformat()}.json").read_text(encoding="utf-8"))
        expected_year = 1 if d <= date(2027, 9, 25) else 2
        if src.get("year") != expected_year:
            errors.append(f"{d}: year is {src.get('year')}, expected {expected_year}")
        built = build_day(src)
        day_errors = validate_day(src, built)
        if day_errors:
            errors.append(f"{d}: " + "; ".join(day_errors))
        (OUT_DAYS / f"{d.isoformat()}.json").write_text(
            json.dumps(built, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
        )
        built_days.append(built)
    if built_days[0]["date"] != "2027-01-01" or built_days[-1]["date"] != "2027-12-31":
        errors.append("built span is not 2027-01-01 through 2027-12-31")
    if len(built_days) != 365:
        errors.append(f"expected 365 days, got {len(built_days)}")
    index = {
        "first": SPAN_FIRST.isoformat(),
        "last": SPAN_LAST.isoformat(),
        "translation": "World English Bible (Updated)",
        "days": len(built_days),
        "note": "Civil year 2027. Lectionary Year 1 through 2027-09-25; lectionary Year 2 from 2027-09-26.",
    }
    (OUT_DIR / "data").mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "data" / "index.json").write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8")
    write_review(built_days)
    if errors:
        raise SystemExit("Validation failed:\n" + "\n".join(errors[:40]))
    gaps = sum(len(d["gaps"]) for d in built_days)
    print(f"Wrote {len(built_days)} abridged days; {gaps} recorded gaps.")


if __name__ == "__main__":
    main()
