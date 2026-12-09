# NVSky handoff (end of round 15)

Paste this at the start of the next chat with a **fresh full source dump** (patch sets 12 to 15 touched most files).
Keep rounds small and say what is being done. Before inventing a mechanism, ask what TWDA does (the user can paste its code).

## Rules that still hold
- Patch format and process: the project instructions and the skill nvda-addon-dev (`@@@` format, applied with the real script before delivery).
- No standalone test files. Checks go into Diagnostics (no `_()`, no Translators comments there).
- Every new wx control gets a mnemonic; check conflicts only inside the same dialog. Comments minimal.
- Every new `_()` string gets a Translators comment. The user handles the .pot/.po files later.
- Never released: no migrations, no compatibility shims.
- Before delivering: besides compile and pyflakes, import every module with stubs (module-level order bugs, such as a name used before it is defined, are not caught by pyflakes). Round 15 shipped with such a bug in tabSpecs.py (`_KIND_WIDTHS` used `_VARIABLE_WIDTHS` before its definition); the user fixed it by moving `_VARIABLE_WIDTHS` up.

## State
| Set | What | Status |
|---|---|---|
| 12 | Templates applied to post tabs, filter counts, Edit tab layout, Diagnostics self-checks; sound work of patch-11 dropped | applied, tested OK |
| 13 | Edit tab dialog sized to its content | applied |
| 14 | Preview is a read-only multiline box (Tab skips a read-only single-line edit) | applied, tested OK |
| 15 | Templates for Notifications, Chat messages, user lists (UserListTabWindow, PeopleWindow); `TabProfileMixin`; tray Home count follows the Home filter; Edit list and Description in the Lists context menu (`client.update_list`) | applied with the ordering fix, **not yet tested** |

## Decisions
- Kinds of rows: post, notification, message, user (`tabSpecs.DEFAULT_TEMPLATES`). Defaults reproduce the old columns and headers exactly.
- Chat: `$message` is the first part of a long message and `$more` the rest (the 511-character cell limit); `$text` is the plain text. Speaking and copying use the whole message.
- User lists: `$handle` includes the @. Explore's People results keep the default user template (Explore's profile belongs to its posts).
- "Show author as" is gone; fixed rule: display name if known, else @handle.
- Tray: only the unread count follows the Home filter; nothing says how many posts are hidden.
- Edit list: name and description only; the type of a list can't change; the Description item is available for every list.

## Failed or dropped approaches
- Overlapping sounds by mixing wave files: dropped. `nvwave.playWaveFile` stops the previous sound, but TWDA overlaps sounds without mixing: get TWDA's sound-playing code first. Until then a quote with media plays its sounds one at a time (the code of patch-11 `_post_sound_events` is not applied).
- A read-only single-line TextCtrl is skipped by Tab: use a multiline one.

## Tests still to run (user)
- Round 12: Auto read with the main window open and closed (follows the template and filter), relative time refresh in a column with `$when`, pinned post prefix in a user timeline (on the `$message` column), Ctrl+C on a post (copies the whole row now), Settings > Display has no "Show author as", Diagnostics (plain Run probe: any `[FAIL]` line is a failure; passed steps are hidden).
- Round 15: Edit this tab on Notifications, Chat (and a popped-out chat), Followers/Following tabs and the People tab (columns change, headers are right, Reset to default); Alt+number, Ctrl+J, Ctrl+C and Space in chat still read the right text; reactions redraw the row; sending a message shows the optimistic row; tray count with a filter on Home; Lists: Edit list (rename, description, check on bsky.app) and Description.
- `client.update_list` reads the record with a raw getRecord call: verify it round-trips (avatar, purpose kept).

## Known edges
- `[$likes likes][, $reposts reposts]` renders ", 2 reposts" when likes is empty: decide whether to trim separators at the edges.
- A one-column template can exceed the ListCtrl cell limit (about 511 characters) in non-virtual lists (Explore, chat); virtual lists are not verified.
- Thread and quotes tabs (`PostBrowserTabWindow`) and Explore's People results still have fixed columns.

## Next work, in order
1. Run the tests above; fix what they show.
2. **TWDA cross-check (big; check everything, the user supplies the sources):** the Edit search flow (replace the tab with new parameters); Explore advanced search extras (`searchPosts` accepts author, mentions, since, until, lang, domain, url, tag, sort; NVSky uses four); share `rowFormat.py` and `tabEditor.py` with TWDA (they only need `uiutil.EscapeCloseDialog` and `nvdaUi.message`); sound overlap (see above); compare every feature, not only these.
3. Templates for the thread and quotes tabs and Explore's People results if wanted.
4. Filter follow-ups: background-sync announcements aware of the filter (the tray part is done).
5. Optional: `SubscribeListDialog` with `UserSearchMixin` (not recommended: it picks a single user from a `wx.Choice`, also runs with a preselected user and no search; the mixin is built for check lists, so it would change a working dialog to save about 25 lines).
6. Release prep: the strings are in place; the user handles the .pot/.po; then the first release.
