# ทดสอบคุณภาพการค้นหา (search regression)

ชุดคำค้น 101 รายการใน `queries.json` (รหัส, ตัวย่อ, อังกฤษ, ไทย, ผสม, พิมพ์ผิด, TM16) รันผ่านฟังก์ชันค้นหาของหน้าเว็บจริง (`window.ICDAPP`) ใน Chromium แบบ headless
แล้วเทียบอันดับของรหัสที่ถูกต้อง (`ok`; ลงท้าย `*` = รหัสนั้นหรือรหัสลูก) กับ `baseline.json`

- อันดับของคำค้นใดแย่ลงหรือหายไปจากผลลัพธ์ -> ล้มเหลว (exit 1)
- อันดับดีขึ้น -> แสดงเป็นหมายเหตุ (IMPROVED) ไม่ล้มเหลว

## วิธีรัน

```
npm ci
npx playwright install --with-deps chromium   # ครั้งแรกเท่านั้น
node tests/search/run_search_test.js
```

สคริปต์เปิดเซิร์ฟเวอร์ static ชั่วคราวสำหรับ `web/` เอง (ใช้ `WEB_DIR=...` เพื่อชี้โฟลเดอร์อื่น) ใช้เวลาไม่กี่วินาที
GitHub Actions รันอัตโนมัติทุก push (job `search-test` ใน `.github/workflows/check.yml`)

## อัปเดต baseline

เมื่อการแก้ไขที่ตั้งใจทำให้ผลดีขึ้น (หรือเพิ่ม/แก้คำค้นใน `queries.json`):

```
node tests/search/run_search_test.js --update
git add tests/search/baseline.json
```

ตรวจ diff ของ `baseline.json` ก่อน commit ว่าเปลี่ยนเฉพาะรายการที่ตั้งใจ อย่าอัปเดตเพื่อให้การถดถอยผ่าน
