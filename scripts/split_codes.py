#!/usr/bin/env python3
"""Split web/data/<system>/codes.json into the two files the web app loads.

  codes-core.json   codes.json without any "notes" (of codes, blocks and chapters), plus "notes_file" naming the
                    file below. Everything search, the result list and the tree read; the app loads it at start-up.
  codes-notes.json  the notes: {"system", "codes": {code: notes}, "blocks": {id: notes}, "chapters": {id: notes}}.
                    Only the code page shows notes, so the app loads this file after start-up
                    (web/assets/app.js loadNotes).

codes.json stays the full canonical build output: the build scripts write it and other tools read it.
Run this after every change to a codes.json:

    python3 scripts/split_codes.py            all systems in SYSTEMS
    python3 scripts/split_codes.py icd10      one system

These scripts run it themselves after writing a codes.json: scripts/who_icd10/build_merged.py (last, after
th_names_fix); add_tm2016.py, drop_tm_only.py, th_names_fix.py and fix_thai_text.py when run on their own
(ICD-10); scripts/tm_icd9_nhso/icd9_th.py and icd9_cms_fix.py (ICD-9-CM; build_icd9.py runs both).
scripts/check_data.py (check n) fails when the split files no longer match codes.json. Idempotent: a file is
written only when its content changes. Python 3.10+, standard library only.
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from paths import DATA  # noqa: E402  (web/data, or $ICD_SITE/data)

SYSTEMS = ('icd10', 'icd9')
CORE = 'codes-core.json'
NOTES = 'codes-notes.json'
PARTS = (('codes', 'c'), ('blocks', 'id'), ('chapters', 'id'))   # lists whose items carry "notes", and their key


def split(doc):
    """(core, notes) for a parsed codes.json; doc is not changed."""
    core, notes = {}, {'system': doc.get('system')}
    for name, key in PARTS:
        notes[name] = {}
    for k, v in doc.items():
        if k in ('chapters', 'blocks', 'codes') and 'notes_file' not in core:
            core['notes_file'] = NOTES   # before the long lists, so it is seen when the file is opened
        part = dict(PARTS).get(k)
        if part is None or not isinstance(v, list):
            core[k] = v
            continue
        items = []
        for x in v:
            if isinstance(x, dict) and 'notes' in x:
                notes[k][x[part]] = x['notes']
                x = {f: y for f, y in x.items() if f != 'notes'}
            items.append(x)
        core[k] = items
    core.setdefault('notes_file', NOTES)
    return core, notes


def dumps(o):
    """Same layout as codes.json: one line, UTF-8, no spaces."""
    return json.dumps(o, ensure_ascii=False, separators=(',', ':'))


def write_if_changed(path, text):
    try:
        with open(path, encoding='utf-8') as f:
            if f.read() == text:
                return False
    except OSError:
        pass
    with open(path, 'w', encoding='utf-8', newline='') as f:
        f.write(text)
    return True


def split_file(codes_path):
    """Write codes-core.json and codes-notes.json next to codes_path. Returns a one-line report."""
    folder = os.path.dirname(os.path.abspath(codes_path))
    with open(codes_path, encoding='utf-8') as f:
        doc = json.load(f)
    core, notes = split(doc)
    out = []
    for name, o in ((CORE, core), (NOTES, notes)):
        text = dumps(o)
        state = 'written' if write_if_changed(os.path.join(folder, name), text) else 'unchanged'
        out.append(f'{name} {len(text.encode("utf-8")):,} bytes {state}')
    n = sum(len(notes[p]) for p, _ in PARTS)
    return f'{codes_path}: {len(core.get("codes", [])):,} codes, notes of {n:,} codes/blocks/chapters; ' + ', '.join(out)


def main(argv):
    systems = argv or list(SYSTEMS)
    for s in systems:
        if s not in SYSTEMS:
            sys.exit(f'unknown system {s!r}; use one of {", ".join(SYSTEMS)}')
        print(split_file(os.path.join(DATA, s, 'codes.json')))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
