#!/usr/bin/env python3
"""Build the static CCL daily-readings site (CCL v2, served at the site root).

Inputs : data/lectionary-v2/ (copied from the CCL v2 build)
         src/usfm/*.usfm       (World English Bible Updated, eBible.org, public domain)
Outputs: site/data/index.json, site/data/days/YYYY-MM-DD.json, site/feasts/*.html
         reports/coverage-v2.txt
"""
import csv, json, re, os, sys, html, zipfile, urllib.request, datetime as dt
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LECT = os.path.join(ROOT, 'data', 'lectionary')
SRC = os.path.join(ROOT, 'src')
USFM = os.path.join(SRC, 'usfm')
OUT = os.path.join(ROOT, 'site', 'data')
WEBU_ZIP_URL = 'https://ebible.org/Scriptures/engwebu_usfm.zip'
YEARS = [(1, 'year1_dailies_2026-27.csv'), (2, 'year2_dailies_2027-28.csv'), (3, 'year3_dailies_2028-29.csv')]

BOOKS = OrderedDict([
 ('GEN','Genesis'),('EXO','Exodus'),('LEV','Leviticus'),('NUM','Numbers'),('DEU','Deuteronomy'),('JOS','Joshua'),
 ('JDG','Judges'),('RUT','Ruth'),('1SA','1 Samuel'),('2SA','2 Samuel'),('1KI','1 Kings'),('2KI','2 Kings'),
 ('1CH','1 Chronicles'),('2CH','2 Chronicles'),('EZR','Ezra'),('NEH','Nehemiah'),('EST','Esther'),('JOB','Job'),
 ('PSA','Psalms'),('PRO','Proverbs'),('ECC','Ecclesiastes'),('SNG','Song of Songs'),('ISA','Isaiah'),('JER','Jeremiah'),
 ('LAM','Lamentations'),('EZK','Ezekiel'),('DAN','Daniel'),('HOS','Hosea'),('JOL','Joel'),('AMO','Amos'),('OBA','Obadiah'),
 ('JON','Jonah'),('MIC','Micah'),('NAM','Nahum'),('HAB','Habakkuk'),('ZEP','Zephaniah'),('HAG','Haggai'),('ZEC','Zechariah'),
 ('MAL','Malachi'),('MAT','Matthew'),('MRK','Mark'),('LUK','Luke'),('JHN','John'),('ACT','Acts'),('ROM','Romans'),
 ('1CO','1 Corinthians'),('2CO','2 Corinthians'),('GAL','Galatians'),('EPH','Ephesians'),('PHP','Philippians'),
 ('COL','Colossians'),('1TH','1 Thessalonians'),('2TH','2 Thessalonians'),('1TI','1 Timothy'),('2TI','2 Timothy'),
 ('TIT','Titus'),('PHM','Philemon'),('HEB','Hebrews'),('JAS','James'),('1PE','1 Peter'),('2PE','2 Peter'),('1JN','1 John'),
 ('2JN','2 John'),('3JN','3 John'),('JUD','Jude'),('REV','Revelation'),
 # deuterocanon: only the books the lectionary data actually cites
 ('1MA','1 Maccabees'),('2MA','2 Maccabees'),
])
ALIASES = {'Ps': 'Psalms', 'Psalm': 'Psalms', 'Pss': 'Psalms', 'Song of Solomon': 'Song of Songs'}
NAME2ID = {v: k for k, v in BOOKS.items()}
for a, n in ALIASES.items(): NAME2ID[a] = NAME2ID[n]
SINGLE_CHAPTER = {'OBA', 'PHM', '2JN', '3JN', 'JUD'}
BOOK_RE = '|'.join(sorted((re.escape(n) for n in NAME2ID), key=len, reverse=True))
CIT_RE = re.compile(r'(?<![A-Za-z])(' + BOOK_RE + r')\s+(\d[\dabc:–\-,; ]*\d[abc]?|\d[abc]?)(?![\d:])')

# ---------------------------------------------------------------- USFM
def fetch_webu():
    if os.path.isdir(USFM) and any(f.endswith('.usfm') for f in os.listdir(USFM)): return
    os.makedirs(SRC, exist_ok=True)
    z = os.path.join(SRC, 'engwebu_usfm.zip')
    if not os.path.exists(z):
        print('downloading', WEBU_ZIP_URL); urllib.request.urlretrieve(WEBU_ZIP_URL, z)
    zipfile.ZipFile(z).extractall(USFM)

def clean_inline(s):
    s = re.sub(r'\\f\s.*?\\f\*', '', s)
    s = re.sub(r'\\x\s.*?\\x\*', '', s)
    s = re.sub(r'\\\+?w\s+([^|\\]*?)(\|[^\\]*?)?\\\+?w\*', r'\1', s)
    s = html.escape(s, quote=False)
    s = re.sub(r'\\qs\s*(.*?)\\qs\*', r'<i class="selah">\1</i>', s)
    s = re.sub(r'\\(bk|add|it)\s*(.*?)\\\1\*', r'<i>\2</i>', s)
    s = re.sub(r'\\nd\s*(.*?)\\nd\*', r'<span class="sc">\1</span>', s)
    s = re.sub(r'\\\+?[a-z]+\d?\*?', '', s)  # any other marker (wj, k, ...) -> plain
    return re.sub(r'\s+', ' ', s)

BLOCK = {'p':'p','m':'p','nb':None,'pi1':'p','pc':'p','mi':'p','li1':'q1','q1':'q1','q2':'q2','q3':'q2','d':'d','sp':'sp','b':'b','qs':None}
def parse_usfm(path):
    """Return {chapter: [(verse, style, newblock, html), ...]} -- verse 0 = psalm title."""
    text = open(path, encoding='utf-8').read()
    chapters = {}; chap = None; verse = 0; style = 'p'; newblock = True
    toks = re.split(r'(?m)(\\(?:c|v|p|m|nb|pi1|pc|mi|li1|q1|q2|q3|d|sp|b|s1|ms1|cl|cp|mt\d|h|toc\d|id|ide|ip|is1|ili|imt\d?|ie)\b)', text)
    i = 1; cur = None
    def emit(t):
        nonlocal newblock
        t = clean_inline(t)
        if chap is None or not t.strip(): return
        chapters[chap].append([verse, style, 1 if newblock else 0, t])
        newblock = False
    pre = toks[0]
    while i < len(toks):
        m, body = toks[i], toks[i+1] if i+1 < len(toks) else ''
        i += 2; tag = m[1:]
        if tag == 'c':
            mm = re.match(r'\s*(\d+)', body); chap = int(mm.group(1)); chapters[chap] = []; verse = 0; style = 'p'; newblock = True
            continue
        if tag == 'v':
            mm = re.match(r'\s*(\d+)\S*\s?(.*)', body, re.S); verse = int(mm.group(1))
            if not clean_inline(mm.group(2)).strip() and '\\f' in mm.group(2):
                # verse number kept in WEBU but text only in a footnote (e.g. Acts 15:34)
                fn = re.sub(r'\\f\s*\+?\s*\\fr\s*[\d:.]+\s*', '', mm.group(2)); fn = re.sub(r'\\f\*.*', '', fn, flags=re.S)
                chapters[chap].append([verse, style, 1 if newblock else 0, '<span class="omit">[WEB note: ' + clean_inline(fn).strip() + ']</span>']); newblock = False
                continue
            emit(mm.group(2)); continue
        if tag in ('s1','ms1','cl','cp','h','id','ide','ip','is1','ili','ie') or tag.startswith(('mt','toc','imt')):
            continue
        if tag == 'd':
            style = 'd'; newblock = True; verse = 0; emit(body); style = 'p'; newblock = True; continue
        if tag == 'sp':
            style = 'sp'; newblock = True; emit(body); style = 'p'; newblock = True; continue
        if tag == 'b':
            newblock = True; emit(body); continue
        if tag == 'nb':
            emit(body); continue
        style = BLOCK.get(tag) or 'p'; newblock = True; emit(body)
    return chapters

def load_bible():
    fetch_webu()
    files = {f.split('-')[1][:3]: f for f in os.listdir(USFM) if f.endswith('.usfm')}
    bible = {}
    for bid in BOOKS:
        bible[bid] = parse_usfm(os.path.join(USFM, files[bid]))
    rom = bible['ROM']
    rom[16] = [f for f in rom[16] if f[0] < 25]
    dox = [f for f in rom[14] if 24 <= f[0] <= 26]
    for k, f in enumerate(dox):
        t = f[3]
        if k == 0: t = '<span class="omit">[In the WEB these verses stand at Romans 14:24–26.]</span> ' + t
        rom[16].append([f[0] + 1, 'p', 1 if k == 0 else 0, t])
    rom[14] = [f for f in rom[14] if f[0] < 24]  # KJV versification: 14 ends at v23
    return bible

# ---------------------------------------------------------------- citations
class CitError(Exception): pass

def parse_refs(bid, refs):
    """'1:1–2:4', '53, 54', '116:1–2, 12–19', '5:20b–6:10', '1–9' -> list of (c1,v1,c2,v2,partial)"""
    out = []; chap = None; single = bid in SINGLE_CHAPTER
    for part in [p.strip() for p in refs.replace(';', ',').split(',') if p.strip()]:
        a, _, b = part.replace('-', '–').partition('–')
        def pt(x, side):
            x = x.strip(); partial = bool(re.search(r'\d[abc]$', x)); x = re.sub(r'(?<=\d)[abc]$', '', x)
            if ':' in x:
                c, v = x.split(':'); return int(c), int(v), partial, True
            n = int(x)
            return None, n, partial, False
        ca, va, pa, hasc_a = pt(a, 0)
        if hasc_a: chap = ca
        if b:
            cb, vb, pb, hasc_b = pt(b, 1)
            if hasc_a:
                if hasc_b: out.append((ca, va, cb, vb, pa or pb))
                else: out.append((ca, va, ca, vb, pa or pb))
            elif single: out.append((1, va, 1, vb, pa or pb))
            elif chap is not None and not hasc_b: out.append((chap, va, chap, vb, pa or pb))
            elif hasc_b and chap is not None: out.append((chap, va, cb, vb, pa or pb)); chap = cb
            elif hasc_b: raise CitError('mixed range ' + part)
            else: out.append((va, None, vb, None, False))  # chapter range
        else:
            if hasc_a: out.append((ca, va, ca, va, pa))
            elif single: out.append((1, va, 1, va, pa))
            elif chap is not None: out.append((chap, va, chap, va, pa))
            else: out.append((va, None, va, None, False))  # whole chapter
    return out

def select(bible, bid, rng):
    c1, v1, c2, v2, _ = rng
    book = bible[bid]; frags = []
    if c1 not in book or c2 not in book: raise CitError(f'{bid} chapter {c1}/{c2} not in WEBU')
    for c in range(c1, c2 + 1):
        verses = sorted({f[0] for f in book[c] if f[0] > 0})
        lo = v1 if (c == c1 and v1 is not None) else 1
        hi = v2 if (c == c2 and v2 is not None) else verses[-1]
        if lo not in verses or hi not in verses: raise CitError(f'{bid} {c}:{lo}-{hi} outside WEBU ({verses[-1]} vv)')
        incl_title = (lo == 1)
        sel = [f for f in book[c] if lo <= f[0] <= hi or (incl_title and f[0] == 0)]
        frags.append((c, sel, c1 != c2 or (v1 is None)))
    return frags

def render(frags, bid, force=False):
    out = []
    multi = len(frags) > 1 or force
    for c, sel, _ in frags:
        if multi and bid != 'PSA': out.append(f'<p class="chap">Chapter {c}</p>')
        elif multi: out.append(f'<p class="chap">Psalm {c}</p>')
        blocks = []; lastv = None
        for i, (v, style, nb, t) in enumerate(sel):
            if i == 0 or nb or not blocks: blocks.append([style, []])
            num = ''
            if v != lastv and v > 0: num = f'<sup class="v">{v}</sup>\u00a0'
            lastv = v
            blocks[-1][1].append(num + t.strip())
        for style, parts in blocks:
            out.append(f'<p class="{style}">' + ' '.join(parts) + '</p>')
    return '\n'.join(out)

STATS = {'ok': 0, 'fail': 0, 'partial': 0, 'failures': [], 'books': set()}
def resolve(bible, book_name, refs, where):
    bid = NAME2ID[book_name]
    try:
        rngs = parse_refs(bid, refs); parts = []; partial = False
        for r in rngs:
            parts.append(render(select(bible, bid, r), bid, bid == 'PSA' and len(rngs) > 1)); partial |= r[4]
        STATS['ok'] += 1; STATS['books'].add(bid)
        if partial: STATS['partial'] += 1
        return {'html': '\n'.join(parts), 'partial': partial}
    except (CitError, ValueError, KeyError) as e:
        STATS['fail'] += 1; STATS['failures'].append(f'{where}: {book_name} {refs} -> {e}')
        return {'html': '', 'partial': False, 'error': str(e)}

# ---------------------------------------------------------------- field parsing
LABEL_RE = re.compile(r'^([^:·*]*?[A-Za-z)]):\s+')
def parse_field(bible, s, where):
    """A CSV cell -> {'label':..., 'readings':[...], 'notes':[...]}"""
    s = (s or '').strip(); notes = []; labels = []
    if not s: return None
    # trailing parenthetical note(s), e.g. "(the course portion ... is spread over ...)"
    while True:
        m = re.search(r'\s*\(([^()]*)\)\s*$', s)
        if m and (not CIT_RE.fullmatch(m.group(1).strip())) and ('course portion' in m.group(1) or ' ' in m.group(1)):
            notes.insert(0, m.group(1)); s = s[:m.start()].rstrip()
        else: break
    while True:
        m = LABEL_RE.match(s)
        if m and not CIT_RE.match(s): labels.append(m.group(1)); s = s[m.end():]
        else: break
    readings = []
    for seg in [x.strip() for x in re.split(r' · | / ', s) if x.strip()]:
        alts = re.split(r'\s+—\s+', seg)
        for k, a in enumerate(alts):
            lab = None
            m = re.match(r'^\*([^*]+?):?\*:?\s*', a)
            if m: lab = m.group(1).rstrip(':'); a = a[m.end():]
            ell = a.endswith('…'); a = a.rstrip('… ').strip()
            m = CIT_RE.search(a)
            if not m or a[m.end():].strip():
                STATS['fail'] += 1; STATS['failures'].append(f'{where}: unparsed segment "{a}"'); 
                readings.append({'cite': a, 'html': '', 'error': 'unparsed'}); continue
            title = a[:m.start()].strip().rstrip(',').strip() or None
            book = m.group(1); refs = m.group(2).strip()
            disp_book = book
            cite = f'{disp_book} {refs}'
            r = resolve(bible, book, refs, where)
            item = {'cite': cite, **r}
            if lab or k > 0: item['label'] = lab or 'or'
            if title: item['title'] = title
            if ell: item['more'] = True
            readings.append(item)
    return {'label': ': '.join(labels) or None, 'readings': readings, 'notes': notes}

def optional_readings(bible, note, where):
    """Citations listed inside parentheses in an optional_notes cell (e.g. Dedication)."""
    out = []
    for m in re.finditer(r'\(([^()]*)\)', note):
        inner = m.group(1)
        inner = inner.split(';')[0]
        segs = [x.strip().rstrip('… ').strip() for x in inner.split(' · ')]
        if segs and all(CIT_RE.fullmatch(x) for x in segs if x):
            out.append(parse_field(bible, ' · '.join(x for x in segs if x), where + ' (optional)'))
    return out

# ---------------------------------------------------------------- build
WD = {'Mon':'Monday','Tue':'Tuesday','Wed':'Wednesday','Thu':'Thursday','Fri':'Friday','Sat':'Saturday','Sun':'Sunday'}
def main():
    """Build the site: CCL v2 at the root of site/ (site/index.html, app.js, style.css, data/, feasts/).

    v1 (the former root edition) is kept in git history and under the tag v1-final; it is no longer built.
    The v1 helper functions above (USFM loading, citation parsing, rendering) are still used by build_v2.
    """
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import build_v2
    return build_v2.main()

if __name__ == '__main__':
    sys.exit(main())
