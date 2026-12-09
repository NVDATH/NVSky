"""
Notifications tab for NVSky.

A FeedListMixin host backed by the `notifications` table (a notification
isn't shaped like a post).
"""
import wx

import ui as nvdaUi

from ..base import db
from ..bsky import client
from ..base import uiutil
from ..base import keymap
from .feedWindow import FeedListMixin, _VirtualPostList
from ..posts.itemActions import ItemActionMixin
from ..posts.userActions import UserActionMixin
from ..posts.embedView import EmbedViewMixin
from ..posts.postText import (
    _format_post_time,
    _announce_now,
    _post_web_url,
    _compose_copy_text,
)


def _describe_notification(notif: dict) -> str:
    reason = notif.get("reason")
    subjectText = (notif.get("subject_text") or "").replace("\n", " ").strip()
    label = {
        # Translators: Notification-type label.
        "like": _("Liked"),
        # Translators: Notification-type label.
        "repost": _("Reposted"),
        # Translators: Notification-type label.
        "follow": _("Followed you"),
        # Translators: Notification-type label.
        "reply": _("Replied"),
        # Translators: Notification-type label.
        "mention": _("Mentioned you"),
        # Translators: Notification-type label.
        "quote": _("Quoted"),
        # Translators: Notification-type label -- the bell-icon activity subscription feature (subscribed to someone's new posts).
        "subscribed-post": _("New post"),
        # Translators: Notification-type label -- someone liked a post you reposted.
        "like-via-repost": _("Liked your repost"),
        # Translators: Notification-type label -- someone reposted a post you reposted.
        "repost-via-repost": _("Reposted your repost"),
        # Translators: Notification-type label -- someone joined through your starter pack.
        "starterpack-joined": _("Joined your starter pack"),
        # Translators: Notification-type label -- your account was verified.
        "verified": _("Your account was verified"),
        # Translators: Notification-type label -- your account's verification was removed.
        "unverified": _("Your verification was removed"),
    # Translators: Fallback notification-type label when the reason is unrecognized.
    }.get(reason, reason or _("Notification"))

    if reason == "follow":
        return label
    if subjectText:
        # Translators: Notification row combining its type and the related post's text. First {} is the type label, second {} is the post text.
        return _("{}: {}").format(label, subjectText)
    return label


class NotificationsWindow(FeedListMixin, ItemActionMixin, UserActionMixin, EmbedViewMixin, wx.Panel):
    """
    Notifications: likes, reposts, follows, replies, mentions, quotes and
    subscribed-account posts. Permanent tab; FeedListMixin over the
    notifications table.
    """

    TAB_KEY = "notifications"
    SUPPORTS_FOCUS_NEXT_UNREAD = True
    SUPPORTS_SELECT_ALL = True
    TEMPLATE_KIND = "notification"
    VIRTUAL_LIST = True

    def __init__(self, parent):
        super().__init__(parent)

        self._account = db.get_active_account()
        # Translators: Permanent tab label for Notifications.
        self.TAB_NAME = _("Notifications")
        self._feedKey = "notifications"
        self._initFeedListState()

        sizer = wx.BoxSizer(wx.VERTICAL)

        self.postList = _VirtualPostList(self, self._cellAt)
        self._buildFeedListColumns()
        sizer.Add(self.postList, proportion=1, flag=wx.EXPAND | wx.ALL, border=10)

        actionRow = wx.BoxSizer(wx.HORIZONTAL)
        # Translators: Button to open the Post action menu. The current shortcut is appended automatically.
        self.postActionButton = wx.Button(self, label=_("&Post action...") + keymap.hint("post_action"))
        # Translators: Button to open the User action menu. The current shortcut is appended automatically.
        self.userActionButton = wx.Button(self, label=_("&User action...") + keymap.hint("user_action"))
        actionRow.Add(self.postActionButton, flag=wx.RIGHT, border=5)
        actionRow.Add(self.userActionButton)
        sizer.Add(actionRow, flag=wx.LEFT | wx.RIGHT | wx.BOTTOM, border=10)

        self.statusBar = wx.StatusBar(self)
        sizer.Add(self.statusBar, flag=wx.EXPAND)

        self.SetSizer(sizer)

        self.postActionButton.Bind(wx.EVT_BUTTON, self.onPostAction)
        self.userActionButton.Bind(wx.EVT_BUTTON, self.onUserAction)
        self.postList.Bind(wx.EVT_LIST_ITEM_FOCUSED, self.onItemFocused)
        self.postList.Bind(wx.EVT_LIST_ITEM_ACTIVATED, self.onItemActivated)
        self.postList.Bind(wx.EVT_CONTEXT_MENU, self.onPostAction)
        self.Bind(wx.EVT_CHAR_HOOK, self.onCharHook)

        self._updateTitle()
        self._loadFromCache(reset=True)

        if self._account is None:
            # Translators: Announced when opening a tab with no active account.
            nvdaUi.message(_("No active account. Log in from Settings first."))
        else:
            # moveFocus=False: the panel isn't in the notebook yet (see _restoreFocusPosition).
            self._restoreFocusPosition(moveFocus=False)

    def onTabActivated(self):
        # Re-reads from the DB, not just re-renders in-memory state --
        # a background sync may have updated this tab's data while it
        # wasn't the active tab (see __init__.py's _onBgSyncCategoryDone,
        # which only live-refreshes the currently-visible tab).
        self._loadFromCache(reset=True)
        if self._account is not None:
            # Translators: Announced when switching to this tab. {} is the tab name.
            nvdaUi.message(_("{} tab").format(self.TAB_NAME))
            self._restoreFocusPosition()

    def _dbGetPage(self, before_indexed_at=None, limit=None):
        return db.get_notification_page(self._account["id"], before_indexed_at=before_indexed_at, limit=limit)

    def _dbGetUnreadCount(self):
        return db.get_unread_notification_count(self._account["id"])

    def _syncPage(self, atprotoClient, cursor, limit):
        return client.sync_notifications(atprotoClient, self._account["id"], cursor=cursor, limit=limit)

    def _markItemRead(self, notif):
        db.mark_notification_read(notif["uri"])

    def _setMarkRead(self, post, read: bool):
        # Mark as... acts on the focused notification, not on the post it is about.
        notif = self._getFocusedPost()
        if notif is None:
            return
        if read:
            db.mark_notification_read(notif["uri"])
            notif["is_read"] = 1
            # Translators: Announced after marking a notification read.
            message = _("Marked as read.")
        else:
            db.mark_notification_unread(notif["uri"])
            notif["is_read"] = 0
            # Translators: Announced after marking a notification unread.
            message = _("Marked as unread.")
        self._updateStatusBar()
        _announce_now(message)

    def onItemActivated(self, evt):
        # Enter acts on the post the notification is about, not on the notification record.
        notif = self._getFocusedPost()
        if notif is None:
            return
        action = self._enterAction()
        if action == "toggle_read":
            read = not notif.get("is_read")
            if self.postList.GetSelectedItemCount() > 1:
                self._markSelectedNotificationsRead(read)
            else:
                self._setMarkRead(None, read)
        elif action == "menu_post":
            self.onPostAction()
        elif action == "menu_user":
            self.onUserAction()
        elif keymap.is_user_action(action):
            self.runUserShortcut(action, notif["author_did"], notif["handle"], notif.get("display_name"))
        else:
            self.runPostShortcut(action)

    def _bulkMarkRead(self, rows):
        db.mark_notifications_read([row["uri"] for row in rows])

    def onDeletePostShortcut(self):
        # Delete would otherwise target the post behind the notification.
        # Translators: Announced when Delete is pressed on a notification.
        nvdaUi.message(_("Delete doesn't apply to notifications. Use the Post action menu to manage the post."))

    def onUserAction(self, evt=None):
        notif = self._getFocusedPost()
        if notif is None:
            # Translators: Announced when the user-action menu is invoked with no notification focused.
            nvdaUi.message(_("No notification selected."))
            return
        self.showUserActionMenu(notif["author_did"], notif["handle"], notif.get("display_name"))

    def _copyFocusedPostRow(self):
        notif = self._getFocusedPost()
        if notif is None:
            return
        parts = self._rowParts(self.postList.GetFocusedItem())
        url = _post_web_url(notif.get("subject_uri"), notif.get("subject_author_handle"))
        uiutil.copy_text_to_clipboard(_compose_copy_text(parts, url))

    def _fullPostContent(self, notif):
        # Translators: Title of the full-notification dialog. {} is who the notification is from.
        title = _("Notification from {}").format(self._authorLabel(notif))
        subjectUri = notif.get("subject_uri")
        return title, _describe_notification(notif), db.get_post(subjectUri) if subjectUri else None

    def onClearCache(self, evt=None):
        if self._account is None:
            # Translators: Announced when clearing cache with no active account.
            nvdaUi.message(_("No active account."))
            return
        confirm = wx.MessageDialog(
            # Translators: Confirmation to clear all cached notifications.
            # Translators: Title of the clear-cache confirmation dialog.
            self, _("Clear all cached notifications? This can't be undone."),
            _("Clear cache"), wx.YES_NO | wx.NO_DEFAULT,
        )
        confirmed = confirm.ShowModal() == wx.ID_YES
        confirm.Destroy()
        if not confirmed:
            return
        db.clear_notifications_cache(self._account["id"])
        self._loadFromCache(reset=True)
        if self._posts:
            self.postList.SetFocus()
            return
        mainWindow = self.GetTopLevelParent()
        checkButton = getattr(mainWindow, "checkUpdatesButton", None)
        if checkButton is not None:
            checkButton.SetFocus()

    # ---------------- post action menu (Alt+A) ----------------

    def _getActionablePost(self):
        notif = self._getFocusedPost()
        if notif is None:
            # Translators: Announced when the post-action menu is invoked with no notification focused.
            nvdaUi.message(_("No notification selected."))
            return None

        subjectUri = notif.get("subject_uri")
        if not subjectUri:
            if notif.get("reason") == "follow":
                # Translators: Announced when Post action is invoked on a follow notification, which has no post.
                nvdaUi.message(_("Follow notifications have no post -- try the User action menu instead."))
            else:
                # Translators: Announced when a notification's post isn't available at all.
                nvdaUi.message(_("This notification's post isn't available -- try Check for updates to resync."))
            return None

        post = db.get_post(subjectUri)
        if post is None:
            # Translators: Announced when a notification's post exists but isn't cached locally yet.
            nvdaUi.message(_("This notification's post isn't cached yet -- try Check for updates to resync."))
            return None
        return post

    def _showBulkPostActionMenu(self, selectedCount):
        # Only bulk mark read/unread (of the notifications themselves) makes sense here.
        menu = wx.Menu()
        markMenu = wx.Menu()
        # Translators: Bulk mark-read menu item. {} is the selected count.
        self._addMenuItem(markMenu, _("Read ({} selected)").format(selectedCount),
                           lambda: self._markSelectedNotificationsRead(True))
        # Translators: Bulk mark-unread menu item. {} is the selected count.
        self._addMenuItem(markMenu, _("Unread ({} selected)").format(selectedCount),
                           lambda: self._markSelectedNotificationsRead(False))
        # Translators: Post action submenu label.
        menu.AppendSubMenu(markMenu, _("Mar&k as..."))
        self.PopupMenu(menu)
        menu.Destroy()

    def _markSelectedNotificationsRead(self, read: bool):
        notifs = self._getSelectedPosts()
        for notif in notifs:
            if read:
                db.mark_notification_read(notif["uri"])
            else:
                db.mark_notification_unread(notif["uri"])
        # Reload from DB rather than patch in-memory state -- avoids
        # guessing the notification dict's exact read-status key name,
        # and guarantees the status bar's unread count matches reality.
        hadFocus = self._listHadFocus()
        self._loadFromCache(reset=True)
        if hadFocus:
            self._guardRefocusAfter()
        # Translators: Announced after marking notifications read.
        # Translators: Announced after marking notifications unread.
        _announce_now(_("Marked as read.") if read else _("Marked as unread."))