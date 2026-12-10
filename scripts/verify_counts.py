#!/usr/bin/env python3
"""Independent check: verse numbers rendered for each reading == verses expected by KJV versification (pythonbible).
Usage: /path/to/venv-with-pythonbible/python scripts/verify_counts.py site/v2/data/days"""
import json, glob, re, sys
import pythonbible as pb
NAME = {'Ps': 'Psalms', 'Psalm': 'Psalms'}
def parts(d):
    for off in (d.get('offices') or {}).values():
        for p in off.get('parts', []): yield p
    for p in (d.get('optional') or {}).get('parts', []): yield p
    for k in ('morning', 'evening', 'evening_prayer'):
        for p in d.get(k) or []: yield p
n = bad = skipped = 0; fails = []
for f in sorted(glob.glob(sys.argv[1] + '/*.json')):
    d = json.load(open(f))
    for p in parts(d):
        for r in p.get('readings', []):
            cite = r['cite']
            if 'Maccabees' in cite: skipped += 1; continue
            c = re.sub(r'(?<=\d)[abc]\b', '', cite).replace('–', '-')
            m = re.match(r'^((?:[1-3] )?[A-Za-z ]+?) (\d.*)$', c)
            bk, rest = m.group(1), m.group(2)
            bk = NAME.get(bk, bk)
            try:
                ids = set()
                for seg in [x.strip() for x in rest.split(';') if x.strip()]:   # pythonbible mis-handles ';'
                    ids |= set(pb.convert_references_to_verse_ids(pb.get_references(f'{bk} {seg}')))
                exp = len(ids)
            except Exception as e:
                fails.append((f[-15:-5], cite, 'pythonbible error')); continue
            got = len(re.findall(r'<sup class="v">', r['html'])); n += 1
            if got != exp: bad += 1; fails.append((f[-15:-5], cite, got, exp))
print('checked', n, 'mismatch', bad, 'maccabees skipped', skipped)
for x in fails[:40]: print(x)
