# plan-23: สรุปงานรอบนี้ (ต่อจาก plan-22)

สร้างจากบทสนทนาโดยตรง ไม่ได้ตรวจกับไฟล์จริง รายการ "ยืนยันแล้ว" มาจากที่คุณแจ้งผลเท่านั้น

## 1. สถานะ release

- **เสร็จ:** comment/log.info/i18n review ครบทุกไฟล์ (§2 ของ plan-22), readme หลัก, buildVars.py (คำอธิบาย), changelog.md (`## 2026.10.1 - initial release`)
- **ทิ้งเป็น known issue:** ทดสอบกับบัญชีอื่นไม่ได้ (block list, chat availability, chat support check, Mark all read กับบัญชีใหญ่), status bar Home เพี้ยนแบบสุ่ม, smoke test บัญชีใหม่
- **ค้างก่อน build:** ดูหัวข้อ 6

## 2. ฟีเจอร์และบั๊กที่ทำรอบนี้ (ยืนยันว่า patch และทดสอบผ่านตามที่คุณแจ้ง)

- starter pack: Follow everyone (แก้ `follow_actor`; สาเหตุเดิมที่รอบก่อนไม่ติดยังอธิบายไม่ได้)
- rename แท็บ: บันทึกให้ทุก temp tab, restore ชื่อ, thread ไม่ถูกทับตอน F5
- status bar ซ้อนชื่อ ("Following of Following of me") แก้แล้ว
- แท็บ **People** (Following/Followers/Muted/Blocked/Subscriptions) + Open in new tab ทุกรายการ, ตัด 3 แท็บใน Settings แล้ว
- การประกาศผลหลังเมนูใช้ `_announce_now`
- รายการว่าง: ซ่อนปุ่ม + ย้ายโฟกัสทุกแท็บ
- URL ที่ถูกย่อ: ขยายจาก facet (chat, โพสต์, thread)
- **tray icon** (ใหม่): tooltip ชื่อเดียว, ถอด-เพิ่มไอคอนเมื่อข้อความเปลี่ยน, คืนโฟกัสเมื่อโฟกัสอยู่ที่ไอคอนตอนถูกถอด (ลองซ้ำทุก 20 ms), ปุ่มเปิด Windows taskbar settings
- **คำสั่งอ่าน unread ทุกแท็บ** (ไม่มีคีย์ลัดเริ่มต้น; พูด "NVSky unread: ..." เฉพาะแท็บที่ unread > 0)

## 3. ยังไม่ยืนยันว่าลงสำเร็จ (ตรวจก่อนปล่อย)

patch ชุด tray หลายรอบเกี่ยวกัน ผมไม่รู้ว่าไฟล์จริงของคุณอยู่สถานะไหน ให้ตรวจตามนี้:

- **tray.py** เป็นฉบับเต็มล่าสุด (มี `RESTORE_INTERVAL_MS = 20`, `set_counts(counts, per_tab=False)`, `category_labels`, ไม่มี log TEMPORARY)
- **db.py:** `get_tray_enabled/set_...`, `get_tray_categories/set_...`, `get_tray_per_tab/set_...`
- **settings.py (Display):** checkbox ไอคอน, checklist 3 แท็บ, combobox "Icon text", ปุ่ม taskbar, ซ่อน/ปิดทั้งหมดตาม checkbox
- **`__init__.py`:** `_trayCounts`, `_refreshTray` ส่ง `per_tab`, เรียกจาก bg sync ของ home/notifications/chat, Jetstream, สลับบัญชี, `script_readUnread`
- **feedWindow/chatWindow:** hook `refresh_tray()` ใน status bar ของ Home/Notifications/Chat/ห้องที่แยกแท็บ
- **เมนูคลิกขวา:** "NVSky &Settings..."

## 4. การตัดสินใจดีไซน์ (บันทึกไว้กันลืม)

- tooltip: โหมดเริ่มต้น "Total unread" (`NVSky: 5 unread`), อีกโหมดรายแท็บ (`NVSky: Home 3, Noti 2, Chat 1`), หมวด 0 ไม่แสดง, 99+ เฉพาะโหมดรายแท็บ, เกิน 127 ตัวอักษรย่อเป็นยอดรวม (ตัวเลข 127 มาจากความจำ ยังไม่ได้ตรวจ)
- ชื่อ "Noti" แทน "Notif" ตามคุณ (ให้ฟังเสียงอ่านก่อน)
- Lists ไม่นับใน tray; Chat นับรวมทุกห้อง
- ห้ามใช้ timer/หน่วงเวลากับการอัปเดตไอคอน (ทำให้แย่ลง); ห้ามแก้หน่วยความจำ Explorer
- ข้อจำกัดที่ยอมรับ: ไอคอนที่ถูกเพิ่มใหม่ไปอยู่ลำดับแรก; ถ้าโฟกัสอยู่ที่ไอคอนตอนอัปเดตอาจได้ยินชื่อไอคอนอื่นสั้น ๆ

## 6. งานค้าง / ต้องตัดสิน

1. **readme (แก้ในแชทหน้า):** ลง patch ชุดล่าสุด (1.1, 1.2) ก่อน ผมสันนิษฐานว่า patch ก่อนหน้าไม่ได้ลงจริง เพราะหัวข้อ "Notification area icon" ไม่อยู่ในไฟล์ ต้องตรวจย่อหน้า "Read the unread count of every open NVSky tab" ด้วย (คำว่า "see below" อาจต้องชี้หัวข้อจริง)
2. **heading ของ Settings:** คุณอยากให้ทุกแท็บเป็น heading ของตัวเอง ต้องเห็นส่วน `## Settings` ทั้งส่วนก่อนจึงเขียน patch ได้
3. **ข้อความ known issue** เรื่อง tray: ตรวจว่าตรงกับพฤติกรรมสุดท้าย (ตัวที่ผมให้ไว้ใน 1.2 ล่าสุดตรงแล้ว)
4. **ฟัง "Noti"** ว่า NVDA อ่านชัดไหม
5. **รอบเช็กสุดท้ายก่อนปล่อย:** (ก) ลบ `debug_dumps/` และไฟล์ `*_diag_*.json` ใน package (ข) รัน `scripts/sync_changelog.py` แล้วเปิด buildVars.py ดูว่า block changelog ไม่ใช่ placeholder (ค) build แล้วติดตั้งบน profile NVDA สะอาด (ง) soundpack ที่มีใบอนุญาตแจกจ่ายได้ พร้อมเครดิตใน readme
6. **Diagnostics tab (hidden, dev-only):** ออกแบบไว้แล้ว (ค่าคงที่ `DIAGNOSTICS_ENABLED = False`, ข้อความอังกฤษล้วนไม่ผ่าน `_()`, Run all + Copy, อ่านอย่างเดียวเป็นหลัก, ไม่รั่ว token) ตกลงว่าทำหลัง release แรก  // เปลี่ยนใจใช้รูปแบบใหม่ จะแจ้งภายหลัง มีต้นแบบจาก NVTweet
7. **ตรวจ patch ก่อนหน้าที่ไม่เคยยืนยัน:** facets_json ว่างในโพสต์ typed model อาจทำให้ Alt+U ไม่เจอคนที่ถูก mention (ยังไม่เจอเคสจริง; ไม่ใส่ readme)

## 7. ลำดับที่เสนอในแชทหน้า

1. แปะ `## Settings` ทั้งส่วน + ผลค้น "unread count of every open" ใน readme
2. ผมส่ง readme patch ชุดเดียวที่ตรงกับไฟล์จริง
3. ตรวจรายการข้อ 3 (โค้ด tray) ด้วยการแปะ tray.py และส่วนที่เกี่ยวของ `__init__.py` ถ้าไม่แน่ใจ
4. รอบเช็กสุดท้ายข้อ 5 แล้วปล่อย