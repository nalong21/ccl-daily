#!/usr/bin/env python3
"""Build a DRAFT preview of CCL v2 with the ashrei ("Happy" -> "Blessed") overrides into site/v2/.

The live primary site at the root of site/ (index.html, app.js, style.css, data/, feasts/) is only read,
never written. Only site/v2/ is produced (and recreated from scratch on each run).

Inputs : data/lectionary-v2/ (same data as the root site)
         data/ashrei_overrides.json (8 verses, 9 tokens)
         src/usfm/*.usfm (World English Bible Updated)
         site/index.html, site/app.js, site/style.css (copied from the root site, then the preview
         pages get a draft banner, a link back to the live site, and an "adapted" Scripture credit)
Outputs: site/v2/{index.html, app.js, style.css, data/, feasts/}
         reports/coverage-v2-preview.txt, reports/ashrei-preview.txt

Usage  : python3 scripts/build_preview.py
"""
import copy, json, os, re, shutil, sys, html

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as B
import build_v2 as V

ROOT = B.ROOT
SITE = os.path.join(ROOT, 'site')
OUT = os.path.join(SITE, 'v2')
OVR = os.path.join(ROOT, 'data', 'ashrei_overrides.json')
HAPPY = re.compile(r'\b(Happy|happy)\b')
SWAP = {'Happy': 'Blessed', 'happy': 'blessed'}

BANNER = ('<div class="draft-banner" role="note">Draft preview — <i>ashrei</i> (“Happy” → “Blessed”) overrides'
          ' · <a href="/">Back to the live site</a></div>\n')
BANNER_CSS = """
/* draft preview banner (site/v2/ only) */
.draft-banner{max-width:var(--measure);margin:0 auto;padding:.55rem 1.25rem;text-align:center;font-size:.85rem;color:var(--muted);border-bottom:1px solid var(--rule)}
.draft-banner a{color:var(--muted)}
"""
CREDIT_OLD = 'Scripture: World English Bible (Updated), public domain, from'
CREDIT_NEW = 'Scripture: adapted from the World English Bible (Updated), public domain, from'


def apply_overrides(bible):
    """Replace whole-word Happy/happy in the cleaned fragments of each listed (book, chapter, verse)."""
    spec = json.load(open(OVR, encoding='utf-8'))
    log = []
    for o in spec['overrides']:
        bid, c, v = o['usfm_book'], o['chapter'], o['verse']
        frags = [f for f in bible[bid].get(c, []) if f[0] == v]
        before = ' '.join(re.sub(r'<[^>]+>', '', f[3]).strip() for f in frags)
        before = re.sub(r'\s+', ' ', before).strip()
        n = 0
        for f in frags:
            f[3], k = HAPPY.subn(lambda m: SWAP[m.group(1)], f[3]); n += k
        after = ' '.join(re.sub(r'<[^>]+>', '', f[3]).strip() for f in frags)
        after = re.sub(r'\s+', ' ', after).strip()
        ok_old = before == o['old_text']
        ok_new = after == o['new_text']
        log.append({'ref': o['ref'], 'expected': o['happy_tokens_in_verse'], 'changed': n,
                    'old_text_matches_webu': ok_old, 'new_text_matches': ok_new, 'fragments': len(frags)})
        if n != o['happy_tokens_in_verse'] or not ok_old or not ok_new:
            raise SystemExit(f'override did not apply cleanly: {o["ref"]} {log[-1]}')
    assert len(log) == spec['_meta']['total_overrides']
    return log


def decorate(path, feast=False):
    s = open(path, encoding='utf-8').read()
    s = s.replace('<body>\n', '<body>\n' + BANNER, 1)
    s = s.replace('<meta name="viewport"', '<meta name="robots" content="noindex">\n<meta name="viewport"', 1)
    assert CREDIT_OLD in s, path
    s = s.replace(CREDIT_OLD, CREDIT_NEW)
    if not feast:
        s = s.replace('<title>Covenant Coherence Lectionary — Daily Readings</title>',
                      '<title>Covenant Coherence Lectionary — Daily Readings (Draft preview)</title>')
    open(path, 'w', encoding='utf-8').write(s)


def main():
    assert os.path.abspath(OUT) != os.path.abspath(SITE)
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)

    bible = B.load_bible()
    log = apply_overrides(bible)
    orig_load = B.load_bible
    B.load_bible = lambda: copy.deepcopy(bible)
    V.OUT = OUT
    root_rep0 = os.path.join(ROOT, 'reports', 'coverage-v2.txt')
    saved_rep = open(root_rep0, 'rb').read() if os.path.exists(root_rep0) else None
    try:
        rc = V.main()
    finally:
        B.load_bible = orig_load
        V.OUT = SITE
    # build_v2 writes the coverage report to reports/coverage-v2.txt; keep the root report untouched
    root_rep = os.path.join(ROOT, 'reports', 'coverage-v2.txt')
    prev_rep = os.path.join(ROOT, 'reports', 'coverage-v2-preview.txt')
    shutil.copy2(root_rep, prev_rep)
    if saved_rep is not None:
        open(root_rep, 'wb').write(saved_rep)      # put the root report back exactly as it was

    for fn in ('index.html', 'app.js', 'style.css'):
        shutil.copy2(os.path.join(SITE, fn), os.path.join(OUT, fn))
    with open(os.path.join(OUT, 'style.css'), 'a', encoding='utf-8') as fh:
        fh.write(BANNER_CSS)
    decorate(os.path.join(OUT, 'index.html'))
    fdir = os.path.join(OUT, 'feasts')
    for fn in sorted(os.listdir(fdir)):
        if fn.endswith('.html'): decorate(os.path.join(fdir, fn), feast=True)

    rep = [f'ashrei overrides applied: {len(log)} verses, {sum(x["changed"] for x in log)} tokens']
    for x in log:
        rep.append(f'  {x["ref"]}: {x["changed"]}/{x["expected"]} tokens; WEBU text matched: {x["old_text_matches_webu"]}; new text matched: {x["new_text_matches"]}')
    open(os.path.join(ROOT, 'reports', 'ashrei-preview.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep))
    return rc


if __name__ == '__main__':
    sys.exit(main())
