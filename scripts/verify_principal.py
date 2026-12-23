#!/usr/bin/env python3
"""Check that every Principal Service in the seven source files appears
on the draft pages, with the source citations."""
from __future__ import annotations

import html
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_principal import clean_heading, display_text

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "principal")
SITE = os.path.join(ROOT, "site", "principal")

FILES = {
    1: "year1_A_principal-service.md",
    2: "year2_B_principal-service.md",
    3: "year3_C_principal-service.md",
    4: "year4_A-prime_principal-service.md",
    5: "year5_B-prime_principal-service.md",
    6: "year6_C-prime_principal-service.md",
    7: "year7_principal-service.md",
}

BOOKS = (
    "Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|Ruth|"
    "1 Samuel|2 Samuel|1 Kings|2 Kings|1 Chronicles|2 Chronicles|Ezra|Nehemiah|"
    "Esther|Job|Psalms?|Proverbs|Ecclesiastes|Song of Songs|Isaiah|Jeremiah|"
    "Lamentations|Ezekiel|Daniel|Hosea|Joel|Amos|Obadiah|Jonah|Micah|Nahum|"
    "Habakkuk|Zephaniah|Haggai|Zechariah|Malachi|Matthew|Mark|Luke|John|Acts|"
    "Romans|1 Corinthians|2 Corinthians|Galatians|Ephesians|Philippians|"
    "Colossians|1 Thessalonians|2 Thessalonians|1 Timothy|2 Timothy|Titus|"
    "Philemon|Hebrews|James|1 Peter|2 Peter|1 John|2 John|3 John|Jude|"
    "Revelation|1 Maccabees|2 Maccabees"
)
CITE = re.compile(rf"(?:{BOOKS})\s+\d[\d\w]*(?::[\d\w]+(?:[–-][\d\w]+)?(?:,\s*[\d\w]+(?:[–-][\d\w]+)?)*)?(?:[–-][\d\w]+)?")
SKIP = re.compile(
    r"^\*\*(Flex|Saturday|Calendar|Adopted|The four|Dates|Frame|Not used)"
)


def headings_and_lines(path):
    lines = open(path, encoding="utf-8").read().splitlines()
    out = []
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("**") and not SKIP.match(line) and re.match(r"^\*\*.+\*\*", line):
            raw = re.match(r"^\*\*(.+?)\*\*", line).group(1)
            year_n = 7 if path.endswith("year7_principal-service.md") else 0
            title = clean_heading(raw, year_n)
            reading = ""
            j = i + 1
            while j < len(lines):
                nxt = lines[j].strip()
                if not nxt or nxt.startswith("*Source:*") or nxt.startswith("*Continuity") or nxt.startswith("*Distinction") or nxt.startswith("*Note:*") or nxt.startswith("*Keynote") or nxt.startswith("*Displaced"):
                    if nxt.startswith("## ") or nxt.startswith("**"):
                        break
                    j += 1
                    continue
                if nxt.startswith("## ") or (nxt.startswith("**") and re.match(r"^\*\*.+\*\*", nxt)):
                    break
                reading = nxt
                break
            out.append((title, reading, "no set" in line.lower()))
            i = j
            continue
        i += 1
    return out


def citations(text):
    # Drop glosses so verse numbers inside glosses are not treated as citations.
    text = re.sub(r"\*\(.+?\)\*", "", text)
    text = re.sub(r"\([^)]*\)", "", text)
    found = []
    for m in CITE.finditer(text):
        cite = re.sub(r"\s+", " ", m.group(0)).strip(" .,;")
        # Trim a trailing word that is not part of the citation.
        cite = re.sub(r"\s+(and|or)$", "", cite)
        if cite not in found:
            found.append(cite)
    return found


def article_html(page, title):
    # Find the article whose heading matches the service title.
    needle = f'<h3 class="service-title">{html.escape(display_text(title))}</h3>'
    i = page.find(needle)
    if i < 0:
        return None
    j = page.find("</article>", i)
    return page[i:j]


def main():
    errors = []
    checked = 0
    cites_checked = 0
    for n, fn in FILES.items():
        page = open(os.path.join(SITE, f"year-{n}.html"), encoding="utf-8").read()
        services = headings_and_lines(os.path.join(SRC, fn))
        if not services:
            errors.append(f"Year {n}: no services parsed from source")
        for title, reading, no_set in services:
            checked += 1
            art = article_html(page, title)
            if art is None:
                errors.append(f"Year {n}: missing service “{title}”")
                continue
            if no_set:
                if "No set is appointed" not in art:
                    errors.append(f"Year {n}: {title} should say no set is appointed")
                continue
            if not reading:
                errors.append(f"Year {n}: {title} has no reading line in the source parse")
                continue
            # Year 2 and 3 vigils point to Year 1; those citations must still appear.
            source_for_cites = reading
            if "as in Year A" in reading:
                y1 = headings_and_lines(os.path.join(SRC, FILES[1]))
                for t, r, _ in y1:
                    if t.startswith("Holy Saturday"):
                        # Year 2 and 3 keep their own Epistle, Canticle, and Gospel.
                        word = r.split("Epistle:")[0]
                        source_for_cites = word + " " + reading
                        break
            for cite in citations(source_for_cites):
                cites_checked += 1
                if html.escape(cite) not in art and cite not in art:
                    errors.append(f"Year {n}: {title}: citation not on page: {cite}")
            # Year 7 must not show placeholder calendar dates.
            if n == 7 and re.search(r"2032|2033|draft date", art):
                errors.append(f"Year 7: {title}: placeholder date shown")
        if n == 7:
            if "Wisdom" not in page or ">Epistle<" in page or ">Canticle<" in page:
                errors.append("Year 7: columns should be First Testament, Psalm, Wisdom, Gospel")
        else:
            for col in ("First Testament", "Psalm", "Epistle", "Canticle", "Gospel"):
                if col not in page:
                    errors.append(f"Year {n}: missing column {col}")

    # Other services keep their alternates. The Great Vigil does not show alternates.
    y1 = open(os.path.join(SITE, "year-1.html"), encoding="utf-8").read()
    tru1 = article_html(y1, "The Feast of Trumpets — The Great Trumpet Gathers")
    if not tru1 or "Joel 2:1, 12–17" not in tru1 or "alt:" not in tru1:
        errors.append("Year 1 Trumpets should still show its alternate reading")
    for n, title in (
        (1, "Holy Saturday / The Great Vigil — From Death to Firstfruits"),
        (2, "Holy Saturday / The Great Vigil — From Death to Firstfruits"),
        (3, "Holy Saturday / The Great Vigil — From Death to Firstfruits"),
    ):
        page = open(os.path.join(SITE, f"year-{n}.html"), encoding="utf-8").read()
        art = article_html(page, title) or ""
        if re.search(r"\balt\b|alternative|optional", art, re.I):
            errors.append(f"Year {n} Great Vigil shows an alternate reading")

    # Year 2 Trumpets and Atonement must follow the year file, not the layout screenshot.
    y2 = open(os.path.join(SITE, "year-2.html"), encoding="utf-8").read()
    tru = article_html(y2, "The Feast of Trumpets")
    ato = article_html(y2, "The Day of Atonement")
    for cite in ("Joel 2:1, 12–17", "Psalm 81", "1 Corinthians 15:51–58", "Revelation 15:3–4", "Mark 13:24–37"):
        if cite not in (tru or ""):
            errors.append(f"Year 2 Trumpets missing {cite}")
    if tru and "Mark 13:24–27" in tru:
        errors.append("Year 2 Trumpets shows the screenshot Gospel range instead of the year file")
    if tru and "Joel 2:1, 2:17" in tru:
        errors.append("Year 2 Trumpets shows the screenshot Joel range instead of the year file")
    for cite in ("Leviticus 16:6–22", "Psalm 32", "Hebrews 9:24–28", "1 Peter 2:21–25", "John 1:29–34"):
        if cite not in (ato or ""):
            errors.append(f"Year 2 Atonement missing {cite}")

    # Existing live pages must be unchanged relative to main — checked by git separately.
    print(f"Services checked: {checked}")
    print(f"Citations checked: {cites_checked}")
    if errors:
        print(f"FAILURES: {len(errors)}")
        for e in errors:
            print(" -", e)
        return 1
    print("All services and citations match the source files.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
