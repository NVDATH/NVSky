# plan-24: NVSky ก่อน release รอบแรก (readme, ตรวจโค้ด, Jetstream v2, diagnostics, pin, autoread)

สรุปจากแชทนี้ ใช้ต่อได้โดยไม่ต้องอัปโหลดซอร์สใหม่ ถ้า patch ไหนลงไม่สำเร็จ ให้แปะเฉพาะเมธอดนั้นมา

## 1. สถานะตอนจบแชท

ถือว่า patch ทุกชุดที่ส่งในแชทนี้ลงแล้วและซอร์สของคุณตรงกับที่ผมมี ยกเว้นรายการที่ระบุในหัวข้อ 6 (ค้างอยู่)

สภาพแวดล้อมที่ทดสอบ: Windows 11, Python 3.13.13, NVDA 2026.2, websockets 17.1, pydantic 2.13.5, httpx 0.28.1 (atproto และ libipld ขึ้น "unknown" เพราะไลบรารีที่ฝังในโฟลเดอร์ `lib/` ไม่มี metadata ไม่ใช่ปัญหา) บัญชีทดสอบติดตาม 27 คน

## 2. ผลทดสอบจริงที่ได้ (ข้อเท็จจริง ไม่ใช่การเดา)

### Jetstream
- v2 ใช้ได้: endpoint `wss://jetstream.us-east.bsky.network/xrpc/network.bsky.jetstream.subscribeEvents`, subprotocol `xrpc.v1.json`, พารามิเตอร์ `collections`/`dids`/`kinds=commit`/`cursor`, frame ห่อเป็น `{"$type":"message","payload":{...}}` มี `seq`, `time`, `witnessedAt`
- เพดานความยาว URL ของ v2: 100 DID (3,957 ตัวอักษร) ผ่าน, 300 DID (11,557) ผ่าน, 1,000 DID (38,157) ถูกปฏิเสธ HTTP 400 ตอน handshake
- v1 `options_update` รับข้อความได้ แต่ **ไม่ใช้ตัวกรอง DID** (ทดสอบ 20 จาก 20 frame ไม่ใช่ DID ในรายชื่อ) จึงไม่ใช้ทางนี้สำหรับรายชื่อยาว
- เอกสารปัจจุบันเรียก v1 ว่า legacy ลิสต์ host v1 เหลือ `jetstream2.us-east` และ `jetstream1.us-west`

### API ของ Bluesky
- `getAuthorFeed` ส่งโพสต์ปักหมุดมาเฉพาะเมื่อขอ `includePins=true` (ค่าเริ่มต้น false) reason ของ pin คือ `{"$type": "app.bsky.feed.defs#reasonPin"}` ไม่มีฟิลด์ `by`
- notification แบบ `like-via-repost`: `reason_subject` ชี้ repost ของเรา, `record.subject` ชี้โพสต์ที่ถูกไลก์จริง, `record.via` ชี้ repost
- thread ของโพสต์ที่ไม่มีอยู่จริงตอบ HTTP 400 (ไม่ใช่ node แบบ notFound)
- `check_chat_supported`, chat log cursor, video upload limits, bookmarks, preferences ทำงานปกติ

### NVDA profile (ทดสอบด้วย diagnostics บน NVDA 2026.2)
- มี API ครบ: `config.ProfileTrigger` (สมาชิก: `enter`, `exit`, `hasProfile`, `spec`, `_shouldNotifyProfileSwitch`), `config.conf.triggersToProfiles`, `listProfiles`, `manualActivateProfile`, `speech.commands.ConfigProfileTriggerCommand(trigger, enter=True)`
- trigger แบบ custom (spec `nvskyProbe`) ที่ผูกกับโปรไฟล์ในหน่วยความจำ ใช้ได้จริง: เสียงสลับจาก ibmeci เป็น sapi5_32 (voice, rate, pitch, volume ตามโปรไฟล์) แล้วสลับกลับครบ
- สถานะกลับเป็นเดิม และไฟล์ `profileTriggers.ini` ไม่เปลี่ยน (เทียบ hash)
- ความหน่วงของการสลับ synth ยังวัดแยกไม่ได้ (ช่วง "before" ถึง "inside" 2.1 วินาที รวมเวลาพูดประโยคแรกด้วย)

## 3. การตัดสินใจ (ถาวร)

- Jetstream: ต้องย้ายไป v2 ก่อน release ไม่ปล่อยแล้วค่อยตาม รายชื่อติดตามยาวเกินราว 250 DID ถือเป็น known issue ใน readme ไม่ทำ sharding (ผู้ใช้กลุ่มนี้น่าจะน้อย) ส่วน v1 เป็นทางสำรองเฉพาะรายชื่อสั้น
- การตรวจตามเวลาของ Home และ Lists ทำงานคู่กับ Jetstream เสมอ (แก้ข้อความใน readme และ Settings ให้ตรงกับโค้ด ช่องตั้งเวลาไม่ถูกซ่อนแล้ว)
- diagnostics.py: อยู่ในตำแหน่งเดิมใน repo, ไม่มี I18N เลย (ไม่มี `_()` ไม่มีคอมเมนต์ Translators), ชื่อแท็บ "Diagnostics" ใน settings.py ก็ไม่แปล, ตัดออกจาก package ตอน build ด้วย scons, import แบบ `try/except ImportError` ถ้าผู้ตรวจ (คนหรือเครื่องมือ) ถูกขอให้ "ใส่ I18N ในส่วนที่ขาด" ห้ามแตะไฟล์นี้ (เขียนเป็นกฎใน docstring แล้ว)
- หลายบัญชี: เพิ่มคอลัมน์ `authors.viewer_known` ใน `CREATE TABLE` ตรง ๆ (ห้ามใช้ ALTER TABLE ช่วง beta) ต้องลบ `nvsky.db` ทิ้งหนึ่งครั้ง สถานะ like/repost ของโพสต์ที่สองบัญชีเห็นร่วมกันไม่แก้ เขียนเป็น known issue
- autoread:
  - ไม่ตั้ง gesture global ให้ล่วงหน้า ผู้ใช้ตั้งเองที่ Input gestures > NVSky ส่วนในหน้าต่างหลักใช้ **Ctrl+Shift+R**
  - เริ่ม/หยุดใช้ **เสียง** (`autoread_start`, `autoread_stop`) ไม่พูด เหลือข้อความพูดเฉพาะกรณีผิดปกติ (speech ไม่รายงานว่าจบ, error, ไม่มีอะไรให้อ่านต่อ, tab ที่ไม่รองรับ)
  - อ่านข้อความเต็มจากข้อมูลที่เก็บไว้ ไม่อ่านจากช่อง ListCtrl (ช่องถูกตัดที่ราว 511 ตัวอักษร) จึงไม่ต้องมีตัวเลือก "read more"
  - ตอนเปิด main โฟกัสเดินตามแถวที่อ่าน โดย cancel เสียงที่ NVDA อ่านเองแล้วอ่านของเราแทน (วิธีเดียวกับ Ctrl+J)
  - จำตำแหน่งทุกแถวด้วย key `lastFocus` เดียวกับแท็บ และธง `autoreadOpen:` ถ้าถูกขัดกลางแถว ครั้งหน้าเริ่มที่แถวนั้นใหม่
  - หยุดเมื่อมีเสียงอื่นที่ NVSky ไม่ได้สั่ง หรือมีการ cancel speech ระหว่างอ่าน ข้อความประกาศของ background sync ถูกระงับระหว่างอ่าน (เสียงเตือนยังเล่น)
  - เสียงของ autoread ยืมจาก NVDA profile ผ่าน trigger แบบ custom เฉพาะ autoread ไม่ใช้กับเสียงอื่นของส่วนเสริม (ส่วนใหญ่เป็นเสียงของ NVDA เอง และ `ui.message` กระจายอยู่หลายร้อยจุด) ตัวเลือกคือ "Current NVDA voice" กับรายชื่อโปรไฟล์ทั้งหมด ถ้าไม่เคยเลือกและมีโปรไฟล์ชื่อ NVSky จะใช้ตัวนั้น
  - ทิศทางที่คุณระบุไว้: ให้ autoread เลียนการใช้งานจริงแบบ tweetAccess คือทำตัวเหมือนกด Space (กระโดดไปแถวที่ยังไม่อ่าน สแกนจากเก่าสุดก่อน) ขยับโฟกัสจริง ทั้งตอนเปิดและไม่เปิด main ส่วน autoread.py ปัจจุบันของ NVSky เริ่มที่แถวถัดจากแถวปัจจุบัน (หรือแถวที่ค้าง) จึงยังต่างจากทิศทางนี้
- แยก `autoread.py` ออกมาให้ TweetAccess ย้ายตรรกะไปใช้: `AutoReader` ไม่รู้จัก NVSky ต้องการแค่ source ที่มี `label`, `rows` (dict ที่มี `uri` ไม่ซ้ำ), `start_index()`, `text(row)`, `row_started(row)`, `row_finished(row)`, `show_row(row)`
- ท้ายคำตอบในแชทไม่ต้องทวนรายการสิ่งที่ต้องทำ

## 4. สิ่งที่ส่งไปแล้ว แยกตามไฟล์

### ไฟล์ใหม่หรือเขียนทับทั้งไฟล์
- `diagnostics.py` (ใหม่): probe แบบอ่านอย่างเดียว + การทดสอบเขียนที่ต้องเปิดเอง ครอบคลุม timeline, author feed (รวม includePins), notifications, bookmarks, preferences, lists, follows, thread (รวมโพสต์ที่ไม่มีอยู่), chat, video limits, Jetstream (รูปร่าง frame, รายชื่อ follow จริง, ทดสอบความยาว URL ด้วย DID ปลอม, ตรวจ filter ของ v1), NVDA profile API, รายชื่อโปรไฟล์และค่าเสียง, และทดสอบสลับเสียงด้วย trigger
- `jetstream.py` (เขียนทับ): v2 เป็นหลัก, v1 สำรอง, แปลง frame ทั้งสองเวอร์ชันให้เป็นรูป v1 ก่อนส่งต่อ (`__init__.py` ส่วน Jetstream จึงไม่ต้องแก้), cursor เป็น timestamp ไมโครวินาที, `can_watch`, `V2_URL_BUDGET=10000`, `V1_URL_BUDGET=4000`
- `autoread.py` (ใหม่): ตามหัวข้อ 3 (ฉบับล่าสุดรวมส่วน profile แล้ว)
- `readme.md` (เขียนใหม่ทั้งไฟล์ แยกแต่ละ tab และแต่ละหน้าของ Settings เป็นหัวข้อ) ตามด้วย patch หลายชุด: หัวข้อ Jetstream, known issues, โพสต์ปักหมุด, หัวข้อ Auto read

### patch ตามไฟล์ซอร์ส
- `notificationsWindow.py`: Enter/Mark as/Delete ทำงานกับโพสต์ที่เกี่ยวข้อง (ไม่ใช่ตัว notification), ป้ายชื่อ notification ชนิดใหม่ (`like-via-repost`, `repost-via-repost`, `starterpack-joined`, `verified`, `unverified`)
- `db.py`: `clear_notifications_cache` ลบ cursor ด้วย, คอลัมน์ `viewer_known`, `upsert_author`, `set_active_account`, `remove_account` (ตั้งบัญชีที่เหลือเป็น active), `get_total_unread_message_count`, `get/set_autoread_delay`
- `client.py`: ตรวจ scheme ของ og:image, `_store_feed_item` ไม่ถือ ReasonPin เป็น repost, `store_jetstream_repost` ส่ง `viewer_known=False`, `check_chat_supported` ไม่ถือ 429 ว่าไม่รองรับ, `get_thread` แจ้งข้อความที่เข้าใจได้เมื่อโพสต์ถูกลบ/ซ่อน (รวม HTTP 400/404), ดึงโพสต์ของ notification แบบ via-repost, `pin_feed_key` และ `sync_author_feed_page` ขอ `includePins` หน้าแรกแล้วเก็บ pin แยก key
- `attachments.py`: `download_to_temp` รับเฉพาะ http/https
- `feedTabs.py` (`UserTimelineTabWindow`): แสดงโพสต์ปักหมุดเป็นแถวแรกเสมอ ขึ้นต้น "Pinned:", ล้างตอนปิดแท็บหรือล้าง cache
- `feedWindow.py`: นับ "N new posts" โดยข้ามโพสต์ปักหมุด
- `chatWindow.py`: `tempMessage` มี `message_id=None` พร้อม guard ในเมนู, status bar ใช้ผลรวม unread คิวรีเดียว
- `userActions.py`: เมนู Alt+U ใช้ค่า cache ของความสัมพันธ์เฉพาะเมื่อ `viewer_known`
- `settings.py`: import แบบมีเงื่อนไขของ `DiagnosticsPage`, หน้า Diagnostics (ชื่อไม่แปล), ชื่อ event เสียงที่ขาด (embed_*, autoread_*), ช่องตั้งเวลา autoread ใน General, ข้อความ Jetstream ที่ถูกต้อง และไม่ซ่อนช่องตั้งเวลาของ Home/Lists
- `soundpack.py`: event `autoread_start`, `autoread_stop`
- `__init__.py`: guard `can_watch` (ไม่เริ่ม Jetstream ถ้ารายชื่อใหญ่เกิน แจ้งผู้ใช้), `_chatUnreadTotal` คิวรีเดียว, ส่วนของ autoread (import, สร้างและปิดตอน terminate, hook ที่ `event_gainFocus`, คำสั่งแบบไม่ผูก gesture, ฟังก์ชัน `toggle_auto_read`, ระงับการประกาศของ background sync ระหว่างอ่าน)
- `mainWindow.py`: ปุ่ม Ctrl+Shift+R

## 5. สิ่งที่ยืนยันด้วยการทดสอบแล้ว กับที่ยังไม่ได้ทดสอบ

ยืนยันแล้ว (จาก report ของ diagnostics): v2 frame และการแปลงเป็นรูป v1, ขีดจำกัด URL, v1 กรอง DID ไม่ได้, thread ของโพสต์ที่ถูกลบได้ข้อความใหม่, `like-via-repost`, `reasonPin`, การทดสอบ like/save, การสลับเสียงด้วย trigger พร้อมสถานะกลับคืนครบ

ยังไม่ได้ทดสอบกับโค้ดจริง: `autoread.py` ทั้งหมด จุดเสี่ยงที่ต้องสังเกต:
- `CallbackCommand` รายงานว่า "อ่านแถวจบ" ตรงเวลาหรือไม่ และไม่เรียกซ้ำ
- ตอนโฟกัสเดินตามแถวใน main: การ cancel เสียงที่ NVDA อ่านเองแล้วอ่านของเราแทนทำงานครบ ไม่มีเสียงซ้อน หรือ event โฟกัสซ้ำที่ทำให้ speech ถูก cancel
- การสลับโปรไฟล์ต่อแถวทำให้เกิด `speechCanceled` ภายในจน autoread หยุดตัวเองหลังแถวแรกหรือไม่ (มีหน้าต่างเวลา 1.5 วินาทีกันไว้แล้ว ถ้ายังหยุดเอง ให้แจ้ง)
- ความหน่วงต่อแถวเมื่อโปรไฟล์ใช้ synth คนละตัว (ถ้ามากเกินไป ทางออกคือสลับโปรไฟล์ครั้งเดียวต่อรอบการอ่าน แทนต่อแถว)
- `pre_speech` ถูกเรียกก่อนเสียงของ NVDA จริงตามที่เอกสารระบุ

## 6. ค้างอยู่

### งานโค้ด
- **ส่วน profile ของ autoread ฝั่ง NVSky ยังไม่ครบ:** `autoread.py` เรียก `db.get_autoread_profile()` แต่ patch ของ `db.py` กับหน้า General (ตัวเลือกโปรไฟล์ที่มี "Current NVDA voice" นำหน้า และ helper อ่านรายชื่อโปรไฟล์) และข้อความใน readme ยังไม่ได้ส่งในแชทนี้ ตอนนี้ถ้าไม่มี getter ฟังก์ชัน `_makeVoice` จะจับ error แล้วใช้เสียงปัจจุบันตามเดิม (ไม่พัง) ค่าที่ต้องเก็บ: `autoread_profile` ใน ui_state (ไม่เคยเลือก = None, เลือก "Current NVDA voice" = "")
- ปรับ start index ของ autoread ให้ตรงทิศทางในหัวข้อ 3 (กระโดดไปแถวที่ยังไม่อ่าน สแกนจากเก่าสุดก่อน) ถ้าตัดสินใจเดินตามทางนั้น
- ถ้า `viewer_known` ยังไม่ได้ลง: ต้องลบ `nvsky.db` หนึ่งครั้งหลังลง

### งานก่อน build (ใช้ตรวจให้ครบ)
- เอา `diagnostics.py` และ `diagnostics*.pyc` ออกจาก package ใน scons, แล้วแตกไฟล์ `.nvda-addon` ตรวจ
- ลบ `debug_dumps/` และไฟล์ `*_diag_*.json`
- รัน `scripts/sync_changelog.py`, ตรวจ `buildVars.py` (changelog ไม่ใช่ placeholder, `lastTestedNVDAVersion` ไม่ต่ำกว่า 2026.2)
- ใส่ไฟล์เสียง `autoread_start.wav`, `autoread_stop.wav` ใน sound pack เริ่มต้น (ไม่มีก็เงียบ)
- license และเครดิต soundpack ใน readme (รอข้อมูลจากคุณ)
- build แล้วติดตั้งบน NVDA profile สะอาด ตรวจว่าไม่มีหน้า Diagnostics

### known issues ที่เขียนใน readme แล้ว
- Jetstream ใช้ไม่ได้เมื่อติดตามรวมสมาชิก list เกินราว 250 บัญชี (ระบบแจ้งและใช้การตรวจตามเวลาแทน)
- Jetstream ทดสอบกับบัญชีที่ติดตามไม่กี่สิบคนเท่านั้น รายชื่อยาวกว่านั้นทดสอบด้วย DID ปลอม
- รายการ conversation ของ Chat เห็นแค่ 50 รายการแรก
- ไฟล์ชั่วคราวจากการเปิดรูป/วิดีโอถูกลบตอน NVDA เริ่มเท่านั้น
- หลายบัญชี: โพสต์ที่สองบัญชีเห็นร่วมกันใช้สถานะ like/repost ร่วมกัน ต้องกด F5 หลังสลับบัญชี
- ฟีเจอร์ group chat/invite link บางส่วนยังเป็น experimental
- ผู้ใช้ที่ติดตามหลายร้อยคนขึ้นไปไม่ได้ real-time (เพดาน URL ของ v2)

### ไอเดียที่ยังไม่ทำ (ไม่จำเป็นก่อน release)
- แสดงโพสต์ปักหมุดของตัวเองในแท็บอื่น (ตอนนี้ทำเฉพาะ timeline ของผู้ใช้)
- sharding หลายการเชื่อมต่อ Jetstream v2 สำหรับรายชื่อยาว
- ย้ายไป v2 ทั้งหมดและเลิก v1 เมื่อ Bluesky ประกาศปิด v1
- ใช้ NVDA profile กับเสียงอื่นของส่วนเสริม (ประเมินแล้วไม่คุ้ม)
- รองรับ Chat, thread, People ใน autoread

## 7. ข้อตกลงการทำงานที่ใช้ในแชทนี้

- โค้ดทุกอย่างเป็นภาษาอังกฤษ ข้อความผู้ใช้ครอบ `_()` พร้อม `# Translators:` (ยกเว้น `diagnostics.py`), control ใหม่มี mnemonic ทุกตัว, คอมเมนต์สั้น
- patch แบบ `old_str`/`new_str` หนึ่งคู่ต่อหนึ่ง fence ระบุชื่อไฟล์กำกับ และใช้หัวข้อย่อยเลขกำกับ ส่วนไฟล์ที่เปลี่ยนมากส่งเป็นไฟล์ทั้งไฟล์
- ในแชท ใช้ ### แยกแต่ละจุดแก้ไข
- ไม่ต้องขอซอร์สใหม่ทั้งชุดทุกรอบ
