"""Apply the Thai repair rules of thfix.WORDS to published JSON files, in place and without re-formatting them.

  python3 scripts/who_icd10/fix_thai_text.py web/data/icd10/codes.json web/data/shared/nhso2562.json ...

The replacements are made on the raw text of each file, so layout (one-line JSON, indentation) stays as it was.
Only the explicit word rules run (not the looser RX patterns used while building), so it is safe on every file.
Running it again changes nothing. Prints how often each rule fired.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from thfix import WORDS, SPACED


def fix_text(text, counts=None):
    for a, b in WORDS:
        n = text.count(a)
        if n:
            text = text.replace(a, b)
            if counts is not None:
                counts[(a, b)] = counts.get((a, b), 0) + n
    text, n = SPACED.subn('ำ', text)
    if n and counts is not None:
        counts[('<พยัญชนะ> า', 'ำ')] = counts.get(('<พยัญชนะ> า', 'ำ'), 0) + n
    return text


def main(paths):
    for path in paths:
        with open(path, encoding='utf-8', newline='') as f:
            old = f.read()
        counts = {}
        new = fix_text(old, counts)
        if new != old:
            with open(path, 'w', encoding='utf-8', newline='') as f:
                f.write(new)
        print(f'{path}: {sum(counts.values())} replacement(s)')
        for (a, b), n in sorted(counts.items(), key=lambda x: -x[1]):
            print(f'    {a} -> {b}  x{n}')
    return 0


if __name__ == '__main__':
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    rc = main(sys.argv[1:])
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'))
    from split_codes import split_file
    for p in sys.argv[1:]:
        if os.path.basename(p) == 'codes.json':
            print(split_file(p))   # codes-core.json + codes-notes.json next to it, the files the page loads
    sys.exit(rc)
