#!/usr/bin/env python3
"""Build the CCL v2 site at the site root (site/).

Inputs : data/lectionary-v2/*.csv, *_sets.json, feasts/*.md  (copied read-only from the v2 build)
         src/usfm/*.usfm  (World English Bible Updated, via build.py)
         data/psalter-companions.json  (collect and devotional thought for each Psalm and Psalm 119 stanza)
         data/ashrei_overrides.json  (ashrei verses: "Happy"/"happy" -> "Blessed"/"blessed")
Outputs: site/data/index.json, site/data/days/YYYY-MM-DD.json, site/data/psalter_companions.json, site/feasts/*.html
         reports/coverage-v2.txt
Called from scripts/build.py, or run directly.
"""
import csv, json, os, re, sys, html, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import glob
import build as B

ROOT = B.ROOT
V2 = os.path.join(ROOT, 'data', 'lectionary-v2')
OUT = os.path.join(ROOT, 'site')          # v2 is the site itself, at the root
YEARS = [(1, 'year1_dailies_2026-27.csv'), (2, 'year2_dailies_2027-28.csv'), (3, 'year3_dailies_2028-29.csv')]
WD = B.WD
BOOK_START = re.compile(r'^(?:' + B.BOOK_RE + r')\b')
CIT_FULL = re.compile(r'^(' + B.BOOK_RE + r')\s+(\d.*)$')

STATS = {'ok': 0, 'fail': 0, 'partial': 0, 'failures': [], 'books': {}, 'cites': set()}

# ---------------------------------------------------------------- ashrei overrides
OVR = os.path.join(ROOT, 'data', 'ashrei_overrides.json')
HAPPY = re.compile(r'\b(Happy|happy)\b')
SWAP = {'Happy': 'Blessed', 'happy': 'blessed'}

def apply_overrides(bible):
    """Apply data/ashrei_overrides.json to the loaded WEBU text.

    Match by (usfm_book, chapter, verse); in the cleaned fragments of that verse replace whole-word
    "Happy" -> "Blessed" and "happy" -> "blessed". Each verse must match its old_text before and its
    new_text after, and the number of changed tokens must equal happy_tokens_in_verse; otherwise the build stops.
    Returns a list of per-verse results.
    """
    spec = json.load(open(OVR, encoding='utf-8'))
    plain = lambda frags: re.sub(r'\s+', ' ', ' '.join(re.sub(r'<[^>]+>', '', f[3]).strip() for f in frags)).strip()
    log = []
    for o in spec['overrides']:
        frags = [f for f in bible[o['usfm_book']].get(o['chapter'], []) if f[0] == o['verse']]
        before = plain(frags)
        n = 0
        for f in frags:
            f[3], k = HAPPY.subn(lambda m: SWAP[m.group(1)], f[3]); n += k
        after = plain(frags)
        res = {'ref': o['ref'], 'expected': o['happy_tokens_in_verse'], 'changed': n,
               'old_ok': before == o['old_text'], 'new_ok': after == o['new_text']}
        if n != o['happy_tokens_in_verse'] or not res['old_ok'] or not res['new_ok']:
            raise SystemExit(f'ashrei override did not apply cleanly: {res}')
        log.append(res)
    if len(log) != spec['_meta']['total_overrides'] or sum(r['changed'] for r in log) != spec['_meta']['total_happy_tokens_changed']:
        raise SystemExit('ashrei override totals do not match the metadata')
    return log

# ---------------------------------------------------------------- Psalter companions (collects and devotional thoughts)
COMP = os.path.join(ROOT, 'data', 'psalter-companions.json')

def psalm_keys(cite):
    """'Psalm 88:8–18; 89:1–4' -> ['88','89'];  'Psalm 119:1–16' -> ['119.1','119.2'];  None if it is not a Psalm cite."""
    m = re.match(r'^Psalm\s+(.*)$', cite)
    if not m: return None
    keys = []
    for piece in [p.strip() for p in m.group(1).split(';') if p.strip()]:
        mm = re.match(r'^(\d+)(?::(.*))?$', piece)
        if not mm: raise ValueError(f'cannot read Psalm citation {cite!r}')
        n, rest = int(mm.group(1)), mm.group(2)
        if n != 119:
            keys.append(str(n)); continue
        stanzas = []
        for part in rest.split(','):
            a, _, b = part.strip().replace('-', '–').partition('–')
            a = int(re.sub(r'[a-z]$', '', a)); b = int(re.sub(r'[a-z]$', '', b)) if b else a
            stanzas += list(range((a - 1) // 8 + 1, (b - 1) // 8 + 1 + 1))
        keys += ['119.%d' % s for s in sorted(set(stanzas))]
    return keys


def add_companions():
    """Write site/data/psalter_companions.json and give every Psalm reading in the day files a 'ps' list of keys.

    Under each Psalm reading the page shows two collapsed toggles, "Collect upon this Psalm" and "Devotional thought".
    A reading that is part of a Psalm shows the whole Psalm's entry; a reading of several Psalms lists one key per Psalm;
    Psalm 119 readings map to the stanza(s) of 8 verses they cover. Canticles never get keys.
    """
    src = json.load(open(COMP, encoding='utf-8'))['entries']
    comp = {k: {'h': v['heading'], 'c': v['collect'], 't': v['thought']} for k, v in src.items()}
    assert len(comp) == 171 and all(v['c'].strip() and v['t'].strip() for v in comp.values()), 'psalter companions incomplete'
    json.dump(comp, open(os.path.join(OUT, 'data', 'psalter_companions.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    stats = {'psalm_readings': 0, 'matched': 0, 'unmatched': [], 'keys_used': set(), 'multi': {}, 's119': {}, 'partial': 0}
    def readings(day):
        for o in day['offices'].values():
            for p in o['parts']:
                for r in p.get('readings', []): yield p, r
        for p in (day.get('optional') or {}).get('parts', []):
            for r in p.get('readings', []): yield p, r
    for f in sorted(glob.glob(os.path.join(OUT, 'data', 'days', '*.json'))):
        day = json.load(open(f, encoding='utf-8')); changed = False
        for p, r in readings(day):
            keys = psalm_keys(r['cite'])
            if keys is None or p['heading'] == 'Canticle': continue
            stats['psalm_readings'] += 1
            if not keys or any(k not in comp for k in keys):
                stats['unmatched'].append((os.path.basename(f)[:-5], r['cite'], keys)); continue
            r['ps'] = keys; changed = True; stats['matched'] += 1; stats['keys_used'].update(keys)
            if len(keys) > 1 and not r['cite'].startswith('Psalm 119'): stats['multi'][r['cite']] = keys
            if r['cite'].startswith('Psalm 119'): stats['s119'][r['cite']] = keys
            if ':' in r['cite'] and not r['cite'].startswith('Psalm 119'): stats['partial'] += 1
        if changed:
            json.dump(day, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    rep = [f'Psalm readings in the 3-year cycle: {stats["psalm_readings"]}',
           f'matched to a collect and a devotional thought: {stats["matched"]} ({100*stats["matched"]/max(stats["psalm_readings"],1):.2f}%)',
           f'unmatched: {len(stats["unmatched"])}', f'companion entries used: {len(stats["keys_used"])} of {len(comp)}',
           f'multi-Psalm readings ({len(stats["multi"])} distinct):'] + [f'  {c} -> {k}' for c, k in sorted(stats['multi'].items())] + \
          [f'Psalm 119 readings ({len(stats["s119"])} distinct):'] + [f'  {c} -> {k}' for c, k in stats['s119'].items()] + \
          [f'readings that are part of a Psalm (shown with the collect for the whole Psalm): {stats["partial"]}'] + \
          [f'UNMATCHED {u}' for u in stats['unmatched']]
    open(os.path.join(ROOT, 'reports', 'psalter-companions.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep[:4]))
    return not stats['unmatched']

# ---------------------------------------------------------------- reference parsing (v2 rules)
def parse_refs_v2(bible, bid, refs):
    """'6; 7:1–5' / '1; 150' / '9:9–13; 9:35–10:8' / '45:3–8; 50:19–21' / '1:1–2:4' / '31b–35'
    -> [(c1, v1, c2, v2, partial)].  After ';' a bare number is a chapter when it can be."""
    single = bid in B.SINGLE_CHAPTER
    nchap = max(bible[bid]) if bible[bid] else 0
    out = []; chap = None
    for si, seg in enumerate([s.strip() for s in refs.split(';') if s.strip()]):
        for pi, part in enumerate([p.strip() for p in seg.split(',') if p.strip()]):
            a, _, b = part.replace('-', '–').partition('–')
            def pt(x):
                x = x.strip(); partial = bool(re.search(r'\d[abc]$', x)); x = re.sub(r'(?<=\d)[abc]$', '', x)
                if ':' in x:
                    c, v = x.split(':'); return int(c), int(v), partial, True
                return None, int(x), partial, False
            ca, va, pa, hca = pt(a)
            bare_chapter = (not hca and not single and (pi == 0 and (si == 0 or chap is None or va <= nchap)))
            if hca: chap = ca
            if b:
                cb, vb, pb, hcb = pt(b)
                if hca and hcb: out.append((ca, va, cb, vb, pa or pb))
                elif hca: out.append((ca, va, ca, vb, pa or pb))
                elif single: out.append((1, va, 1, vb, pa or pb))
                elif hcb and chap is not None: out.append((chap, va, cb, vb, pa or pb)); chap = cb
                elif bare_chapter: out.append((va, None, vb, None, False)); chap = vb
                elif chap is not None: out.append((chap, va, chap, vb, pa or pb))
                else: out.append((va, None, vb, None, False))
            else:
                if hca: out.append((ca, va, ca, va, pa))
                elif single: out.append((1, va, 1, va, pa))
                elif bare_chapter: out.append((va, None, va, None, False)); chap = va
                elif chap is not None: out.append((chap, va, chap, va, pa))
                else: out.append((va, None, va, None, False)); chap = va
    return out

def resolve(bible, book, refs, where):
    bid = B.NAME2ID[book]
    try:
        rngs = parse_refs_v2(bible, bid, refs); parts = []; partial = False
        for r in rngs:
            parts.append(B.render(B.select(bible, bid, r), bid, bid == 'PSA' and len(rngs) > 1)); partial |= r[4]
        STATS['ok'] += 1; STATS['books'][bid] = STATS['books'].get(bid, 0) + 1; STATS['cites'].add(f'{book} {refs}')
        if partial: STATS['partial'] += 1
        return {'html': '\n'.join(parts), 'partial': partial}
    except (B.CitError, ValueError, KeyError, IndexError) as e:
        STATS['fail'] += 1; STATS['failures'].append(f'{where}: {book} {refs} -> {e}')
        return {'html': '', 'partial': False, 'error': str(e)}

def reading(bible, text, where, **extra):
    """One citation string such as 'Psalm 6; 7:1–5' -> reading dict."""
    text = text.strip(); title = None
    m = re.match(r'^(.*?)\(((?:' + B.BOOK_RE + r')\s+\d[^)]*)\)\s*$', text)     # 'the Benedictus (Luke 1:68–79)'
    if m and m.group(1).strip(): title = m.group(1).strip(); text = m.group(2)
    m = CIT_FULL.match(text)
    if not m:
        STATS['fail'] += 1; STATS['failures'].append(f'{where}: unparsed "{text}"')
        return {'cite': text, 'html': '', 'error': 'unparsed', **extra}
    book, refs = m.group(1), m.group(2).strip()
    r = {'cite': f'{book} {refs}', **resolve(bible, book, refs, where), **extra}
    if title: r['title'] = title
    return r

def cell_readings(bible, cell, where, **extra):
    """CSV cell: 'Luke 2:1–20; John 1:1–14', 'Psalm 6; 7:1–5' -> list of readings.
    A ';'-piece that starts with a book name opens a new reading; any other piece continues the last one."""
    groups = []
    for piece in [p.strip() for p in (cell or '').split(';') if p.strip()]:
        if BOOK_START.match(piece) or not groups: groups.append(piece)
        else: groups[-1] += '; ' + piece
    return [reading(bible, g, where, **extra) for g in groups]

ALT_LABELS = [(r'festal alt', 'Alternative (festal)'), (r'keystone alt', 'Alternative (keystone)'),
              (r'canticle alt', 'Alternative (canticle)'), (r'alt\. epistle', 'Alternative epistle'),
              (r'cr[eè]che alternative', 'Alternative (crèche)'), (r'alt', 'Alternative'), (r'institution', 'Institution')]
def pretty_label(l):
    l = l.strip().rstrip(':')
    for pat, out in ALT_LABELS:
        if re.fullmatch(pat, l): return out
    return l[:1].upper() + l[1:]

def slot_readings(bible, text, where):
    """A slot of a Sunday/feast set ('Isaiah 27:12–13 *(gloss)* — *alt:* Joel 2:1, 12–17', 'A *(palms)* / B *(passion)*')."""
    s = re.sub(r'`[^`]*`', '', text or '').strip()
    glosses = []
    def hold(m): glosses.append(m.group(1)); return f'\x00{len(glosses)-1}\x00'
    s = re.sub(r'\*\((.*?)\)\*', hold, s)                              # glosses can contain dashes and slashes
    s = re.split(r'(?<=[\d\x00a-c]) \*(?!\()', s)[0].strip()                # trailing editorial italics ('*Keynote:* ...')
    out = []
    options = re.split(r'\s+/\s+', s)
    for opt in options:
        for piece in re.split(r'\s+—\s+', opt):
            piece = piece.strip(); label = None; gloss = None
            m = re.match(r'^\*([^*()]+?):\*\s*', piece)
            if m: label = pretty_label(m.group(1)); piece = piece[m.end():]
            g = re.search(r'\x00(\d+)\x00', piece)
            if g: gloss = glosses[int(g.group(1))]; piece = piece.replace(g.group(0), ' ').strip()
            piece = re.sub(r'\s+', ' ', piece).strip()
            if not piece: continue
            if len(options) > 1 and gloss and not label: label = gloss[:1].upper() + gloss[1:]; gloss = None
            extra = {}
            if label: extra['label'] = label
            if gloss: extra['gloss'] = gloss
            out.append(reading(bible, piece, where, **extra))
    return out

# ---------------------------------------------------------------- titles / feasts
def short(title):
    return (title or '').replace('☩ ', '').split(' — ')[0].strip()
def clean(title):
    return (title or '').replace('☩ ', '').strip()
def christmas_heading(date, weekday, title):
    """Christmas Day is Christmas Day. After it, until the Epiphany, Advent IV yields to Christmas."""
    d = dt.date.fromisoformat(date)
    if d.month == 12 and d.day == 25 and 'Advent IV' in title:
        return 'Christmas Day'
    if 'in the week of Advent IV' not in title:
        return title
    christmas = dt.date(d.year if d.month == 12 else d.year - 1, 12, 25)
    epiphany = dt.date(christmas.year + 1, 1, 6)
    if christmas < d < epiphany:
        return f'{weekday} after Christmas'
    return title

FEAST_PAGES = [  # (substring in the CSV 'optional' text, page slug)
    ('eve of dedication', 'dedication'), ('dedication', 'dedication'), ('thanksgiving', 'thanksgiving'),
    ('purim', 'purim'), ('passover', 'passover-unleavened-bread'), ('weeks', 'weeks-pentecost'),
    ('shavuot', 'weeks-pentecost'), ('booths', 'booths'), ('trumpets', 'trumpets'), ('atonement', 'atonement')]

def scrub(text):
    """Feast pages are for public reading: drop attributions to a person, keep the dates."""
    text = re.sub(r'\(Nate (\d{4}-\d{2}-\d{2})\)', r'(\1)', text)
    text = re.sub(r'\s*\(Nate\)', '', text)
    text = re.sub(r'\(\s*decided by Nate\s*\)', '', text)
    text = text.replace("Einstein's December pages", 'the v1 feast pages')
    text = re.sub(r'; see `DECISIONS_FOR_NATE\.md` for the open items', '; open items are still pending', text)
    return text

PAGE_TMPL = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} — Covenant Coherence Lectionary</title>
<link rel="stylesheet" href="../style.css">
</head>
<body>
<header class="masthead">
  <p class="series"><a href="../">Covenant Coherence Lectionary</a></p>
  <p class="sub">Feast pages</p>
</header>
<main class="feast">
<p class="back"><a href="../">← Daily readings</a> · <a href="./">All feast pages</a></p>
{body}
</main>
<footer>
  <p>Scripture: adapted from the World English Bible (Updated), public domain, from <a href="https://ebible.org/find/details.php?id=engwebu">eBible.org</a>.</p>
  <p>Collects: contemporary renderings of the collects in <i>The Psalter of David</i> (Hatton–Taylor, 1644; attributed to Jeremy Taylor), public domain.</p>
</footer>
</body>
</html>
"""

def drop_duplicate_feast_column(body):
    """The feast index table lists the feast name twice (the 'Page' link text and the 'Feast' column).
    Drop the 'Feast' column when every row repeats the link text."""
    def fix(m):
        t = m.group(0)
        rows = re.findall(r'<tr>(.*?)</tr>', t, re.S)
        cells = [re.findall(r'<t[dh][^>]*>(.*?)</t[dh]>', r, re.S) for r in rows]
        if not cells or len(cells[0]) < 2: return t
        heads = [re.sub(r'<[^>]+>', '', c).strip() for c in cells[0]]
        if heads[:2] != ['Page', 'Feast']: return t
        plain = lambda c: re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', '', c)).strip()
        if not all(len(c) >= 2 and plain(c[0]) == plain(c[1]) for c in cells[1:]): return t
        def drop(rm):
            cs = re.findall(r'<t[dh][^>]*>.*?</t[dh]>', rm.group(1), re.S)
            del cs[1]
            return '<tr>\n' + '\n'.join(cs) + '\n</tr>'
        return re.sub(r'<tr>(.*?)</tr>', drop, t, flags=re.S)
    return re.sub(r'<table>.*?</table>', fix, body, flags=re.S)

def build_feasts():
    try:
        import markdown
    except ImportError:
        markdown = None
        print('NOTE: python "markdown" package not installed; feast pages (site/feasts/) left as committed. pip install markdown to rebuild them.')
    src = os.path.join(V2, 'feasts'); out = os.path.join(OUT, 'feasts'); os.makedirs(out, exist_ok=True)
    titles = {}
    for fn in sorted(os.listdir(src)):
        if not fn.endswith('.md'): continue
        slug = fn[:-3]; text = scrub(open(os.path.join(src, fn), encoding='utf-8').read())
        titles[slug] = re.match(r'#\s*(.+)', text).group(1).strip()
        if slug == 'index': titles[slug] = 'Feast pages'
        if markdown is None: continue
        body = markdown.markdown(text, extensions=['tables'])
        body = re.sub(r'href="([a-z0-9\-]+)\.md(#[^"]*)?"', lambda m: f'href="{"./" if m.group(1)=="index" else m.group(1)+".html"}{m.group(2) or ""}"', body)
        body = body.replace('<table>', '<div class="tablewrap"><table>').replace('</table>', '</table></div>')
        if slug == 'index': body = drop_duplicate_feast_column(body)
        name = 'index.html' if slug == 'index' else slug + '.html'
        page = PAGE_TMPL.format(title=html.escape(titles[slug]), body=body)
        assert not re.search(r'\bNate\b|Panama|Inhabit\b|Einstein|DECISIONS_FOR', page), fn
        open(os.path.join(out, name), 'w', encoding='utf-8').write(page)
    return titles

# ---------------------------------------------------------------- build
def main():
    bible = B.load_bible()
    ovr_log = apply_overrides(bible)
    feast_titles = build_feasts()
    sets = {y: json.load(open(os.path.join(V2, f'year{y}_sets.json'), encoding='utf-8')) for y, _ in YEARS}
    rows = []
    for y, fn in YEARS:
        for r in csv.DictReader(open(os.path.join(V2, fn), encoding='utf-8')):
            r['_year'] = y; rows.append(r)
    ORDER = {'MP': 0, 'DAY': 0, 'EP': 1, 'COMPLINE': 2}
    unknown = sorted({r['office'] for r in rows} - set(ORDER))
    assert not unknown, ('unknown office values in the v2 CSV', unknown)
    rows.sort(key=lambda r: (r['date'], ORDER[r['office']]))
    dates = sorted({r['date'] for r in rows})
    d0 = dt.date.fromisoformat(dates[0])
    for i, d in enumerate(dates): assert d == (d0 + dt.timedelta(days=i)).isoformat(), ('gap', d)
    by = {}
    for r in rows: by.setdefault(r['date'], {})[r['office']] = r
    year_first = {y: min(r['date'] for r in rows if r['_year'] == y) for y, _ in YEARS}

    def set_of(year, code):
        if code.startswith('NEXT:'):
            # the v2 dailies name the next year's set; after Year 3 the source markdown (year3_dailies.md) uses Year 1's set
            return sets[year + 1 if year < 3 else 1].get(code[5:])
        return sets[year].get(code)
    def title_of(year, code, plain=False):
        s = set_of(year, code)
        if s: return clean(s['title'])
        return code

    os.makedirs(os.path.join(OUT, 'data', 'days'), exist_ok=True)
    for date in dates:
        offs = by[date]; any_row = next(iter(offs.values())); y = any_row['_year']
        wd = any_row['weekday']; W = f'{date} {wd}'
        wk = 1 + (dt.date.fromisoformat(date) - dt.date.fromisoformat(year_first[y])).days // 7
        week_code = any_row['week']; target = any_row['target']
        day = {'date': date, 'weekday': WD[wd], 'year': y, 'week': wk, 'week_code': week_code}
        feast_row = any(r['kind'].startswith('feast') for r in offs.values())

        def psalm_parts(r):
            parts = []
            if r['psalm1']: parts.append({'heading': 'Psalm', 'readings': cell_readings(bible, r['psalm1'], W + ' psalm1')})
            if r['psalm2']:
                why = r['psalm2_why']
                canticle = why.startswith('canticle')
                rd = cell_readings(bible, r['psalm2'], W + ' psalm2')
                if canticle:
                    name = why.split(':', 1)[1].strip()
                    heading = 'Canticle'; note = name
                    for x in rd: x['label'] = name
                else:
                    heading = 'Psalm'; note = why
                    for x in rd: x['label'] = why[:1].upper() + why[1:]
                parts.append({'heading': heading, 'readings': rd})
            if r['proverb']: parts.append({'heading': 'Proverbs', 'readings': cell_readings(bible, r['proverb'], W + ' proverb')})
            return parts

        def ordered(first, second, r, echo=None):
            """Nate 2026-12-10: First Testament, first psalm, New Testament (Epistle/Gospel), second psalm or canticle, Proverbs.
            The echo stays right after the New Testament reading, where it was."""
            pp = psalm_parts(r)                      # [psalm1?, psalm2?, proverb?] in that order
            i = 0
            p1 = []
            if r['psalm1']: p1 = [pp[0]]; i = 1
            p2 = [pp[i]] if r['psalm2'] else []
            prov = [x for x in pp if x['heading'] == 'Proverbs']
            return [x for x in (first, *p1, second, echo, *p2, *prov) if x]

        def principal_parts(st, where):
            """Principal Service set in the order First Testament · Proper Psalm · Epistle · Canticle · Gospel (Nate, 12/10)."""
            ps = []
            for key, head in (('OT', 'First Testament'), ('PS', 'Proper Psalm'), ('EP', 'Epistle')):
                if st['slots'].get(key): ps.append({'heading': head, 'readings': slot_readings(bible, st['slots'][key], f'{where} {key}')})
                if key == 'PS' and st.get('psalm_alt'):
                    # the Proper Psalm of the Sundays that close Psalm 119 weeks: the former proper psalm is kept as an alternative
                    alt = slot_readings(bible, st['psalm_alt'], where + ' psalm_alt')
                    for x in alt:
                        if not x.get('label'): x['label'] = 'Alternative'
                    part = next((q for q in ps if q['heading'] == 'Proper Psalm'), None)
                    if part: part['readings'] += alt
                    else: ps.append({'heading': 'Proper Psalm', 'readings': alt})
            ca = st.get('canticle')
            if ca and ca.get('ref'):
                rd = cell_readings(bible, ca['ref'], where + ' canticle')
                for x in rd: x['label'] = ca['name']
                ps.append({'heading': 'Canticle', 'readings': rd})
            if st['slots'].get('GOS'): ps.append({'heading': 'Gospel', 'readings': slot_readings(bible, st['slots']['GOS'], f'{where} GOS')})
            return ps

        if wd in ('Sat', 'Sun'):
            r = offs['DAY']
            if wd == 'Sun':
                s = set_of(y, week_code); assert s, (date, week_code)
                day['title'] = clean(s['title'])
                ps = principal_parts(s, f'{W} set {week_code}')
                # Sunday DAY rows: ot = Proper Psalm, nt = Gospel (shown from the set); psalm1 and proverb are empty (old Sunday psalms and Proverbs dropped)
                day['offices'] = {'morning': {'title': 'The Principal Service', 'parts': ps}}
                c = offs.get('COMPLINE')
                assert c, ('Sunday without a Compline row', date)
                cp = []
                if c['ot']: cp.append({'heading': 'First Testament', 'readings': cell_readings(bible, c['ot'], W + ' compline ot')})
                if c['nt']: cp.append({'heading': 'New Testament', 'readings': cell_readings(bible, c['nt'], W + ' compline nt')})
                cp += psalm_parts(c)
                # the 'tied to the Principal Service (n cross-reference links)' / 'rotation' kind is editorial and is not shown
                day['offices']['evening'] = {'title': 'Compline (Sunday evening)', 'parts': cp, 'tab': 'Compline'}
            else:
                day['title'] = f'{WD[wd]} in the week of {short(title_of(y, week_code))}'
                nxt = by.get((dt.date.fromisoformat(date) + dt.timedelta(days=1)).isoformat())
                if nxt: nset = set_of(nxt['DAY']['_year'], nxt['DAY']['week']); ncode = nxt['DAY']['week']   # Sunday may fall in the next year
                else: ncode = target; nset = set_of(y, target)     # last Saturday of the year: 'NEXT:TRU'
                day['orientation'] = 'Preparing for ' + (clean(nset['title']) if nset else title_of(y, target))
                ep = ordered({'heading': 'First Testament', 'readings': cell_readings(bible, r['ot'], W + ' ot')},
                             {'heading': 'Epistle', 'readings': cell_readings(bible, r['nt'], W + ' nt')}, r)
                day['offices'] = {'morning': {'title': 'Readings for the Day',
                                  'note': 'Saturday carries the First Testament and Epistle of the coming Principal Service. The whole set is read together at Vespers on Saturday evening or on Sunday morning.',
                                  'parts': ep}}
                if nset:
                    ps = principal_parts(nset, f'{W} vespers {ncode}')
                    day['offices']['evening'] = {'title': 'Principal Service (Vespers)',
                        'note': f'The Principal Service of {clean(nset["title"])}, begun on Saturday evening. No separate Saturday Evening Prayer is appointed.',
                        'parts': ps, 'vespers': True}
                else:
                    raise AssertionError(('no vespers set', date, target))
        else:
            day['title'] = f'{WD[wd]} in the week of {short(title_of(y, week_code))}'
            if feast_row:
                day['feast'] = title_of(y, target)
                # Weekday Christmas Day is the feast itself; the heading is the feast name, not the Advent weekday.
                if target == 'NATDAY':
                    day['title'] = 'Christmas Day'
            else:
                day['orientation'] = ('Reflecting on ' if wd in ('Mon', 'Tue') else 'Preparing for ') + title_of(y, target)
            day['offices'] = {}
            for o, name in (('MP', 'morning'), ('EP', 'evening')):
                r = offs[o]; parts = []
                kind = r['kind']
                oth = 'First Testament'; nth = 'New Testament'
                if kind.startswith('feast proper'): nth = 'Epistle'
                if kind.startswith('feast Gospel'): nth = 'Gospel'
                e = None
                if r['echo_verse']:
                    e = {'heading': 'Echo', 'readings': cell_readings(bible, r['echo_verse'], W + f' {o} echo')}
                    e['link'] = 'echoing ' + short(title_of(y, target))
                parts = ordered({'heading': oth, 'readings': cell_readings(bible, r['ot'], W + f' {o} ot')},
                                {'heading': nth, 'readings': cell_readings(bible, r['nt'], W + f' {o} nt')}, r, e)
                note = None
                if r['note']:
                    m = re.match(r'displaced First Testament of (\w+) \(ledger\): (.*)', r['note'])
                    note = f'The First Testament reading displaced from {short(title_of(y, m.group(1)))}: {m.group(2)}.' if m else r['note']
                day['offices'][name] = {'title': 'Morning Prayer' if o == 'MP' else 'Evening Prayer', 'parts': parts}
                if note: day['offices'][name]['note'] = note
        # optional observance
        opt = next((r['optional'] for r in offs.values() if r['optional']), '')
        if opt:
            low = opt.lower(); slug = next((s for k, s in FEAST_PAGES if k in low), None)
            note = re.sub(r'\s*\(see feasts?/[^)]*\)', '', opt).strip()
            note = note[:1].upper() + note[1:]
            o = {'note': note}
            if slug: o['page'] = slug; o['page_title'] = feast_titles.get(slug, slug)
            if slug in ('dedication', 'purim') and 'eve' not in low:
                s = sets[y].get('DED' if slug == 'dedication' else 'PUR')
                if s:
                    ps = principal_parts(s, f'{W} optional')
                    o['title'] = clean(s['title']); o['parts'] = ps
            day['optional'] = o
        day['title'] = christmas_heading(date, day['weekday'], day['title'])
        json.dump(day, open(os.path.join(OUT, 'data', 'days', date + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))

    idx = {'first': dates[0], 'last': dates[-1], 'translation': 'World English Bible (Updated)',            'years': [{'year': y, 'first': year_first[y], 'last': max(r['date'] for r in rows if r['_year'] == y)} for y, _ in YEARS]}
    json.dump(idx, open(os.path.join(OUT, 'data', 'index.json'), 'w'), indent=1)
    total = STATS['ok'] + STATS['fail']
    rep = [f'CCL v2 — citations resolved: {STATS["ok"]}/{total} ({100*STATS["ok"]/max(total,1):.2f}%)',
           f'Distinct citations: {len(STATS["cites"])}',
           f'Citations with part-verses (a/b/c, shown as whole verses): {STATS["partial"]}',
           f'Days built: {len(dates)} ({dates[0]} to {dates[-1]})',
           'Books used: ' + ', '.join(B.BOOKS[b] for b in B.BOOKS if b in STATS['books']),
           'Failures:'] + STATS['failures']
    open(os.path.join(ROOT, 'reports', 'coverage-v2.txt'), 'w').write('\n'.join(rep) + '\n')
    orep = [f'ashrei overrides applied: {len(ovr_log)} verses, {sum(r["changed"] for r in ovr_log)} tokens']
    orep += [f'  {r["ref"]}: {r["changed"]}/{r["expected"]} tokens' for r in ovr_log]
    open(os.path.join(ROOT, 'reports', 'ashrei.txt'), 'w', encoding='utf-8').write('\n'.join(orep) + '\n')
    print('\n'.join(orep))
    print('\n'.join(rep[:6])); print('\n'.join(STATS['failures'][:60]))
    comp_ok = add_companions()
    return 0 if STATS['fail'] == 0 and comp_ok else 1

if __name__ == '__main__':
    sys.exit(main())
