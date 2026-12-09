# NVSky handoff (end of the 6-round refactor)

Paste this at the start of the next chat, together with a **fresh source dump** (the project file
`NVSky-29.md` still holds the layout from before the refactor; it is stale).

## State
- Refactor rounds 1-6 are applied by the user and tested on overall use (not every feature, e.g. avatar
  upload is hard to check). Working source = the old dump + all round patches.
- Never released. No .po/.pot exist yet; I18N is done once before the first release.
- Plain-English patch format: PATCH N/Total, one old_str/new_str pair per fence, applied with the user's
  Notepad++ script. Big mechanical changes were sent as whole files or "delete lines X-Y" instructions.

## New module map
| Module | What it holds |
|---|---|
| `postText.py` | Leaf helpers: post/embed text, label visibility, `_announce_now`, `_search_feed_key`, `propagate_post_state`, `sync_like_state`. No imports of feedWindow. |
| `feedWindow.py` | `RemovableTabMixin`, `FeedListMixin` (now with `_removePostFromList`), `FeedWindow` (Home). No re-exports. |
| `userActions.py` / `itemActions.py` / `embedView.py` | Mixins; import `postText`, never `feedWindow`. |
| `postTabs.py` | `PostBrowserTabWindow` base, `ThreadTabWindow`, `QuotesTabWindow`. |
| `feedTabs.py` | `ProfileDialog`, `UserListTabWindow`, `UserTimelineTabWindow`, `FeedPreviewTabWindow`, `SavedWindow`, `LikesWindow`. |
| `chatDialogs.py` | All chat dialogs (new chat, join group, invite link, join requests, manage members, share to chat). |
| `chatWindow.py` | `ChatWindow`, `ConvoTabWindow`, shared message mixin. |
| `uiutil.py` | Adds `EscapeCloseDialog` (base of the non-modal dialogs) and `user_choice_label`. |
| `mainWindow.py` | Adds `currentOriginKey()`. |
| `client.py` | Facade: session, feed/post sync, posting, profile, lists, users; re-exports the four modules below with `from .clientX import *`. |
| `clientCore.py` | `models`, `_dict_get`, `_view_field`, link facets, `build_facets`. Leaf. |
| `clientChat.py` | Chat/group calls, `_chat_invoke`, chat cache sync. |
| `clientPrefs.py` | Saved feeds, muted words, content labels, notification prefs. |
| `clientMedia.py` | Blob and video upload (`upload_blob_dict` is public now). |
| `settings.py` / `settingsKeymap.py` | Settings dialog; Keymap page and key-capture dialog. |

Shared helpers added: `client.fetch_user_list`, `client.sync_lists`, `client._paginate`, `client._post_base_row`,
`client._store_author_view`.

## Small behaviour differences introduced
- Thread tab Post-action menu now has mnemonics (same as Quotes).
- Closing a Quotes tab now deletes its cache entry (it used to leak).
- Ctrl+F5 reload of Lists with zero lists now resets the right pane.
- `JoinRequestsDialog` uses `GetFocusedItem()`.

## Not done from the original plan (optional)
- Shared search+checklist mixin for `NewChatDialog`, `ManageGroupMembersDialog`, `ManageMembersDialog` (lists); about 70% duplicated.
- `settings.py` `DisplayPanel` is still large (tabs, tray, content labels, notifications).
- Stale comment in `compose.py` about "feedWindow.py's loading beep".

## Next work (in this order)
1. **atproto 0.0.73 -> 0.0.75.** Expect 73->74 to change more than 74->75. Read the changelogs, grep our
   typed SDK calls and the raw/bypass code (`_put_preferences`, `_chat_invoke`, `_create_record`, `_fetch_thread_json`,
   `_pref_to_dict` FieldInfo workaround), run Diagnostics "Typed SDK calls vs raw bypass" and "Typed vs raw: same data?".
   Libraries are upgraded from Settings > Diagnostics > Upgrade libraries.
2. **Cross-check with TWDA** (formerly TweetAccess; same idea on another platform). The user supplies the source.
   Look for features, shortcuts, announcements and structure worth pulling into NVSky. A few remaining features wait on this.
3. **Edit own list** (rename and description) plus showing list description: Lists tab has remove / manage members only.
   Idea: reuse `AddListDialog` prefilled, purpose locked, write back with `_put_record` after reading the existing record.
4. Release prep: I18N (.pot/.po), then the first release.
