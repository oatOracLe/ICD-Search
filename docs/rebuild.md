# สร้างข้อมูลใหม่จากไฟล์สำรอง

เอกสารนี้อธิบายวิธีสร้างข้อมูลใน `web/data/` ใหม่หลังเครื่องที่ใช้สร้างเดิมหายไป (โฟลเดอร์ `/home/claude/icd-site`, `/home/claude/who`, `/home/claude/src`) สคริปต์ทั้งหมดอ่านพาธจาก `scripts/paths.py` แล้ว และเขียนผลลงใน `web/` ของ repository โดยตรง

## 1. ไฟล์สำรองมีอะไร

ไฟล์ `icd-build-backup-2026-11-08.zip` (สำรองเมื่อ 8 พ.ย. 2569, เก็บส่วนตัว ห้ามขึ้น GitHub) ประกอบด้วย

| โฟลเดอร์ในไฟล์ zip | เนื้อหา | ใช้กับ |
|---|---|---|
| `who/` | ไฟล์กลางของ ICD-10: `tab_lines.jsonl`, `idx_lines.jsonl` (ข้อความที่ถอดจาก PDF ของ WHO), `who_tab.json`, `who_index.json`, ข้อมูล ICD-10-TM 2009 (`icd10_tm_backup.json`, `tables10_tm_backup.json`, `icd10-kw_tm_backup.json`, `idx10_tm_backup/`) และสำเนาสคริปต์เก่า | `build_merged.py`, `build_who_index.py`, `parse_who_*.py` |
| `src/` | ผล OCR ICD-9-CM (`ocr9/*.tsv`, `ocr9b/*.tsv`), ข้อมูลกลางของ ICD-10-TM (`tm_lines.jsonl`, `tm_en.json`, `tm_th.json`, `index10.json`, `table_regions.json`), `icd9_parsed.json`, `recovered9.json` | `parse_icd9.py`, `build_icd9.py`, `build_icd10.py` ฯลฯ |
| `internal-src/`, `internal-work/` | ของฉบับภายใน SCG 2017 (ห้ามเผยแพร่ ไม่เกี่ยวกับข้อมูลสาธารณะ) | ไม่ใช้ในเอกสารนี้ |

สิ่งที่ไม่อยู่ในไฟล์สำรอง: PDF ต้นฉบับ, ภาพหน้าเล่ม `src/ocr9/*.png`, ไฟล์ OneOCR (ห้ามแจกจ่าย)

## 2. วิธีกู้คืน

```bash
mkdir -p /home/claude/work && cd /home/claude/work
unzip icd-build-backup-2026-11-08.zip          # ได้ who/ src/ internal-src/ internal-work/
sha256sum -c SHA256SUMS.txt                    # ตรวจความครบ (ถ้าต้องการ)
```

ถ้าไม่ต้องการทำงานฉบับภายใน ให้ลบ `internal-src/` และ `internal-work/` ออกจากโฟลเดอร์ทำงาน หรือแตกเฉพาะ `who/*` และ `src/*`

วางไฟล์ PDF ต้นฉบับ (ตามต้องการ)
- `who/S0052.pdf` = WHO ICD-10 2016 Volume 1 (ไฟล์ที่รหัสเดิมชื่อ S0052)
- `who/Index.pdf` = WHO ICD-10 2016 Volume 3 (ดัชนี)
- โฟลเดอร์อัปโหลด (`ICD_UPLOADS`) ใส่ `-10-TM_2009_AllOK.pdf` (ICD-10-TM 2009), `S0034.pdf` (ICD-9-CM) และ PDF คู่มือ สปสช. 2562

## 3. ตัวแปรสภาพแวดล้อม

| ตัวแปร | ค่าเริ่มต้น | ความหมาย |
|---|---|---|
| `ICD_SITE` | `<repo>/web` | โฟลเดอร์เว็บที่สคริปต์เขียนข้อมูลลง (`data/icd10/…`, `data/icd9/…`, `data/shared/…`) |
| `ICD_WORK` | `/home/claude/work` | โฟลเดอร์ทำงานที่มี `who/` และ `src/` |
| `ICD_UPLOADS` | `/mnt/user-data/uploads` | ที่วาง PDF ที่ไม่ได้อยู่ในไฟล์สำรอง (ใช้กับ `extract_tm.py`, `parse_tables.py`, `parse_index10.py`, `parse_morph.py`, `nhso_topics.py`, `ocr9.sh`) |
| `ICD_DATA` | `$ICD_SITE/data` | ใช้เฉพาะ `icd9_cms_fix.py`, `build_index9_cdc.py` (หรือส่งเป็นอาร์กิวเมนต์) |

ค่าเริ่มต้นเขียนทับ `web/data` ที่ commit ไว้ ถ้าต้องการลองสร้างโดยไม่แตะของจริง ให้คัดลอก `web/` ไปที่อื่นแล้วตั้ง `ICD_SITE` ชี้ไปที่สำเนา (และคัดลอก `who/` กับ `src/` ไปไว้ใน `ICD_WORK` อีกชุด เพราะสคริปต์เขียนไฟล์กลางลงที่นั่นด้วย)

```bash
export ICD_SITE=/tmp/site-test ICD_WORK=/tmp/work-test
cp -r web $ICD_SITE; mkdir -p $ICD_WORK && cp -r /home/claude/work/who /home/claude/work/src $ICD_WORK/
```

ต้องติดตั้ง `pip install pymupdf` (สำหรับขั้นที่อ่าน PDF), `opencv-python` (สำหรับ `parse_icd9.py`), tesseract และ poppler (`ocr9.sh`) รันสคริปต์ด้วย `python3 scripts/.../xxx.py` (อย่าใช้ `python3 -I` เพราะสคริปต์ import ไฟล์ข้างกัน)

## 4. ลำดับการรัน

**ICD-10** (สคริปต์ใน `scripts/who_icd10/`)

1. `extract_who.py tab` และ `extract_who.py idx` — ถอดบรรทัดจาก `who/S0052.pdf` และ `who/Index.pdf` เป็น `tab_lines.jsonl`, `idx_lines.jsonl`
2. `parse_who_tab.py` → `who/who_tab.json`; `parse_who_index.py` → `who/who_index.json`
3. `build_merged.py` → `data/icd10/codes.json` (ท้ายสคริปต์เรียก `drop_tm_only` และ `add_tm2016` เอง แล้วเรียก `fix_thai_text` และ `th_names_fix` ซ่อมชื่อไทยและชื่ออังกฤษ จากนั้น `split_codes` แยกเป็น `data/icd10/codes-core.json` และ `codes-notes.json`)
4. `build_who_index.py` → `data/icd10/index/*`, `keywords.json`, `tables.json` (อ่าน `codes.json` ที่ได้จากขั้น 3)
5. `parse_morph.py` → `data/icd10/morph.json` (ต้องมี PDF ICD-10-TM 2009)

ถ้าไฟล์กลางใน `who/` ครบ (จากไฟล์สำรอง) เริ่มที่ขั้น 3 ได้เลย

ชื่อไทยมาจาก TM 2009: `extract_tm.py` → `parse_tm.py` → `build_icd10.py` (ใน `scripts/tm_icd9_nhso/`) ใช้ PDF TM 2009 ผลคือ `src/tm_*.json` และ `who/icd10_tm_backup.json` ในไฟล์สำรองเป็นผลของขั้นนี้แล้ว (ไม่ต้องรันซ้ำ) หมายเหตุ: `build_icd10.py` เขียน `codes.json` แบบ TM ล้วน ซึ่ง `build_merged.py` จะเขียนทับ อย่ารันหลังขั้น 3

ชื่อไทยบางรหัสใน TM 2009 หายส่วนต้น (ชื่อที่ขึ้นบรรทัดใหม่ในหนังสือถูกตัด เช่น A09.9 เหลือ "อักเสบจากสาเหตุที่ไม่ระบุรายละเอียด") หรือไปติดกับรหัสข้างเคียง `scripts/who_icd10/th_names_fix.py` เก็บตาราง `FIX` (รหัส → ชื่อที่ถอดมา, ชื่อเต็มจาก ICD-10-TM 2016 e-book) และแก้ `codes.json` แบบรันซ้ำได้ (เปลี่ยนเฉพาะรหัสที่ชื่อปัจจุบันตรงกับชื่อที่ถอดมา ถ้าไม่ตรงจะแจ้งและไม่แตะ) รอบที่สองตรวจชื่อไทยทุกรหัสที่มาจากหนังสือ (ไม่นับชื่อที่เว็บเขียนเอง `thx` และชื่อประกอบหลักที่ 5 `cmp`) เพิ่มชื่อที่เลื่อนไปหนึ่งรหัสในบล็อกเดียวกัน (I71-I72, I77), ชื่อรหัสข้างเคียงที่ติดมา (I42.8, I46-I49, I63.8), ข้อความซ้ำ (C11.1, C83.7) และคำที่ OCR ทำวรรณยุกต์หาย (ตั ง, ลิ น, ถุงนำ) ตาราง `FIX` จึงมีราว 400 รหัส รายการที่ยังยืนยันจากหนังสือไม่ได้ส่งให้ผู้ลงรหัสตรวจเอง ตารางในไฟล์นี้มี 3 ชุด: `FIX` (รหัส → ชื่อไทยที่ถอดได้จากเล่มแล้วแก้), `FIX_WEB` (ชื่อไทยที่เว็บเขียนเองและติดธง thx) และ `FIX_EN` (ชื่ออังกฤษที่มีหัวบทถัดไปหรือคำอธิบายรวมติดมา) รันซ้ำแล้วไม่เปลี่ยนอะไร รันเดี่ยวได้: `python3 scripts/who_icd10/th_names_fix.py web/data/icd10/codes.json` (สคริปต์แยกไฟล์ `codes-core.json` และ `codes-notes.json` ให้เองด้วย) ตรวจซ้ำด้วย `check_data.py` ข้อ m (ชื่อขึ้นต้น/ลงท้ายด้วยคำเชื่อม, วงเล็บไม่ครบ, ข้อความซ้ำติดกัน, วรรณยุกต์หาย, ชื่อที่ลงท้ายด้วยชื่อเต็มของรหัสถัดไป)

**ICD-9-CM** (สคริปต์ใน `scripts/tm_icd9_nhso/`)

1. `ocr9.sh` (ต้องมี `S0034.pdf`) แล้ว `ocr9b.sh` — ได้ `src/ocr9/*.tsv|png`, `src/ocr9b/*.tsv` ไฟล์ `.tsv` มีในไฟล์สำรองแล้ว แต่ภาพ `.png` ไม่มี
2. `parse_icd9.py` — อ่าน `src/ocr9*/…` (ต้องมีภาพ `ocr9/p*.png`) → `src/icd9_parsed.json`
3. `build_icd9.py` → `data/icd9/codes.json` แล้วเรียก `icd9_th.py` และ `icd9_cms_fix.py` ต่อ
4. `build_index9_cdc.py` → ดัชนีหัตถการ `data/icd9/index/*`, `keywords.json` (ใช้ `ref/Pindex12.rtf`)

**อื่น ๆ**: `nhso_topics.py` → `data/shared/nhso2562.json` (ต้องมี PDF สปสช. 2562); `parse_tables.py`, `parse_index10.py` และ `build_index10.py` เป็นรุ่นเก่าเช่นกัน (ดัชนีและตาราง ICD-10 ปัจจุบันมาจาก `build_who_index.py` แล้ว) อย่ารันสามตัวนี้ทับข้อมูลปัจจุบัน

หลังสร้างเสร็จรัน `python3 scripts/check_data.py`

## 5. ผลการทดสอบเมื่อ 9 ธ.ค. 2569

ทดสอบโดยตั้ง `ICD_SITE`/`ICD_WORK` เป็นสำเนาชั่วคราว ไม่แตะข้อมูลจริง

| ขั้น | ผล |
|---|---|
| `build_merged.py` จากไฟล์กลางในไฟล์สำรอง | `codes.json`, `codes-core.json` และ `codes-notes.json` ตรงกับที่ commit ทุกไบต์ (17,852 รหัส; ทดสอบ 9 ธ.ค. 2569 ในสำเนาชั่วคราว ตรวจด้วย `cmp`) |
| `build_who_index.py` | ไฟล์ดัชนี, `keywords.json`, `tables.json` ตรงกับที่ commit ทุกไฟล์ |
| `build_icd9.py` (+ `icd9_th.py`, `icd9_cms_fix.py`) และ `build_index9_cdc.py` | ข้อมูล ICD-9 ตรงกับที่ commit ทุกไฟล์ |
| `extract_who.py` + `parse_who_*.py` + `build_merged.py` จาก PDF ที่แนบใหม่ | **ไม่ตรง**: ได้ 17,742 รหัส (ขาด W26.0, W26.8, W26.9, Y83) และ 126 รหัสต่างกัน (ส่วนใหญ่เป็นหมายเหตุและชื่อ en ที่ปนข้อความจากหน้าที่มีลายมือ/ข้อความไทยทับ เช่น หน้า 710–711 ของ S0052) |

## 6. สิ่งที่สร้างใหม่ไม่ได้ในตอนนี้ และเหตุผล

- **ถอดข้อความจาก PDF ของ WHO ให้ได้ผลเหมือนเดิม**: `tab_lines.jsonl`/`idx_lines.jsonl` ที่ถอดใหม่จาก PDF ที่แนบมาต่างจากไฟล์ในไฟล์สำรอง (บรรทัดเพิ่ม/ลด ตำแหน่ง y ต่างกัน ลำดับข้อความบนหน้าที่มีข้อความไทยทับต่างกัน) ลองกับ PyMuPDF 1.24.14, 1.26.4 และรุ่นล่าสุดแล้วยังไม่เหมือน เป็นไปได้ว่าไฟล์ PDF หรือรุ่น PyMuPDF ต่างจากตอนสร้างเดิม จึงให้ถือไฟล์ `tab_lines.jsonl`, `idx_lines.jsonl`, `who_tab.json`, `who_index.json` ในไฟล์สำรองเป็นต้นทางที่ใช้ได้จริง และเก็บไฟล์สำรองไว้ให้ดี
- **ICD-10-TM 2009 ขั้น `extract_tm.py`, `parse_tm.py`, `parse_morph.py`**: ต้องใช้ `-10-TM_2009_AllOK.pdf` ซึ่งยังไม่ได้แนบ (ผลลัพธ์ขั้นกลางมีในไฟล์สำรอง)
- **ICD-9-CM ขั้น OCR และ `parse_icd9.py`**: ต้องใช้ `S0034.pdf` (สร้างภาพ `ocr9/p*.png` ใหม่ด้วย `ocr9.sh`) `parse_icd9.py` ใช้ภาพตรวจกล่องแรเงา จึงรันไม่ได้ถ้าไม่มีภาพ (ใช้ `icd9_parsed.json` ในไฟล์สำรองแทนได้)
- **`nhso_topics.py`**: ต้องใช้ PDF สปสช. 2562
- **สคริปต์ที่ไม่ได้แก้ในรอบนี้** (งานอื่นดูแลอยู่): `build_tm2016_add.py` (ค่าเริ่มต้น `/home/claude/supp/icd_supplement.db` ซึ่งเป็นฐานข้อมูลส่วนตัว ไม่อยู่ใน repository) ต้องรอให้งานที่ดูแลไฟล์นั้นแก้พาธให้ใช้ `scripts/paths.py`; ส่วน `add_tm2016.py` และ `thfix.py` ไม่มีพาธเครื่องเดิม
