# plan-25: NVSky ก่อน release (สรุปส่งต่อแชตถัดไป)

สรุปงานจากแชต plan-24 ต่อเนื่อง ใช้ต่อได้โดยไม่ต้องอัปโหลดซอร์สทั้งชุด ให้แนบเฉพาะไฟล์ที่ระบุในหัวข้อ 7

## 0. เริ่มแชตใหม่ด้วยเรื่องนี้ก่อน (เร่งด่วน)

**atproto อัปเป็น > 0.0.73 ใน lib แล้ว (ผู้ใช้ทำเอง)** ส่วนเสริมยังทำงานได้ ไม่ล่ม แต่ **คอลัมน์ Embed หายไปทั้งหมด** ทุกแท็บ ต้องหาสาเหตุและแก้

สิ่งที่เทียบแล้วระหว่าง 0.0.72 กับ 0.0.73 (ดึงผ่าน GitHub API เพราะหน้าเว็บ compare ถูกบล็อก robots; ดูหัวข้อ 4):
- ไฟล์ส่วนใหญ่เป็นโมเดลที่สร้างอัตโนมัติ: เพิ่ม endpoint ใหม่ (`app.bsky.actor.link`, `getGroupedNotifications`, `unspecced` สำหรับ explore, namespace `place` กับ `social`), ปรับคำอธิบายพารามิเตอร์ของ Jetstream
- ไฟล์รันไทม์ที่เปลี่ยนจริง: `atproto_client/client/client.py` (ราว 51 บรรทัด), `models/string_formats.py` (แยก `is_valid_handle`), `models/type_conversion.py` และ `unknown_type.py` (เพิ่มชนิด record)
- รายการคอมมิตมีเรื่อง **"Accept $type in lexicon documents (#755)"** ซึ่งน่าสงสัยที่สุดสำหรับอาการนี้ เพราะโค้ดของเราอ่านชนิด embed จาก `$type` (ยังไม่ได้ยืนยัน)

**สมมติฐานที่ต้องพิสูจน์ก่อนแก้:** `client._extract_embed_info(post)` ใช้ `getattr(embedView, "$type", "")` และ `_fill_media_info` เทียบสตริงของ `$type` หากใน 0.0.73 attribute นั้นว่างหรือชื่อเปลี่ยน `embed_json` จะได้ `$type` ว่าง คอลัมน์ Embed (`_describe_embed`) จึงว่างหมด และเสียง embed (`_embed_sound_event`) น่าจะหายด้วย

**ขั้นแรกของแชตใหม่ (ถูกที่สุด):**
1. เพิ่มขั้นใน diagnostics: ดึง timeline หน้าแรกที่มีโพสต์แนบรูป/วิดีโอ/ลิงก์/quote แล้วพิมพ์ `type(post.embed)`, ชื่อคลาส, `getattr(embed, "$type", None)`, `getattr(embed, "py_type", None)`, และ `model_dump(mode="json", by_alias=True)` ของ embed หนึ่งตัวต่อชนิด (ตัดฟิลด์ยาว)
2. เทียบกับรายงานก่อนหน้า (2026-10-16, atproto 0.0.72: `embeds={'none': 5}` ใน timeline ตัวอย่าง จึงไม่มีตัวอย่างโพสต์ที่มี embed ในรายงานนั้น ต้องหาโพสต์ที่มี embed เอง)
3. แก้ `_extract_embed_info` ให้อ่านชนิดจากค่าที่ยืนยันแล้ว แล้วลองกับทุกชนิด (images, video, external, record, recordWithMedia, gallery)
4. ดูส่วนต่างของ `client/client.py` (51 บรรทัด) เฉพาะไฟล์นั้น ไม่ต้องดูทั้ง diff

## 1. สิ่งที่ทำเสร็จแล้วในแชตก่อนหน้า (ไฟล์ที่ส่งให้แล้ว)

| งาน | ไฟล์ | สถานะ |
|---|---|---|
| autoread เลียนการกด Space (เก่าสุดก่อน, โฟกัสเดินจริง, โหมด cache เมื่อ main ปิด) + voice profile | `autoread.py` (ทั้งไฟล์), `db.py` (get/set_autoread_profile), `settings.py` (ตัวเลือก profile) | ผู้ใช้ทดสอบเบื้องต้น "ค่อนข้างโอเค" |
| diagnostics: probe รูปร่าง error | `diagnostics.py` | ผ่าน; `_extract_error_message` ไม่ต้องแก้ |
| keymap: ทะเบียน 77 แถว, Settings > Keymap, ต่อ handler ทุกไฟล์ (49 patch), action ที่ผู้ใช้ตั้งเอง 39 รายการ | `keymap.py`, `settings.py`, และ handler ใน feedWindow/mainWindow/compose/chatWindow/exploreWindow/feedTabs/userActions/itemActions/listsWindow/notificationsWindow/peopleWindow/embedView | ส่ง patch แล้ว **ยังไม่มีผลทดสอบจากผู้ใช้** รายการทดสอบอยู่ท้ายแชตนั้น |
| tray: รวมวิธีของ tweetAccess (overlay กัน focus event ที่ Explorer ยกเอง) | `tray.py` (ทั้งไฟล์) + patch `chooseNVDAObjectOverlayClasses` ใน `__init__.py` | ส่งแล้ว **ยังไม่มีผลทดสอบ** |
| multi-account ขั้น 1: DB กลาง + ไฟล์ต่อบัญชี | `db.py` (ทั้งไฟล์), `uiutil.start_worker` (ผูกบัญชีตอนกด), diagnostics "Database self-check" | **ผ่านครบ 25 ข้อบนเครื่องผู้ใช้** (รวมการเข้ารหัส) |
| multi-account ขั้น 2: Settings แยกรายบัญชี | `settings.py` 19 patch + `__init__.py` 2 patch | ส่งแล้ว **ยังไม่มีผลทดสอบ** |

## 2. multi-account: ที่เหลือและการตัดสินใจ

**แบบที่ยืนยันแล้ว (ตาม tweetAccess):** หน้าต่างหลักแสดงทีละบัญชี สลับผ่านเมนู tray หรือหน้า Accounts ส่วนบัญชีอื่นซิงก์เบื้องหลังต่อ ค่าตั้งค่าทั้งหมดแยกรายบัญชี ยกเว้น Accounts กับ Keymap (และธง `bg_enabled` ต่อบัญชี ซึ่งอยู่ใน DB กลาง)

**ผู้ใช้หาบัญชีที่สองทดสอบไม่ได้** (สมัครไม่ผ่านเพราะ hCaptcha) ทางเลือกที่เคยเสนอและยังเปิดอยู่: เพื่อนที่มีบัญชีอยู่แล้วสร้าง App Password ชั่วคราว (ไม่ติ๊กสิทธิ์ DM) ให้ทดสอบ ถ้าไม่ได้ ความมั่นใจต้องมาจากการอ่านโค้ด, diagnostics self-check และรูปแบบที่ tweetAccess ทดสอบแล้ว (เอกสาร `nvsky-multi-account.md`)

**ระดับความมั่นใจที่ประเมินไว้:**
- สูง (ยืนยันแล้วหรือตรวจเองได้): ชั้น DB, วงจรชีวิตบัญชี (เพิ่ม ลบ สลับ), การแยกค่าตั้งค่า
- ปานกลาง: งานเบื้องหลังต่อบัญชี (เขียนให้รับบัญชีเป็นพารามิเตอร์ ไม่พึ่งบัญชี active)
- ต่ำถ้าไม่มีบัญชีที่สอง: session สองบัญชีพร้อมกันบนเครือข่าย, race ระหว่าง worker ที่เริ่มก่อนสลับกับผลที่มาทีหลัง

**งานที่ยังไม่ทำ (ตามลำดับ):**
1. **ฟังก์ชันสลับบัญชีจุดเดียว** (`GlobalPlugin.switch_account(id)`): `db.set_active_account` + เรียกตัวเดียวกับ `_onSettingsAccountChanged` (โหลดเสียง/รูปแบบเวลา, rebuild แท็บ, restart Jetstream, refresh tray) ใช้ร่วมกันทั้ง Settings, เมนู tray และ action ใน keymap ถ้า Settings เปิดอยู่ต้องสั่งให้หน้า Accounts รีเฟรชลิสต์และโหลดหน้าต่อบัญชีใหม่
2. **เมนู tray มีรายการบัญชี** (เมื่อมีมากกว่าหนึ่ง) อ้างอิงโค้ดใน `tray_tweetAccess.py` (`accounts=` และ `on_account=` ใน `TrayIcon`) และประกาศผลหลังเมนูปิด (helper รอจนโฟกัสไม่ใช่เมนูแล้วค่อยพูด; ดูส่วนนี้ใน `nvsky-multi-account.md`)
3. **action สลับบัญชีใน keymap** ยังไม่มีใน `_DEFS` (เสนอ: "Switch to the next account" และ "previous account" ไม่ตั้งปุ่มให้) ส่วน keymap อยู่ใน DB กลางอยู่แล้ว //twetaccess ใช้ alt+w แล้วแสดงรายการบัญชีมาให้เลือก คล้ายใน NVDA menu / tray icon menu
4. **งานเบื้องหลังทุกบัญชี**: ปรับ `_onBgSyncTick/_runBgSync` ให้วนทุกบัญชีที่ `db.get_bg_enabled(id)` เป็นจริง โดยแต่ละบัญชีรันใน `db.account_context(id)` (ค่าช่วงเวลาและหมวดประกาศอ่านจากบัญชีนั้นเอง), `db.set_bg_sync_last` ต่อบัญชี, ปิด connection ท้าย worker (`db.close_all_connections()` ปิดทุกไฟล์ของ thread นั้นแล้ว), ประกาศ/เสียงเมื่อมีของใหม่ในบัญชี **ที่ไม่ใช่บัญชีที่กำลังดู** ให้ระบุชื่อบัญชี (เมื่อมีมากกว่าหนึ่งบัญชี) แสดงผลสดเฉพาะแท็บของบัญชี active
5. **Jetstream ต่อบัญชี** (ตอนนี้ผูกกับบัญชี active ตัวเดียว), ตัวนับ unread ของ tray (ตัดสินใจ: แสดงของบัญชี active หรือรวมทุกบัญชี), `_runInitialFullSync` ตอนเพิ่มบัญชี
6. **autoread ต้องรู้เรื่องการสลับบัญชี** (หยุดเมื่อบัญชี active เปลี่ยน)
7. **กวาด `threading.Thread(target=worker, daemon=True).start()` ราว 60 จุด** เป็น `uiutil.start_worker(worker, progress=False)` เพื่อให้ผูกบัญชีตอนกด (ตอนนี้ถ้าสลับบัญชีภายในไม่กี่วินาทีหลังสั่งงาน ผลอาจลงบัญชีใหม่) อยากทำเป็นสคริปต์สร้าง patch หรือแก้เป็นไฟล์
8. **กฎกันพลาดจาก tweetAccess:** handler ต้องตรวจว่าบัญชียังมีอยู่ (`db.account_exists`) และผลลัพธ์ที่มาทีหลังต้องลงบัญชีของคำขอ ไม่ใช่บัญชี active; `_rebuildTabs` ตรวจเรื่องการแย่งโฟกัสหน้าต่าง (เอกสารเสนอปิดการใช้งานหน้าต่างระหว่าง rebuild) เพิ่มข้อตรวจ self-check ใหม่ใน diagnostics สำหรับตรรกะเลือกบัญชีที่ถึงเวลาซิงก์

**สิ่งที่รู้อยู่แล้วเกี่ยวกับ `db.py` ใหม่ (เพื่อไม่ต้องอ่านซ้ำ):**
- ฟังก์ชันที่รับ `account_id` ไปที่ไฟล์ของบัญชีนั้นตรง ๆ ฟังก์ชันที่ไม่รับ (เช่น `get_post(uri)`, `upsert_author`, ค่า `get_ui_state` ทั่วไป) ใช้บัญชีของ thread (`db.account_context`) หรือบัญชี active
- `db.get_active_account()` ตอบบัญชีของ context ถ้ามี จึงโค้ดเดิมใน worker ของบัญชีอื่นทำงานถูกโดยไม่ต้องแก้
- คีย์ใน central: `keymap` และคำนำหน้า `bg_enabled:`
- `AccountRemovedError` ถูกยกเมื่อมีใครขอไฟล์ของบัญชีที่ถูกลบ; ไฟล์ตกค้างถูกกวาดตอน `init_db()`
- คอลัมน์ `authors.viewer_known` ยังอยู่ (ใช้กับโปรไฟล์ชั่วคราวจาก Jetstream) แต่ตรรกะรีเซ็ตเมื่อสลับบัญชีถูกลบแล้ว

## 3. การตรวจ atproto 0.0.73 (งานใหม่ ต่อจากหัวข้อ 0)

- ผู้ใช้เลือกวิธี **ดู changelog/คอมมิตเฉพาะจุดที่กระทบส่วนเสริม** (ไม่โหลดทั้งสองรุ่นมาเทียบ) เหมาะสมแล้วเพราะประหยัด token กว่ามาก
- หลังแก้เรื่อง embed ให้รัน diagnostics ทั้งชุดเทียบกับรายงาน 2026-10-16 (ทุกขั้น OK; ดูค่าที่ควรเหมือนเดิมในรายงานนั้น: timeline, author feed ที่มี `reasonPin`, notifications, bookmarks, preferences, lists, follows, thread, chat, video limits, รูปร่างของ error, Jetstream v2/v1)
- **เรื่องที่รอ atproto อัปเดตไว้ตั้งแต่ก่อน: บั๊ก pydantic (`py_type`/FieldInfo) ที่เป็นเหตุของ raw-JSON bypass ทั้งไฟล์ `client.py`** ตอนนี้ถึงเวลาตรวจใหม่: เพิ่ม probe ใน diagnostics ที่เรียกแบบ typed (เช่น `dm.get_messages`, `get_log`, `send_message`, `create_record`) เทียบกับแบบ raw แล้วดูว่าตัวไหนถอน bypass ได้ ห้ามถอนก่อนมีผลทดสอบ ผู้ใช้ตัดสินใจแล้วว่า **ไม่เปิด issue** ใน GitHub
- ระวัง: คอมไพล์ `_extract_embed_info` และ `_view_field` ที่เคยแก้ปัญหา dict/DotDict อาจได้รับผลจากการเปลี่ยนโมเดลเช่นกัน

## 4. เคล็ดลับเข้าถึง changelog (ประหยัด)

หน้าเว็บ `github.com/MarshalX/atproto/compare/v0.0.72...v0.0.73` เปิดจากเครื่องมือไม่ได้ (`ROBOTS_DISALLOWED`) ใช้ API แทนในแซนด์บ็อกซ์ (ปลายทางที่อนุญาต: `api.github.com`):

`curl -s https://api.github.com/repos/MarshalX/atproto/compare/v0.0.72...v0.0.73`

แล้วพิมพ์เฉพาะรายการคอมมิต และ `patch` ของไฟล์ใน `packages/atproto_client` ที่ไม่ใช่โมเดลที่สร้างอัตโนมัติ (`models/app|com|chat|tools/`) อย่าพิมพ์ทั้ง diff

## 5. งานค้างอื่น ๆ ก่อน release

- ตัด `diagnostics.py` (และ `diagnostics*.pyc`) ออกจากแพ็กเกจใน scons, ลบ `debug_dumps/`, รัน `scripts/sync_changelog.py`, ตรวจ `buildVars.py` (`lastTestedNVDAVersion` ไม่ต่ำกว่า 2026.2), ตรวจแพ็กเกจที่ build แล้วว่าไม่มีหน้า Diagnostics
- readme: เติมให้ครบ (known issues: Jetstream รายชื่อติดตามยาวเกิน ~250 DID, อัปโหลด avatar/banner ที่ทดสอบตรงยังไม่ได้, `block_actor_list`, ฟีเจอร์ group chat ที่ยัง experimental; เพิ่มหัวข้อ keymap, multi-account, tray) license และเครดิต soundpack รอข้อมูลจากผู้ใช้; ไฟล์เสียง `autoread_start.wav`, `autoread_stop.wav` ใน sound pack
- **เก็บกวาดโค้ด (ผู้ใช้ให้ Claude ตัดสินใจ ต้องสะอาดที่สุด)**: ทำหลังงาน multi-account และ atproto จบ รายการที่พบแล้ว: ตัวแปร `_homeRow*`/`_listRow*` และ `_onJetstreamCheckChanged` ที่ไม่ทำอะไรใน `GeneralPanel`; ปุ่มซ่อน 4 ปุ่มใน `ListsWindow` (add/remove/show in new tab/manage members); คอมเมนต์ของนักพัฒนา ("paste back a traceback", "LOW CONFIDENCE ... never exercised") และอ้างอิง `plan-NN.md` ในโค้ด; import fallback ของ `speechCanceled` ใน `autoread.py` และการเช็ก `hasattr` ใน `keymap.py` (ตัดเงื่อนไข backward compatible ได้เพราะรองรับ NVDA 2026.1 ขึ้นไปเท่านั้น); เขียนสคริปต์รายชื่อฟังก์ชันที่ไม่ถูกอ้างถึงเลยแล้วลบตามผล
- **ตัดสินใจแล้วว่าไม่ทำ:** shortcut global ของ autoread ตั้งต้น (ผู้ใช้ตั้งเองใน Input gestures), เปิด GitHub issue เรื่อง pydantic, แยก `feedWindow.py` ต่อ, "Add list" แบบ optimistic, Section F (พักไว้)

## 6. ข้อตกลงการทำงาน (ย่อ)

- สื่อสารเป็นภาษาไทย โค้ดทุกอย่างเป็นภาษาอังกฤษ ข้อความผู้ใช้ครอบ `_()` พร้อม `# Translators:` (ยกเว้น `diagnostics.py` ซึ่งห้ามแตะเรื่อง I18N) control ใหม่มี mnemonic ทุกตัว คอมเมนต์สั้น
- patch แบบ `old_str:`/`new_str:` **หนึ่งคู่ต่อหนึ่ง fence** ระบุชื่อไฟล์ก่อนทุกบล็อก ใช้หัวข้อย่อยเลขกำกับ (1.1, 1.2) ถ้าแก้เกิน 1-2 บรรทัดส่งทั้งเมธอด ไฟล์ที่เปลี่ยนมากส่งเป็นไฟล์ทั้งไฟล์ ใน old_str ต้องมีบริบทที่ไม่ซ้ำทั้งไฟล์
- ใช้ `###` แยกจุดแก้ไขในแชต; ห้ามบอกว่า "แก้ตามโค้ดด้านบน" โดยไม่แปะเนื้อหาจริง
- เมื่อ patch รอบไหนยืนยันว่าใช้ได้ ถือว่าซอร์สของผู้ใช้ตรงกับที่ Claude ส่ง ไม่ต้องขอซอร์สใหม่ทั้งชุด ถ้า patch ไหนลงไม่ได้ ผู้ใช้จะระบุ แล้วขอเฉพาะเมธอด/ไฟล์นั้น
- **ลดต้นทุนแชต:** อย่าแนบซอร์สทั้งชุด (กว่า 1 MB) แนบเฉพาะไฟล์ในหัวข้อ 7 และสรุปนี้

## 7. ไฟล์ที่ควรแนบในแชตถัดไป

- **งาน embed/atproto 0.0.73:** `client.py`, `diagnostics.py`, `feedWindow.py` (ส่วน `_describe_embed`, `_embed_sound_event`), ผลรายงาน diagnostics ล่าสุดหลังอัปเกรด และเลขรุ่นที่ติดตั้งจริงในโฟลเดอร์ `lib/`
- **งาน multi-account ขั้น 3-4:** `__init__.py`, `settings.py`, `tray.py`, `db.py` (ฉบับล่าสุด), `mainWindow.py`, `keymap.py`, `bgsync.py`, `jetstream.py`
- ส่งต่อไฟล์เหล่านี้ตามความจำเป็นเท่านั้น และเรียงงานตามหัวข้อ 0 ก่อน

## 8 user request

เพิ่มปุ่ม upgrade atproto ลงใน diadnostic อำนวยความสะดวกให้ผู้ใช้อัพเกรดได้ง่ายขึ้นในอนาคต เก็บกวาด .disc.info + bin folder ออกให้เรียบร้อย
