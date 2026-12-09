"""Build scripts/who_icd10/tm2016_add.json: ICD-10 codes used in Thailand (ICD-10-TM 2016, as listed by the
Thai DRG grouper's principal-diagnosis table) that the site does not have yet.

Three kinds of record come out:

1. Restored  - codes that were on the site before commit a201402 (ICD-10-TM 2009 records, removed as "TM only")
               but are still in ICD-10-TM 2016. English, Thai and notes come back unchanged from the TM 2009
               record; a few whose meaning changed in 2016 are renamed below (RENAME).
2. Composed  - optional 5th characters: musculoskeletal site codes (M), closed/open fracture and open wound into
               cavity (S), immunofluorescence staining (N00-N07, TM), course/subtype characters of F codes.
               Name = parent name + the subdivision label. English labels follow WHO Volume 1 / ICD-10 DCR; Thai
               labels follow the subdivision tables printed in the ICD-10-TM 2016 e-book where it has one
               (M site tables, N staining) and are the site's own translation otherwise. Flag thx.
3. Single    - codes added one by one (SINGLE): Thai is the site's translation. Flag thx.

4. Appendix E - codes that are in the Thai DRG code list (table tdrg_dx_mdc, all flagged unacceptable as principal
               diagnosis) but not in the principal-diagnosis table: M99.xx site codes (composed), Z89.xx / Z96.6x /
               K08.80 / U80-U89 (restored from TM 2009), U08.9 / U09.9 (post-2016 WHO additions, SINGLE). The 3-character
               parents U80, U81, U89 come back with them (EXTRA).

4th characters that WHO defines in a subdivision list but our WHO extraction missed (O04.1-O04.9, R87.x, F7x.9)
are added as ordinary WHO codes (flag gen), and broken names noticed on the way are fixed (FIX).

Inputs (not in the repo): the Thai DRG supplement database and the site data before commit a201402.
    python3 scripts/who_icd10/build_tm2016_add.py /path/icd_supplement.db
"""
import json
import os
import re
import sqlite3
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, 'scripts', 'who_icd10', 'tm2016_add.json')

# ---------- subdivision tables ----------
SITE = {  # chapter XIII site codes (ICD-10-TM 2016 e-book p.388)
    '0': ('multiple sites', 'หลายตำแหน่ง'),
    '1': ('shoulder region', 'บริเวณไหล่'),
    '2': ('upper arm', 'ต้นแขน'),
    '3': ('forearm', 'แขนท่อนปลาย'),
    '4': ('hand', 'มือ'),
    '5': ('pelvic region and thigh', 'บริเวณเชิงกรานและต้นขา'),
    '6': ('lower leg', 'ขาท่อนปลาย'),
    '7': ('ankle and foot', 'ข้อเท้าและเท้า'),
    '8': ('other site', 'ตำแหน่งอื่น'),
    '9': ('site unspecified', 'ไม่ระบุตำแหน่ง'),
}
SPINE = {  # before M40 (e-book p.401)
    '0': ('multiple sites in spine', 'หลายตำแหน่งในสันหลัง'),
    '1': ('occipito-atlanto-axial region', 'บริเวณกระดูกท้ายทอย-กระดูกแอตลาส-กระดูกแอกซิส'),
    '2': ('cervical region', 'บริเวณคอ'),
    '3': ('cervicothoracic region', 'บริเวณคอร่วมทรวงอก'),
    '4': ('thoracic region', 'บริเวณทรวงอก'),
    '5': ('thoracolumbar region', 'บริเวณทรวงอกร่วมเอว'),
    '6': ('lumbar region', 'บริเวณเอว'),
    '7': ('lumbosacral region', 'บริเวณเอวร่วมใต้กระเบนเหน็บ'),
    '8': ('sacral and sacrococcygeal region', 'บริเวณใต้กระเบนเหน็บและใต้กระเบนเหน็บร่วมก้นกบ'),
    '9': ('site unspecified', 'ไม่ระบุตำแหน่ง'),
}
KNEE = {  # M23 (e-book p.396)
    '0': ('multiple sites', 'หลายตำแหน่ง'),
    '1': ('anterior cruciate ligament or anterior horn of medial meniscus',
          'เอ็นไขว้เข่าด้านหน้าหรือขาหน้าของหมอนรองเข่าด้านใน'),
    '2': ('posterior cruciate ligament or posterior horn of medial meniscus',
          'เอ็นไขว้เข่าด้านหลังหรือขาหลังของหมอนรองเข่าด้านใน'),
    '3': ('medial collateral ligament or other and unspecified medial meniscus',
          'เอ็นข้างเข่าด้านในหรือส่วนอื่นและที่ไม่ระบุรายละเอียดของหมอนรองเข่าด้านใน'),
    '4': ('lateral collateral ligament or anterior horn of lateral meniscus',
          'เอ็นข้างเข่าด้านนอกหรือขาหน้าของหมอนรองเข่าด้านนอก'),
    '5': ('posterior horn of lateral meniscus', 'ขาหลังของหมอนรองเข่าด้านนอก'),
    '6': ('other and unspecified lateral meniscus', 'ส่วนอื่นและที่ไม่ระบุรายละเอียดของหมอนรองเข่าด้านนอก'),
    '7': ('capsular ligament', 'เอ็นหุ้มข้อเข่า'),
    '9': ('unspecified ligament or unspecified meniscus', 'เอ็นที่ไม่ระบุรายละเอียดหรือหมอนรองเข่าที่ไม่ระบุรายละเอียด'),
}
STAIN = {  # before N00, ICD-10-TM extension (e-book p.421)
    '0': ('IgM staining', 'ย้อมติดสีไอจีเอ็ม'),
    '1': ('IgA staining', 'ย้อมติดสีไอจีเอ'),
    '2': ('IgG staining', 'ย้อมติดสีไอจีจี'),
    '8': ('multiple immunoglobulin staining', 'ย้อมติดสีอิมมูโนโกลบูลินหลายชนิด'),
    '9': ('staining unspecified', 'ไม่ระบุการย้อมสี'),
}
M99 = {  # site of lesion, WHO supplementary subclassification for M99 (e-book p.418; Thai labels cleaned up)
    '0': ('head region', 'บริเวณศีรษะ'),
    '1': ('cervical region', 'บริเวณคอ'),
    '2': ('thoracic region', 'บริเวณทรวงอก'),
    '3': ('lumbar region', 'บริเวณเอว'),
    '4': ('sacral region', 'บริเวณใต้กระเบนเหน็บ'),
    '5': ('pelvic region', 'บริเวณเชิงกราน'),
    '6': ('lower extremity', 'ขา'),
    '7': ('upper extremity', 'แขน'),
    '8': ('rib cage', 'ซี่โครง'),
    '9': ('abdomen and other', 'ท้องและตำแหน่งอื่น'),
}
FRACTURE = {'0': ('closed', 'แบบปิด'), '1': ('open', 'แบบเปิด')}
THORAX = {'0': ('without open wound into thoracic cavity', 'ไม่มีแผลเปิดเข้าสู่ช่องอก'),
          '1': ('with open wound into thoracic cavity', 'มีแผลเปิดเข้าสู่ช่องอก')}

DEMENTIA = {  # F00-F03 (ICD-10 DCR)
    '0': ('without additional symptoms', 'ไม่มีอาการอื่นร่วม'),
    '1': ('other symptoms, predominantly delusional', 'มีอาการอื่นร่วม ส่วนใหญ่เป็นอาการหลงผิด'),
    '2': ('other symptoms, predominantly hallucinatory', 'มีอาการอื่นร่วม ส่วนใหญ่เป็นอาการประสาทหลอน'),
    '3': ('other symptoms, predominantly depressive', 'มีอาการอื่นร่วม ส่วนใหญ่เป็นอาการซึมเศร้า'),
    '4': ('other mixed symptoms', 'มีอาการอื่นแบบผสม'),
}
SUBST = {  # F10-F19, by 4th character (ICD-10 DCR)
    '0': {'0': ('uncomplicated', 'ไม่มีภาวะแทรกซ้อน'),
          '1': ('with trauma or other bodily injury', 'ร่วมกับการบาดเจ็บหรืออันตรายต่อร่างกายแบบอื่น'),
          '2': ('with other medical complications', 'ร่วมกับภาวะแทรกซ้อนทางกายแบบอื่น'),
          '3': ('with delirium', 'ร่วมกับภาวะเพ้อ'),
          '4': ('with perceptual distortions', 'ร่วมกับการรับรู้ผิดเพี้ยน'),
          '5': ('with coma', 'ร่วมกับโคม่า'),
          '6': ('with convulsions', 'ร่วมกับอาการชัก'),
          '7': ('pathological intoxication', 'การเมาแบบผิดปกติ (pathological intoxication)')},
    '2': {'0': ('currently abstinent', 'ปัจจุบันหยุดใช้แล้ว'),
          '1': ('currently abstinent, but in a protected environment',
                'ปัจจุบันหยุดใช้แล้ว แต่อยู่ในสภาพแวดล้อมที่ควบคุมไว้'),
          '2': ('currently on a clinically supervised maintenance or replacement regime [controlled dependence]',
                'ปัจจุบันอยู่ระหว่างใช้ยาคงระดับหรือยาทดแทนภายใต้การดูแลของแพทย์ [การติดที่ควบคุมได้]'),
          '3': ('currently abstinent, but receiving treatment with aversive or blocking drugs',
                'ปัจจุบันหยุดใช้แล้ว แต่ได้รับยาที่ทำให้เกิดอาการไม่พึงประสงค์หรือยาต้านฤทธิ์'),
          '4': ('currently using the substance [active dependence]', 'ปัจจุบันยังใช้สารอยู่ [การติดที่ยังใช้อยู่]'),
          '5': ('continuous use', 'ใช้ต่อเนื่อง'),
          '6': ('episodic use [dipsomania]', 'ใช้เป็นช่วงๆ [dipsomania]')},
    '3': {'0': ('uncomplicated', 'ไม่มีภาวะแทรกซ้อน'), '1': ('with convulsions', 'ร่วมกับอาการชัก')},
    '4': {'0': ('without convulsions', 'ไม่มีอาการชัก'), '1': ('with convulsions', 'ร่วมกับอาการชัก')},
    '5': {'0': ('schizophrenia-like', 'คล้ายโรคจิตเภท'),
          '1': ('predominantly delusional', 'ส่วนใหญ่เป็นอาการหลงผิด'),
          '2': ('predominantly hallucinatory', 'ส่วนใหญ่เป็นอาการประสาทหลอน'),
          '3': ('predominantly polymorphic', 'ส่วนใหญ่มีอาการหลายรูปแบบ'),
          '4': ('predominantly depressive symptoms', 'ส่วนใหญ่เป็นอาการซึมเศร้า'),
          '5': ('predominantly manic symptoms', 'ส่วนใหญ่เป็นอาการแมเนีย'),
          '6': ('mixed', 'แบบผสม')},
    '7': {'0': ('flashbacks', 'อาการย้อนรำลึก (flashbacks)'),
          '1': ('personality or behaviour disorder', 'ความผิดปกติของบุคลิกภาพหรือพฤติกรรม'),
          '2': ('residual affective disorder', 'ความผิดปกติทางอารมณ์ที่หลงเหลืออยู่'),
          '3': ('dementia', 'ภาวะสมองเสื่อม'),
          '4': ('other persisting cognitive impairment', 'ความบกพร่องทางปัญญาแบบอื่นที่คงอยู่'),
          '5': ('late-onset psychotic disorder', 'โรคจิตที่เกิดภายหลัง')},
}
COURSE = {  # F20 (ICD-10 DCR; "including treatment resistant" is the ICD-10-TM wording)
    '0': ('continuous, including treatment resistant', 'เป็นต่อเนื่อง รวมถึงชนิดดื้อต่อการรักษา'),
    '1': ('episodic with progressive deficit', 'เป็นช่วงๆ ร่วมกับความบกพร่องที่เพิ่มขึ้น'),
    '2': ('episodic with stable deficit', 'เป็นช่วงๆ ร่วมกับความบกพร่องที่คงที่'),
    '3': ('episodic remittent', 'เป็นช่วงๆ และหายระหว่างช่วง'),
    '4': ('incomplete remission', 'ทุเลาบางส่วน'),
    '5': ('complete remission', 'ทุเลาสมบูรณ์'),
    '8': ('other', 'แบบอื่น'),
    '9': ('period of observation less than one year', 'ติดตามอาการมาน้อยกว่าหนึ่งปี'),
}
SOMATIC = {'0': ('without somatic syndrome', 'ไม่มีกลุ่มอาการทางกาย'), '1': ('with somatic syndrome', 'มีกลุ่มอาการทางกาย')}
PSYCHOTIC = {'0': ('with mood-congruent psychotic symptoms', 'มีอาการโรคจิตที่สอดคล้องกับอารมณ์'),
             '1': ('with mood-incongruent psychotic symptoms', 'มีอาการโรคจิตที่ไม่สอดคล้องกับอารมณ์')}
F_TABLE = {
    'F06.3': {'0': ('organic manic disorder', 'แมเนียจากโรคทางกาย'),
              '1': ('organic bipolar affective disorder', 'อารมณ์สองขั้วจากโรคทางกาย'),
              '2': ('organic depressive disorder', 'ซึมเศร้าจากโรคทางกาย'),
              '3': ('organic mixed affective disorder', 'อารมณ์แปรปรวนแบบผสมจากโรคทางกาย')},
    'F31.3': SOMATIC, 'F32.0': SOMATIC, 'F32.1': SOMATIC, 'F33.0': SOMATIC, 'F33.1': SOMATIC,
    'F32.3': PSYCHOTIC, 'F33.3': PSYCHOTIC,
    'F38.0': {'0': ('mixed affective episode', 'ช่วงอารมณ์แปรปรวนแบบผสม')},
    'F38.1': {'0': ('recurrent brief depressive disorder', 'โรคซึมเศร้าระยะสั้นที่เป็นซ้ำ')},
    'F40.0': {'0': ('without panic disorder', 'ไม่มีโรคแพนิก'), '1': ('with panic disorder', 'ร่วมกับโรคแพนิก')},
    'F43.2': {'0': ('brief depressive reaction', 'ปฏิกิริยาซึมเศร้าระยะสั้น'),
              '1': ('prolonged depressive reaction', 'ปฏิกิริยาซึมเศร้าระยะยาว'),
              '2': ('mixed anxiety and depressive reaction', 'ปฏิกิริยาวิตกกังวลร่วมกับซึมเศร้า'),
              '3': ('with predominant disturbance of other emotions', 'มีความแปรปรวนของอารมณ์แบบอื่นเป็นหลัก'),
              '4': ('with predominant disturbance of conduct', 'มีความแปรปรวนของความประพฤติเป็นหลัก'),
              '5': ('with mixed disturbance of emotions and conduct', 'มีความแปรปรวนของอารมณ์และความประพฤติร่วมกัน'),
              '8': ('with other specified predominant symptoms', 'มีอาการเด่นแบบอื่นที่ระบุรายละเอียด')},
}

# ---------- codes added one by one (English, Thai) ----------
_IG = ('without gangrene', 'ไม่มีเนื้อตายเน่า')
_WG = ('with gangrene', 'มีเนื้อตายเน่า')
SINGLE = {
    'A92.5': ('Zika virus disease', 'โรคติดเชื้อไวรัสซิกา'),
    'B48.5': ('Pneumocystosis', 'โรคติดเชื้อนิวโมซิสติส'),
    'C12.0': ('Malignant neoplasm of piriform sinus, lateral wall', 'เนื้องอกร้ายของโพรงไพริฟอร์ม ผนังด้านข้าง'),
    'C12.1': ('Malignant neoplasm of piriform sinus, medial wall', 'เนื้องอกร้ายของโพรงไพริฟอร์ม ผนังด้านใน'),
    'C12.2': ('Malignant neoplasm of piriform sinus, apex', 'เนื้องอกร้ายของโพรงไพริฟอร์ม ส่วนยอด'),
    'C12.8': ('Overlapping lesion of piriform sinus', 'รอยโรคคาบเกี่ยวของโพรงไพริฟอร์ม'),
    'C12.9': ('Malignant neoplasm of piriform sinus, unspecified', 'เนื้องอกร้ายของโพรงไพริฟอร์ม ไม่ระบุรายละเอียด'),
    'D18.07': ('Haemangioma, multiple sites', 'เนื้องอกไม่ร้ายของหลอดเลือด หลายตำแหน่ง'),
    'E23.00': ('Hypogonadotropic hypogonadism', 'ภาวะต่อมเพศทำงานน้อยจากฮอร์โมนกระตุ้นต่อมเพศต่ำ'),
    'E23.01': ('Idiopathic growth hormone deficiency', 'ภาวะขาดฮอร์โมนการเจริญเติบโตโดยไม่ทราบสาเหตุ'),
    'E23.02': ('Isolated deficiency of adrenocorticotropic hormone [ACTH]',
               'ภาวะขาดฮอร์โมนกระตุ้นต่อมหมวกไต [ACTH] เพียงชนิดเดียว'),
    'E23.03': ('Isolated deficiency of thyroid-stimulating hormone [TSH]',
               'ภาวะขาดฮอร์โมนกระตุ้นต่อมไทรอยด์ [TSH] เพียงชนิดเดียว'),
    'E23.04': ('Necrosis of pituitary gland (postpartum)', 'เนื้อตายของต่อมใต้สมอง (หลังคลอด)'),
    'E23.05': ('Panhypopituitarism', 'ต่อมใต้สมองทำงานน้อยทุกฮอร์โมน'),
    'E23.06': ('Partial deficiency of anterior pituitary hormone other than isolated hormone deficiency',
               'ภาวะขาดฮอร์โมนต่อมใต้สมองส่วนหน้าบางส่วน ที่ไม่ใช่การขาดฮอร์โมนชนิดเดียว'),
    'E23.08': ('Other hypopituitarism', 'ต่อมใต้สมองทำงานน้อยแบบอื่น'),
    'E23.09': ('Hypopituitarism, unspecified', 'ต่อมใต้สมองทำงานน้อย ไม่ระบุรายละเอียด'),
    'E88.4': ('Metabolic syndrome', 'กลุ่มอาการเมตาบอลิก'),
    'G62.3': ('Crow-Fukase syndrome [POEMS syndrome]', 'กลุ่มอาการโครว์-ฟุกาเสะ [กลุ่มอาการ POEMS]'),
    'G83.6': ('Upper motor neuron facial paralysis', 'อัมพาตใบหน้าจากเซลล์ประสาทสั่งการส่วนบน'),
    'G90.5': ('Complex regional pain syndrome type I', 'กลุ่มอาการปวดเฉพาะที่แบบซับซ้อน ชนิดที่ 1'),
    'G90.6': ('Complex regional pain syndrome type II', 'กลุ่มอาการปวดเฉพาะที่แบบซับซ้อน ชนิดที่ 2'),
    'G90.7': ('Complex regional pain syndrome, other and unspecified',
              'กลุ่มอาการปวดเฉพาะที่แบบซับซ้อน แบบอื่นและที่ไม่ระบุรายละเอียด'),
    'G94.3': ('Encephalopathy in diseases classified elsewhere', 'โรคสมองในโรคที่จำแนกไว้ที่อื่น'),
    'I70.00': ('Atherosclerosis of aorta, ' + _IG[0], 'หลอดเลือดแดงเอออร์ตาแข็ง ' + _IG[1]),
    'I70.01': ('Atherosclerosis of aorta, ' + _WG[0], 'หลอดเลือดแดงเอออร์ตาแข็ง ' + _WG[1]),
    'I70.10': ('Atherosclerosis of renal artery, ' + _IG[0], 'หลอดเลือดแดงไตแข็ง ' + _IG[1]),
    'I70.11': ('Atherosclerosis of renal artery, ' + _WG[0], 'หลอดเลือดแดงไตแข็ง ' + _WG[1]),
    'I70.200': ('Atherosclerosis of arteries of upper extremities, ' + _IG[0], 'หลอดเลือดแดงของแขนแข็ง ' + _IG[1]),
    'I70.201': ('Atherosclerosis of arteries of lower extremities, ' + _IG[0], 'หลอดเลือดแดงของขาแข็ง ' + _IG[1]),
    'I70.202': ('Atherosclerosis of arteries of both upper and lower extremities, ' + _IG[0],
                'หลอดเลือดแดงของทั้งแขนและขาแข็ง ' + _IG[1]),
    'I70.209': ('Atherosclerosis of arteries of extremities, unspecified, ' + _IG[0],
                'หลอดเลือดแดงของแขนขาแข็ง ไม่ระบุตำแหน่ง ' + _IG[1]),
    'I70.210': ('Atherosclerosis of arteries of upper extremities, ' + _WG[0], 'หลอดเลือดแดงของแขนแข็ง ' + _WG[1]),
    'I70.211': ('Atherosclerosis of arteries of lower extremities, ' + _WG[0], 'หลอดเลือดแดงของขาแข็ง ' + _WG[1]),
    'I70.212': ('Atherosclerosis of arteries of both upper and lower extremities, ' + _WG[0],
                'หลอดเลือดแดงของทั้งแขนและขาแข็ง ' + _WG[1]),
    'I70.219': ('Atherosclerosis of arteries of extremities, unspecified, ' + _WG[0],
                'หลอดเลือดแดงของแขนขาแข็ง ไม่ระบุตำแหน่ง ' + _WG[1]),
    'I70.30': ('Atherosclerosis of carotid artery, ' + _IG[0], 'หลอดเลือดแดงคาโรติดแข็ง ' + _IG[1]),
    'I70.31': ('Atherosclerosis of carotid artery, ' + _WG[0], 'หลอดเลือดแดงคาโรติดแข็ง ' + _WG[1]),
    'I70.80': ('Atherosclerosis of other arteries, ' + _IG[0], 'หลอดเลือดแดงอื่นแข็ง ' + _IG[1]),
    'I70.81': ('Atherosclerosis of other arteries, ' + _WG[0], 'หลอดเลือดแดงอื่นแข็ง ' + _WG[1]),
    'I70.90': ('Generalized and unspecified atherosclerosis, ' + _IG[0],
               'หลอดเลือดแดงแข็งทั่วไปและที่ไม่ระบุรายละเอียด ' + _IG[1]),
    'I70.91': ('Generalized and unspecified atherosclerosis, ' + _WG[0],
               'หลอดเลือดแดงแข็งทั่วไปและที่ไม่ระบุรายละเอียด ' + _WG[1]),
    'I86.40': ('Gastric varices with bleeding', 'หลอดเลือดขอดที่กระเพาะอาหาร มีเลือดออก'),
    'I86.49': ('Gastric varices without bleeding', 'หลอดเลือดขอดที่กระเพาะอาหาร ไม่มีเลือดออก'),
    'J39.4': ('Upper airway resistance syndrome', 'กลุ่มอาการแรงต้านทางเดินหายใจส่วนบนสูง'),
    'J98.7': ('Respiratory infections, not elsewhere classified', 'การติดเชื้อของระบบหายใจ มิได้จำแนกไว้ที่ใด'),
    'K08.83': ('Alveolar (process) cleft', 'ช่องโหว่ของสันกระดูกเบ้าฟัน'),
    'K14.82': ('Atrophy of tongue', 'ลิ้นฝ่อ'),
    'K58.1': ('Irritable bowel syndrome with predominant diarrhoea',
              'กลุ่มอาการลำไส้ไวเกินต่อการกระตุ้นที่มีท้องร่วงเป็นหลัก'),
    'K58.2': ('Irritable bowel syndrome with predominant constipation',
              'กลุ่มอาการลำไส้ไวเกินต่อการกระตุ้นที่มีท้องผูกเป็นหลัก'),
    'K58.3': ('Irritable bowel syndrome with mixed bowel habits',
              'กลุ่มอาการลำไส้ไวเกินต่อการกระตุ้นที่มีท้องร่วงและท้องผูกสลับกัน'),
    'K58.8': ('Other and unspecified irritable bowel syndrome',
              'กลุ่มอาการลำไส้ไวเกินต่อการกระตุ้นแบบอื่นและที่ไม่ระบุรายละเอียด'),
    'K92.3': ('Lower gastrointestinal haemorrhage, unspecified', 'เลือดออกในทางเดินอาหารส่วนล่าง ไม่ระบุรายละเอียด'),
    'P35.4': ('Congenital Zika virus disease', 'โรคติดเชื้อไวรัสซิกาแต่กำเนิด'),
    'R00.3': ('Pulseless electrical activity, not elsewhere classified',
              'ภาวะหัวใจมีคลื่นไฟฟ้าแต่คลำชีพจรไม่ได้ มิได้จำแนกไว้ที่ใด'),
    'T76': ('Unspecified effects of external causes', 'ผลของสาเหตุภายนอกที่ไม่ระบุรายละเอียด'),
    'U10': ('Multisystem inflammatory syndrome associated with COVID-19',
            'กลุ่มอาการอักเสบหลายระบบที่สัมพันธ์กับโควิด-19'),
    'U10.9': ('Multisystem inflammatory syndrome associated with COVID-19, unspecified',
              'กลุ่มอาการอักเสบหลายระบบที่สัมพันธ์กับโควิด-19 ไม่ระบุรายละเอียด'),
    'F61.0': ('Mixed personality disorders', 'ความผิดปกติทางบุคลิกภาพแบบผสม'),
    'F61.1': ('Troublesome personality changes', 'การเปลี่ยนแปลงบุคลิกภาพที่ก่อปัญหา'),
    'M62.7': ('Rhabdomyolysis', 'ภาวะกล้ามเนื้อลายสลาย'),
    'M75.6': ('Tear of labrum of degenerative shoulder joint', 'การฉีกขาดของแลบรัมในข้อไหล่ที่เสื่อม'),
    'N87.3': ('High-grade squamous intraepithelial lesion [HSIL], so stated',
              'รอยโรคในเยื่อบุผิวชนิดสความัสระดับสูง [HSIL] ที่ระบุไว้ชัดเจน'),
}
for _p, _e, _t in (('J96.0', 'Acute respiratory failure', 'การหายใจล้มเหลวเฉียบพลัน'),
                   ('J96.1', 'Chronic respiratory failure', 'การหายใจล้มเหลวเรื้อรัง'),
                   ('J96.9', 'Respiratory failure, unspecified', 'การหายใจล้มเหลว ไม่ระบุรายละเอียด')):
    SINGLE[_p + '0'] = (_e + ', type I [hypoxic]', _t + ' ชนิดที่ 1 [ออกซิเจนในเลือดต่ำ]')
    SINGLE[_p + '1'] = (_e + ', type II [hypercapnic]', _t + ' ชนิดที่ 2 [คาร์บอนไดออกไซด์ในเลือดสูง]')
    SINGLE[_p + '9'] = (_e + ', type unspecified', _t + ' ไม่ระบุชนิด')
SINGLE.update({
    'U08': ('Personal history of COVID-19', 'ประวัติส่วนตัวของโควิด-19'),
    'U08.9': ('Personal history of COVID-19, unspecified', 'ประวัติส่วนตัวของโควิด-19 ไม่ระบุรายละเอียด'),
    'U09': ('Post COVID-19 condition', 'ภาวะหลังโควิด-19'),
    'U09.9': ('Post COVID-19 condition, unspecified', 'ภาวะหลังโควิด-19 ไม่ระบุรายละเอียด'),
})
# 3-character parents of Appendix E codes, restored from TM 2009 (WHO-deleted U80-U89 resistance categories)
EXTRA = ('U80', 'U81', 'U89')
DAGGER = {'B48.5': '†', 'G94.3': '*'}

# restored TM 2009 records whose 2016 meaning differs
RENAME = {
    'I70.20': ('Atherosclerosis of arteries of extremities, without gangrene', 'หลอดเลือดแดงของแขนขาแข็ง ไม่มีเนื้อตายเน่า'),
    'I70.21': ('Atherosclerosis of arteries of extremities, with gangrene', 'หลอดเลือดแดงของแขนขาแข็ง มีเนื้อตายเน่า'),
    'S36.91': ('Injury of unspecified intra-abdominal organ with open wound into cavity',
               'การบาดเจ็บที่อวัยวะที่ไม่ระบุรายละเอียดในช่องท้องร่วมกับมีแผลเปิดเข้าสู่ช่องท้อง'),
}
RENAME.update({  # Z89 names of the TM 2009 records that were mistranslated or mistyped
    'Z89.44': ('Loss of tarsal, Pirogoff amputation, postoperative or acquired',
               'การสูญเสียกระดูกข้อเท้า ถูกตัดแบบพีโรกอฟ จากการผ่าตัดหรือเหตุอื่น'),
    'Z89.61': ('Loss of leg above knee, hemipelvectomy, postoperative or acquired',
               'การสูญเสียขาเหนือระดับเข่า แบบตัดครึ่งเชิงกราน จากการผ่าตัดหรือเหตุอื่น'),
    'Z89.62': ('Loss of leg above knee, hindquarter, postoperative or acquired',
               'การสูญเสียขาเหนือระดับเข่า แบบฮินด์ควอเตอร์ (ตัดขาพร้อมครึ่งเชิงกราน) จากการผ่าตัดหรือเหตุอื่น'),
    'Z89.63': ('Loss of leg above knee, hip disarticulation, postoperative or acquired',
               'การสูญเสียขาเหนือระดับเข่า ข้อสะโพกหลุดจากกัน จากการผ่าตัดหรือเหตุอื่น'),
})
# inclusion notes of those records (English typo, Thai wording)
NOTE_FIX = {
    'Z89.61': (['Amputation above knee, hemipelvectomy, postoperative or acquired'],
               ['ขาเหนือระดับเข่าถูกตัด แบบตัดครึ่งเชิงกราน จากการผ่าตัดหรือเหตุอื่น']),
    'Z89.62': (['Amputation above knee, hindquarter, postoperative or acquired'],
               ['ขาเหนือระดับเข่าถูกตัด แบบฮินด์ควอเตอร์ จากการผ่าตัดหรือเหตุอื่น']),
}
# restored TM 2009 records whose English name or notes are scanning debris (not translated: no thx)
EN_FIX = {'U89.9': 'Agent resistant to unspecified antibiotic'}
NOTES_DROP = {'U89.9'}  # holds the ICD-O morphology preface that the old extraction attached to it
# TM 2009 codes that ICD-10-TM 2016 reuses as site codes: built like their siblings instead
RECOMPOSE = {'M89.80', 'M89.88'}
# broken names already on the site
FIX = {
    'I70.0': {'th': 'หลอดเลือดแดงเอออร์ตาแข็ง'},
    'I70.8': {'th': 'หลอดเลือดแดงอื่นแข็ง'},
    'K14.8': {'th': 'โรคอื่นของลิ้น'},
}
for _c in ('F70', 'F71', 'F72', 'F73', 'F78', 'F79'):
    FIX[_c + '.8'] = {'en': None, 'th': None}  # filled in below from the current text (cut at ".9")


def lower1(s):
    return s if s[:2].isupper() or s[:3] in ('IgM', 'IgA', 'IgG') else s[:1].lower() + s[1:]


def label_for(c, parent):
    """(en_label, th_label, kind) for an optional subdivision, or None."""
    d = c[-1]
    ch, cat = c[0], int(c[1:3])
    if ch == 'M' and (len(c) == 6 or cat == 45 and len(c) == 5):  # M45: site code is the 4th character
        t = KNEE if cat == 23 else SPINE if 40 <= cat <= 54 else M99 if cat == 99 else SITE
        return t.get(d) + ('opt',) if d in t else None
    if ch == 'S' and len(c) == 6:
        t = THORAX if c.startswith('S26') else FRACTURE
        return t.get(d) + ('opt',) if d in t else None
    if ch == 'N' and len(c) == 6 and cat <= 7:
        return STAIN.get(d) + ('tm',) if d in STAIN else None
    if ch == 'F':
        p4 = c[:5]
        if cat <= 2 and len(c) == 6 or c[:4] == 'F03.' and len(c) == 5:
            return DEMENTIA[d] + ('tm',) if d in DEMENTIA else None
        if 10 <= cat <= 19 and len(c) == 6:
            t = SUBST.get(c[4], {})
            return t[d] + ('tm',) if d in t else None
        if cat == 20 and len(c) == 6:
            return COURSE[d] + ('tm',) if d in COURSE else None
        if p4 in F_TABLE and len(c) == 6:
            return F_TABLE[p4][d] + ('tm',) if d in F_TABLE[p4] else None
    return None


def main(supp):
    cur = json.load(open(os.path.join(ROOT, 'web/data/icd10/codes.json'), encoding='utf8'))
    # re-runnable on data that already has the merge applied: codes this script added are not "on the site" yet
    prev = {r['c'] for r in json.load(open(OUT, encoding='utf8'))['codes']} if os.path.exists(OUT) else set()
    site = {x['c']: x for x in cur['codes'] if not x.get('tm16') and x['c'] not in prev}
    pre_txt = subprocess.run(['git', 'show', 'a201402^:web/data/icd10/codes.json'], cwd=ROOT,
                             capture_output=True, check=True).stdout
    pre = {x['c']: x for x in json.loads(pre_txt)['codes']}
    db = sqlite3.connect(supp)
    tm16 = {}
    appx = {c for c, in db.execute('select code_dot from tdrg_dx_mdc')}
    for code, desc in db.execute('select code_dot, description from tdrg_pdx_assign order by code_dot'):
        tm16.setdefault(code, desc)

    # names fixed first, so composed children use them
    for c, f in FIX.items():
        if c[:2] == 'F7':
            en, th = site[c]['en'], site[c]['th']
            f['en'] = en.split(' .9')[0]
            f['th'] = re.sub(r'\s*\.9$', '', th).replace('อื่นไม่ระบุว่ามีข้อบกพร่องทางพฤติกรรม', 'อื่น')
    names = {c: dict(en=x['en'], th=x['th']) for c, x in site.items()}
    for c, f in FIX.items():
        names[c].update(f)

    want = sorted({c for c in tm16 if c not in site} | {c for c in SINGLE if c not in site}
                  | {c for c in appx if c not in site} | {c for c in EXTRA if c not in site})
    out, skipped = [], []
    # WHO 4th characters missed by the subdivision-list extraction (named like their siblings)
    gen_from = {'O04': 'O03', 'R87': 'R83'}
    for c in want:
        rec = {'c': c}
        if c[:3] in gen_from and len(c) == 5:
            src = names.get(gen_from[c[:3]] + c[3:])
            sp, tp = names[gen_from[c[:3]]], names[c[:3]]
            rec.update(en=tp['en'] + src['en'][len(sp['en']):], th=tp['th'] + src['th'][len(sp['th']):], gen=True)
        elif c[:2] == 'F7' and c.endswith('.9') and c[:3] in names:
            p = names[c[:3]]
            rec.update(en=p['en'] + ', without mention of impairment of behaviour',
                       th=p['th'] + ' ไม่ได้ระบุถึงความบกพร่องของพฤติกรรม', gen=True)
        elif c in pre and c not in SINGLE and c not in RECOMPOSE:
            x = pre[c]
            rec.update({k: v for k, v in x.items() if k in ('en', 'th', 'notes', 'da', 'who_del', 'rep')})
            rec['tm16'] = 1
            if c in EN_FIX:
                rec['en'] = EN_FIX[c]
            if c in NOTES_DROP:
                rec.pop('notes', None)
            if c in NOTE_FIX:
                for n in rec['notes']:
                    n['en'], n['th'] = NOTE_FIX[c]
            if c in RENAME:
                rec['en'], rec['th'] = RENAME[c]
                rec['thx'] = 1
        elif c in SINGLE:
            rec['en'], rec['th'] = SINGLE[c]
            rec.update(tm16=1, thx=1)
            if c in DAGGER:
                rec['da'] = DAGGER[c]
        else:
            parent = c[:-1].rstrip('.')
            lab = label_for(c, parent)
            pn = names.get(parent)
            if not lab or not pn:
                skipped.append((c, tm16.get(c)))
                continue
            rec['en'] = pn['en'] + ', ' + lower1(lab[0])
            rec['th'] = pn['th'] + ' ' + lab[1]
            rec.update(tm16=1, thx=1, cmp=1)
            if lab[2] == 'opt':
                rec['opt'] = 1
        names[c] = dict(en=rec['en'], th=rec['th'])
        out.append(rec)

    doc = {
        'about': 'ICD-10-TM 2016 codes (Thai DRG principal-diagnosis list) missing from the WHO 2016 data. '
                 'Built by build_tm2016_add.py, merged by add_tm2016.py.',
        'fix': FIX,
        'codes': out,
    }
    with open(OUT, 'w', encoding='utf8') as f:
        json.dump(doc, f, ensure_ascii=False, indent=0, separators=(',', ':'))
        f.write('\n')
    kinds = {}
    for r in out:
        k = 'gen' if r.get('gen') else 'restored' if r['c'] in pre and not r.get('thx') or r['c'] in RENAME else \
            'single' if r['c'] in SINGLE else 'opt' if r.get('opt') else 'tm'
        kinds[k] = kinds.get(k, 0) + 1
    print(f'{OUT}: {len(out)} codes {kinds}; fixes {len(FIX)}; skipped {len(skipped)}')
    for s in skipped[:40]:
        print('  skipped', *s)


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '/home/claude/supp/icd_supplement.db')
