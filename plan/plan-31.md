# NVSky handoff (end of round 11)

Paste this at the start of the next chat, together with a **fresh source dump** (NVSky-30.md is stale:
rounds 7-11 added files and changed many). Keep rounds small and say what is being done; the user dislikes
long silent work. Before inventing a mechanism, ask what TWDA does (the user can paste its code).

## Rules that still hold
- Patch format and process: see the project instructions
  new files and full replacements as separate attachments, apply to a working copy before delivering).
- **No standalone test files.** Checks go into Diagnostics (diagnostics.py: no `_()`, no Translators comments).
- Every new wx control gets a mnemonic; check conflicts only inside the same dialog. Comments minimal.
- The add-on has never been released: no migrations, no compatibility shims.

## State by round (status as reported by the user)
| Round | What | Status |
|---|---|---|
| 7 | `userPicker.py`: `UserSearchMixin`, `take_checked` shared by NewChatDialog, ManageGroupMembersDialog, lists ManageMembersDialog | applied, works |
| 8 | `settingsPrefs.py`: `Task`, `ContentLabelsController`, `NotificationPrefsController` split out of `DisplayPanel`; 2 stale comments in compose.py | sent, not explicitly confirmed |
| 9 | Prototype of the Edit tab dialog; keymap `rename_tab` became `edit_tab` (Ctrl+F2), toolbar button "Edit this tab..." | applied |
| 10 | Single-page dialog, working per-tab kind filter, `postFilter.py`, `db.get_tab_profile/set_tab_profile` | applied, tested OK |
| 11 | Filter counts like TWDA, preview layout, overlapping sounds by mixing files, 3 Diagnostics self-checks | sent, **status unknown** |

atproto 0.0.75 is installed and verified on NVDA 2026.3.1 / Python 3.13 (typed calls and raw bypass give identical data).

## New modules (all in globalPlugins/NVSky)
- `rowFormat.py` (portable leaf, stdlib only): templates with `$name`, `${name}`, optional groups `[ ... ]`
  (dropped when a variable directly inside is empty), `|` column separator (top level only), escapes
  `\$ \[ \] \| \\`. API: `compile_template`, `render_cells`, `render`, `validate`, `variables_used`, `TemplateError`.
- `tabEditor.py` (generic): `TabSpec` + `TabEditorDialog`, one page: tab name (temp tabs only), kind filter list,
  template box + Insert variable + Preview (one line) + Reset to default, OK/Cancel. Still shows a prototype
  note for the template (`TEMPLATE_NOTE`): remove it when the template is applied.
- `tabSpecs.py` (NVSky adapter): `post_values(post)` (18 variables, content-warned posts expose no content),
  variable descriptions, `DEFAULT_POST_TEMPLATE = "$embed | $user | $message | $when"`, filter kinds, `build_spec(panel)`.
- `postFilter.py`: kinds reposts, replies, quotes, images, videos, gifs, links, warned; settings hide/only;
  several "only" kinds are OR-ed; hide beats only.
- `userPicker.py`, `settingsPrefs.py` (see rounds 7, 8).
- Tab profile: permanent tabs in `ui_state` key `tab_profile:<TAB_KEY>` (per account); temp tabs inside their
  `open_temp_tabs` entry (`"profile"`), so it goes when the tab is removed. `FeedListMixin._getProfile()`
  loads it lazily; `applyTabEdit(profile)` stores and applies the filter. `MainWindow.editCurrentTab()` opens the dialog.

## Settled decisions
- Dialog title "Edit tab: <name>", toolbar button "Edit this tab...". One page, no notebook. Permanent tabs are not renamable.
- Settings per tab only; no user-wide default; fallback is the built-in default.
- Column headers are not user-editable: derive them (a part that is exactly one variable gets that variable's
  header, default Embed / Author / Message / Posted; otherwise "Column N", or "Post" for a single column).
- Templates keep multi-column rows (NVDA reads the cells joined by "; ", skipping empty ones; verified in NVDA source).
- Settings > Display > "Show author as" goes away once templates apply (no migration). Tab names then use a
  fixed rule: display name if known, else @handle.
- Filter: TWDA style. After OK say "Filter set. N posts shown, M hidden." (or "Filter removed. N posts shown.");
  status bar "<tab> U unread N total, filter hides M". Search tabs use the same internal filter (Bluesky search has
  no media/reply operators); an "Edit search" flow like TWDA's (replace the tab with new parameters) comes later.
- Column reordering with Ctrl+Shift+Left/Right is dropped (parked; `wx.ListCtrl.SetColumnsOrder` exists and NVDA
  reads rows in display order, in case it is ever wanted).

## Next work, in order
1. **Settle round 11 first.** Ask which parts are applied. Keep: filter counts, layout, `_embed_sound_events` /
   `_post_sound_events` (a quote with media has two events). **Sound overlap is unresolved:** I verified only that
   `nvwave.playWaveFile` stops the previous sound (module-global player); I did not check other ways, and the user
   says TWDA overlaps sounds without mixing. Get TWDA's sound-playing code and copy its approach. Then remove
   `mix_wavs`, `_mixed_path`, `play_together`'s mixing and the Diagnostics probe "Sound mixing" if superseded.
2. **Apply the template to tabs (the actual feature, not done yet).** Columns come from `render_cells`:
   - `FeedListMixin`: `_buildFeedListColumns` (headers/widths from the template), `_rowCells`, `_insertRow`
     (Explore is a non-virtual list), `_rowParts`, `_onTimeRefreshTick` (today `TIME_COLUMN_INDEX`; use the columns
     whose part uses `$when`; Notifications keeps index 2), rebuild columns in place on change keeping focus.
   - `UserTimelineTabWindow._rowCells` writes the "Pinned:" prefix into `cells[2]`: use the column that holds `$message`.
   - Consumers must follow the same row text: `_copyFocusedPostRow`, Alt+number, Ctrl+J, Space, `autoread._row_text`
     (CacheSource needs the tab's identity to read its profile from the database: `_resolve_cached_tab` must return it).
   - Remove "Show author as": `_currentAuthorMode`, `_authorLabel`, `userActions._displayLabel`, `DisplayPanel`, autoread `_mode`.
   - Known edge: `[$likes likes][, $reposts reposts]` renders ", 2 reposts" when likes is empty; decide whether to trim edge separators.
   - ListCtrl cells hold about 511 characters; a one-column template can overflow (chat splits into a second column).
   - Store `"template"` in the tab profile; remove `TEMPLATE_NOTE`; add Diagnostics checks (no test files).
3. Templates for Notifications, Chat messages and user lists (variables sketched: notifications `$user $reason $subject
   $subjecthandle $when`; chat `$from $message $reactions $replyto $when`; users `$handle $name $bio`).
4. Filter follow-ups: Home tray count with the filter, background-sync announcement aware of the filter.
5. Cross-check with TWDA (the user supplies sources; explore.py already read): Edit search flow, Explore advanced search
   extras (`searchPosts` accepts author, mentions, since, until, lang, domain, url, tag, sort; NVSky uses four),
   share `rowFormat.py` and `tabEditor.py` with TWDA (they only need `uiutil.EscapeCloseDialog` and `nvdaUi.message`).
6. Edit own list (rename and description) plus showing the list description: reuse `AddListDialog` prefilled with the
   purpose locked, write back with `_put_record` after reading the existing record.
7. Optional: `SubscribeListDialog` still has its own typeahead (a `wx.Choice`, does not fit `UserSearchMixin`).
8. Release prep: I18N (.pot/.po), then the first release.
