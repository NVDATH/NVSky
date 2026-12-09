# plan-27: NVSky รีดประสิทธิภาพภาพรวม (สรุปส่งต่อแชตถัดไป)

ต่อจาก plan-26 ใช้ต่อได้โดยไม่ต้องอัปโหลดอะไรนอกจากซอร์สล่าสุด ซอร์สชุดใน project (`NVSky-26.md`) เก่าแล้ว ไม่มี patch virtual list ขอซอร์สล่าสุดทั้งชุดจากผู้ใช้ก่อนเริ่ม ผู้ใช้ตกลงแล้วว่าสคริปต์ตรวจ/เก็บกวาดไม่ต้องดูแลต่อ ให้ตรวจจากซอร์สโดยตรง

## 0. ข้อตกลงที่ใช้กับงานนี้

- วัดก่อนแก้ทุกข้อ (debug-first): ใส่ `log.info` ชั่วคราวรูปแบบ `NVSky: TEMP ...` ให้ผู้ใช้ส่งบรรทัดกลับมา แล้วค่อยตัดสินใจ
- ผู้ใช้สำรองไฟล์ก่อนลง patch และใช้ไฟล์สำรองคืนแทน reverse patch ไม่ต้องทำ patch ย้อนกลับ
- patch รูปแบบเดิม (old_str/new_str หนึ่งคู่ต่อหนึ่ง fence, หัวข้อ `PATCH N/Total — ไฟล์ — ชื่อ`) ตรวจ `old_str` กับซอร์สก่อนส่งเสมอ ผมไม่มี wxPython/NVDA จึงทดสอบตรรกะด้วยของจำลองได้เท่านั้น ต้องบอกผู้ใช้ตรง ๆ
- ผู้ใช้ไม่ชอบให้สรุปงานค้างซ้ำท้ายคำตอบ ให้รายงานผลแล้วหยุด

## 1. สถานะที่ยืนยันแล้ว

**ลงแล้ว (ผู้ใช้ยืนยัน):** `patches-virtual-1.md` (16 patch) และ `patches-virtual-2.md` (14 patch)
- เป็น virtual list (`wx.LC_VIRTUAL`, คลาส `_VirtualPostList`, สวิตช์ `VIRTUAL_LIST` ใน `FeedListMixin`) ที่: Home, Notifications, Saved, Likes, user timeline, feed/search preview, ไทม์ไลน์ในแท็บ Lists, แท็บลิสต์ที่เปิดแยก
- ตั้งใจให้เป็นลิสต์ปกติ: Explore, Thread, Quotes (เล็กและไม่โต)
- การทดสอบมือของผู้ใช้หลังลง set 1 (Home): ไม่พบปัญหา และรู้สึกเลื่อนลื่นขึ้น หัวข้อที่ผู้ใช้ยังไม่ได้ทดสอบ: Clear cache (Ctrl+Delete) ในแท็บ virtual, Ctrl+A กับการทำงานหลายโพสต์ในแท็บอื่น ผลมือหลังลง set 2 ผู้ใช้ยังไม่ได้รายงานละเอียด อย่าอ้างว่าทดสอบแล้ว

**ผลวัด (ค่าเฉลี่ย 3 ครั้งต่อชุด):**

| | ก่อน (864 แถว) | หลัง set 1 (868) | หลัง set 2 (996) |
|---|---|---|---|
| ลิสต์ Home | 0.130 s | 0.009 s | 0.004 s |
| ลิสต์ Notifications | 0.011 s (87) | 0.018 s (87, ยังไม่ virtual) | 0.002 s (95) |
| ลิสต์ Lists | 0.009 s (64) | 0.009 s | 0.001 s (66) |
| เวลาสร้างแท็บรวมตอนเปิดหน้าต่าง | 0.291 s | 0.188 s | 0.132 s |
| ส่วนที่เหลือของการเปิด (show ฯลฯ) | 0.04 s | 0.04 s | 0.03 s |

อ่านผล: ลิสต์ไม่ใช่คอขวดอีกแล้ว (ผลรวมของลิสต์ที่ log ไว้ < 0.01 s, อ่าน DB ประมาณ 0.01 s)

**ค่าที่ยังคงอยู่ในโค้ด (ต้องถอดก่อน release):** patch TEMP 3 ตัวจาก set 1: `import time` ใน `feedWindow.py`, `log.info` ใน `FeedListMixin._loadFromCache`, `log.info` ใน `GlobalPlugin._openMainWindow` (`__init__.py`) ถ้าจะวัดต่อให้คงไว้

## 2. ข้อค้นพบที่ยืนยันแล้ว (ใช้เป็นฐานของแผน)

**2.1 เวลาที่เหลือตอนเปิดหน้าต่างไม่ใช่ลิสต์**
ประมาณ 0.11 s ของ 0.132 s อยู่นอกลิสต์ จากเวลาในบรรทัด log: Notifications โหลดเสร็จ 07:56:05.355, Lists โหลด 07:56:05.432 ห่างกันประมาณ 0.077 s ซึ่งเป็นการสร้างแท็บ Explore + Chat (และ Saved/Likes ถ้าเปิด) ตามลำดับใน `_buildTabs` ข้อนี้เป็นการอนุมานจากเวลาใน log ยังไม่ได้วัดต่อแท็บ

**2.2 ทุกครั้งที่เรียก `get_client_for_active_account()` มีการเรียกเครือข่ายเพิ่ม (อ่านซอร์สจริง ไม่ใช่เดา)**
ใน atproto 0.0.73 `Client.login(session_string=...)` เรียก `_fetch_bsky_profile` (`app.bsky.actor.getProfile`) เสมอ เว้นแต่ส่ง `fetch_bsky_profile=False` `_client_from_cached_session` ใน `client.py` เรียก `login(session_string=...)` ด้วยค่าตั้งต้น จึงทุกการเรียก = สร้าง client ใหม่ (httpx) + 1 round trip ก่อนจะทำงานจริง ฟังก์ชันนี้ถูกเรียก 93 จุดในโค้ด (ทุก action, F5, sync, และ Jetstream ต่อทุกอีเวนต์) ขนาดของผลยังไม่ได้วัด
- `client.me` ถูกใช้: `client.me.did` 19 ที่ใน `client.py` กับ 2 ที่ใน `diagnostics.py` และ `getattr(client.me, "did", None)` ในตัวเช็กเซสชัน ดังนั้นถ้าข้ามการดึงโปรไฟล์ ต้องตั้ง `client.me` เองเป็นอ็อบเจ็กต์ที่มี `did` และ `handle`

## 3. งานเรียงตามความคุ้ม (ทุกข้อวัดก่อน)

**A. เวลาได้มา client (น่าจะคุ้มที่สุด เพราะกระทบทุก action)**
- วัด: `log.info` เวลาของ `get_client_for_active_account()` ต่อครั้ง (กี่ ms เมื่อมีเซสชันในหน่วยความจำ)
- ถ้าสูง (เกิน ~50 ms): ส่ง `fetch_bsky_profile=False` ใน `_client_from_cached_session` และตั้ง `client.me` เองจาก session/บัญชี (เช่น `types.SimpleNamespace(did=..., handle=...)`) ตรวจทุกจุดที่ใช้ `me`
- พิจารณา Jetstream: ต่อ worker สร้าง client เดียวแทนต่ออีเวนต์ (ระวังข้อมูลใน learnings: concurrent login/refresh race)

**B. เวลาสร้างแต่ละแท็บตอนเปิดหน้าต่าง (ราว 0.11 s ที่ยังไม่รู้ว่าอยู่ที่ไหน)**
- วัด: `log.info` ต่อแท็บใน `_buildTabs` (สร้างแท็บใด ใช้เวลาเท่าไร)
- ผู้ต้องสงสัย: Chat (`_loadFromCache` มี N+1: ต่อ conversation เรียก `get_convo_members` และ `get_unread_message_count`), Explore, People, ต้นไม้ของ Lists
- ทางแก้ที่เป็นไปได้: รวม query ของ Chat; ไม่สร้าง/โหลดแท็บที่ไม่ใช่แท็บเริ่มต้นจน onTabActivated (ต้องตรวจโค้ดที่อ่านสถานะของแท็บที่ซ่อนอยู่ เช่น `propagate_post_state`, `_refreshOtherSavedTabs`)

**C. ต้นทุนต่อการเลื่อนหนึ่งแถว (`onItemFocused`)**
- ต่อครั้งที่โฟกัสแถวที่ยังไม่อ่าน: `db.set_ui_state` (INSERT + commit) + `_markItemRead` (UPDATE + commit) + `_updateStatusBar` (query unread, `refresh_tray` อ่านค่าหลายรายการ และอาจ RemoveIcon/SetIcon เมื่อตัวเลขเปลี่ยน) นี่คือสมมติฐาน ต้องวัดว่าเป็นกี่ ms
- ทางแก้ที่เป็นไปได้: เลื่อนการเขียน DB (debounce/ชุด) เก็บสถานะอ่านในหน่วยความจำก่อน, รวมการอัปเดต tray ภายในช่วงเวลาสั้น ๆ

**D. เวลาเริ่มของ add-on ตอน NVDA เปิด**
- `GlobalPlugin.__init__` → `_checkLibs` import ไลบรารีทั้งชุด (atproto, pydantic, cryptography ฯลฯ) ตอนเริ่ม และ `client.py` มี `from atproto import models` ระดับโมดูล ซึ่งขัดกับ docstring ของไฟล์ว่า import แบบ lazy เพื่อให้ NVDA เริ่มเร็ว
- วัด: เวลา import ของ add-on (`time.perf_counter` ที่หัว `__init__.py` และหลังกลุ่ม import) และเวลาของ `__init__` ถ้าเกิน ~0.5 s ค่อยพิจารณา lazy import/ย้ายเข้า thread

**E. รายการอื่นที่ไม่เร่ง**
- ลิสต์ข้อความแชต (`messageList`) ยังเป็นโหมดปกติ ประเมินเมื่อแคชข้อความโตจนวัดได้ว่าช้า
- นโยบายตัดแคช: การอ่าน DB ตอนนี้ ~0.01 s ที่ ~1,000 แถว ยังไม่ใช่ปัญหา แคชโตไม่จำกัด (ไม่มีโค้ดตัดทิ้ง ยกเว้น Clear cache) ถ้าจะทำต้องให้ผู้ใช้ตัดสินใจเรื่องโพสต์ที่ยังไม่อ่านแต่เก่า
- ยังไม่เคยวัดที่หลายพันแถวใน NVSky (ผู้ใช้มี ~1,000) ข้อมูลที่ขนาดใหญ่มาจาก TweetAccess (3,210 แถว: ลิสต์ 0.62 s ก่อนใช้ virtual list)

## 4. ไฟล์ที่ควรแนบในแชตถัดไป

- ซอร์สล่าสุดทั้งชุด (หลังลง patch ทั้งหมดแล้ว)
- บรรทัด `TEMP` จาก NVDA log หลังเริ่มงานวัดใหม่
- `virtual-list-advice-for-tweetaccess.md` ส่งให้ฝั่ง TweetAccess แล้ว ไม่ต้องทำอะไรต่อจากฝั่งนี้
