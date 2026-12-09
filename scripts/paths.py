"""Central paths for the data-build scripts (see docs/rebuild.md).

ROOT  repo root (parent of scripts/)
SITE  output web root; env ICD_SITE, default ROOT/web  (scripts write data/... under it)
WORK  working folder holding who/, src/, ...; env ICD_WORK, default /home/claude/work
"""
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.environ.get('ICD_SITE') or os.path.join(ROOT, 'web')
WORK = os.environ.get('ICD_WORK') or '/home/claude/work'

WHO = os.path.join(WORK, 'who')   # WHO ICD-10 2016: PDFs, *_lines.jsonl, who_tab.json, who_index.json, TM 2009 backups
SRC = os.path.join(WORK, 'src')   # ICD-10-TM / ICD-9-CM: OCR (ocr9/, ocr9b/), tm_*.json, index10.json, ...
DATA = os.path.join(SITE, 'data')
UPLOADS = os.environ.get('ICD_UPLOADS') or '/mnt/user-data/uploads'   # original PDFs not kept in the backup (TM 2009, ICD-9-CM S0034, NHSO)
