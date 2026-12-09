"""Merge scripts/who_icd10/tm2016_add.json into the ICD-10 data: ICD-10-TM 2016 codes the WHO 2016 data lacks.

Runs after drop_tm_only() in build_merged.py, and on the published data:
    python3 scripts/who_icd10/add_tm2016.py web/data/icd10/codes.json

Idempotent: codes listed in the add file are replaced, not duplicated. Each added code gets its parent (nearest
existing shorter code) and block from that parent; leaf flags are recomputed for the whole tree.
Flags on added codes:
    tm16  in ICD-10-TM 2016 (Thai DRG principal-diagnosis list), not in WHO 2016
    opt   WHO optional subdivision (musculoskeletal site, fracture closed/open, open wound into cavity)
    thx   name composed or translated for this site, not copied from an ICD-10-TM book
    cmp   name = parent name + meaning of the last character
    gen   WHO 4th character from a subdivision list (same meaning as on the rest of the data)
"""
import json
import os
import sys

ADD = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'tm2016_add.json')

SOURCE = ('ICD-10 WHO ฉบับ 2016 (Volume 1, เอกสาร S0052 รวมรหัสที่ WHO ปรับปรุงภายหลัง) เป็นหลัก '
          'ชื่อภาษาไทยและหมายเหตุสองภาษาจาก ICD-10-TM 2009 '
          'เพิ่มรหัสของ ICD-10-TM 2016 ตามรายการรหัสโรคหลักของ Thai DRG (ชื่อที่เว็บนี้เรียบเรียงหรือแปลเองมีหมายเหตุกำกับ)')
VERSION = 'WHO 2016 + ICD-10-TM 2016 (ชื่อไทยจาก TM 2009)'


def parent_of(code, have):
    s = code
    while True:
        s = s[:-1].rstrip('.')
        if len(s) < 3:
            return None
        if s in have:
            return s


def add_tm2016(doc, add=None):
    add = add or json.load(open(ADD, encoding='utf8'))
    new = {r['c']: dict(r) for r in add['codes']}
    codes = [x for x in doc['codes'] if x['c'] not in new]
    by = {x['c']: x for x in codes}
    for c, f in add.get('fix', {}).items():
        if c in by:
            by[c].update({k: v for k, v in f.items() if v})
    by.update(new)
    for c in sorted(new):                      # shorter codes first, so a new parent exists before its children
        x = new[c]
        p = parent_of(c, by)
        if p:
            x['p'] = p
            x['b'] = by[p]['b']
        else:                                  # new 3-character category: block of its neighbour
            blocks = {by[k]['b'] for k in by if len(k) == 3 and by[k].get('b')}
            inside = sorted(r for r in blocks if r[:3] <= c[:3] <= r[-3:])   # block whose range holds the code
            if inside:
                x['b'] = inside[0]
            else:
                near = max((k for k in by if len(k) == 3 and k < c and k[0] == c[0] and by[k].get('b')), default=None)
                x['b'] = by[near]['b']
    allc = sorted(codes + list(new.values()), key=lambda x: x['c'])
    kids = {x['p'] for x in allc if x.get('p')}
    for x in allc:
        x['leaf'] = x['c'] not in kids
    doc['codes'] = allc
    doc['source'] = SOURCE
    doc['version'] = VERSION
    return sorted(new)


if __name__ == '__main__':
    path = sys.argv[1]
    doc = json.load(open(path, encoding='utf8'))
    before = len(doc['codes'])
    added = add_tm2016(doc)
    with open(path, 'w', encoding='utf8') as f:
        json.dump(doc, f, ensure_ascii=False, separators=(',', ':'))
    print(f'{path}: {before} -> {len(doc["codes"])} codes ({len(added)} from {os.path.basename(ADD)})')
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
    from split_codes import split_file
    print(split_file(path))   # codes-core.json + codes-notes.json next to it, the files the page loads
