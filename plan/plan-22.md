# NVSky — plan-22.md

Continuation from plan-21.md. Scope of the session this file opens:
pre-release review pass across the whole codebase, focused on comment
accuracy/conciseness and removing any leftover debug/temporary code --
in preparation for the project's first public release.

---

## 1. Closed out from plan-21.md

### Jetstream (real-time Home/Following/Lists updates) -- SHIPPED
- Full implementation: connection infra (jetstream.py), Home feed
  (post + repost), Lists (post only, matches bsky.app's own list-feed
  behavior of excluding reposts), Settings toggle with auto-start on
  plugin load, cursor persistence across restarts, replay-dedup on
  reconnect, burst-collapsed notifications after a sleep/reconnect gap.
- Known permanent limitations (documented for user-facing readme):
  Lists' member list is read once at Jetstream start -- adding/
  removing members requires toggling Jetstream off/on (or an NVDA
  restart) to pick up the change. Does not cover Notifications, Chat,
  or Discover (protocol/scale limitations, not implementation gaps --
  see plan-21.md's original Jetstream scoping notes).
- Considered and explicitly DECLINED: extending Jetstream to activity-
  subscription notifications ("subscribed-post"). Investigated fully --
  READ/WRITE both confirmed working via the existing raw-JSON bypass,
  normal sync (F5/bgsync) already surfaces these correctly with real
  post content since this session's notification-display fix (see
  below). Real-time speed-up judged not worth the added complexity
  (a second local DID list to maintain, dedup risk against the normal
  sync path, forced Jetstream restarts on every subscribe/unsubscribe)
  for a feature that already works correctly end to end, just on a
  polling cadence.

### RateLimitExceededError friendlier handling -- DONE
- `_extract_error_message()` (client.py) now detects a rate-limit
  error by exception class name or a plain HTTP 429, and surfaces a
  human-readable wait-time message (using the RateLimit-Reset header
  when present) instead of the SDK's raw exception text.

### Activity-subscription notification display bug -- FIXED
- CONFIRMED: `subscribed-post` (hyphenated -- this is the real
  `reason` string sent by listNotifications, distinct from the
  underscored `subscribed_post` key NVSky's own
  NOTIFICATION_CATEGORY_TYPES uses internally for the UNRELATED
  putPreferencesV2 endpoint) was never resolved to real post content
  and had no display label, so every subscribed-post notification
  showed as a bare, meaningless "@handle subscribed-post" row.
- Fixed: `_store_notification`/`sync_notifications` now resolve
  subscribed-post the same way as reply/mention/quote (the
  notification's own record IS the new post); notificationsWindow.py
  now maps it to a real label ("New post").
- Confirmed via testing: notification VOLUME for a subscribed account
  correctly excludes plain reposts (activity subscription only covers
  app.bsky.feed.post creates, both plain posts and quote posts --
  per set_activity_subscription's own {"post", "reply"} payload) --
  this is intentional platform behavior, not a bug, and needed no fix.

### Background-sync announcement wording -- FIXED
- Chat's background-sync announcement used the same generic "New post
  in: X" / "New activity: X" wording as every other category, with no
  indication the name was a conversation, not a feed/list. Chat now
  gets its own wording ("New chat with X" / "New chats with X, Y").

### Self-repost jetstream/sync interaction bugs -- FIXED (2 rounds)
- Round 1: a background/manual sync's getTimeline response for a post
  the account itself just reposted (via Jetstream) could come back
  with no `reason` at all, silently clobbering the repost framing and
  sinking the post to its own original (older) indexed_at. Fixed by
  preserving existing self-repost state when a sync response doesn't
  frame the post as a repost at all.
- Round 2: posts/feed_items hold one row per uri -- reposting a post
  that a FOLLOWED account had ALSO reposted meant that account's own
  repost entry (arriving later in the same timeline page) overwrote
  the user's own repost framing on the same row. Fixed by checking
  viewer.repost (server-confirmed "I still repost this") before
  letting another account's repost framing win.
- Both fixes are QA'd; no outstanding repro known as of this writing.

### Repost/reply/copy-row UX polish -- DONE
- Ctrl+C on a focused post row (FeedListMixin, ThreadTabWindow,
  QuotesTabWindow) no longer includes the formatted post time --
  confirmed not useful in practice once actually used day to day.

---

## 2. This session's scope: pre-release review pass

Decided approach, given the size of the codebase (a full "review
everything, patch every comment" pass in one go is not realistic --
this is a file-by-file audit, done incrementally, patches sent only
where a real problem is found):

### 2a. What counts as "a real problem" (patch-worthy)
- A comment that describes a bug/limitation as CURRENT when the code
  beneath it has since been fixed (the exact class of mistake made
  repeatedly this session with get_activity_subscriptions' own
  docstring -- read the comment, trusted it, never checked the code).
- A comment block whose TEMPORARY/DEBUG marker was never followed up
  and removed once its purpose was served (the debug_dump() call in
  _store_notification, just cleaned up above, is the exact pattern
  to hunt for elsewhere).
- A comment so long it now obscures the three or four lines of code
  it's attached to, where the same information could be said in one
  or two sentences.
- Comments describing "LOW CONFIDENCE" or "CONFIRMED via testing"
  that no longer reflect reality (something proven broken has since
  been fixed elsewhere, or vice versa).

### 2b. What does NOT get touched
- Working comments that are already short, accurate, and add real
  value (there are many -- this file's own convention of documenting
  *why*, not *what*, is worth preserving, not stripping wholesale).
- No code logic changes in this pass -- comment/cleanup only. Any
  real bug spotted along the way gets its own separate, explicitly
  flagged patch, not folded silently into a "just comments" patch.

### 2c. Proposed order (one file at a time, confirm before moving on)
1. client.py (largest file, most LOW CONFIDENCE/CONFIRMED markers
   accumulated over multiple SDK-migration sessions -- highest risk
   of stale claims)
2. jetstream.py + the Jetstream-related sections of __init__.py
   (newest code this session -- check for leftover debug scaffolding
   specifically, e.g. anything still named _jetstreamSeenUris-style
   or referencing removed features like poll_interval)
3. db.py
4. chatWindow.py
5. feedWindow.py / itemActions.py / userActions.py / embedView.py
   (post-refactor split -- check the re-export docstring in
   feedWindow.py still matches reality, no leftover references to
   the old single-file structure)
6. feedTabs.py / listsWindow.py / notificationsWindow.py /
   exploreWindow.py
7. settings.py (largest UI file, most copy-pasted panel boilerplate)
8. mainWindow.py / compose.py / uiutil.py / soundpack.py /
   timeutils.py / attachments.py / crypto.py (smaller, lower risk)

Each file reviewed produces either "no changes needed" or a small
batch of targeted patches -- never a full-file rewrite unless the
user explicitly asks for one.

---

## 3. Backlog carried over, unchanged from plan-21.md

- Content label support beyond the 4 hardcoded categories (porn/
  sexual/nudity/graphic-media) -- confirmed via a real bsky.app
  screenshot that a single labeler can expose 20+ categories, and
  different labelers expose entirely different sets. Requires
  discovering per-labeler label definitions dynamically (labeler
  service lexicon), not just widening a hardcoded list. Scoped as
  its own dedicated session, same size class as the atproto 0.0.72
  migration or Jetstream itself -- not started.
- Further split feedWindow.py's remaining structural pieces --
  SUPERSEDED: UserActionMixin/UserListMixin/ItemActionMixin/
  EmbedViewMixin already split out into userActions.py/itemActions.py/
  embedView.py this project (see plan-21.md's item 7 and this
  session's own refactor). feedWindow.py now holds only
  RemovableTabMixin, FeedListMixin, FeedWindow, and shared module-
  level helpers -- no further split identified as worthwhile.
- RateLimitExceededError -- SUPERSEDED, see section 1 above (done).
- block_actor_list -- still untested, still can't test without a
  second account's list. No change.
- Remaining chat.bsky.convo.* LOW CONFIDENCE bypasses -- still not
  worth testing individually; revisit only on next atproto upgrade.
- _extract_error_message()'s exact shape -- still never hit a real
  error requiring a shape check.
- Filing the py_type/FieldInfo/alias_generator bug upstream -- still
  decided not to bother.
- i18n -- still happening incrementally, nothing to schedule.

---

## 4. Release readiness checklist (new, for this session)

Not started yet -- listed here so nothing gets missed once the
comment-review pass (section 2) is done:
- [ ] README pass: document Jetstream (what it does, its Settings
      toggle, the Lists-membership-snapshot limitation, what it does
      NOT cover)
- [ ] Version bump + manifest.ini review
- [ ] Final debug_dumps/ folder sweep -- confirm no leftover files
      from this session's testing ship in the release package
- [ ] Fresh-install smoke test (no prior config/DB) on a clean profile
- [ ] Changelog draft covering plan-19 through plan-22