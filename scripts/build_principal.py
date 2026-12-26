#!/usr/bin/env python3
"""Build the draft Principal Service pages under site/principal/.

Reads the seven year files in data/principal/ and writes static HTML.
Does not touch the daily-readings pages, feast pages, or site data.
"""
from __future__ import annotations

import html
import json
import os
import re
from collections import OrderedDict

from principal_title_readability import apply_readability

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "data", "principal")
OUT = os.path.join(ROOT, "site", "principal")
REPORT = os.path.join(ROOT, "reports", "principal-build.txt")

YEARS = [
    {
        "n": 1,
        "file": "year1_A_principal-service.md",
        "label": "Year 1",
        "cycle": "A",
        "gospel": "Matthew",
        "theme": "The Exodus",
        "draft": False,
        "tentative": False,
        "dates": None,
        "date_note": "The source file’s earlier first-instance year is not shown.",
        "frame": "tishrei",
    },
    {
        "n": 2,
        "file": "year2_B_principal-service.md",
        "label": "Year 2",
        "cycle": "B",
        "gospel": "Mark",
        "theme": "The Diaspora",
        "draft": False,
        "tentative": False,
        "dates": None,
        "date_note": "The source file’s earlier first-instance year is not shown.",
        "frame": "tishrei",
    },
    {
        "n": 3,
        "file": "year3_C_principal-service.md",
        "label": "Year 3",
        "cycle": "C",
        "gospel": "Luke–Acts",
        "theme": "The Great Ingathering",
        "draft": False,
        "tentative": False,
        "dates": None,
        "date_note": "The source file’s earlier first-instance year is not shown.",
        "frame": "tishrei",
    },
    {
        "n": 4,
        "file": "year4_A-prime_principal-service.md",
        "label": "Year 4",
        "cycle": "A′",
        "gospel": "Matthew",
        "theme": "The Exodus, in the Key of Formation and Practice",
        "draft": True,
        "tentative": False,
        "dates": "First instance 2032–33",
        "date_note": None,
        "frame": "tishrei",
    },
    {
        "n": 5,
        "file": "year5_B-prime_principal-service.md",
        "label": "Year 5",
        "cycle": "B′",
        "gospel": "Mark",
        "theme": "The Diaspora, in the Key of Formation and Conduct",
        "draft": True,
        "tentative": False,
        "dates": "Lead-in 2026–27",
        "date_note": None,
        "frame": "tishrei",
    },
    {
        "n": 6,
        "file": "year6_C-prime_principal-service.md",
        "label": "Year 6",
        "cycle": "C′",
        "gospel": "Luke–Acts",
        "theme": "The Great Ingathering, in the Key of Formation and Practice",
        "draft": True,
        "tentative": False,
        "dates": "Lead-in 2027–28",
        "date_note": None,
        "frame": "tishrei",
    },
    {
        "n": 7,
        "file": "year7_principal-service.md",
        "label": "Year Seven",
        "cycle": "Sabbatical",
        "gospel": "The journey into God’s rest",
        "theme": "The Sabbatical Year",
        "draft": True,
        "tentative": True,
        "dates": "First instance 2028–29",
        "date_note": "Begins at the Feast of Trumpets, like Years 1–6. Placeholder dates from an earlier draft are not shown.",
        "frame": "advent",
    },
]

# Present year first. Build order stays 1–7 so Year 1's vigil is parsed before Years 2 and 3.
NAV_ORDER = (5, 6, 7, 1, 2, 3, 4)

SMALL = {
    "a", "an", "the", "and", "or", "of", "to", "in", "on", "for", "from",
    "with", "by", "at", "as", "but", "nor", "into", "unto", "upon",
}
HEAD_RE = re.compile(r"^\*\*(.+?)\*\*(.*)$")
SECTION_RE = re.compile(r"^##\s+(.+)$")
CODE_RE = re.compile(r"`\[([A-Z0-9]+)")
GLOSS_RE = re.compile(r"\*\((.+?)\)\*")
ALT_SPLIT = re.compile(
    r"\s+—\s+\*(alt|festal alt|crèche alternative|institution|alt\. epistle|keystone alt|canticle alt):\*\s*",
    re.I,
)
BOOKS = (
    "Genesis|Exodus|Leviticus|Numbers|Deuteronomy|Joshua|Judges|Ruth|"
    "1 Samuel|2 Samuel|1 Kings|2 Kings|1 Chronicles|2 Chronicles|Ezra|Nehemiah|"
    "Esther|Job|Psalm|Psalms|Proverbs|Ecclesiastes|Song of Songs|Isaiah|Jeremiah|"
    "Lamentations|Ezekiel|Daniel|Hosea|Joel|Amos|Obadiah|Jonah|Micah|Nahum|"
    "Habakkuk|Zephaniah|Haggai|Zechariah|Malachi|Matthew|Mark|Luke|John|Acts|"
    "Romans|1 Corinthians|2 Corinthians|Galatians|Ephesians|Philippians|"
    "Colossians|1 Thessalonians|2 Thessalonians|1 Timothy|2 Timothy|Titus|"
    "Philemon|Hebrews|James|1 Peter|2 Peter|1 John|2 John|3 John|Jude|"
    "Revelation|1 Maccabees|2 Maccabees"
)
CITE_RE = re.compile(rf"(?:{BOOKS})\s+\d[\d\w:.,;\-–— ]*")


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def display_text(text: str) -> str:
    """Visible wording only. Anchor ids stay based on the source text."""
    text = (text or "").replace("Booths", "Tabernacles")
    text = text.replace(
        "Elul — the month of return, toward the Trumpet",
        "The Weeks of Return — toward the Trumpet",
    )
    for n in (1, 2, 3, 4):
        text = text.replace(f"Elul {n}", f"Return {n}")
    if text == "The Feast of Tabernacles — The Foretaste of the Feast: the Hakhel Service of the Word":
        text = "The Feast of Tabernacles — The Foretaste of the Feast"
    if text == "The Feast of Tabernacles — No Longer Egypt, but All the Lands":
        text = "The Feast of Tabernacles — No Longer Egypt, but All the Lands: the Hakhel Service of the Word"
    return text


def slugify(text: str) -> str:
    text = text.lower().replace("′", "").replace("'", "")
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "service"


# Titles longer than this are trimmed. Shorter titles stay as the source gives them,
# unless a parenthetical identifier or an editorial dash-tail can be removed.
BRIEF_TITLE = 44
TITLE_LOG = []  # filled while pages are built


def quotes_balanced(text: str) -> bool:
    return text.count('"') % 2 == 0 and text.count("“") == text.count("”")


def split_outside_quotes(text: str, sep: str):
    """Split on the first separator that is not inside quotation marks."""
    in_quote = False
    i = 0
    while i <= len(text) - len(sep):
        ch = text[i]
        if ch in '"“”':
            in_quote = not in_quote if ch != "”" else False
            if ch == "“":
                in_quote = True
        if not in_quote and text.startswith(sep, i):
            return text[:i], text[i + len(sep) :]
        i += 1
    return None


def shorten_title(title: str) -> str:
    """Trim a reading title. Never add words. Empty stays empty."""
    original = (title or "").strip()
    if not original:
        return ""
    text = original
    notes = []
    dropped_meaning = False

    def accept(candidate, note, meaning_drop):
        nonlocal text, dropped_meaning
        candidate = candidate.strip(" ,;:—")
        if len(candidate) < 8 or not quotes_balanced(candidate):
            return False
        notes.append(note)
        if meaning_drop:
            dropped_meaning = True
        text = candidate
        return True

    # Parenthetical identifiers, e.g. "Song of the Servant (1 Peter)".
    m = re.search(r"\s*\(([^)]+)\)\s*$", text)
    if m and text[: m.start()].strip():
        accept(text[: m.start()], f"dropped parenthetical ({m.group(1)})", False)

    # Editorial tails after an em dash.
    parts = split_outside_quotes(text, " — ")
    if parts and len(parts[0].strip()) >= 12:
        head, tail = parts
        editorial = bool(re.search(
            r"spine|cycle|opens the|spoken at|facet|keynote|autumn run|festival illumination",
            tail,
            re.I,
        ))
        accept(head, "dropped dash tail: " + tail.strip(), not editorial)

    # Later clauses after a semicolon or colon.
    if len(text) > BRIEF_TITLE:
        for sep in ("; ", ": "):
            parts = split_outside_quotes(text, sep)
            if parts and accept(parts[0], "dropped later clause: " + parts[1].strip(), True):
                break

    # Relative clause, only outside quotation marks.
    if len(text) > BRIEF_TITLE:
        in_quote = False
        cut_at = None
        for m in re.finditer(r"\s+(Who|Which|That|Whose)\s+", text):
            before = text[: m.start()]
            if before.count('"') % 2 == 0 and m.start() >= 12:
                cut_at = m.start()
                break
        if cut_at:
            accept(text[:cut_at], "dropped relative clause: " + text[cut_at:].strip(), True)

    # Lists broken by an ellipsis, if the opening phrase is usable.
    if len(text) > BRIEF_TITLE and ("…" in text or "..." in text):
        head = re.split(r"…|\.\.\.", text, 1)[0]
        accept(head, "dropped text after ellipsis", True)

    # Still long: cut at a comma outside quotation marks.
    if len(text) > 52:
        cut = None
        in_quote = False
        for i, ch in enumerate(text):
            if ch == '"':
                in_quote = not in_quote
            elif not in_quote and text.startswith(", ", i) and i >= 16:
                cut = i
                if i <= 48:
                    break
        if cut:
            accept(text[:cut], "dropped text after comma: " + text[cut + 2 :].strip(), True)

    if not text or not quotes_balanced(text):
        text = original
        notes = ["shortening would have broken the title; left unchanged"]
        dropped_meaning = False

    why = ""
    if text == original and len(original) > 48:
        if ";" in original or ": " in original:
            why = "Left long: the opening clause is too short to stand as the whole title, and cutting further would drop the rest of the sentence."
        else:
            why = "Left long: one clause, with no semicolon, colon, or other trim point that keeps the sentence intact."

    TITLE_LOG.append({
        "before": original,
        "after": text,
        "changed": text != original,
        "notes": notes,
        "dropped_meaning": dropped_meaning and text != original,
        "left_long": bool(why),
        "why": why,
    })
    return text


def clean_gloss_for_title(text: str) -> str:
    """Drop note prefixes so the title is the descriptive phrase, not the note."""
    text = (text or "").strip()
    if re.match(r"^alt\s+", text, re.I):
        return ""
    text = re.sub(r"^(?:festal proper|seasonal proper|(?:the\s+)?canticle):\s*", "", text, flags=re.I)
    text = re.sub(r"^esp\.\s*v\.\s*\d+\s*:\s*", "", text, flags=re.I)
    text = re.sub(r"^with\s+\d[\d\s:,.\-–]*:\s*", "", text, flags=re.I)
    text = text.replace("[-two]", "").replace("[-Two]", "")
    return text.strip(" .")


def title_case_gloss(text: str) -> str:
    text = clean_gloss_for_title(text)
    text = text.strip()
    text = re.sub(r"^(festal proper|seasonal proper|canticle):\s*", "", text, flags=re.I)
    text = text.strip(" .")
    if not text:
        return ""
    words = text.split()
    out = []
    for i, word in enumerate(words):
        bare = re.sub(r"^[^A-Za-z0-9]+|[^A-Za-z0-9]+$", "", word)
        lead = re.match(r'^["“]+', word)
        if i > 0 and bare.lower() in SMALL and not word[:1].isupper():
            out.append(word)
        elif lead and len(word) > len(lead.group(0)) and word[len(lead.group(0))].islower():
            n = len(lead.group(0))
            out.append(word[:n] + word[n].upper() + word[n + 1 :])
        elif word[:1].islower():
            out.append(word[:1].upper() + word[1:])
        else:
            out.append(word)
    return shorten_title(" ".join(out))


def clean_heading(raw: str, year_n: int = 0) -> str:
    text = raw.replace("☩", "").strip()
    text = re.sub(r"\*+", "", text)
    text = re.sub(r"\s+", " ", text).strip()
    if year_n == 7:
        # Placeholder-year dates (including Hebrew-year dates tied to that draft) are not current.
        text = re.sub(r"\s*\(real Tishri[^)]*\)", "", text)
        text = re.sub(r"\s*\(Tishri \d+, 5794\)", "", text)
        text = re.sub(r":\s*the Trumpets proper is on Sun Sep 25", "", text)
        text = re.sub(r":\s*the Hakhel Service of the Word is on Sun Oct 9", "", text)
        text = re.sub(r"\s+", " ", text).strip(" :")
    return text


def placement_note(rest: str) -> str:
    """Keep only short calendar placement notes; drop decision commentary."""
    notes = re.findall(r"\*\((.+?)\)\*", rest)
    keep = []
    for note in notes:
        low = note.lower()
        if "draft date" in low:
            continue
        if any(k in low for k in (
            "near tishri", "near tishrei", "sunday", "thursday", "friday",
            "saturday", "wednesday", "only when", "omitted", "long epiphany",
            "optional", "christmas", "nov 1", "5-kingdom", "5 kingdom",
            "weekday", "feast-core", "doorway",
        )):
            # Drop notes that are mainly editorial asides.
            if "facet" in low or "keynote" in low:
                continue
            keep.append(note)
    return "; ".join(keep)


def first_gloss(chunk: str) -> str:
    m = GLOSS_RE.search(chunk)
    return m.group(1).strip() if m else ""


def strip_labels(chunk: str) -> str:
    chunk = chunk.strip()
    chunk = re.sub(
        r"^(First Testament|Psalm|Epistle|Gospel|Wisdom|Canticle):\s*",
        "",
        chunk,
        flags=re.I,
    )
    return chunk.strip()


def citation_text(chunk: str) -> str:
    """Citation only: drop glosses, source tags, and trailing commentary."""
    chunk = strip_labels(chunk)
    chunk = re.sub(r"`\[[^\]]*\]`", "", chunk)
    chunk = GLOSS_RE.sub("", chunk)
    chunk = re.sub(r"\s+", " ", chunk).strip(" ·")
    # Drop a trailing italic commentary that is not part of the citation.
    chunk = re.sub(r"\s+\*[^*]+\*\s*$", "", chunk).strip()
    return chunk


def split_alts(chunk: str):
    """Return (main, [(kind, alt_text), ...])."""
    parts = ALT_SPLIT.split(chunk)
    main = parts[0].strip()
    alts = []
    i = 1
    while i + 1 < len(parts):
        alts.append((parts[i].strip(), parts[i + 1].strip()))
        i += 2
    return main, alts


def parse_canticle(chunk: str):
    chunk = strip_labels(chunk)
    # "Song of the Lamb (Dignus es), Revelation 15:3–4"
    m = re.match(r"(.+?),\s*((?:%s)\s+.+)$" % BOOKS, chunk)
    if m:
        name = m.group(1).strip()
        name = re.sub(r"\s*\([^)]*\)\s*$", "", name).strip()
        # Keep a biblical parenthetical such as "(1 Peter)" or "(Revelation 19)".
        raw_name = m.group(1).strip()
        if re.search(r"\((?:1 Peter|Revelation \d+|Dignus|Magnificat|Benedictus|Gloria|Ecce|Surge|Quaerite|Cantemus|Exultavit|Philippians|Colossians|Ephesians|1 Chronicles|Deuteronomy)[^)]*\)", raw_name):
            # Prefer the English song name; keep a short biblical identifier when it is part of the name.
            eng = re.sub(r"\s*\((?:Dignus es|Magnificat|Benedictus|Gloria in Excelsis|Ecce, Deus|Surge, Illuminare|Quaerite Dominum|Cantemus Domino|Exultavit Cor Meum)\)", "", raw_name)
            name = eng.strip()
        cite = citation_text(m.group(2))
        gloss = first_gloss(chunk)
        return name, cite, gloss
    return "", citation_text(chunk), first_gloss(chunk)


def reading_from_chunk(chunk: str, slot: str):
    chunk = chunk.strip()
    if not chunk:
        return None
    # Palm / Passion pairs use " / ".
    if " / " in chunk and slot in ("psalm", "gospel"):
        sides = [s.strip() for s in chunk.split(" / ")]
        readings = []
        for side in sides:
            gloss = first_gloss(side)
            role = gloss if gloss in ("palms", "passion") else ""
            readings.append({
                "cite": citation_text(side),
                "title": role.capitalize() if role else (title_case_gloss(gloss) if gloss else ""),
                "alts": [],
                "role": role,
            })
        return {"pair": readings}

    main, alts = split_alts(chunk)
    if slot == "canticle":
        name, cite, gloss = parse_canticle(main)
        title = shorten_title(name) if name else title_case_gloss(gloss)
        alt_items = []
        for kind, alt in alts:
            alt_items.append({"kind": kind, "cite": citation_text(alt), "title": title_case_gloss(first_gloss(alt))})
        return {"cite": cite, "title": title, "alts": alt_items, "canticle_name": name}

    gloss = first_gloss(main)
    alt_items = []
    for kind, alt in alts:
        # Alt may itself contain a further gloss.
        alt_main, _ = split_alts(alt)
        alt_items.append({
            "kind": kind,
            "cite": citation_text(alt_main),
            "title": title_case_gloss(first_gloss(alt_main)),
        })
    # Gospel alternatives written as "(alt John 20:1–18)"
    m = re.search(r"\*\(alt\s+([^)]+)\)\*", main)
    if m and not alt_items:
        alt_items.append({"kind": "alt", "cite": m.group(1).strip(), "title": ""})
        main = main[: m.start()] + main[m.end():]
    return {
        "cite": citation_text(main),
        "title": title_case_gloss(gloss) if gloss and gloss not in ("palms", "passion") else "",
        "alts": alt_items,
    }


def split_slots(line: str):
    """Split a Principal Service line on middle dots, keeping glosses intact."""
    # Protect middle dots inside glosses by a temporary marker — glosses here do not use ·.
    parts = [p.strip() for p in line.split(" · ")]
    return [p for p in parts if p]


def classify_year16(parts):
    """Map a Year 1–6 reading line onto the five slots."""
    slots = OrderedDict((k, None) for k in ("first", "psalm", "epistle", "canticle", "gospel"))
    leftovers = []
    unlabeled = []
    for part in parts:
        low = part.lower()
        if low.startswith("canticle:") or part.startswith("Canticle:"):
            slots["canticle"] = part
        elif low.startswith("first testament:"):
            slots["first"] = part
        elif low.startswith("epistle:"):
            slots["epistle"] = part
        elif low.startswith("gospel:"):
            slots["gospel"] = part
        elif low.startswith("psalm:") or part.startswith("Psalm ") or part.startswith("Psalms "):
            slots["psalm"] = part
        else:
            unlabeled.append(part)
    # Fill remaining slots in order: first, psalm, epistle, gospel.
    order = ["first", "psalm", "epistle", "gospel"]
    for part in unlabeled:
        placed = False
        # A canticle used in the psalm slot (Year 3 Advent).
        if slots["psalm"] is None and re.match(rf"(?:{BOOKS})\s+", strip_labels(part)) and "canticle" in part.lower():
            slots["psalm"] = part
            placed = True
        if placed:
            continue
        for key in order:
            if slots[key] is None:
                slots[key] = part
                placed = True
                break
        if not placed:
            leftovers.append(part)
    return slots, leftovers


def parse_vigil(line: str, year_a_vigil: dict | None):
    vigil = {
        "word": [],
        "responses": [],
        "epistle": None,
        "canticle": None,
        "gospel": None,
        "as_year_a": False,
    }
    if "as in Year A" in line:
        vigil["as_year_a"] = True
        if year_a_vigil:
            vigil["word"] = list(year_a_vigil["word"])
            vigil["responses"] = list(year_a_vigil["responses"])
    # Word readings
    m = re.search(r"Vigil of the Word:\*(.+?)(?:\*Responses:\*|$)", line)
    if m:
        body = m.group(1)
        # Responses may follow without a clean split if the regex stopped early.
        for piece in re.split(r"\s+·\s+", body):
            piece = piece.strip()
            if piece:
                vigil["word"].append({
                    "cite": citation_text(piece),
                    "title": title_case_gloss(first_gloss(piece)),
                })
    m = re.search(r"\*Responses:\*\s*(.+?)(?:\s+Epistle:|$)", line)
    if m:
        body = m.group(1).strip()
        # "Exodus 15 · Psalm 42 · Psalm 98"
        for piece in re.split(r"\s+·\s+", body):
            piece = piece.strip()
            if piece:
                vigil["responses"].append({"cite": citation_text(piece), "title": ""})
    m = re.search(r"Epistle:\s*(.+?)(?:\s+·\s+Canticle:|$)", line)
    if m:
        vigil["epistle"] = reading_from_chunk(m.group(1), "epistle")
    m = re.search(r"Canticle:\s*(.+?)(?:\s+·\s+Gospel:|$)", line)
    if m:
        vigil["canticle"] = reading_from_chunk("Canticle: " + m.group(1), "canticle")
    m = re.search(r"Gospel:\s*(.+)$", line)
    if m:
        vigil["gospel"] = reading_from_chunk(m.group(1), "gospel")
    # Great Vigil alternates are not shown, even if a source line marked one.
    for key in ("epistle", "canticle", "gospel"):
        if vigil.get(key):
            vigil[key]["alts"] = []
    return vigil


def parse_year7_line(line: str):
    parts = split_slots(line)
    slots = OrderedDict((k, None) for k in ("first", "psalm", "wisdom", "gospel"))
    unlabeled = []
    for part in parts:
        low = part.lower()
        if low.startswith("psalm:"):
            slots["psalm"] = part
        elif low.startswith("wisdom:"):
            slots["wisdom"] = part
        elif low.startswith("gospel:"):
            slots["gospel"] = part
        elif low.startswith("first testament:"):
            slots["first"] = part
        else:
            unlabeled.append(part)
    order = ["first", "gospel"]
    # First unlabeled is First Testament; last unlabeled after wisdom is Gospel.
    if unlabeled and slots["first"] is None:
        slots["first"] = unlabeled.pop(0)
    if unlabeled and slots["gospel"] is None:
        slots["gospel"] = unlabeled.pop()
    leftovers = unlabeled
    parsed = OrderedDict()
    for key, chunk in slots.items():
        parsed[key] = reading_from_chunk(chunk, key) if chunk else None
    return parsed, leftovers


def parse_file(path: str, year_meta: dict, year_a_vigil=None):
    text = open(path, encoding="utf-8").read().splitlines()
    services = []
    section = ""
    optional = False
    i = 0
    pending = None
    unused_notes = []
    displaced = []
    while i < len(text):
        line = text[i].rstrip()
        sec = SECTION_RE.match(line)
        if sec:
            section = sec.group(1).strip()
            optional = section.lower().startswith("optional")
            i += 1
            continue
        if line.startswith("**Not used on this calendar**"):
            unused_notes.append(re.sub(r"\*+", "", line))
            i += 1
            continue
        if line.startswith("*Displaced First Testament"):
            displaced.append(re.sub(r"\*+", "", line))
            i += 1
            continue
        hm = HEAD_RE.match(line)
        if hm and not line.startswith("**Flex") and not line.startswith("**Saturday") and not line.startswith("**Calendar") and not line.startswith("**Adopted") and not line.startswith("**The four") and not line.startswith("**Dates") and not line.startswith("**Frame") and not line.startswith("**Not used"):
            title = clean_heading(hm.group(1), year_meta["n"])
            rest = hm.group(2)
            code_m = CODE_RE.search(rest)
            code = code_m.group(1) if code_m else ""
            no_set = "no set" in rest.lower() or title.lower().startswith("late-easter")
            pending = {
                "title": title,
                "code": code,
                "section": section,
                "optional": optional,
                "placement": placement_note(rest),
                "no_set": no_set,
                "line": "",
                "vigil": None,
                "slots": None,
                "leftovers": [],
            }
            i += 1
            # Reading line is the next non-empty, non-source, non-note line.
            while i < len(text):
                nxt = text[i].rstrip()
                if not nxt or nxt.startswith("*Source:*") or nxt.startswith("*Continuity") or nxt.startswith("*Distinction") or nxt.startswith("*Note:*") or nxt.startswith("*Keynote"):
                    i += 1
                    if nxt.startswith("*Source:*") or nxt.startswith("*Continuity") or nxt.startswith("*Keynote"):
                        # Year 7 source lines follow the reading; keep scanning only blanks/sources until next heading.
                        continue
                    continue
                if nxt.startswith("## ") or HEAD_RE.match(nxt) or nxt.startswith("*Displaced"):
                    break
                if nxt.startswith("*Vigil") or "Canticle:" in nxt or " · " in nxt or nxt.startswith("Vigil"):
                    pending["line"] = nxt
                    i += 1
                    break
                # A wrapped note line that is not a reading.
                i += 1
            services.append(pending)
            pending = None
            continue
        i += 1

    # Second pass: parse reading lines.
    parsed = []
    for svc in services:
        if svc["no_set"] or not svc["line"]:
            parsed.append(svc)
            continue
        line = svc["line"]
        if line.startswith("*Vigil") or line.startswith("Vigil"):
            svc["vigil"] = parse_vigil(line, year_a_vigil)
            parsed.append(svc)
            continue
        if year_meta["n"] == 7:
            slots, leftovers = parse_year7_line(line)
            svc["slots"] = slots
            svc["leftovers"] = leftovers
        else:
            raw_slots, leftovers = classify_year16(split_slots(line))
            slots = OrderedDict()
            for key, chunk in raw_slots.items():
                slots[key] = reading_from_chunk(chunk, key) if chunk else None
            svc["slots"] = slots
            svc["leftovers"] = leftovers
        parsed.append(svc)
    return parsed, unused_notes, displaced


def anchor_for(svc, used):
    if svc["code"]:
        base = svc["code"].lower()
    else:
        short = re.split(r"\s*[—:]\s*", svc["title"], maxsplit=1)[0]
        base = slugify(short)
    anchor = base
    n = 2
    while anchor in used:
        anchor = f"{base}-{n}"
        n += 1
    used.add(anchor)
    return anchor


def alt_html(alts):
    if not alts:
        return ""
    bits = []
    for alt in alts:
        label = alt["kind"]
        cite = alt["cite"]
        title = f" — {esc(display_text(alt['title']))}" if alt.get("title") else ""
        bits.append(f'<span class="alt">{esc(label)}: {esc(cite)}{title}</span>')
    return "".join(bits)


def cell_title(reading):
    if not reading:
        return ""
    if "pair" in reading:
        return "<br>".join(esc(display_text(p["title"])) for p in reading["pair"] if p.get("title"))
    return esc(display_text(reading.get("title") or ""))


def cell_cite(reading):
    if not reading:
        return ""
    if "pair" in reading:
        bits = []
        for p in reading["pair"]:
            role = f'<span class="role">{esc(p["role"])}</span> ' if p.get("role") else ""
            bits.append(role + esc(p["cite"]))
        return "<br>".join(bits)
    cite = esc(reading.get("cite") or "")
    # Multiple citations already joined by semicolons in the source stay as written.
    return cite + alt_html(reading.get("alts") or [])


def table_html(svc, columns):
    slots = svc["slots"]
    keys = [c[0] for c in columns]
    head = "".join(f"<th>{esc(c[1])}</th>" for c in columns)
    title_cells = [cell_title(slots.get(k)) for k in keys]
    titles = "".join(f"<td>{cell}</td>" for cell in title_cells)
    cites = "".join(f"<td class=\"cite\">{cell_cite(slots.get(k))}</td>" for k in keys)
    title_row = f"<tr class=\"titles\">{titles}</tr>" if any(title_cells) else ""
    # Mobile stacked fallback, same data.
    stacked = []
    for key, label in columns:
        reading = slots.get(key)
        stacked.append(
            "<div class=\"slot\">"
            f"<p class=\"slot-name\">{esc(label)}</p>"
            f"<p class=\"slot-title\">{cell_title(reading)}</p>"
            f"<p class=\"slot-cite\">{cell_cite(reading)}</p>"
            "</div>"
        )
    return (
        '<div class="tablewrap"><table class="lection">'
        f"<thead><tr>{head}</tr></thead>"
        f"<tbody>{title_row}<tr class=\"cites\">{cites}</tr></tbody>"
        "</table></div>"
        f'<div class="stack">{"".join(stacked)}</div>'
    )


def vigil_html(vigil):
    def items(rows):
        out = []
        for row in rows:
            title = f" — {esc(display_text(row['title']))}" if row.get("title") else ""
            out.append(f"<li>{esc(row['cite'])}{title}</li>")
        return "".join(out)

    note = ""
    if vigil.get("as_year_a"):
        note = '<p class="quiet-note">The vigil readings of the Word are the Year 1 readings, as this year’s file directs.</p>'
    ep = vigil.get("epistle") or {}
    ca = vigil.get("canticle") or {}
    go = vigil.get("gospel") or {}
    return (
        note
        + '<div class="vigil">'
        + "<h3>Vigil of the Word</h3><ol>" + items(vigil.get("word") or []) + "</ol>"
        + "<h3>Responses</h3><ol>" + items(vigil.get("responses") or []) + "</ol>"
        + "<table class=\"lection\"><thead><tr><th>Epistle</th><th>Canticle</th><th>Gospel</th></tr></thead><tbody>"
        + f"<tr class=\"titles\"><td>{esc(display_text(ep.get('title') or ''))}</td><td>{esc(display_text(ca.get('title') or ''))}</td><td>{esc(display_text(go.get('title') or ''))}</td></tr>"
        + f"<tr class=\"cites\"><td class=\"cite\">{esc(ep.get('cite') or '')}</td><td class=\"cite\">{esc(ca.get('cite') or '')}</td><td class=\"cite\">{esc(go.get('cite') or '')}</td></tr>"
        + "</tbody></table></div>"
    )


def page_shell(title, body, year_nav=True):
    nav = ""
    if year_nav:
        by_n = {y["n"]: y for y in YEARS}
        links = " · ".join(
            f'<a href="year-{n}.html">{esc(by_n[n]["label"])}</a>' for n in NAV_ORDER
        )
        nav = f'<nav class="yearnav" aria-label="Years">{links}</nav>'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{esc(title)}</title>
<meta name="robots" content="noindex">
<link rel="stylesheet" href="principal.css">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 16 16'%3E%3Cpath d='M7 1h2v4h4v2H9v8H7V7H3V5h4z' fill='%237a2e2e'/%3E%3C/svg%3E">
</head>
<body>
<header class="masthead">
  <p class="series">Covenant Coherence Lectionary</p>
  <p class="sub">Principal Service · draft</p>
</header>
{nav}
{body}
<footer>
  <p>Draft pages for the seven-year Principal Service. Citations follow the year files. These pages are separate from the daily readings.</p>
</footer>
</body>
</html>
"""


def year_status(meta):
    bits = []
    if meta["draft"]:
        bits.append("Draft")
    if meta["tentative"]:
        bits.append("Tentative")
    if meta["dates"]:
        bits.append(meta["dates"])
    return " · ".join(bits)


# Approved reading-title updates. Keys are year, citation, and the title as rendered
# before this fix. Values are the replacement title and, for KJV updates, the WEBU verse.
TITLE_FIXES = {
    (1, "Psalm 81", "Blow Up the Trumpet in the New Moon"): (
        "Blow the Trumpet at the New Moon",
        "Psalm 81:3 WEBU: Blow the trumpet at the New Moon, at the full moon, on our feast day.",
    ),
    (1, "Hebrews 4:12–13", "The Word of God Is Quick, and Powerful"): (
        "The Word of God Is Living and Active",
        "Hebrews 4:12 WEBU: For the word of God is living and active, and sharper than any two-edged sword.",
    ),
    (3, "Hebrews 7:23–28", "Those Priests Were Many, Prevented by Death"): (
        "Many Priests, Hindered by Death",
        "Hebrews 7:23 WEBU: Many, indeed, have been made priests, because they are hindered from continuing by death.",
    ),
    (1, "Matthew 9:1–8", "The Son of Man Hath Power on Earth to Forgive Sins"): (
        "The Son of Man Has Authority on Earth to Forgive Sins",
        "Matthew 9:6 WEBU: the Son of Man has authority on earth to forgive sins.",
    ),
    (1, "Jeremiah 16:14–21", "No More \"the LORD Liveth, That Brought Up Israel Out of Egypt,\" but \"Out of the Land of the North, and from All the Lands\""): (
        "No More \"As the LORD Lives, Who Brought Israel Out of Egypt,\" but \"from the Land of the North and All the Countries\"",
        "Jeremiah 16:14–15 WEBU: it will no more be said, 'As the LORD lives, who brought up the children of Israel out of the land of Egypt;' but, 'As the LORD lives, who brought up the children of Israel from the land of the north, and from all the countries where he had driven them.'",
    ),
    (1, "Hebrews 13:9–16", "Let Us Go Forth unto Him Without the Camp"): (
        "Let Us Go Out to Him Outside the Camp",
        "Hebrews 13:13 WEBU: Let's therefore go out to him outside of the camp, bearing his reproach.",
    ),
    (1, "James 3:1–12", "Be Not Many Masters; the Tongue"): (
        "Let Not Many of You Be Teachers",
        "James 3:1 WEBU: Let not many of you be teachers, my brothers, knowing that we will receive heavier judgment.",
    ),
    (1, "Hebrews 12:18–29", "Ye Are Come unto Mount Sion"): (
        "You Have Come to Mount Zion",
        "Hebrews 12:22 WEBU: But you have come to Mount Zion and to the city of the living God, the heavenly Jerusalem.",
    ),
    (1, "Hebrews 2:5–9", "We See Jesus Crowned with Glory and Honour"): (
        "We See Jesus Crowned with Glory and Honor",
        "Hebrews 2:9 WEBU: we see him who has been made a little lower than the angels, Jesus, because of the suffering of death crowned with glory and honor.",
    ),
    (1, "Psalm 147:1–14", "He Gathereth Together the Outcasts of Israel"): (
        "He Gathers Together the Outcasts of Israel",
        "Psalm 147:2 WEBU: He gathers together the outcasts of Israel.",
    ),
    (1, "2 Corinthians 9:6–15", "He That Soweth Bountifully"): (
        "He Who Sows Bountifully",
        "2 Corinthians 9:6 WEBU: He who sows bountifully will also reap bountifully.",
    ),
    (1, "Isaiah 2:1–5", "All Nations Shall Flow unto It"): (
        "All Nations Shall Flow to It",
        "Isaiah 2:2 WEBU: all nations shall flow to it.",
    ),
    (1, "James 5:7–10", "Be Patient unto the Coming of the Lord"): (
        "Be Patient Until the Coming of the Lord",
        "James 5:7 WEBU: Be patient therefore, brothers, until the coming of the Lord.",
    ),
    (1, "Hebrews 2:10–18", "Bringing Many Sons unto Glory"): (
        "Bringing Many Children to Glory",
        "Hebrews 2:10 WEBU: in bringing many children to glory.",
    ),
    (1, "Isaiah 60:1–6", "The Gentiles Shall Come to Thy Light"): (
        "Nations Will Come to Your Light",
        "Isaiah 60:3 WEBU: Nations will come to your light, and kings to the brightness of your rising.",
    ),
    (1, "Isaiah 49:1–7", "I Will Also Give Thee for a Light to the Gentiles"): (
        "I Will Also Give You as a Light to the Nations",
        "Isaiah 49:6 WEBU: I will also give you as a light to the nations, that you may be my salvation to the end of the earth.",
    ),
    (1, "Hebrews 1:1–4", "God Spake in Time Past by the Prophets"): (
        "God Spoke to the Fathers Through the Prophets",
        "Hebrews 1:1 WEBU: God, having in the past spoken to the fathers through the prophets at many times and in various ways.",
    ),
    (1, "James 1:19–27", "Be Ye Doers of the Word"): (
        "Be Doers of the Word",
        "James 1:22 WEBU: But be doers of the word, and not only hearers, deluding your own selves.",
    ),
    (1, "Joel 2:1–2, 12–17", "Blow Ye the Trumpet"): (
        "Blow the Trumpet in Zion",
        "Joel 2:1 WEBU: Blow the trumpet in Zion, and sound an alarm in my holy mountain!",
    ),
    (1, "2 Corinthians 5:20b–6:10", "Be Ye Reconciled to God"): (
        "Be Reconciled to God",
        "2 Corinthians 5:20 WEBU: we beg you on behalf of Christ, be reconciled to God.",
    ),
    (1, "Isaiah 43:16–21", "Which Maketh a Way in the Sea"): (
        "Who Makes a Way in the Sea",
        "Isaiah 43:16 WEBU: The LORD, who makes a way in the sea, and a path in the mighty waters.",
    ),
    (1, "Isaiah 51:9–11", "Art Thou Not It Which Hath Dried the Sea"): (
        "Isn't It You Who Dried Up the Sea",
        "Isaiah 51:10 WEBU: Isn't it you who dried up the sea, the waters of the great deep; who made the depths of the sea a way for the redeemed to pass over?",
    ),
    (1, "Deuteronomy 30:1–6", "The LORD Will Gather Thee from All the Nations Whither He Hath Scattered Thee"): (
        "The LORD Will Gather You from All the Peoples",
        "Deuteronomy 30:3 WEBU: the LORD your God will return and gather you from all the peoples where the LORD your God has scattered you.",
    ),
    (1, "Acts 17:22–31", "He Hath Made of One Blood All Nations"): (
        "He Made from One Blood Every Nation",
        "Acts 17:26 WEBU: He made from one blood every nation of men to dwell on all the surface of the earth.",
    ),
    (1, "Acts 1:1–11", "Unto the Uttermost Part of the Earth"): (
        "To the Uttermost Parts of the Earth",
        "Acts 1:8 WEBU: You will be witnesses to me in Jerusalem, in all Judea and Samaria, and to the uttermost parts of the earth.",
    ),
    (1, "Zechariah 9:9–12", "Thy King Cometh"): (
        "Your King Comes to You",
        "Zechariah 9:9 WEBU: Behold, your King comes to you!",
    ),
    (1, "Isaiah 55:10–13", "My Word Shall Not Return unto Me Void"): (
        "My Word Will Not Return to Me Void",
        "Isaiah 55:11 WEBU: so is my word that goes out of my mouth: it will not return to me void.",
    ),
    (1, "2 Peter 1:3–8", "His Divine Power Hath Given unto Us All Things"): (
        "His Divine Power Has Granted to Us All Things",
        "2 Peter 1:3 WEBU: his divine power has granted to us all things that pertain to life and godliness.",
    ),
    (1, "Isaiah 51:1–6", "Look unto the Rock Whence Ye Are Hewn"): (
        "Look to the Rock You Were Cut From",
        "Isaiah 51:1 WEBU: Look to the rock you were cut from, and to the quarry you were dug from.",
    ),
    (1, "Psalm 133", "How Good and How Pleasant It Is for Brethren to Dwell Together in Unity"): (
        "How Good and Pleasant for Brothers to Live Together in Unity",
        "Psalm 133:1 WEBU: See how good and how pleasant it is for brothers to live together in unity!",
    ),
    (1, "Genesis 50:15–21", "Ye Thought Evil Against Me"): (
        "You Meant Evil Against Me",
        "Genesis 50:20 WEBU: As for you, you meant evil against me, but God meant it for good.",
    ),
    (1, "James 4:13–17", "Ye Know Not What Shall Be on the Morrow"): (
        "You Don't Know What Your Life Will Be Like Tomorrow",
        "James 4:14 WEBU: Yet you don't know what your life will be like tomorrow.",
    ),
    (1, "Ezekiel 18:1–4, 25–32", "Turn Yourselves, and Live Ye"): (
        "Turn Yourselves, and Live",
        "Ezekiel 18:32 WEBU: Therefore turn yourselves, and live!",
    ),
    (1, "James 5:1–6", "The Hire of the Labourers Kept Back by Fraud Crieth"): (
        "The Wages Kept Back by Fraud Cry Out",
        "James 5:4 WEBU: Behold, the wages of the laborers who mowed your fields, which you have kept back by fraud, cry out.",
    ),
    (2, "Psalm 39:4–7, 12–13", "I Am a Stranger with Thee"): (
        "I Am a Stranger with You",
        "Psalm 39:12 WEBU: For I am a stranger with you, a foreigner, as all my fathers were.",
    ),
    (2, "Ruth 2:8–12", "Why Have I Found Grace in Thine Eyes"): (
        "Why Have I Found Favor in Your Sight",
        "Ruth 2:10 WEBU: Why have I found favor in your sight, that you should take knowledge of me, since I am a foreigner?",
    ),
    (2, "Psalm 104:10–15", "Wine That Maketh Glad the Heart of Man"): (
        "Wine That Makes the Heart of Man Glad",
        "Psalm 104:15 WEBU: wine that makes the heart of man glad.",
    ),
    (2, "Deuteronomy 10:17–22", "He… Loveth the Stranger"): (
        "He Loves the Foreigner",
        "Deuteronomy 10:18 WEBU: He executes justice for the fatherless and widow and loves the foreigner in giving him food and clothing.",
    ),
    (2, "John 3:31–36", "He That Cometh from Above Is Above All"): (
        "He Who Comes from Above Is Above All",
        "John 3:31 WEBU: He who comes from above is above all.",
    ),
    (5, "Esther 9:20–28", "The Institution"): (
        "The Institution of Purim",
        "Source gloss: the institution: days of feasting and gladness, and gifts to the poor. Year 4 uses The Institution of Purim for Esther 9:20–28.",
    ),
    (6, "Isaiah 12:2–6", "Shout Aloud, O Inhabitant of Zion"): (
        "Cry Aloud and Shout, You Inhabitant of Zion",
        "Isaiah 12:6 WEBU: Cry aloud and shout, you inhabitant of Zion, for the Holy One of Israel is great among you!",
    ),
    (6, "Isaiah 12:2–6", "The Canticle"): (
        "Cry Aloud and Shout, You Inhabitant of Zion",
        "Isaiah 12:6 WEBU: Cry aloud and shout, you inhabitant of Zion, for the Holy One of Israel is great among you!",
    ),
    (3, "Luke 10:1–11, 16–20", "The Seventy Sent; the Harvest Is Plentiful"): (
        "The Seventy Sent",
        "Source gloss: the seventy[-two] sent; the harvest is plentiful. Nate asked for The Seventy Sent. Luke 10:1 WEBU: the Lord also appointed seventy others, and sent them two by two.",
    ),
    (4, "John 8:12", "At the Feast, \"I Am the Light of the World\""): (
        "At the Feast, \"I Am the Light of the World\"",
        "Source gloss: with 7:2, 10: at the Feast, \"I am the light of the world\". John 8:12 WEBU: I am the light of the world.",
    ),
    (1, "Romans 1:1–7", "Promised Afore by His Prophets"): (
        "Promised Before Through His Prophets",
        "Romans 1:2 WEBU: which he promised before through his prophets in the holy Scriptures.",
    ),
    (1, "Numbers 11:24–30", "\"Would God That All the LORD's People Were Prophets\""): (
        "I Wish That All the LORD's People Were Prophets",
        "Numbers 11:29 WEBU: I wish that all the LORD's people were prophets, that the LORD would put his Spirit on them!",
    ),
    (2, "Isaiah 64:1–9", "O That You Would Rend the Heavens and Come Down"): (
        "Oh That You Would Tear the Heavens and Come Down",
        "Isaiah 64:1 WEBU: Oh that you would tear the heavens, that you would come down, that the mountains might quake at your presence!",
    ),
    (6, "Genesis 22:1–18", "\"In Your Offspring Shall All the Nations of the Earth Be Blessed\""): (
        "All the Nations of the Earth Will Be Blessed",
        "Genesis 22:18 WEBU: All the nations of the earth will be blessed by your offspring.",
    ),
    (1, "Isaiah 27:12–13", "The Great Trumpet Shall Be Blown"): (
        "The Great Trumpet Will Be Blown",
        "Isaiah 27:13 WEBU: a great trumpet will be blown.",
    ),
    (1, "Matthew 24:29–35", "He Shall Send His Angels with a Great Sound of a Trumpet"): (
        "He Will Send Out His Angels with a Great Sound of a Trumpet",
        "Matthew 24:31 WEBU: He will send out his angels with a great sound of a trumpet, and they will gather together his chosen ones from the four winds.",
    ),
    (1, "Daniel 7:1–3, 15–18", "The Saints of the Most High Shall Take the Kingdom"): (
        "The Saints of the Most High Will Receive the Kingdom",
        "Daniel 7:18 WEBU: But the saints of the Most High will receive the kingdom.",
    ),
    (1, "1 John 3:1–3", "We Shall Be Like Him"): (
        "We Will Be Like Him",
        "1 John 3:2 WEBU: we will be like him, for we will see him just as he is.",
    ),
    (1, "Matthew 8:5–13", "Many Shall Come from the East and West"): (
        "Many Will Come from the East and the West",
        "Matthew 8:11 WEBU: many will come from the east and the west, and will sit down with Abraham, Isaac, and Jacob in the Kingdom of Heaven.",
    ),
    (1, "Matthew 25:31–46", "Before Him Shall Be Gathered All Nations"): (
        "Before Him All the Nations Will Be Gathered",
        "Matthew 25:32 WEBU: Before him all the nations will be gathered.",
    ),
    (1, "Romans 15:4–13", "There Shall Be a Root of Jesse"): (
        "There Will Be a Root of Jesse",
        "Romans 15:12 WEBU: There will be the root of Jesse, he who arises to rule over the Gentiles.",
    ),
    (1, "Isaiah 35:1–10", "The Ransomed of the LORD Shall Return"): (
        "The LORD's Ransomed Ones Will Return",
        "Isaiah 35:10 WEBU: Then the LORD's ransomed ones will return, and come with singing to Zion.",
    ),
    (1, "Numbers 6:22–27", "They Shall Put My Name upon the Children of Israel"): (
        "They Shall Put My Name on the Children of Israel",
        "Numbers 6:27 WEBU: So they shall put my name on the children of Israel; and I will bless them.",
    ),
    (3, "Numbers 6:22–27", "They Shall Put My Name upon the Children of Israel"): (
        "They Shall Put My Name on the Children of Israel",
        "Numbers 6:27 WEBU: So they shall put my name on the children of Israel; and I will bless them.",
    ),
    (4, "Numbers 6:22–27", "They Shall Put My Name upon the Children of Israel"): (
        "They Shall Put My Name on the Children of Israel",
        "Numbers 6:27 WEBU: So they shall put my name on the children of Israel; and I will bless them.",
    ),
    (5, "Numbers 6:22–27", "They Shall Put My Name upon the Children of Israel"): (
        "They Shall Put My Name on the Children of Israel",
        "Numbers 6:27 WEBU: So they shall put my name on the children of Israel; and I will bless them.",
    ),
    (6, "Numbers 6:22–27", "They Shall Put My Name upon the Children of Israel"): (
        "They Shall Put My Name on the Children of Israel",
        "Numbers 6:27 WEBU: So they shall put my name on the children of Israel; and I will bless them.",
    ),
    (1, "John 18:1–19:42", "A Bone of Him Shall Not Be Broken, Jn 19:36"): (
        "A Bone of Him Will Not Be Broken",
        "John 19:36 WEBU: A bone of him will not be broken.",
    ),
    (1, "Isaiah 51:12–16", "I, Even I, Am He That Comforteth You"): (
        "I, Even I, Am He Who Comforts You",
        "Isaiah 51:12 WEBU: I, even I, am he who comforts you.",
    ),
    (1, "Hebrews 4:1–11", "There Remaineth a Rest"): (
        "There Remains a Sabbath Rest",
        "Hebrews 4:9 WEBU: There remains therefore a Sabbath rest for the people of God.",
    ),
    (1, "Psalm 124", "The Snare Is Broken, and We Are Escaped"): (
        "The Snare Is Broken, and We Have Escaped",
        "Psalm 124:7 WEBU: The snare is broken, and we have escaped.",
    ),
    (1, "1 Peter 4:12–19", "Think It Not Strange Concerning the Fiery Trial"): (
        "Don't Be Astonished at the Fiery Trial",
        "1 Peter 4:12 WEBU: Beloved, don't be astonished at the fiery trial which has come upon you to test you, as though a strange thing happened to you.",
    ),
    (2, "John 16:16–24", "Your Sorrow Shall Be Turned into Joy"): (
        "Your Sorrow Will Be Turned into Joy",
        "John 16:20 WEBU: You will be sorrowful, but your sorrow will be turned into joy.",
    ),
    (2, "Isaiah 61:10–62:3", "The Nations Shall See Your Vindication"): (
        "The Nations Will See Your Righteousness",
        "Isaiah 62:2 WEBU: The nations will see your righteousness, and all kings your glory.",
    ),
    (2, "Daniel 12:1–3", "Those Who Sleep in the Dust Shall Awake"): (
        "Those Who Sleep in the Dust Will Awake",
        "Daniel 12:2 WEBU: Many of those who sleep in the dust of the earth will awake.",
    ),
    (2, "1 John 3:1–7", "See What Love; We Shall Be Like Him"): (
        "See What Love; We Will Be Like Him",
        "1 John 3:2 WEBU: we will be like him, for we will see him just as he is.",
    ),
    (2, "Genesis 23:1–4, 17–20", "I Am a Stranger and a Sojourner with You"): (
        "I Am a Stranger and a Foreigner Living with You",
        "Genesis 23:4 WEBU: I am a stranger and a foreigner living with you.",
    ),
    (2, "Isaiah 61:1–4, 8–11", "The Spirit upon Me"): (
        "The Lord GOD's Spirit Is on Me",
        "Isaiah 61:1 WEBU: The Lord GOD's Spirit is on me, because the LORD has anointed me.",
    ),
    (2, "Psalm 15", "Who Shall Dwell on Your Holy Hill"): (
        "Who Shall Live on Your Holy Hill",
        "Psalm 15:1 WEBU: LORD, who shall dwell in your sanctuary? Who shall live on your holy hill?",
    ),
    (3, "Luke 13:22–30", "They Shall Come from the East, and from the West"): (
        "They Will Come from the East, West, North, and South",
        "Luke 13:29 WEBU: They will come from the east, west, north, and south, and will sit down in God's Kingdom.",
    ),
    (3, "Malachi 4:1–2a", "The Sun of Righteousness Shall Rise with Healing in Its Wings"): (
        "The Sun of Righteousness Shall Arise with Healing in Its Wings",
        "Malachi 4:2 WEBU: to you who fear my name shall the sun of righteousness arise with healing in its wings.",
    ),
    (3, "Jeremiah 23:5–8", "The Righteous Branch Shall Reign"): (
        "The Righteous Branch Will Reign",
        "Jeremiah 23:5 WEBU: he will reign as king and deal wisely.",
    ),
    (3, "Luke 3:7–18", "John's Preaching: What Then Shall We Do?"): (
        "John's Preaching: What Then Must We Do?",
        "Luke 3:10 WEBU: The multitudes asked him, \"What then must we do?\"",
    ),
    (3, "Psalm 138", "All the Kings of the Earth Shall Praise You"): (
        "All the Kings of the Earth Will Give You Thanks",
        "Psalm 138:4 WEBU: All the kings of the earth will give you thanks, LORD.",
    ),
    (3, "Psalm 22:19–28", "All the Families of the Nations Shall Worship"): (
        "All the Relatives of the Nations Shall Worship",
        "Psalm 22:27 WEBU: All the relatives of the nations shall worship before you.",
    ),
    (4, "Deuteronomy 18:15–18", "A Prophet Like Me; Him You Shall Heed"): (
        "A Prophet Like Me; You Shall Listen to Him",
        "Deuteronomy 18:15 WEBU: You shall listen to him.",
    ),
    (4, "Ezekiel 2:3–5", "They Shall Know"): (
        "They Will Know",
        "Ezekiel 2:5 WEBU: they will know that there has been a prophet among them.",
    ),
    (4, "Isaiah 56:6–8", "My House Shall Be Called a House of Prayer for All Peoples"): (
        "My House Will Be Called a House of Prayer for All Peoples",
        "Isaiah 56:7 WEBU: my house will be called a house of prayer for all peoples.",
    ),
    (4, "Psalm 15", "Who Shall Dwell on Your Holy Hill?"): (
        "Who Shall Live on Your Holy Hill?",
        "Psalm 15:1 WEBU: Who shall live on your holy hill?",
    ),
    (4, "Leviticus 19:9–10", "Leave the Gleanings for the Poor and the Sojourner"): (
        "Leave Them for the Poor and for the Foreigner",
        "Leviticus 19:10 WEBU: You shall leave them for the poor and for the foreigner.",
    ),
    (4, "Exodus 22:21–27", "You Shall Not Wrong a Sojourner"): (
        "You Shall Not Wrong an Alien",
        "Exodus 22:21 WEBU: You shall not wrong an alien or oppress him, for you were aliens in the land of Egypt.",
    ),
    (5, "Isaiah 56:6–7", "My House Shall Be Called a House of Prayer for All Nations"): (
        "My House Will Be Called a House of Prayer for All Peoples",
        "Isaiah 56:7 WEBU: my house will be called a house of prayer for all peoples.",
    ),
    (5, "Mark 11:15–19", "My House Shall Be Called a House of Prayer for All the Nations"): (
        "My House Will Be Called a House of Prayer for All the Nations",
        "Mark 11:17 WEBU: My house will be called a house of prayer for all the nations.",
    ),
    (5, "2 Kings 4:42–44", "They Shall Eat and Have Some Left"): (
        "They Will Eat and Have Some Left",
        "2 Kings 4:43 WEBU: They will eat, and will have some left over.",
    ),
    (5, "Daniel 12:1–3", "Many Who Sleep in the Dust Shall Awake"): (
        "Many Who Sleep in the Dust Will Awake",
        "Daniel 12:2 WEBU: Many of those who sleep in the dust of the earth will awake.",
    ),
    (5, "Deuteronomy 10:18–19", "He Loves the Sojourner"): (
        "He Loves the Foreigner",
        "Deuteronomy 10:18 WEBU: He executes justice for the fatherless and widow and loves the foreigner in giving him food and clothing.",
    ),
    (6, "Psalm 22:25–31", "The Afflicted Shall Eat and Be Satisfied"): (
        "The Humble Shall Eat and Be Satisfied",
        "Psalm 22:26 WEBU: The humble shall eat and be satisfied.",
    ),
    (6, "Joel 3:17–18", "A Fountain Shall Flow from the House of the LORD"): (
        "A Fountain Will Flow Out from the LORD's House",
        "Joel 3:18 WEBU: a fountain will flow out from the LORD's house.",
    ),
    (6, "Deuteronomy 24:19–22", "Leave the Gleanings for the Sojourner"): (
        "It Shall Be for the Foreigner",
        "Deuteronomy 24:19 WEBU: It shall be for the foreigner, for the fatherless, and for the widow.",
    ),
    (2, "1 Peter 2:11–17", "Sojourners and Exiles"): (
        "Foreigners and Pilgrims",
        "1 Peter 2:11 WEBU: Beloved, I beg you as foreigners and pilgrims, to abstain from fleshly lusts.",
    ),
    (5, "1 Peter 2:11–12", "As Sojourners and Exiles"): (
        "As Foreigners and Pilgrims",
        "1 Peter 2:11 WEBU: Beloved, I beg you as foreigners and pilgrims, to abstain from fleshly lusts.",
    ),
    (5, "Psalm 15", "Who May Dwell on Your Holy Hill"): (
        "Who Shall Live on Your Holy Hill",
        "Psalm 15:1 WEBU: LORD, who shall dwell in your sanctuary? Who shall live on your holy hill?",
    ),
}

TITLE_FIX_LOG = []


def fix_reading_title(year_n, cite, title):
    if not title:
        return title
    key = (year_n, cite, title)
    if key not in TITLE_FIXES:
        return title
    new, basis = TITLE_FIXES[key]
    TITLE_FIX_LOG.append({
        "year": year_n,
        "cite": cite,
        "old": title,
        "new": new,
        "basis": basis,
    })
    return new


def apply_title_fixes(year_n, services):
    def fix_one(reading):
        if not reading:
            return
        if "pair" in reading:
            for part in reading["pair"]:
                part["title"] = apply_readability(
                    year_n,
                    part.get("cite") or "",
                    fix_reading_title(year_n, part.get("cite") or "", part.get("title") or ""),
                )
            return
        reading["title"] = apply_readability(
            year_n,
            reading.get("cite") or "",
            fix_reading_title(year_n, reading.get("cite") or "", reading.get("title") or ""),
        )
        for alt in reading.get("alts") or []:
            alt["title"] = apply_readability(
                year_n,
                alt.get("cite") or "",
                fix_reading_title(year_n, alt.get("cite") or "", alt.get("title") or ""),
            )

    for svc in services:
        if svc.get("slots"):
            for reading in svc["slots"].values():
                fix_one(reading)
        vigil = svc.get("vigil")
        if vigil:
            for row in (vigil.get("word") or []) + (vigil.get("responses") or []):
                row["title"] = apply_readability(
                    year_n,
                    row.get("cite") or "",
                    fix_reading_title(year_n, row.get("cite") or "", row.get("title") or ""),
                )
            for key in ("epistle", "canticle", "gospel"):
                fix_one(vigil.get(key))


# Year 7 is shown from Trumpets, then the rest of the church year.
YEAR7_SECTION_ORDER = (
    "The Autumn Feasts — Trumpets, Atonement, Tabernacles",
    "Toward Christ the King",
    "Advent",
    "Christmas",
    "Epiphany",
    "The Transfiguration",
    "Lent — the Forty Days",
    "Holy Week",
    "Easter",
    "Pentecost and Trinity",
    "The Season after Pentecost",
)


def year7_page_order(services):
    grouped = {name: [] for name in YEAR7_SECTION_ORDER}
    for svc in services:
        section = svc.get("section") or ""
        if section not in grouped:
            raise SystemExit(f"Year 7 section not in the page order: {section}")
        grouped[section].append(svc)
    ordered = []
    for name in YEAR7_SECTION_ORDER:
        if not grouped[name]:
            raise SystemExit(f"Year 7 section missing: {name}")
        ordered.extend(grouped[name])
    return ordered


def render_year(meta, services):
    columns = (
        [("first", "First Testament"), ("psalm", "Psalm"), ("wisdom", "Wisdom"), ("gospel", "Gospel")]
        if meta["n"] == 7
        else [("first", "First Testament"), ("psalm", "Psalm"), ("epistle", "Epistle"), ("canticle", "Canticle"), ("gospel", "Gospel")]
    )
    used = set()
    toc = []
    blocks = []
    current_section = None
    for svc in services:
        anchor = anchor_for(svc, used)
        svc["anchor"] = anchor
        if svc["section"] != current_section:
            current_section = svc["section"]
            heading = current_section
            if heading.startswith("Tishrei — "):
                heading = "The Fall Festivals — " + heading[len("Tishrei — "):]
            if heading == "Christmas / Nativity — Tabernacles fulfilled":
                heading = "Christmas / Nativity"
            if heading == "Easter — Firstfruits → toward Shavuot":
                heading = "Easter — Firstfruits → toward Pentecost"
            blocks.append(f'<h2 id="{esc(slugify(current_section))}">{esc(display_text(heading))}</h2>')
        toc.append(f'<a href="#{esc(anchor)}">{esc(display_text(svc["title"]))}</a>')
        place = f'<p class="place">{esc(display_text(svc["placement"]))}</p>' if svc["placement"] else ""
        opt = '<p class="place">Optional feast-day proper</p>' if svc["optional"] else ""
        if svc["no_set"]:
            body = '<p class="quiet-note">No set is appointed for this slot.</p>'
        elif svc.get("vigil"):
            body = vigil_html(svc["vigil"])
        elif svc.get("slots"):
            body = table_html(svc, columns)
        else:
            body = '<p class="quiet-note">No reading line was found for this service.</p>'
        blocks.append(
            f'<article class="service" id="{esc(anchor)}">'
            f'<h3 class="service-title">{esc(display_text(svc["title"]))}</h3>'
            f"{opt}{place}{body}</article>"
        )
    status = year_status(meta)
    status_html = f'<p class="status">{esc(status)}</p>' if status else ""
    date_note = f'<p class="status">{esc(meta["date_note"])}</p>' if meta["date_note"] else ""
    frame = (
        "First Testament · Psalm · Wisdom · Gospel. Wisdom stands in the place of the Epistle. There is no separate canticle."
        if meta["n"] == 7
        else "First Testament · Psalm · Epistle · Canticle · Gospel."
    )
    body = f"""
<main>
<p class="crumb"><a href="./">All years</a></p>
<header class="yearhead" id="year-{meta['n']}">
  <h1>{esc(meta['label'])} ({esc(meta['cycle'])})</h1>
  <p class="theme">{esc(meta['gospel'])} · {esc(meta['theme'])}</p>
  {status_html}
  {date_note}
  <p class="frame">{esc(frame)}</p>
</header>
<details class="toc">
<summary>Services</summary>
<nav aria-label="Services">{' · '.join(toc)}</nav>
</details>
{''.join(blocks)}
</main>
"""
    return page_shell(f"{meta['label']} Principal Service — Covenant Coherence Lectionary", body)


def render_index(all_services):
    cards = []
    by_n = {meta["n"]: meta for meta in YEARS}
    for meta in (by_n[n] for n in NAV_ORDER):
        status = year_status(meta)
        status_html = f'<span class="status">{esc(status)}</span>' if status else ""
        n = len(all_services[meta["n"]])
        cards.append(
            f'<li id="year-{meta["n"]}"><a href="year-{meta["n"]}.html">{esc(meta["label"])} ({esc(meta["cycle"])})</a>'
            f' — {esc(meta["theme"])} {status_html}'
            f'<span class="count">{n} services</span></li>'
        )
    body = f"""
<main>
<header class="yearhead">
  <h1>Principal Service</h1>
  <p class="theme">Lections for each service of the seven-year lectionary</p>
  <p class="status">Draft. Years 4–6 and Year Seven are still drafts. Year Seven is tentative.</p>
</header>
<p class="intro">Each year lists its Principal Service propers. Every year, including Year Seven, begins with the autumn feasts. Year Seven's columns are First Testament, Psalm, Wisdom, and Gospel.</p>
<ol class="years">
{''.join(cards)}
</ol>
</main>
"""
    return page_shell("Principal Service — Covenant Coherence Lectionary", body, year_nav=True)


CSS = """\
:root{--ink:#2a2622;--muted:#7a716a;--rule:#e4ddd3;--paper:#fbf8f3;--accent:#7a2e2e;--measure:52rem}
@media (prefers-color-scheme:dark){:root{--ink:#e8e2d9;--muted:#a39a90;--rule:#3a352f;--paper:#1c1a17;--accent:#d49a8a}}
*{box-sizing:border-box}
html{-webkit-text-size-adjust:100%}
body{margin:0;background:var(--paper);color:var(--ink);font-family:"Iowan Old Style","Palatino Linotype",Palatino,"Book Antiqua",Georgia,"Times New Roman",serif;font-size:1.05rem;line-height:1.55}
a{color:var(--accent)}
.masthead,main,footer,.yearnav{max-width:var(--measure);margin:0 auto;padding:0 1.1rem}
.masthead{text-align:center;padding-top:1.6rem}
.series{margin:0;font-variant:small-caps;letter-spacing:.08em;font-size:1.1rem}
.sub{margin:.1rem 0 .6rem;color:var(--muted);font-style:italic}
.yearnav{text-align:center;font-size:.92rem;color:var(--muted);padding-bottom:.4rem}
.yearnav a{color:var(--muted);text-decoration:none;margin:0 .15rem}
.yearnav a:hover{color:var(--accent)}
.crumb{text-align:center;font-size:.9rem}
.yearhead{text-align:center;margin:1.2rem 0 1rem}
.yearhead h1{font-weight:normal;font-size:1.7rem;margin:.2rem 0}
.theme,.frame,.status,.intro,.place{text-align:center;color:var(--muted);margin:.25rem 0}
.status{font-style:italic;font-size:.95rem}
.frame{font-size:.95rem}
.years{padding-left:1.2rem}
.years li{margin:.55rem 0}
.years .status,.years .count{display:block;color:var(--muted);font-size:.9rem;font-style:italic}
.toc{margin:.5rem 0 1.5rem;text-align:center}
.toc summary{display:block;cursor:pointer;list-style:none;font-variant:small-caps;letter-spacing:.06em;font-size:.95rem;color:var(--muted);padding:.4rem .6rem;min-height:2.4rem}
.toc summary::-webkit-details-marker{display:none}
.toc summary::before{content:"+ "}
.toc[open]>summary::before{content:"– "}
.toc[open]>summary{color:var(--accent)}
.toc nav{font-size:.88rem;line-height:1.7;color:var(--muted);margin:.2rem 0 0;text-align:center}
.toc a{color:var(--muted)}
h2{font-weight:normal;font-variant:small-caps;letter-spacing:.06em;font-size:1.05rem;color:var(--accent);text-align:center;margin:2.2rem 0 .4rem}
.service{margin:1.6rem 0 2rem}
.service-title{font-weight:normal;font-size:1.2rem;text-align:center;margin:.2rem 0 .6rem}
.tablewrap{overflow-x:auto;margin:.4rem 0}
table.lection{border-collapse:collapse;width:100%;min-width:40rem;background:transparent}
table.lection th,table.lection td{border:1px solid var(--ink);padding:.45rem .4rem;text-align:center;vertical-align:middle;font-weight:normal}
table.lection th{font-variant:small-caps;letter-spacing:.04em;font-size:.92rem}
table.lection tr.titles td{font-size:.95rem}
table.lection td.cite{font-size:.95rem}
.alt{display:block;margin-top:.25rem;color:var(--muted);font-style:italic;font-size:.85rem}
.role{font-style:italic;color:var(--muted);font-size:.85rem}
.quiet-note{text-align:center;color:var(--muted);font-style:italic}
.vigil h3{font-weight:normal;text-align:center;font-size:1rem;color:var(--muted);font-variant:small-caps}
.vigil ol{max-width:28rem;margin:.2rem auto 1rem}
.stack{display:none}
footer{border-top:1px solid var(--rule);margin-top:2.5rem;padding-top:1rem;padding-bottom:2rem;font-size:.85rem;color:var(--muted);text-align:center}
@media (max-width:40rem){
  .tablewrap{display:none}
  .stack{display:block;border:1px solid var(--ink)}
  .slot{border-top:1px solid var(--ink);padding:.55rem .7rem;text-align:center}
  .slot:first-child{border-top:0}
  .slot-name{margin:0;font-variant:small-caps;letter-spacing:.04em;color:var(--muted);font-size:.85rem}
  .slot-title{margin:.15rem 0;font-size:.98rem}
  .slot-cite{margin:.1rem 0 0}
}
"""


def collect_untitled(meta, services):
    missing = []
    slot_names = {
        "first": "First Testament",
        "psalm": "Psalm",
        "epistle": "Epistle",
        "canticle": "Canticle",
        "wisdom": "Wisdom",
        "gospel": "Gospel",
    }
    for svc in services:
        if svc.get("no_set"):
            missing.append(f"Year {meta['n']}: {svc['title']} — service has no set")
            continue
        if svc.get("vigil"):
            v = svc["vigil"]
            for row in (v.get("word") or []) + (v.get("responses") or []):
                if not row.get("title"):
                    missing.append(f"Year {meta['n']}: {svc['title']} — vigil {row['cite']}")
            for key in ("epistle", "canticle", "gospel"):
                reading = v.get(key)
                if reading and not reading.get("title"):
                    missing.append(f"Year {meta['n']}: {svc['title']} — {key} {reading.get('cite')}")
            continue
        slots = svc.get("slots") or {}
        for key, reading in slots.items():
            if not reading:
                missing.append(f"Year {meta['n']}: {svc['title']} — {slot_names[key]} missing")
                continue
            if "pair" in reading:
                for p in reading["pair"]:
                    if not p.get("title") and p.get("role") not in ("palms", "passion"):
                        missing.append(f"Year {meta['n']}: {svc['title']} — {slot_names[key]} {p.get('cite')}")
                continue
            if not reading.get("title"):
                missing.append(
                    f"Year {meta['n']}: {svc['title']} — {slot_names[key]} {reading.get('cite')}"
                )
    return missing


def write_title_report():
    """Record every shortened title, and titles deliberately left long."""
    changed = []
    seen = set()
    left = []
    left_seen = set()
    for row in TITLE_LOG:
        key = (row["before"], row["after"])
        if row["changed"] and key not in seen:
            seen.add(key)
            changed.append(row)
        if row["left_long"] and row["before"] not in left_seen:
            left_seen.add(row["before"])
            left.append(row)
    lines = [
        "Principal Service reading titles: shortening report",
        "Titles are trimmed in scripts/build_principal.py. No words are added.",
        "A flag means the trim dropped a clause or phrase, so the shorter title should be reviewed.",
        "",
        f"Distinct titles shortened: {len(changed)}",
        f"Of those, flagged as dropping meaning: {sum(1 for r in changed if r['dropped_meaning'])}",
        f"Titles left long: {len(left)}",
        "",
        "Changed titles (before -> after)",
        "",
    ]
    for row in changed:
        flag = "  [drops meaning]" if row["dropped_meaning"] else ""
        lines.append(f"{row['before']} -> {row['after']}{flag}")
        if row["notes"]:
            lines.append("    " + "; ".join(row["notes"]))
    still = []
    still_seen = set()
    for row in TITLE_LOG:
        if row["changed"] and len(row["after"]) > 70 and row["after"] not in still_seen:
            still_seen.add(row["after"])
            still.append(row)
    lines += ["", "Shortened, but still longer than 70 characters", ""]
    if not still:
        lines.append("(none)")
    for row in still:
        lines.append(row["after"])
        lines.append("    Kept this long because the rest of the phrase is inside a quotation or a single clause, and a further cut would break it.")
    lines += ["", "Titles deliberately left long", ""]
    if not left:
        lines.append("(none)")
    for row in left:
        lines.append(row["before"])
        lines.append("    " + row.get("why", "Left long."))
    path = os.path.join(ROOT, "reports", "principal-title-shortening.txt")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def main():
    TITLE_LOG.clear()
    TITLE_FIX_LOG.clear()
    os.makedirs(OUT, exist_ok=True)
    year_a_vigil = None
    all_services = {}
    report = []
    untitled = []
    leftovers = []
    for meta in YEARS:
        path = os.path.join(SRC, meta["file"])
        services, unused, displaced = parse_file(path, meta, year_a_vigil)
        if meta["n"] == 1:
            for svc in services:
                if svc.get("vigil"):
                    year_a_vigil = svc["vigil"]
                    break
        # Re-parse years 2 and 3 now that Year 1 vigil is known.
        if meta["n"] in (2, 3):
            services, unused, displaced = parse_file(path, meta, year_a_vigil)
        apply_title_fixes(meta["n"], services)
        all_services[meta["n"]] = services
        page_services = year7_page_order(services) if meta["n"] == 7 else services
        html_out = render_year(meta, page_services)
        out_path = os.path.join(OUT, f"year-{meta['n']}.html")
        with open(out_path, "w", encoding="utf-8") as fh:
            fh.write(html_out)
        untitled.extend(collect_untitled(meta, services))
        for svc in services:
            if svc.get("leftovers"):
                leftovers.append(f"Year {meta['n']} {svc['title']}: {svc['leftovers']}")
            if not svc.get("slots") and not svc.get("vigil") and not svc.get("no_set"):
                leftovers.append(f"Year {meta['n']} {svc['title']}: no parsed readings")
        report.append(f"Year {meta['n']}: {len(services)} services")
        if unused:
            report.append("  unused: " + " | ".join(unused))
        if displaced:
            report.append(f"  displaced First Testament notes omitted from tables: {len(displaced)}")

    with open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(render_index(all_services))
    with open(os.path.join(OUT, "principal.css"), "w", encoding="utf-8") as fh:
        fh.write(CSS)

    # Stable link list for the report.
    links = ["principal/", "principal/index.html"]
    for meta in YEARS:
        links.append(f"principal/year-{meta['n']}.html")
        links.append(f"principal/year-{meta['n']}.html#year-{meta['n']}")
        for svc in all_services[meta["n"]]:
            links.append(f"principal/year-{meta['n']}.html#{svc['anchor']}")
    with open(os.path.join(ROOT, "reports", "principal-links.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(links) + "\n")
    with open(os.path.join(ROOT, "reports", "principal-untitled.txt"), "w", encoding="utf-8") as fh:
        fh.write("\n".join(untitled) + "\n")

    write_title_report()
    report.append(f"Untitled slots: {len(untitled)}")
    report.append(f"Parse leftovers: {len(leftovers)}")
    report.extend(leftovers)
    os.makedirs(os.path.dirname(REPORT), exist_ok=True)
    with open(REPORT, "w", encoding="utf-8") as fh:
        fh.write("\n".join(report) + "\n")
    # Machine-readable dump for verification.
    dump = {}
    for n, services in all_services.items():
        dump[str(n)] = [
            {
                "title": s["title"],
                "anchor": s.get("anchor"),
                "code": s["code"],
                "line": s["line"],
                "no_set": s["no_set"],
            }
            for s in services
        ]
    with open(os.path.join(ROOT, "reports", "principal-services.json"), "w", encoding="utf-8") as fh:
        json.dump(dump, fh, ensure_ascii=False, indent=2)
    print("\n".join(report))


if __name__ == "__main__":
    main()
