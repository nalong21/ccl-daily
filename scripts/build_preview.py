#!/usr/bin/env python3
"""Build the DRAFT preview of the site into site/v2/: the live site plus, under each Psalm reading, two
collapsed toggles, "Collect upon this Psalm" and "Devotional thought".

The live site at the root of site/ (index.html, app.js, style.css, data/, feasts/) is only read, never written.
Only site/v2/ is produced (recreated from scratch on each run), and the root reports are left as they were.

Inputs : data/lectionary-v2/, data/ashrei_overrides.json, src/usfm/*.usfm  (same as the root build)
         data/psalter-companions.json  (collect and devotional thought for each Psalm and each stanza of Psalm 119)
         site/index.html, site/app.js, site/style.css  (copied from the root site, then patched for the preview)
Outputs: site/v2/{index.html, app.js, style.css, data/, feasts/}
         site/v2/data/psalter_companions.json   (one shared file, loaded once by app.js)
         reports/preview-coverage.txt, reports/psalter-companions.txt

How a Psalm reading is matched to its companions (the "ps" field added to each Psalm reading in the v2 day files):
  * "Psalm 146:5–10", "Psalm 31:1–6", "Psalm 95:1–7a"   -> the whole Psalm: "146", "31", "95".
  * "Psalm 88:8–18; 89:1–4", "Psalm 133; 134"           -> one key per Psalm: ["88","89"], ["133","134"]
                                                          (';' always starts another Psalm); the toggles show both,
                                                          each headed with its Psalm number.
  * "Psalm 119:161–168"                                 -> the stanza of 8 verses containing it: "119.21".
    "Psalm 119:1–16" (two stanzas)                      -> ["119.1","119.2"], each headed "Psalm 119:1–8 (Aleph)" etc.
  Only readings whose citation starts with "Psalm" get toggles; canticles (Magnificat, Benedictus, Nunc Dimittis,
  Song of Isaiah, ...) never do.

Usage  : python3 scripts/build_preview.py
"""
import copy, glob, json, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build as B
import build_v2 as V

ROOT = B.ROOT
SITE = os.path.join(ROOT, 'site')
OUT = os.path.join(SITE, 'v2')
COMP = os.path.join(ROOT, 'data', 'psalter-companions.json')

BANNER = ('<div class="draft-banner" role="note">Draft preview — Psalter collects &amp; devotional thoughts'
          ' · <a href="/">Back to the live site</a></div>\n')
ROBOTS = '<meta name="robots" content="noindex, nofollow">\n'
FOOT_ADD = ('  <p>Collects: contemporary renderings of the collects in <i>The Psalter of David</i> (Hatton–Taylor, 1644;'
            ' attributed to Jeremy Taylor), public domain. Devotional thoughts: draft, for review.</p>\n')

CSS = """
/* draft preview (site/v2/ only) */
.draft-banner{max-width:var(--measure);margin:0 auto;padding:.55rem 1.25rem;text-align:center;font-size:.85rem;color:var(--muted);border-bottom:1px solid var(--rule)}
.draft-banner a{color:var(--muted)}
.companions{margin:.5rem 0 0;text-align:center}
.companions details{margin:0}
.companions summary{display:block;cursor:pointer;list-style:none;font-variant:small-caps;letter-spacing:.06em;font-size:.95rem;color:var(--muted);padding:.4rem .6rem;min-height:2.4rem}
.companions summary::-webkit-details-marker{display:none}
.companions summary::before{content:"+\\2002"}
.companions details[open]>summary::before{content:"\\2013\\2002"}
.companions details[open]>summary{color:var(--accent)}
.companions .compbody{text-align:left;font-size:1rem;line-height:1.65;margin:.1rem 0 .9rem;padding:.1rem 0 .1rem 1rem;border-left:2px solid var(--rule)}
.companions .compbody p{margin:0 0 .6rem;hyphens:auto}
.companions .compbody p.comphead{font-variant:small-caps;letter-spacing:.05em;color:var(--muted);font-size:.9rem;margin:0 0 .15rem}
.companions .compbody p:last-child{margin-bottom:0}
"""

JS_COMP = """  var comp = null, compP = null;
  function loadComp() {
    if (!compP) compP = fetch('data/psalter_companions.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) { comp = j; }).catch(function () { comp = {}; });
    return compP;
  }
  function companions(r) {
    if (!r.ps || !r.ps.length || !comp) return '';
    var items = r.ps.map(function (k) { return comp[k]; }).filter(Boolean);
    if (!items.length) return '';
    function box(title, field) {
      var h = '<details><summary>' + title + '</summary><div class="compbody">';
      items.forEach(function (e) {
        if (items.length > 1) h += '<p class="comphead">' + esc(e.h) + '</p>';
        h += '<p>' + esc(e[field]) + '</p>';
      });
      return h + '</div></details>';
    }
    return '<div class="companions">' + box('Collect upon this Psalm', 'c') + box('Devotional thought', 't') + '</div>';
  }

"""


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


def walk_readings(day):
    for o in day['offices'].values():
        for p in o['parts']:
            for r in p.get('readings', []):
                yield p, r
    opt = day.get('optional')
    if opt:
        for p in opt.get('parts', []):
            for r in p.get('readings', []):
                yield p, r


def add_companions(out_days, comp):
    stats = {'psalm_readings': 0, 'matched': 0, 'unmatched': [], 'days_changed': 0, 'multi': {}, 's119': {}, 'partial': 0,
             'non_psalm_with_ps': 0, 'keys_used': set(), 'canticle_psalm_cites': 0}
    for f in sorted(glob.glob(os.path.join(out_days, '*.json'))):
        day = json.load(open(f, encoding='utf-8')); changed = False
        for p, r in walk_readings(day):
            keys = psalm_keys(r['cite'])
            if keys is None: continue
            if p['heading'] == 'Canticle': stats['canticle_psalm_cites'] += 1; continue   # none exist; guard only
            stats['psalm_readings'] += 1
            if not keys or any(k not in comp for k in keys):
                stats['unmatched'].append((os.path.basename(f)[:-5], r['cite'], keys)); continue
            r['ps'] = keys; changed = True; stats['matched'] += 1; stats['keys_used'].update(keys)
            if len(keys) > 1 and not r['cite'].startswith('Psalm 119'): stats['multi'][r['cite']] = keys
            if r['cite'].startswith('Psalm 119'): stats['s119'][r['cite']] = keys
            if re.search(r':', r['cite']) and not r['cite'].startswith('Psalm 119'): stats['partial'] += 1
        if changed:
            json.dump(day, open(f, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':')); stats['days_changed'] += 1
    return stats


def patch_once(s, old, new, what):
    assert s.count(old) == 1, f'preview patch target not found exactly once: {what}'
    return s.replace(old, new)


def patch_app(path):
    s = open(path, encoding='utf-8').read()
    s = patch_once(s, "    h += '<div class=\"text\">' + (r.html || '<p class=\"note\">Text unavailable.</p>') + '</div></div>';",
                      "    h += '<div class=\"text\">' + (r.html || '<p class=\"note\">Text unavailable.</p>') + '</div>' + companions(r) + '</div>';", 'renderReading')
    s = patch_once(s, "  function renderReading(r) {", JS_COMP + "  function renderReading(r) {", 'insert helpers')
    s = patch_once(s, "    fetch('data/days/' + want + '.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })",
                      "    Promise.all([fetch('data/days/' + want + '.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }), loadComp()])", 'show fetch')
    s = patch_once(s, ".then(function (day) { if (want === state.date) { render(day); setTabLabels(day); } })",
                      ".then(function (res) { var day = res[0]; if (want === state.date) { render(day); setTabLabels(day); } })", 'show then')
    open(path, 'w', encoding='utf-8').write(s)


def decorate(path, index=False):
    s = open(path, encoding='utf-8').read()
    s = patch_once(s, '<body>\n', '<body>\n' + BANNER, 'banner')
    s = patch_once(s, '<meta name="viewport"', ROBOTS + '<meta name="viewport"', 'robots')
    s = patch_once(s, '\n</footer>', '\n' + FOOT_ADD + '</footer>', 'footer')
    if index:
        s = patch_once(s, '<title>Covenant Coherence Lectionary — Daily Readings</title>',
                          '<title>Covenant Coherence Lectionary — Daily Readings (Draft preview)</title>', 'title')
    open(path, 'w', encoding='utf-8').write(s)


def main():
    assert os.path.abspath(OUT) != os.path.abspath(SITE)
    rep_files = [os.path.join(ROOT, 'reports', n) for n in ('coverage-v2.txt', 'ashrei.txt')]
    saved = {p: open(p, 'rb').read() for p in rep_files if os.path.exists(p)}   # root reports are restored below
    if os.path.isdir(OUT): shutil.rmtree(OUT)
    os.makedirs(OUT)

    V.OUT = OUT
    try:
        rc = V.main()
    finally:
        V.OUT = SITE
    cov = open(rep_files[0], encoding='utf-8').read()
    for p, b in saved.items(): open(p, 'wb').write(b)
    open(os.path.join(ROOT, 'reports', 'preview-coverage.txt'), 'w', encoding='utf-8').write(cov)

    # shared companions file: compact keys (h = heading, c = collect, t = thought)
    src = json.load(open(COMP, encoding='utf-8'))['entries']
    comp = {k: {'h': v['heading'], 'c': v['collect'], 't': v['thought']} for k, v in src.items()}
    assert len(comp) == 171 and all(v['c'].strip() and v['t'].strip() for v in comp.values())
    json.dump(comp, open(os.path.join(OUT, 'data', 'psalter_companions.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    st = add_companions(os.path.join(OUT, 'data', 'days'), comp)

    for fn in ('index.html', 'app.js', 'style.css'):
        shutil.copy2(os.path.join(SITE, fn), os.path.join(OUT, fn))
    with open(os.path.join(OUT, 'style.css'), 'a', encoding='utf-8') as fh: fh.write(CSS)
    patch_app(os.path.join(OUT, 'app.js'))
    decorate(os.path.join(OUT, 'index.html'), index=True)
    fdir = os.path.join(OUT, 'feasts')
    for fn in sorted(os.listdir(fdir)):
        if fn.endswith('.html'): decorate(os.path.join(fdir, fn))

    rep = [f'Psalm readings in the 3-year cycle: {st["psalm_readings"]}',
           f'matched to a collect and a devotional thought: {st["matched"]} ({100*st["matched"]/max(st["psalm_readings"],1):.2f}%)',
           f'unmatched: {len(st["unmatched"])}', f'day files with toggles: {st["days_changed"]}',
           f'companion entries used: {len(st["keys_used"])} of {len(comp)}',
           f'multi-Psalm readings ({len(st["multi"])} distinct):'] + [f'  {c} -> {k}' for c, k in sorted(st['multi'].items())] + \
          [f'Psalm 119 readings ({len(st["s119"])} distinct):'] + [f'  {c} -> {k}' for c, k in st['s119'].items()] + \
          [f'readings that are part of a Psalm (shown with the collect for the whole Psalm): {st["partial"]}']
    rep += [f'UNMATCHED {u}' for u in st['unmatched']]
    open(os.path.join(ROOT, 'reports', 'psalter-companions.txt'), 'w', encoding='utf-8').write('\n'.join(rep) + '\n')
    print('\n'.join(rep[:5]))
    return rc if not st['unmatched'] else 1


if __name__ == '__main__':
    sys.exit(main())
