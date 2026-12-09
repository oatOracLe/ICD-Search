"""Repair Thai text damaged by PDF extraction: sara am (ำ) read as mai tho + sara aa (้า), ่า or a second tone mark, and a few stray glyphs."""
import re

WORDS = [
    ('น้้า', 'น้ำ'), ('ช้้า', 'ช้ำ'), ('ซ้้า', 'ซ้ำ'), ('ต้้า', 'ต่ำ'),
    ('ต้าแหน่ง', 'ตำแหน่ง'), ('ล้าไส้', 'ลำไส้'), ('ก้าเนิด', 'กำเนิด'), ('บ้าบัด', 'บำบัด'),
    ('จ้ากัด', 'จำกัด'), ('จ้านวน', 'จำนวน'), ('ก้าลัง', 'กำลัง'), ('ส้าเร็จ', 'สำเร็จ'), ('ส้าหรับ', 'สำหรับ'),
    ('อ้านาจ', 'อำนาจ'), ('บ้ารุง', 'บำรุง'), ('ด้าเนิน', 'ดำเนิน'), ('ก้าหนด', 'กำหนด'), ('ค้าว่า', 'คำว่า'),
    ('ค้าอธิบาย', 'คำอธิบาย'), ('ก้าจัด', 'กำจัด'), ('ส้าคัญ', 'สำคัญ'), ('ท้าลาย', 'ทำลาย'), ('ซ้าซ้อน', 'ซ้ำซ้อน'),
    ('ต้่า', 'ต่ำ'),
    # tone mark kept and the sara am drawn as a second tone mark: ต่้า สม่้า กระหน่่า
    ('ต่้า', 'ต่ำ'), ('ม่้า', 'ม่ำ'), ('หน่่า', 'หน่ำ'), ('ถ่ายด้า', 'ถ่ายดำ'),
    # sara am typed after the tone mark: ตำ่า ซำ้า นำ้า
    ('ตำ่า', 'ต่ำ'), ('ซำ้า', 'ซ้ำ'), ('นำ้า', 'น้ำ'),
    # sara am read as mai ek + sara aa (ท่า ส่า ล่า ...); the ICD-10-TM 2009 text has these, ท่า alone is a real word (ท่าก้น)
    ('กระท่า', 'กระทำ'), ('ท่าร้าย', 'ทำร้าย'), ('ท่างาน', 'ทำงาน'), ('ท่าให้', 'ทำให้'), ('ท่าได้', 'ทำได้'),
    ('ท่าผิด', 'ทำผิด'), ('ท่าการ', 'ทำการ'), ('ท่าหัตถการ', 'ทำหัตถการ'), ('ท่าเอง', 'ทำเอง'),
    ('ส่าหรับ', 'สำหรับ'), ('จ่าแนก', 'จำแนก'), ('จ่าเพาะ', 'จำเพาะ'), ('จ่าลอง', 'จำลอง'), ('ประจ่า', 'ประจำ'),
    ('ล่าดับ', 'ลำดับ'), ('ล่าไส้', 'ลำไส้'), ('ล่าบาก', 'ลำบาก'), ('ค่าสั่ง', 'คำสั่ง'), ('อ่านาจ', 'อำนาจ'),
    ('ก่าลัง', 'กำลัง'), ('ต่ารวจ', 'ตำรวจ'), ('น่าวิถี', 'นำวิถี'), ('ฟ่าผ่า', 'ฟ้าผ่า'),
    # doubled tone mark, wrong letter in a PDF font (NHSO 2562 manual) and a stray fi-like glyph for ฮ ฆ ่
    ('ว่่า', 'ว่า'), ('ร่่ว', 'ร่ว'), ('แอลกอăอลล์', 'แอลกอฮอล์'), ('ăี', 'ฮี'), ('ăอ', 'ฮอ'), ('Û่า', 'ฆ่า'),
    ('ปัũน', 'ปั่น'), ('ปีũ', 'ปี่'), ('ฝัũงเครื่อง', 'ฝังเครื่อง'), ('ฝัũง', 'ฝั่ง'), ('เป็็น', 'เป็น'), ('เป็นต้น ่', 'เป็นต้น'),
    # more glyphs of the NHSO 2562 PDF font that came out as Latin letters
    ('ตำĒหน่ง', 'ตำแหน่ง'), ('Ēว่น', 'แว่น'), ('บุţม', 'บุ๋ม'), ('กีāา', 'กีฬา'), ('ชŢอค', 'ช็อค'), ('กŢาซ', 'ก๊าซ'),
    ('แกŢส', 'แก๊ส'), ('แพทยĄ', 'แพทย์'),
]
SPACED = re.compile('(?<=[\u0e01-\u0e2e\u0e48-\u0e4b]) \u0e32')   # ค านวณ น้ า ต าแหน่ง: sara am came out as a space and า
RX = [
    (re.compile(r'(?<!เ)ท้า(?!ย|ทาย|ว)'), 'ทำ'),            # ทำร้าย ทำให้ ทำงาน … (not เท้า ท้าย ท้าทาย)
    (re.compile(r'(?<=เลือด)ด้า(?!น)'), 'ดำ'),              # หลอดเลือดดำ
    (re.compile(r'(?<=สี)ด้า(?!น)'), 'ดำ'),
    (re.compile(r'(?<![หขผ])น้า'), 'นำ'),                    # การนำเสียง การนำไฟฟ้า (not หน้า; a broken น้ำ is น้้า, see WORDS)
    (re.compile(r'ซ้า(?!ย)'), 'ซ้ำ'),                       # ซ้ำ (not ซ้าย)
]


QUICK = re.compile('[\u0e48\u0e49ăÛũĒţāŢĄ]| \u0e32')   # every rule above needs one of these characters


def fix(s):
    if not isinstance(s, str) or not QUICK.search(s):
        return s
    for a, b in WORDS:
        s = s.replace(a, b)
    s = SPACED.sub('ำ', s)
    for rx, b in RX:
        s = rx.sub(b, s)
    return s


def fix_all(o):
    """Apply to every Thai string ('th' fields) in a nested structure."""
    if isinstance(o, dict):
        for k, v in o.items():
            if k == 'th':
                o[k] = [fix(x) for x in v] if isinstance(v, list) else fix(v)
            else:
                fix_all(v)
    elif isinstance(o, list):
        for v in o:
            fix_all(v)
    return o
