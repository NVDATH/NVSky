# plan-26: NVSky ก่อน release (สรุปส่งต่อแชตถัดไป)

สรุปงานจากแชต plan-25 ต่อเนื่อง ใช้ต่อได้โดยไม่ต้องอัปโหลดซอร์สทั้งชุด ซอร์สชุดใน project (`NVSky-25.md`) เก่าแล้ว มี patch และสคริปต์ลงไปอีกมาก อย่าถือเป็นฉบับจริง ถ้าต้องดูโค้ดให้ขอเฉพาะเมธอดหรือไฟล์ที่เกี่ยว (ดูหัวข้อ 6)

## 0. งานแรกของแชตใหม่: ตรวจความเข้ากันได้กับ NVDA 2026.3

ผู้ใช้อัปเกรด NVDA เป็น 2026.3 แล้ว และใช้งานดูแล้วยังปกติ (ยังไม่พบอาการผิดปกติ) รอบก่อนทดสอบบน NVDA 2026.2 (Python 3.13.13, Windows 11) งานนี้อาจไม่เจออะไรเลย แต่ตรวจให้ชัวร์ก่อน release

1. **รวบรวมข้อเท็จจริง:** ให้ผู้ใช้รัน Settings > Diagnostics > Run probe โดยติ๊ก Verbose เพื่อให้ขั้น Environment ขึ้น (เลข NVDA, Python, pydantic, httpx, websockets, cryptography) ควรเพิ่มเลขรุ่น wxPython และ sqlcipher3 ลงขั้น `_probe_environment` ด้วย (patch เล็ก) ทุกขั้นต้องผ่าน
2. **ถ้า Python ของ NVDA เปลี่ยนรุ่น (จุดเสี่ยงที่สุด):** ไลบรารีที่คอมไพล์แล้วใน `lib/` ผูกกับรุ่น Python: `sqlcipher3`, `libipld`, `pydantic_core`, `cryptography`, `cffi` (และ `.pyd` อื่น ๆ) ต้อง build ใหม่ให้ตรงรุ่น ถ้าเลขรุ่น Python เท่าเดิม (3.13.x) ข้อนี้ไม่ต้องทำอะไร
3. **ตรวจ NVDA log:** ค้น `NVSky`, `Traceback`, `DeprecationWarning`, `deprecated`, และ ImportError/AttributeError เกี่ยวกับ `speech`, `config`, `controlTypes`, `gui`, `NVDAObjects.UIA`
4. **เทียบกับรายการ "changes for developers" ของ NVDA 2026.3:** ค้นเว็บหาบันทึกรุ่น (release notes/changes) แล้วเทียบกับรายการ API ที่ add-on ใช้ด้านล่าง
5. **ทดสอบมือสั้น ๆ (smoke test):** เปิดหน้าต่างหลัก (NVDA+Shift+Y), เลื่อนแท็บ, Space ไปโพสต์ที่ยังไม่อ่าน, F5, เขียนโพสต์, แชต, tray icon (tooltip, เมนู, ไม่แย่งโฟกัสแปลก ๆ), เปลี่ยน keymap, Settings ทุกหน้า, auto read พร้อม voice profile, เสียง embed, Jetstream, ประกาศซิงก์เบื้องหลัง, Clear all cache
6. **ปรับไฟล์แพ็กเกจ:** `buildVars.py`: `lastTestedNVDAVersion` เป็น 2026.3 (ค่าต้องไม่ต่ำกว่า 2026.2) ตรวจ `minimumNVDAVersion` (ตั้งใจให้เป็น 2026.1)

### API ของ NVDA/ระบบที่ add-on ใช้ (จุดที่ต้องตรวจเมื่อ NVDA เปลี่ยนรุ่น)

- `speech.extensions`: `pre_speech`, `pre_speechCanceled` (autoread), `speech.commands`: `CallbackCommand`, `ConfigProfileTriggerCommand(trigger, enter=True)`; `speech.speak`, `speech.cancelSpeech`, `speech.priorities.Spri.NOW`
- `config`: `ProfileTrigger`, `config.conf.triggersToProfiles`, `listProfiles()`, `profiles`
- `controlTypes.Role`: `LISTITEM`, `BUTTON`, `POPUPMENU`, `MENUITEM`, `MENUBAR`
- tray: `NVDAObjects.UIA.UIA` กับ `_get_shouldAllowUIAFocusEvent` (overlay ของปุ่มใน notification area, window class `Windows.UI.Input.InputSite.WindowClass`), `globalPluginHandler.GlobalPlugin.chooseNVDAObjectOverlayClasses`, `winUser.getAncestor/getClassName/getForegroundWindow`
- `gui`: `gui.mainFrame.prePopup/postPopup`, `gui.mainFrame.sysTrayIcon.preferencesMenu`, `gui.nvdaControls.CustomCheckListBox`
- `ui.message(..., speechPriority=)`, `queueHandler.queueFunction(queueHandler.eventQueue, ...)`, `core.callLater`, `api.getFocusObject`, `braille.handler.message`
- `nvwave.playWaveFile(path, asynchronous=)`, `tones.beep`
- `globalVars.appArgs.configPath`, `addonHandler.getCodeAddon().manifest`, `buildVersion`, `logHandler.log`
- wxPython: `wx.Notebook`, `wx.ListCtrl`, `wx.TreeCtrl`, `wx.adv.TaskBarIcon`, `wx.Timer`, `wx.CallAfter/CallLater`

## 1. สิ่งที่เสร็จและยืนยันแล้วในแชต plan-25

- **atproto 0.0.73** (ผู้ใช้อัปเอง): คอลัมน์ Embed หายเพราะรุ่นนี้เก็บชนิดไว้ใน `py_type` ไม่ใช่ `$type` แก้แล้วที่ `client._embed_type`
- **bypass:** ผลเทียบ typed กับ raw: preferences, chat getMessages, getPostThread, activity subscriptions เท่ากัน ถอด bypass ของ preferences (`_fix_field_info`, `_clean_dumped`) และสลับ `get_activity_subscriptions` เป็น typed ส่วน chat getMessages, thread, getLog, การเขียน record/preferences/กลุ่มแชต เก็บ raw ไว้ **โดยตั้งใจ** (ทนชนิด union ใหม่ และ round-trip ข้อมูลไม่ตกหล่น) ไม่ใช่การเลี่ยงบั๊กแล้ว งานนี้ปิด
- **multi-account:** `GlobalPlugin.switch_account(id, after_menu=False)` จุดเดียว, action "Switch to the next/previous account" ใน keymap (ไม่ตั้งปุ่ม), เมนู tray มีรายการบัญชีเมื่อมีมากกว่าหนึ่ง (ประกาศหลังเมนูปิดด้วย `uiutil.announce_after_menu`), ซิงก์เบื้องหลังทุกบัญชีที่ `bg_enabled` (บัญชีละ tick ผลัดกัน ใน `db.account_context`, `bgsync.collect_due/group_by_account`; ประกาศนำหน้า `@handle:` เมื่อไม่ใช่บัญชีที่ดูอยู่; login ล้มจะประทับเวลาเพื่อไม่ให้บัญชีอื่นอด), `safe_ui_callback` ทิ้ง callback ของ panel ที่ `_account` ไม่ใช่บัญชี active, Jetstream worker รันใน context ของบัญชี, `_rebuildTabs` ปิดหน้าต่างหลักชั่วคราวเมื่อหน้าต่างอื่นถือโฟกัส ทดสอบได้เฉพาะบัญชีเดียว (ไม่มีบัญชีที่สอง ยืมเพื่อนไม่ได้) ความมั่นใจมาจาก self-check ใน diagnostics + การอ่านโค้ด + pattern ของ tweetAccess (`nvsky-multi-account.md`) Jetstream กับตัวนับ tray ยังเป็นบัญชี active ตัวเดียวโดยตั้งใจ
- **keymap/tray:** ผู้ใช้ยืนยันว่าทำงานถูกต้อง ตัดแถว Tab, Shift+Tab, Up, Down ออกจากรายการ (ปุ่มเดินพื้นฐาน) แต่ยังห้ามตั้งเป็นทางลัด (เช็กใน `keymap.check`)
- **auto read:** เริ่มที่แถวที่ยังไม่อ่านเก่าสุดเหมือน Space (ตัดตรรกะกลับไปอ่านแถวที่ถูกตัดกลางคันทิ้งแล้ว เพราะทำให้วนซ้ำ), เล่นเสียง embed/content_warning เองทุกแถวทั้งโหมดหน้าต่างเปิดและปิด (ผู้ใช้ยืนยันแล้ว), voice profile ผ่าน trigger ส่วนตัวต่อแถว
- **GIF:** GIF จากตัวเลือก GIF ถูกโพสต์เป็น external embed (`media.tenor.com` หรือพาธ `.gif`) ตรวจใน `feedWindow._is_gif_url` ผู้ใช้ยืนยันว่าตรวจจับได้ ข้อความคอลัมน์ Embed `Animated GIF` / `Animated GIF: <title>` / `Quote + animated GIF` เมนู Open GIF / Copy GIF URL เสียงใหม่ `embed_gif`
- **diagnostics:** รายงานเงียบ: ขั้นที่ยืนยันแล้วใส่ `confirmed=True` จะไม่ขึ้น (ขึ้นเมื่อล้ม หรือติ๊ก Verbose) UI: checklist ตัวเลือก (Verbose, Write tests), ช่องจำนวน DID สำหรับ Jetstream URL test (ตั้งต้น 0), ตัดช่อง voice profile test ออกจาก UI (โค้ดยังอยู่), ปุ่ม Upgrade libraries/Clean lib อยู่ท้ายลำดับ Tab มีขั้นตรวจ Sound pack coverage
- **เก็บกวาด:** ลบฟังก์ชันที่ไม่ใช้ (`find_first_url`, `get_postgate_detached_uris`, `COLUMN_HANDLE`, `_stopTimeRefreshTimer`, ตัวแปร `_homeRow*`/`_listRow*`, `_onJetstreamCheckChanged`), ปุ่มซ่อนใน `ListsWindow` ทั้ง 5 ปุ่ม, fallback ของ NVDA รุ่นเก่า (`speechCanceled` ใน `autoread.py`, `hasattr` ใน `keymap.py`), sweep `threading.Thread(target=worker...)` 45 จุดเป็น `uiutil.start_worker(worker, progress=False)` (ผู้ใช้ยืนยัน progress ยังทำงาน), Settings title ขึ้นต้นด้วยชื่อหน้า
- **เอกสารส่งต่อให้ YoutubePlus:** `voice-profile-handoff.md` (ภาษาอังกฤษ ใช้วิธี voice profile ต่อแถวของ autoread)

## 2. ลงแล้วแต่ผมยังไม่เห็นผลยืนยัน (ตรวจเป็นอย่างแรกของแชตใหม่ ถ้ายังไม่ได้ตรวจ)

ผู้ใช้รัน `tidy_comments.py` (เขียนทับ docstring/คอมเมนต์ที่เป็นร่องรอยการพัฒนา; มีตัวกันว่าจะแทนเฉพาะ docstring ที่ยังมีคำร่องรอย; สำรองต้นฉบับไว้ที่ `<โฟลเดอร์ NVSky>_tidy_backup` นอกแพ็กเกจ) และ `remove_debug_dump.py` (ลบฟังก์ชัน `debug_dump` กับทุกจุดเรียกใน `client.py`) ไปแล้ว ยังต้องตรวจ:

1. บรรทัด `PROBLEM:` จากผลรัน `tidy_comments.py` (ถ้ามี ส่งมาให้แก้ตาราง)
2. รัน `find_dev_comments.py` ซ้ำ ควรเหลือแต่สัญญาณผิด ~20 บรรทัด (`used to re-sync`, `server-confirmed`, `from memory only`, `FOCUSED to ` ฯลฯ) และต้องไม่มี `debug_dump`
3. NVDA log ไม่มี error (เช่น `NameError: debug_dump`), probe ผ่านทุกขั้น

## 3. งานก่อน release (ยังค้าง)

- เก็บกวาดโค้ดส่วนที่เหลือถ้ามี (ดูผล `find_unused.py` ซ้ำครั้งเดียวหลังเก็บกวาดทุกรอบ ไม่ต้องรันทุกรอบ)
- **readme:** ให้ครบ known issues: Jetstream รายชื่อติดตามยาวเกิน ~250 DID, อัปโหลด avatar/banner ที่ทดสอบตรงยังไม่ได้, `block_actor_list`, group chat ยังเป็นฟีเจอร์ experimental (ฟังก์ชันกลุ่มแชตเคยติดป้าย LOW CONFIDENCE ในโค้ด ตอนนี้ตัดป้ายออกแล้ว ข้อจำกัดนี้อยู่ใน readme เท่านั้น), เพิ่มหัวข้อ keymap, multi-account, tray; **license และเครดิต sound pack** ผู้ใช้จะให้เมื่อพร้อม (ห้ามทวง)
- **sound pack `default` ยังขาดไฟล์:** `repost`, `unrepost`, `save`, `unsave`, `block_mute`, `content_warning`, `main_open`, `main_close`, `autoread_start`, `autoread_stop` และ `embed_gif` (ตรวจด้วยขั้น Sound pack coverage ของ diagnostics) auto read เงียบตอนเริ่ม/หยุดเพราะไม่มีไฟล์ ไม่ใช่บั๊ก
- **แพ็กเกจ:** ตัด `diagnostics.py` (และ `diagnostics*.pyc`) ออกใน scons, ตัด `_applyPendingLibUpgrade` ใน `__init__.py` (ยังไม่เคยทดสอบ) กับโฟลเดอร์ `lib.new` และ `_upgrade` ออกจากแพ็กเกจ, ลบโฟลเดอร์ `debug_dumps/`, รัน `scripts/sync_changelog.py`, ตรวจ `buildVars.py`, ตรวจว่าแพ็กเกจที่ build ไม่มีหน้า Diagnostics
- ผู้ใช้วางแผน **ทดสอบใช้งานยาว ๆ ก่อน** ไม่รีบ release ไม่น่ามีฟีเจอร์ใหญ่เพิ่ม

## 4. พักไว้ (อย่าเริ่มเองถ้าผู้ใช้ไม่เปิดเรื่อง)

- **portable:** ผู้ใช้มี use case จริง (เครื่องที่บ้านกับเครื่องที่ทำงานผ่าน NVDA แบบพกพา) แต่ข้อมูลยังไม่พอ จึงพักไว้ ปัญหาแกนกลางคือ `crypto.py` ใช้ DPAPI ผูกกับ Windows user ของเครื่องนั้น (ทั้งกุญแจ DB และ App Password) ย้ายไปเครื่องอื่นแล้วถอดรหัสไม่ได้ `db.py` จะย้ายไฟล์เป็น `.bak` แล้วเริ่มใหม่เงียบ ๆ แนวทางที่เสนอไว้ (รอผู้ใช้ตัดสิน): ระยะ 1: โหมดเก็บข้อมูลสามแบบ `windows` (ค่าตั้งต้น/ของเดิม) / `none` (ไม่เข้ารหัส) / ข้อความอธิบายชัดเมื่อถอดรหัส DPAPI ไม่ได้; ระยะ 2: โหมด `passphrase` (scrypt + AES-GCM จาก `cryptography` ใน lib, ปลดล็อกครั้งเดียวต่อรอบ NVDA แบบ lazy ตอนเปิด NVSky ครั้งแรก, tray แสดงสถานะล็อก, ซิงก์เบื้องหลังรอจนปลดล็อก, ห้ามรีเซ็ตข้อมูลเมื่อรหัสผิด) ถ้าตรวจว่า NVDA เป็นแบบพกพา (`config.isInstalledCopy()` ยังไม่ได้ยืนยันกับ NVDA จริง) ค่อยถามเลือกโหมดครั้งแรก เครื่องปกติใช้ `windows` เงียบ ๆ ตัวเลือกอื่น: ส่งออก/นำเข้าบัญชีและค่าตั้งค่าแบบเข้ารหัสด้วยรหัสผ่าน หรือเขียนเป็นข้อจำกัดใน readme
- **ปุ่ม Upgrade libraries ใน diagnostics:** ผู้ใช้ต้องการให้ `pip install --upgrade atproto` แบบปกติ ได้ dependency ใหม่ทั้งชุด ไม่ฟิกเฉพาะ atproto ยังไม่เคยทดสอบ ห้ามกด ก่อน release ต้องตัดออกพร้อม diagnostics

## 5. ยังไม่เคยทดสอบจริง (ความเสี่ยงที่ยอมรับไว้)

- สลับระหว่างสองบัญชีจริง และซิงก์เบื้องหลังหลายบัญชี
- ฟังก์ชันกลุ่มแชต (`chat.bsky.group.*`) บางตัว
- profile ที่ใช้ synthesizer คนละตัวกับที่ใช้อยู่ (voice profile ต่อแถวใน auto read)
- เส้นทางที่ DPAPI ถอดรหัสไม่ได้ (ย้ายเครื่อง)
- เสียง `embed_gif` (ยังไม่มีไฟล์)

## 6. ข้อตกลงการทำงาน (ย่อ)

- สื่อสารเป็นภาษาไทย โค้ดทุกอย่างเป็นภาษาอังกฤษ ข้อความผู้ใช้ครอบ `_()` พร้อม `# Translators:` (ยกเว้น `diagnostics.py` ห้ามแตะเรื่อง I18N) control ใหม่มี mnemonic ทุกตัว คอมเมนต์สั้น ใช้ `log.info` เท่าที่จำเป็น
- patch แบบ `old_str:`/`new_str:` **หนึ่งคู่ต่อหนึ่ง fence** ระบุชื่อไฟล์ก่อนทุกบล็อก ใช้หัวข้อย่อยเลขกำกับ (1.1, 1.2) ถ้าแก้เกิน 1-2 บรรทัดส่งทั้งเมธอด ใน old_str ต้องมีบริบทที่ไม่ซ้ำทั้งไฟล์ ใช้ `###` แยกจุดแก้ในแชต
- งานกวาดเชิงกลไกหลายสิบจุด ผู้ใช้ยอมรับสคริปต์ Python ที่รันบนเครื่องตัวเอง (ต้องมีโหมดทดลองก่อนเขียนจริง, ตรวจคอมไพล์ก่อนเขียน, มีการสำรอง) ผมทดสอบสคริปต์กับไฟล์จำลองเท่านั้น ไม่ใช่ไฟล์จริง ต้องบอกผู้ใช้ตรง ๆ ตามนั้นเสมอ และไม่ใช้สคริปต์แทน patch ในจุดที่มีไม่กี่แห่ง
- สคริปต์ตรวจ/เก็บกวาดที่ทำไว้: `sweep_threads.py` (ใช้แล้ว), `find_unused.py`, `find_dev_comments.py` (รันซ้ำได้ก่อน release), `tidy_comments.py`, `remove_debug_dump.py` (ใช้แล้ว)
- diagnostics: ผลที่ยืนยันแล้วเก็บโค้ดไว้รันซ้ำได้ แต่ไม่แสดงในรายงานปกติ (`confirmed=True`) ขั้นใหม่ที่ยังไม่ยืนยันขึ้นรอบแรกครั้งเดียว ผ่านแล้วค่อยปักหมุด อย่าให้ผู้ใช้ตรวจซ้ำสิ่งที่ยืนยันแล้ว
- เมื่อ patch รอบไหนยืนยันว่าใช้ได้ ถือว่าซอร์สของผู้ใช้ตรงกับที่ผมส่ง ไม่ต้องขอซอร์สใหม่ทั้งชุด ถ้า patch ไหนลงไม่ได้ ผู้ใช้จะระบุ แล้วขอเฉพาะเมธอด/ไฟล์นั้น
- เชื่อข้อมูลที่ผู้ใช้แจ้ง (เช่นเลขรุ่น atproto ที่อัปเอง) ไม่ถามซ้ำ และอย่าอ้างว่าไฟล์หรือผลถึงมือผู้ใช้โดยไม่ตรวจ

## 7. ไฟล์ที่ควรแนบในแชตถัดไป

- **งานตรวจ NVDA 2026.3:** ผลรายงาน diagnostics (ติ๊ก Verbose) และข้อความจาก NVDA log ที่ค้นหาตามข้อ 0 (ถ้ามี) เท่านั้น ไม่ต้องแนบซอร์สเว้นแต่พบปัญหา ถ้าพบ ให้แนบเฉพาะไฟล์/เมธอดที่เกี่ยว
- `buildVars.py` และ `manifest.ini` (ถ้าต้องปรับเลขรุ่น NVDA ที่ทดสอบ)
- ส่งต่อไฟล์เหล่านี้ตามความจำเป็นเท่านั้น และเรียงงานตามหัวข้อ 0 ก่อน
