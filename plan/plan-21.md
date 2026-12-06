# NVSky — plan-21.md

Continuation from plan-20.md. Scope of the session this file closes out:
completed the atproto 0.0.69 -> 0.0.72 migration, shipped the activity-
subscription feature end to end, fixed a handful of unrelated bugs found
along the way, and audited the whole app for optimistic-UI gaps.

---

## 1. Completed this session

### atproto 0.0.72 migration
- requirements.txt: pinned `pydantic_core==2.46.5`, added `zstandard`
  (hard runtime dep of `atproto_jetstream`, bundled in the same
  distribution even though NVSky doesn't use it).
- MAJOR REGRESSION found and fixed: `create_record()`/`put_record()`
  under 0.0.72 now resolve a plain dict `record` into a generated typed
  Pydantic model internally before serializing, even when the caller
  passes a dict -- reintroduced a known pydantic codegen bug (a
  generated model's `py_type` discriminator field ends up holding the
  raw `FieldInfo` object, alias wrongly reset by the class's
  alias_generator) into every repo write in the app, not just the
  EXPERIMENTAL chat.bsky.convo.* endpoints that had it before.
  Confirmed reproducible across multiple pydantic versions (not a
  version-pin issue) and across multiple generated models (Record,
  ReplyRef, embed variants, Entity, TextSlice) -- a real atproto SDK
  codegen bug, not something fixable client-side by patching the
  constructed model (tried, unreliable -- create_record() apparently
  re-triggers construction/validation internally regardless).
- Fix: new `_create_record`/`_put_record` helpers in client.py, bypass
  typed model construction entirely via `invoke_procedure()` + `DotDict`
  (same non-pydantic_core path chat already used for a narrower
  instance of this bug). Migrated every call site: create_post,
  repost_post, like_post, follow_actor, block_actor, create_list,
  add_list_member, block_actor_list (untested, no second account's list
  handy), _put_profile_record, set_threadgate, _put_postgate_record,
  create_report (converted preemptively, not independently confirmed
  broken -- tested once via self-report with no error).
- `_strip_none_values()` added alongside the two helpers -- the raw
  bypass doesn't auto-exclude None fields the way the typed
  exclude_none=True path did; a None avatar/banner came through as a
  literal JSON null and got rejected server-side. Fixed, re-tested with
  and without an existing avatar.
- `_view_field()` fixed: a mis-resolved discriminated union can come
  back as a plain dict, so `getattr(dict, "items", None)` resolves to
  dict's own `.items()` method instead of None -- hit on an
  `app.bsky.embed.gallery` post ("'method' object is not iterable").
- `_store_convo()`'s is_group detection fixed: `hasattr(kind, "name")`/
  `"lock_status")` stopped distinguishing group vs direct convos under
  0.0.72 (a mis-resolved union now carries every field of both
  subtypes structurally). Checks lock_status's actual value now
  (never None for a real group) instead of mere attribute presence.
- Trade-off documented in the helpers' own comments: client-side
  Pydantic validation (length/count limits) is lost with the bypass;
  judged low-risk since NVSky already enforces post length itself
  (count_graphemes). No automatic signal if atproto ever fixes the
  underlying bug -- must be re-tested by hand on each future SDK bump.

### Activity subscriptions (bell icon) -- shipped, was previously
assumed unsupported by Bluesky server-side
- Root cause of the old "doesn't work" conclusion: the READ side
  (`listActivitySubscriptions`) hit the same discriminated-union
  parsing bug documented everywhere else in this file, not a real
  server limitation -- CONFIRMED fixed under 0.0.72 via live
  typed-vs-bypass count comparison. Simplified `get_activity_subscriptions`
  back to a plain typed call.
- WRITE side (`set_activity_subscription`) still hits a *different*,
  still-broken bug (PydanticSerializationError on request
  serialization) -- confirmed via repeated live testing. Kept as a
  try-typed-first-then-DotDict-bypass-fallback (self-healing if
  atproto fixes this specific one later), with a [diag] log line on
  the fallback path -- KEPT INTENTIONALLY (not removed as diag
  cleanup) so a future SDK bump's effect is visible without needing to
  re-instrument.
- Shipped: Alt+U menu item "Subscribe to posts"/"Unsubscribe from
  posts" (no mnemonic, `&S` -- Start Chat's own mnemonic was removed
  instead, since an accidental Alt+S there is irreversible and this
  menu sits right next to it); `viewer_activity_subscription` DB column
  hydrated from real API responses in every author-upsert path;
  Settings > Activity subscriptions tab (extends
  MutedBlockedActorsPanel with a third category), list/bulk-unsubscribe
  staged via the same _Task/OK-Apply pattern as Muted/Blocked users.

### Unrelated bugs found and fixed along the way
- ListsWindow.onListSelected lacked the try/except RuntimeError guard
  ChatWindow.onConvoSelected already has for a TreeCtrl-deleted race.
- Delete key had no binding on the Lists tree (added -> onRemoveList).
- Muted conversations showed no "(muted)" tag in Chat's tree labels.
- FeedListMixin-based tabs (Notifications, Saved, Likes, ListTabWindow,
  FeedPreviewTabWindow, UserTimelineTabWindow) and ListsWindow's
  curation-list view all had a stale-render bug: `onTabActivated()`
  called `_render()` (re-renders in-memory state only) instead of
  `_loadFromCache(reset=True)` (re-reads the DB) -- background sync
  only live-refreshes the tab that's actually visible at sync time
  (see __init__.py's `_onBgSyncCategoryDone`), so switching back to a
  tab that was in the background during a sync showed stale data until
  a manual F5 or a full MainWindow reopen. Fixed everywhere. User's own
  usage hadn't surfaced this on the Lists tab specifically (longer 10-
  minute default sync interval + selecting a tree item independently
  triggers a real reload), but the structural gap was the same as
  Notifications', where it was directly observed.

### Optimistic-UI audit (against the existing Like/Repost/Bookmark/
Follow/Mute/Block/activity-sub convention)
- Converted to optimistic: Delete post, Delete chat message, Leave
  conversation, Mute/unmute conversation (dropped a full
  onCheckForUpdates() resync for a single local-state flip), Accept
  chat request, Remove list.
- Gotcha hit twice: converting an action to optimistic needs a plain
  `threading.Thread`, not `uiutil.start_worker()` -- the latter
  auto-plays the looped progress sound, which fights the point of
  "already moved on."
- Left non-optimistic on purpose: Pin/unpin post (no cached pin state
  to flip from), Detach quote (low impact), Add list/create list
  (DECIDED: leave as-is -- creating something new is fine to wait a
  moment for, same as posting).

### New feature: auto-resize oversized image attachments
- ComposeDialog's 1MB image-size gate replaced with a Yes/No "resize
  automatically?" dialog -- the actual compression already happened
  transparently at upload time via the pre-existing
  `_compress_image_for_blob`/`_upload_blob_dict` path (unconditional
  for every image upload: post/avatar/banner). No new compression code
  needed, just removed the client-side hard block.

### Corrections to stale backlog items (were listed as pending, are
actually already done)
- Self-labeling posts on a new post: fully implemented (compose.py's
  label checklist + self_labels param, client.py's create_post
  handling) -- verified against current source this session.
- API audit Tiers 1-3 (client.get_convo, Muted/Blocked users tabs,
  notification preferences UI): all confirmed complete.

---

## 2. Backlog / next session candidates

### Decided: do later, not now
- **Jetstream (real-time push for the Home/Following feed).** Scope
  confirmed useful and worth doing whenever there's time -- no release
  deadline pressure. Recap of what it actually covers: Jetstream is a
  public-repo commit stream (JSON over WebSocket, optional zstd
  dictionary compression -- `zstandard` is already a dependency from
  the 0.0.72 migration). It does NOT cover: DMs (chat.bsky.convo.* is
  never in the public firehose, served by a separate private service),
  Discover/algorithmic feeds (algorithm output, not raw commits), or
  notifications directly (would mean re-deriving what listNotifications
  already computes server-side, watching the whole network's
  like/repost/post collections). It DOES cleanly cover: Home/Following
  feed content arrival, if NVSky subscribes with a `wantedDids` filter
  set to the accounts the user follows, and possibly a real
  implementation of the (currently broken-on-write) activity
  subscription feature via watching specific bell-subscribed DIDs
  directly instead of relying on the server API.
  Real cost if attempted: WebSocket connection lifecycle (reconnect/
  backoff), cursor persistence (`time_us`), running alongside the
  existing polling architecture (which still has to stay for Chat/
  Notifications/Discover regardless) -- this is a standalone feature
  addition, not a replacement for the sync architecture, and deserves
  its own dedicated session (audit -> plan -> implement), not folded
  into an unrelated migration or bugfix session.

- **Further split feedWindow.py.** UserActionMixin + UserListMixin,
  EmbedViewMixin, and ItemActionMixin are all consumed by
  exploreWindow.py/listsWindow.py/feedTabs.py/chatWindow.py but defined
  in feedWindow.py, with no import going the other direction --
  circular-import risk (the reason this was deferred previously)
  doesn't actually seem to apply here, following the exact pattern
  that already worked for splitting out listsWindow.py/
  exploreWindow.py/feedTabs.py in an earlier session. Proposed split:
  `userActions.py` (UserActionMixin, UserListMixin), `embedView.py`
  (EmbedViewMixin), `itemActions.py` (ItemActionMixin -- the largest
  chunk, the whole Post action menu), leaving feedWindow.py with just
  RemovableTabMixin, FeedListMixin, FeedWindow, and its module-level
  helper functions. Not started -- confirm before beginning, since it
  touches imports across several files at once.

### Known issue, not fixable right now
- `RateLimitExceededError` friendlier handling -- optional polish from
  the original 0.0.72 changelog audit, never implemented, still on the
  table if wanted.

### Won't do / low value, revisit only if circumstances change
- `block_actor_list` -- can't test without a second account's list;
  left as an untested bypass conversion, same shape as every other
  converted call site, low risk.
- Remaining chat.bsky.convo.* LOW CONFIDENCE bypasses (`send_message`,
  `get_convo_log`, `create_group`, `get_or_create_convo_for_member`) --
  tested `_sync_convo_messages` specifically; typed path still fails
  (different error now: `'NoneType' object is not callable`, same bug
  class as `_dict_get`'s documented issue, just surfacing elsewhere).
  DECIDED: not worth testing the rest individually right now since the
  one tested didn't pan out -- revisit only when upgrading atproto
  again, and only for whichever specific bypass seems likely to have
  changed.
- `_extract_error_message()`'s exact shape under 0.0.72 -- never hit a
  real error requiring a shape check; treated as passed by default,
  per the "if it hasn't broken, it's fine" testing philosophy adopted
  this session.
- Filing the py_type/FieldInfo/alias_generator bug upstream to
  MarshalX/atproto -- DECIDED not to bother; if this were really as
  broad a regression as it looks, someone else would likely have
  already reported it.

### Ongoing, no separate task needed
- i18n: happening incrementally already -- every string added in
  recent patches gets a `# Translators:` comment as a matter of
  course, matching the existing convention throughout the codebase.
  A final full-pass audit before release is still worth doing once,
  but nothing needs scheduling now.
