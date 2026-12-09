# NVSky handoff (end of chat 33)

Goal now: **first release**. All planned features are in. What is left is release preparation and a few manual tests.
Keep rounds small and say what is being done. Before inventing a mechanism, ask what TWDA does (the user can have another chat search the TWDA source and paste answers).

## Source for the next chat
- The package was restructured (see Layout). **No Python source is needed for release prep**: upload `buildVars.py`, `SConstruct`, `scripts/sync_changelog.py`, `changelog.md`, `readme.md`, `manifest.ini.tpl` instead.
- If a bug needs code, upload only the folder it lives in. One `.md` per folder, named after the folder (`tabs.md`, `base.md`, ...), each file as `## File: name.py` followed by its fenced code, exactly like the old dump. Round trip was proved: `extract_sources.py tabs.md OUT --map '*.py=tabs'` restores identical files. Do not upload everything: the Python source is about 1.3 MB (`tabs` alone about 465 KB).

## Layout (globalPlugins/NVSky), done and working
- root: `__init__.py`, `libswap.py` (dev only), `lib/`, `SoundPack/`
- `base/`: crypto, db, keymap, rowFormat, soundpack, timeutils, uiutil
- `bsky/`: attachments, bgsync, client, clientChat, clientCore, clientMedia, clientPrefs, jetstream
- `posts/`: embedView, itemActions, postDetails, postFilter, postText, userActions, userPicker
- `tabs/`: chatDialogs, chatWindow, exploreWindow, feedTabs, feedWindow, listsWindow, notificationsWindow, peopleWindow, postTabs, tabEditor, tabSpecs
- `shell/`: autoread, compose, mainWindow, settings, settingsKeymap, settingsPrefs, tray
- `dev/`: diagnostics (must stay out of release builds; `settings.py` imports it inside try/except ImportError)
- Names `core`, `api`, `ui` are avoided on purpose: NVDA has modules with those names.
- Patch headers use the new paths (`globalPlugins/NVSky/tabs/feedWindow.py`); the patch script matches by file name only.

## Rules that still hold
- Patch format and process: the skill nvda-addon-dev (`@@@` format, applied with the real script before delivery). Files cannot be moved or created by patches.
- No standalone test files. Checks go into Diagnostics (no `_()`, no Translators comments there).
- Every new wx control gets a mnemonic; conflicts are checked inside the same dialog or panel. Comments minimal.
- Every new `_()` string gets a Translators comment. The user handles the .pot/.po files.
- Never released: no migrations, no compatibility shims.
- Before delivering: compile, then import every module with stubbed NVDA/wx modules (module-level order bugs are not caught by pyflakes). In chat 33 a stub harness was used: stub classes for `wx` etc. whose attributes are subclassable, `globalVars.appArgs.configPath` set, `ctypes.windll` stubbed; import the package root, then every module. Also check every relative import statically (lazy imports inside functions too): `restructure.py` has `check_tree()` that does this.
- A patch must not register a keymap id, setting, or shortcut that has no working code behind it. Say at the top of the reply what does not work yet.

## State
| Set | What | Status |
|---|---|---|
| 17 | TWDA adoption part 1 (original file; the revised 46-block file was not used) | applied |
| 18 | Virtual list: `uiutil.guard_refocus` drops NVDA's repeated focus event for the focused row after an update (0.5 s, same window and row); skip re-focusing a row that is already focused; cells cut at 511 UTF-16 units with "(more...)" | applied, no problem found |
| 19 | Settings: Enter action list built from the keymap, quote target, posts per request, download folder; Ctrl+Shift+T reopen tab (10 per account, `db.push_closed_tab`); Alt+W accounts menu; open shared post in chat; guard for notification mark read | applied, no problem found |
| 20 | Edit this tab on a search tab (`FeedPreviewTabWindow._retarget`); chat conversation filter (All, Unread, Direct, Groups, Requests) | applied, no problem found |
| 21 | Advanced search with every `searchPosts` parameter (author, since, until, lang, mentions, domain, url, tag, sort); fixed the language filter (SDK rejects a list) | applied, no problem found |
| 22 | Quote with media plays quote sound, then media sound, in sequence; load older chat messages (Ctrl+Shift+F5, cursor kept in ui_state `convo_older:{convo}:{account}`) | applied, no problem found |
| 23 | Explore posts list is a virtual list like the other post tabs | applied, confirmed multi-column |
| 24 | Video length in the Embed column ("Video (0:07)"), read from the HLS playlist in the background; Thread and Quotes tabs track read state, Space jumps to the next unread | applied (Diagnostics passed, including the new "Video length" step); manual tests pending |
| restructure | `restructure.py` run on the real source | done, add-on works |
| readme.md | updated for everything above, with the disclaimer | delivered, user has not reviewed or applied it yet |

## Decisions
- Bluesky video embeds carry no length. It is added up from `#EXTINF` of the playlist, once per playlist per session, stored as `video_duration` in `embed_json`, and kept when a sync rewrites the row. Thread and Quotes rows do not show it.
- Sort order Top only changes which posts the search returns; the lists are still ordered by date. (An earlier reply said otherwise; the readme is right.)
- TWDA does not overlap sounds either: it plays them one after the other. NVSky does the same. Mixing wave files stays dropped.
- Per-tab background check intervals: decided not to do (standard SDK calls, categories are enough).
- Disclaimer in the readme: code developed by Claude, the maintainer supplies ideas and tests on a real NVDA, no warranty, not affiliated with Bluesky, NV Access or Anthropic. The maintainer's name is not in the readme (add it if wanted).
- Dev-only code lives in `dev/` and `libswap.py`; both must be excluded from release builds.

## Failed or dropped
- A `lang` filter sent as a list: the SDK rejects it (found while checking patch 21).
- A read-only single-line TextCtrl is skipped by Tab: use a multiline one (older note).
- Overlapping sounds by mixing wave files: dropped.

## Tests still to run (user)
- Patch 24: a video post shows "Video (m:ss)" after a load or F5; in a thread, Space jumps to the next unread post without any menu, read state survives closing and reopening the tab; same in a Quotes tab; status bar shows the unread count.
- Readme: read it once, check the claims against real behaviour, add name or contact if wanted.
- Build: run `scons` on the restructured tree; the built add-on must contain no `dev/` folder and no `libswap.py`, and no Diagnostics page; install it on a clean NVDA profile (first run, login, every tab).
- `scons pot` must pick up the strings of all sub-folders.

## Known edges
- Sound pack coverage (Diagnostics): the default pack lacks repost, unrepost, save, unsave, block_mute, content_warning, main_open, main_close, autoread_start, autoread_stop. They stay silent; decide before release.
- Conversation list loads only the first 50 conversations per status (messages of one conversation can now be loaded further back by hand).
- Enter key action list has about 43 entries (all keymap post and user actions); grouping would help.
- Thread and Quotes tabs and Explore's People results keep fixed columns and have no row template.
- `[$likes likes][, $reposts reposts]` style templates: separators at the edges of a cell are dropped when next to an empty variable (done in patch 17).
- Not supported on purpose: filters by minimum like count or excluded words (the API has none; TWDA does them locally).

## Next work, in order
1. **Build config for the new layout.** Upload `buildVars.py` and `SConstruct`. Needed: translation sources must recurse into sub-folders (`scons pot`); files left out of builds change from `diagnostics.py` to the `dev/` folder (and `libswap.py` stays at the root). Check `.github/workflows` (build_addon.yaml, notify_translators.yml) still work.
2. **Readme and docs.** Review `readme.md`, apply it, add the maintainer name or contact if wanted. Prepare `changelog.md` for the first version, the version number in `buildVars.py`, the manifest text. Translators copy `readme.md` to `addon/doc/<lang>/readme.md`.
3. **Default sound pack.** Add the 10 missing sounds or accept silence.
4. **Strings.** Run `scons pot` (or the Notify Translators workflow) so translators can update their .po files; the user handles the translations.
5. **Smoke test** of the built add-on on a clean profile, then tag `vX.Y.Z` to run the release workflow.
6. Optional after release: video length in Thread rows, templates for Thread, Quotes and Explore People, more than 50 conversations, grouping the Enter key choices.
