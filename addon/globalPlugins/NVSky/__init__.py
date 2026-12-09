import sys
import os
import json
import queue
import threading

_addonDir = os.path.dirname(__file__)
_libDir = os.path.join(_addonDir, "lib")

# Developer-only: libswap.py is left out of release builds.
try:
    from . import libswap
except ImportError:
    pass
else:
    libswap.apply_pending(_addonDir, _libDir)

# Add our own lib/ folder to sys.path FIRST (insert at index 0).
if _libDir not in sys.path:
    sys.path.insert(0, _libDir)

import wx
import globalPluginHandler
import gui
import speech
import ui
import ui as nvdaUi
import addonHandler
from logHandler import log

addonHandler.initTranslation()

from .base import db
from .bsky import bgsync
from .bsky import client
from .base import uiutil
from .base import soundpack
from .bsky import attachments
from .bsky import jetstream
from .posts import postFilter
from .base import timeutils
from .posts.postText import _label_visibility
from .shell.settings import NVSkySettingsDialog, LoginDialog
from .tabs.feedWindow import FeedWindow, FeedListMixin
from .tabs.notificationsWindow import NotificationsWindow
from .tabs.listsWindow import ListsWindow, ListTabWindow
from .tabs.exploreWindow import ExploreWindow
from .tabs.peopleWindow import PeopleWindow
from .tabs.feedTabs import UserListTabWindow, UserTimelineTabWindow, FeedPreviewTabWindow, SavedWindow, LikesWindow
from .tabs.postTabs import ThreadTabWindow, QuotesTabWindow
from .shell.mainWindow import MainWindow
from .tabs.chatWindow import ChatWindow, ConvoTabWindow
from .shell.compose import ComposeDialog
from .shell import tray
from .shell import autoread
from .base import keymap

keymap.configure(lambda: db.get_ui_state("keymap"), lambda text: db.set_ui_state("keymap", text))

BG_SYNC_TICK_MS = 60_000  # check once a minute which categories are due


# Set/cleared by GlobalPlugin.__init__/terminate. Module-level because
# NVSkySettingsPanel is opened via NVDA's own global settings dialog
# (gui.mainFrame.popupSettingsDialog), which has no direct reference to
# GlobalPlugin or MainWindow to call into otherwise -- see
# rebuild_main_window_tabs() below and settings.py's onAccountChanged.
_activePlugin = None


def rebuild_main_window_tabs(focus=False):
    """
    Tells an already-open MainWindow to rebuild every tab against whatever account is active now
    (each tab caches its account when it is constructed).
    """
    if _activePlugin is not None:
        _activePlugin._rebuildTabs(focus)


def get_main_window():
    """
    Returns the live MainWindow instance, or None if it isn't open --
    same rationale as rebuild_main_window_tabs() above: code running
    inside NVDA's own Settings dialog (Feed manager's "View feed...")
    has no direct reference to it otherwise.
    """
    if _activePlugin is not None:
        return _activePlugin._mainWindow
    return None


def open_settings_dialog():
    """
    Accessor for code with no direct GlobalPlugin reference (e.g.
    MainWindow's toolbar Settings button) -- same rationale as
    get_main_window()/rebuild_main_window_tabs() above.
    """
    if _activePlugin is not None:
        _activePlugin.onOpenSettings(None)


def set_jetstream_enabled_runtime(enabled: bool):
    """
    Accessor for settings.py's GeneralPanel (no direct GlobalPlugin
    reference) -- starts/stops the live Jetstream connection to match
    the just-saved Settings toggle, without waiting for the next NVSky
    restart.
    """
    if _activePlugin is None:
        return
    if enabled:
        _activePlugin._startJetstream()
    else:
        _activePlugin._stopJetstream()


def _next_account_id(accounts, activeId, delta):
    """Id of the account `delta` places after the active one (wraps); None with fewer than two accounts."""
    if len(accounts) < 2:
        return None
    ids = [a["id"] for a in accounts]
    start = ids.index(activeId) if activeId in ids else 0
    return ids[(start + delta) % len(ids)]


def switch_account(account_id, after_menu=False):
    if _activePlugin is not None:
        return _activePlugin.switch_account(account_id, after_menu)
    return False


def account_choices():
    """[(account id, menu text)] with unread counts, for the accounts menu."""
    return _activePlugin._trayAccountChoices() if _activePlugin is not None else []


def reopen_temp_tab(entry, position=None):
    if _activePlugin is not None:
        return _activePlugin.reopenTempTab(entry, position)
    return False


def cycle_account(delta):
    if _activePlugin is not None:
        _activePlugin.cycle_account(delta)


_trayTimer = None
TRAY_DEBOUNCE_MS = 300


def refresh_tray():
    """Accessor for code with no GlobalPlugin reference (e.g. FeedWindow):
    re-reads the unread counts and updates the notification area icon.
    Calls within TRAY_DEBOUNCE_MS share one refresh, which reads the counts when it runs."""
    global _trayTimer
    plugin = _activePlugin
    if plugin is None:
        return
    if _trayTimer is not None and _trayTimer.IsRunning():
        return
    _trayTimer = wx.CallLater(TRAY_DEBOUNCE_MS, plugin._refreshTray)


class GlobalPlugin(globalPluginHandler.GlobalPlugin):
    scriptCategory = _("NVSky")

    __gestures = {
        "kb:NVDA+shift+y": "openFeed",
    }

    def __init__(self):
        super().__init__()
        global _activePlugin
        self._checkLibs()
        self._initDatabase()
        attachments.cleanup_old_temp_files()
        self._terminating = False
        self._autoReader = autoread.AutoReader()
        self._mainWindow = None
        self._settingsDialog = None
        self._jetstreamClient = None
        self._jetstreamQueue = None
        self._jetstreamWorkerThread = None
        self._jetstreamAccountId = None
        self._jetstreamSeenUris = {}
        self._jetstreamHomeDids = set()
        self._jetstreamListDids = {}

        # NVDA's own Preferences-menu convention for add-on settings --
        # replaces the old NVDASettingsDialog.categoryClasses hook,
        # which was also the actual root cause of the ListCtrl-panel
        # double-announcement bug (nesting our own notebook inside
        # NVDA's own Settings dialog notebook). See settings.py's
        # NVSkySettingsDialog docstring for the full explanation.
        self._settingsMenuItem = gui.mainFrame.sysTrayIcon.preferencesMenu.Append(
            wx.ID_ANY, _("NVSk&y Settings..."), _("Configure NVSky")
        )
        gui.mainFrame.sysTrayIcon.Bind(wx.EVT_MENU, self.onOpenSettings, self._settingsMenuItem)

        self._bgSyncRunning = False
        self._bgSyncTimer = wx.Timer(gui.mainFrame)
        gui.mainFrame.Bind(wx.EVT_TIMER, self._onBgSyncTick, self._bgSyncTimer)
        self._bgSyncTimer.Start(BG_SYNC_TICK_MS)

        # Delayed so DB init and the Settings menu are fully ready and
        # NVDA's own startup isn't competing with a network call.
        self._trayIcon = None
        wx.CallLater(3000, self._autoStartJetstream)
        wx.CallLater(3000, self._refreshTray)

        _activePlugin = self

    def terminate(self):
        global _activePlugin
        try:
            self._bgSyncTimer.Stop()
        except Exception:
            pass
        try:
            self._autoReader.terminate()
        except Exception:
            pass
        self._stopJetstream()
        self._removeTray()
        self._terminating = True
        try:
            soundpack.reset_progress()
        except Exception:
            pass
        try:
            gui.mainFrame.sysTrayIcon.preferencesMenu.Remove(self._settingsMenuItem)
        except Exception:
            pass
        if self._settingsDialog:
            try:
                self._settingsDialog.Close()
            except Exception:
                pass
        if self._mainWindow:
            try:
                self._mainWindow.Close()
            except Exception:
                pass
        db.close_all_connections()
        _activePlugin = None
        super().terminate()

    def event_gainFocus(self, obj, nextHandler):
        try:
            skip = uiutil.refocus_guarded(obj) or uiutil.jump_title_suppressed(obj.name)
            rowText = None if skip else uiutil.jump_row_text_for(obj)
        except Exception:
            skip, rowText = False, None
        if skip:
            return
        nextHandler()
        self._autoReader.onGainFocus(obj)
        if rowText:
            # After Ctrl+J: drop NVDA's own announcement (parent controls) and speak just the row.
            speech.cancelSpeech()
            ui.message(rowText)

    def chooseNVDAObjectOverlayClasses(self, obj, clsList):
        # Called for every object NVDA creates; see tray.choose_overlay.
        try:
            tray.choose_overlay(obj, clsList)
        except Exception:
            log.debugWarning("NVSky: could not choose the overlay of an object", exc_info=True)

    def _checkLibs(self):
        # On a worker thread: importing atproto takes ~0.7 s and would hold up NVDA's start.
        threading.Thread(target=self._checkLibsWorker, daemon=True).start()

    def _checkLibsWorker(self):
        libsToCheck = [
            "atproto", "httpx", "pydantic", "libipld",
            "cryptography", "websockets", "cffi",
        ]
        failed = []
        for name in libsToCheck:
            try:
                __import__(name)
            except Exception as e:
                failed.append(f"{name}: {e}")

        if failed:
            log.error("NVSky: lib import failed:\n" + "\n".join(failed))
            wx.CallAfter(ui.message, _("NVSky failed to load required libraries. Check the NVDA log for details."))

    def _initDatabase(self):
        try:
            db.init_db()
        except Exception as e:
            log.error(f"NVSky: database init failed: {e}")
            ui.message(_("NVSky failed to initialize its local database. Check the NVDA log for details."))

    def onOpenSettings(self, evt):
        if self._settingsDialog is not None:
            self._settingsDialog.Raise()
            return
        gui.mainFrame.prePopup()
        self._settingsDialog = NVSkySettingsDialog(
            gui.mainFrame, on_account_changed=self._onSettingsAccountChanged
        )
        self._settingsDialog.Bind(wx.EVT_CLOSE, self._onSettingsDialogClosed)
        self._settingsDialog.Show()

    def _onSettingsAccountChanged(self):
        # This fires from AccountsPanel on add/remove/switch. If
        # MainWindow was never opened (e.g. first-ever login done via
        # Settings > Accounts after cancelling the standalone
        # LoginDialog), there's nothing to rebuild -- open it fresh
        # instead, same as the direct first-login path.
        # Sounds and the time format are per-account settings: load the active account's.
        self._autoReader.stop("quiet")
        timeutils.invalidate_time_format_cache()
        soundpack.reload()
        if self._mainWindow is None:
            self._openMainWindow()
            self._runInitialFullSync()
        else:
            self._rebuildTabs()
        self._restartJetstreamIfRunning()
        self._refreshTray()

    def switch_account(self, account_id, after_menu=False):
        """The one way to change the active account from outside the Settings accounts page."""
        if not db.account_exists(account_id) or account_id == db.current_account_id():
            return False
        dialog = self._settingsDialog

        def proceed():
            db.set_active_account(account_id)
            self._onSettingsAccountChanged()
            if dialog is not None and self._settingsDialog is dialog:
                dialog.accountSwitchedExternally()
            account = db.get_active_account()
            if account is not None:
                # Translators: Announced after switching the active account. {} is the account handle.
                text = _("{} is now the active account.").format(account["handle"])
                if after_menu:
                    uiutil.announce_after_menu(text)
                else:
                    nvdaUi.message(text)

        if dialog is not None:
            dialog._applyBeforeSwitch(proceed)  # saves the edits made for the account being left first
        else:
            proceed()
        return True

    def cycle_account(self, delta):
        target = _next_account_id(db.get_all_accounts(), db.current_account_id(), delta)
        if target is None:
            # Translators: Announced when a switch-account command is used with only one account.
            nvdaUi.message(_("There is only one account."))
            return
        self.switch_account(target)

    def _onSettingsDialogClosed(self, evt):
        # NVSkySettingsDialog.onClose already calls gui.mainFrame.postPopup()
        # itself (same self-contained pattern as JoinGroupDialog etc in
        # chatWindow.py) -- nothing left to do here besides clearing the
        # reference so onOpenSettings knows it's free to reopen.
        self._settingsDialog = None
        evt.Skip()

    def _buildTabs(self):
        """
        (Re)builds every permanent + restored-temp tab into
        self._mainWindow.notebook, ordered per db.get_tab_order() --
        ONE combined interleaved order covering permanent AND temp
        tabs together, so a temp tab moved to sit before/between
        permanent tabs (via Ctrl+Shift+PageUp/PageDown) stays there
        across restarts instead of always landing after every
        permanent tab (see db.get_tab_order's docstring). Falls back to
        each tab's default position (permanent tabs in their built-in
        order, then temp tabs in db.get_open_temp_tabs()'s own order)
        for anything never seen in a saved order -- list.sort() is
        stable, so ties keep this relative order automatically.

        Shared by script_openFeed (fresh MainWindow, empty notebook)
        and _rebuildTabs (MainWindow already open, notebook cleared
        right before this runs). Caller is responsible for suppressing/
        restoring activation speech (_activationSuppressed) and for the
        final activateInitialTab()/Show().

        Returns the active account (or None).
        """
        account = db.get_active_account()
        # chat_supported is set at login by client.check_chat_supported (a probe, not a documented
        # flag). It defaults to True for an account without the column or when nobody is logged in.
        chatSupported = account is None or bool(account.get("chat_supported", 1))

        homeTab = FeedWindow(self._mainWindow.notebook)

        # (kind, key, panel, label, removable) -- kind/key double as
        # the identity db.get_tab_order() entries are matched against.
        allTabs = [
            # Translators: Permanent tab label.
            ("permanent", "home", homeTab, _("Home"), False),
        ]
        enabledTabs = db.get_enabled_tabs()
        notebook = self._mainWindow.notebook
        if "notifications" in enabledTabs:
            # Translators: Permanent tab label.
            allTabs.append(("permanent", "notifications", NotificationsWindow(notebook), _("Notifications"), False))
        if "explore" in enabledTabs:
            # Translators: Permanent tab label.
            allTabs.append(("permanent", "explore", ExploreWindow(notebook), _("Explore"), False))
        if "saved" in enabledTabs:
            # Translators: Permanent tab label.
            allTabs.append(("permanent", "saved", SavedWindow(notebook), _("Saved"), False))
        if "likes" in enabledTabs:
            # Translators: Permanent tab label.
            allTabs.append(("permanent", "likes", LikesWindow(notebook), _("Likes"), False))
        if "chat" in enabledTabs and chatSupported:
            # Translators: Permanent tab label.
            allTabs.append(("permanent", "chat", ChatWindow(notebook), _("Chat"), False))
        elif "chat" in enabledTabs:
            # Translators: Announced when the active account doesn't support DMs, so the Chat tab is hidden.
            nvdaUi.message(_("This account doesn't support direct messages -- the Chat tab has been hidden."))
        if "lists" in enabledTabs:
            # Translators: Permanent tab label.
            allTabs.append(("permanent", "lists", ListsWindow(notebook), _("Lists"), False))
        if "people" in enabledTabs:
            # Translators: Permanent tab label.
            allTabs.append(("permanent", "people", PeopleWindow(notebook), _("People"), False))

        if account is not None:
            for entry in db.get_open_temp_tabs(account["id"]):
                built = self._tempTab(entry, account, chatSupported)
                if built is not None:
                    allTabs.append(built)

        savedOrder = db.get_tab_order(account["id"]) if account is not None else []
        orderIndex = {(kind, key): i for i, (kind, key) in enumerate(savedOrder)}
        allTabs.sort(key=lambda t: orderIndex.get((t[0], t[1]), len(savedOrder)))

        for i, (_kind, _key, panel, label, removable) in enumerate(allTabs):
            self._mainWindow.addTab(panel, label, select=(i == 0), removable=removable, play_sound=False)

        return account

    def _tempTab(self, entry, account, chatSupported):
        """(kind, key, panel, label, removable) for one saved temp tab entry, or None (a stale entry is dropped)."""
        if entry.get("type") == "list":
            # entry["custom_name"] wins over the list's own name
            # if the user renamed this tab last session.
            # Translators: Fallback tab label when a restored list tab has no name cached.
            listName = entry.get("custom_name") or entry.get("list_name", _("List"))
            tempTab = ListTabWindow(
                self._mainWindow.notebook, entry["list_uri"], listName, origin_key=entry.get("origin_key"),
            )
            return ("list", entry["list_uri"], tempTab, listName, True)
        elif entry.get("type") == "search_preview":
            if not entry.get("source_key"):
                # Entry from an older version without "source_key": drop it.
                db.remove_open_temp_tab(account["id"], "search_preview", entry.get("key"))
                return None
            # Translators: Fallback tab label when a restored search/feed preview tab has no name cached.
            name = entry.get("custom_name") or entry.get("name", _("Preview"))
            tempTab = FeedPreviewTabWindow(
                self._mainWindow.notebook, name, entry.get("kind", "feed"), entry.get("source_key"),
                filters=entry.get("filters"), feed_key=entry.get("key"), origin_key=entry.get("origin_key"),
            )
            return ("search_preview", entry.get("key"), tempTab, name, True)
        elif entry.get("type") == "user_list":
            kind = entry.get("list_kind")
            userListTab = None
            if kind in ("followers", "following", "known_followers", "muted", "blocked", "subscriptions"):
                did = entry.get("did")
                if did:
                    # Translators: Fallback owner label when a restored followers/following tab has no name cached.
                    ownerLabel = entry.get("owner_label", _("user"))
                    userListTab = UserListTabWindow(
                        self._mainWindow.notebook, kind, did, ownerLabel, origin_key=entry.get("origin_key"),
                    )
            elif kind == "search":
                query = entry.get("query")
                if query:
                    userListTab = UserListTabWindow(
                        self._mainWindow.notebook, kind, query, origin_key=entry.get("origin_key"),
                    )
            elif kind in ("likes", "reposts"):
                postUri = entry.get("post_uri")
                if postUri:
                    ownerLabel = entry.get("owner_label")
                    userListTab = UserListTabWindow(
                        self._mainWindow.notebook, kind, postUri, ownerLabel, origin_key=entry.get("origin_key"),
                    )
            if userListTab is None:
                db.remove_open_temp_tab(account["id"], "user_list", entry.get("key"))
                return None
            if entry.get("custom_name"):
                userListTab.TAB_NAME = entry["custom_name"]
            return ("user_list", entry.get("key"), userListTab, userListTab.TAB_NAME, True)
        elif entry.get("type") == "user_timeline":
            did = entry.get("did")
            if not did:
                db.remove_open_temp_tab(account["id"], "user_timeline", entry.get("key"))
                return None
            # Translators: Fallback owner label when a restored user-timeline tab has no name cached.
            ownerLabel = entry.get("owner_label", _("user"))
            timelineTab = UserTimelineTabWindow(
                self._mainWindow.notebook, did, ownerLabel, origin_key=entry.get("origin_key"),
            )
            if entry.get("custom_name"):
                timelineTab.TAB_NAME = entry["custom_name"]
            return ("user_timeline", did, timelineTab, timelineTab.TAB_NAME, True)
        elif entry.get("type") == "quotes":
            targetUri = entry.get("target_uri")
            cachedQuotes = db.get_user_list_cache(account["id"], f"quotes:{targetUri}") if targetUri else None
            if not targetUri or cachedQuotes is None:
                db.remove_open_temp_tab(account["id"], "quotes", entry.get("key"))
                return None
            quotesTab = QuotesTabWindow(
                self._mainWindow.notebook, targetUri, cachedQuotes, origin_key=entry.get("origin_key"),
            )
            if entry.get("custom_name"):
                quotesTab.TAB_NAME = entry["custom_name"]
            return ("quotes", targetUri, quotesTab, quotesTab.TAB_NAME, True)
        elif entry.get("type") == "thread":
            rootUri = entry.get("root_uri")
            cachedPosts = db.get_user_list_cache(account["id"], f"thread:{rootUri}") if rootUri else None
            if not rootUri or cachedPosts is None:
                # No cached copy to restore from (e.g. cache was
                # cleared, or this entry predates the cache
                # existing at all) -- drop it rather than
                # opening a genuinely empty thread tab.
                db.remove_open_temp_tab(account["id"], "thread", entry.get("key"))
                return None
            targetIndex = next(
                (i for i, p in enumerate(cachedPosts) if p.get("uri") == rootUri), 0
            )
            threadTab = ThreadTabWindow(
                self._mainWindow.notebook, rootUri, cachedPosts, targetIndex,
                origin_key=entry.get("origin_key"),
            )
            if entry.get("custom_name"):
                threadTab._customName = entry["custom_name"]
                threadTab.TAB_NAME = entry["custom_name"]
            return ("thread", rootUri, threadTab, threadTab.TAB_NAME, True)
        elif entry.get("type") == "conversation":
            if not chatSupported:
                return None
            convo = db.get_convo(account["id"], entry.get("convo_id") or entry.get("key"))
            if convo is None:
                # Conversation no longer in the local cache (e.g.
                # left/deleted since last session) -- drop the
                # stale entry instead of trying to reopen it
                # every time.
                db.remove_open_temp_tab(account["id"], "conversation", entry.get("key"))
                return None
            convoMembers = db.get_convo_members(account["id"], convo["convo_id"])
            label = entry.get("custom_name") or db.describe_convo_from_members(convo, convoMembers)
            convoTab = ConvoTabWindow(
                self._mainWindow.notebook, convo, account, convoMembers,
                origin_key=entry.get("origin_key"),
            )
            # ConvoTabWindow's own __init__ always computes
            # TAB_NAME from the convo record -- override it here
            # so a persisted rename sticks.
            convoTab.TAB_NAME = label
            return ("conversation", convo["convo_id"], convoTab, label, True)
        return None

    def reopenTempTab(self, entry, position=None):
        account = db.get_active_account()
        if self._mainWindow is None or account is None:
            return False
        built = self._tempTab(entry, account, bool(account.get("chat_supported", 1)))
        if built is None:
            return False
        _kind, _key, panel, label, removable = built
        self._mainWindow.addTab(panel, label, select=True, removable=removable, position=position)
        self._mainWindow._persistTabOrder()
        return True

    def _onBgSyncTick(self, evt):
        if self._bgSyncRunning:
            return
        accounts = db.get_all_accounts()
        due = bgsync.collect_due(bgsync.utc_now(), accounts, *bgsync.db_readers())
        if not due:
            return
        accountId, categories = next(iter(bgsync.group_by_account(due).items()))
        account = next((a for a in accounts if a["id"] == accountId), None)
        if account is not None:
            self._runBgSync(account, categories)

    def _runBgSync(self, account, categories):
        self._bgSyncRunning = True
        accountId = account["id"]

        def run():
            import datetime
            try:
                atprotoClient = client.get_client_for_active_account()
            except Exception as e:
                log.error(f"NVSky: background sync login failed for @{account['handle']}: {e}")
                # Stamped, so one failing account cannot hold back the others.
                try:
                    failedAt = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    for category in categories:
                        db.set_bg_sync_last(accountId, category, failedAt)
                except Exception as stampError:
                    log.error(f"NVSky: stamping a failed background sync failed: {stampError}")
                db.close_all_connections()
                wx.CallAfter(self._onBgSyncAllDone)
                return

            try:
                announceCategories = db.get_bg_sync_announce_categories()
                for category in categories:
                    if not db.account_exists(accountId):
                        break
                    syncFn, needsMyDid = bgsync.SYNC_FUNCTIONS[category]
                    try:
                        if needsMyDid:
                            changed, names = syncFn(atprotoClient, account["id"], account["did"])
                        else:
                            changed, names = syncFn(atprotoClient, account["id"])
                    except Exception as e:
                        log.error(f"NVSky: background sync failed for {category}: {e}")
                        changed, names = False, []

                    nowIso = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    db.set_bg_sync_last(account["id"], category, nowIso)
                    wx.CallAfter(
                        self._onBgSyncCategoryDone, accountId, account["handle"], category, changed, names,
                        category in announceCategories,
                    )
            finally:
                # A fresh thread runs every tick and keeps one connection per database file open:
                # close them so they don't pile up.
                db.close_all_connections()

            wx.CallAfter(self._onBgSyncAllDone)

        def worker():
            try:
                with db.account_context(accountId):
                    run()
            except Exception as e:
                log.error(f"NVSky: background sync for @{account['handle']} stopped: {e}")
                wx.CallAfter(self._onBgSyncAllDone)

        threading.Thread(target=worker, daemon=True).start()

    @uiutil.safe_ui_callback(check_app_closing=False)
    def _onBgSyncCategoryDone(self, accountId, handle, category, changed, names, announce):
        if not changed:
            return
        isActive = accountId == db.current_account_id()
        if category in ("home", "notifications", "chat"):
            self._refreshTray()
        # "notification" sound covers every category with genuinely
        # new content, not just the Notifications tab itself -- a new
        # post appearing in Home/Lists/Chat/etc while background sync
        # runs deserves the same audible cue.
        soundpack.play("notification")
        prefix = f"@{handle}: " if not isActive and len(db.get_all_accounts()) > 1 else ""
        say = lambda text: nvdaUi.message(prefix + text)
        if announce and names and not self._autoReader.running:
            if category == "chat":
                if len(names) == 1:
                    # Translators: Announced when background sync finds a new chat message. {} is the conversation's name.
                    say(_("New chat with {}").format(names[0]))
                else:
                    # Translators: Announced when background sync finds new chat messages in several conversations. {} is a comma-separated list of conversation names.
                    say(_("New chats with {}").format(", ".join(names)))
            elif len(names) == 1:
                # Translators: Announced when background sync finds a new post in one feed/list. {} is its name.
                say(_("New post in: {}").format(names[0]))
            else:
                # Translators: Announced when background sync finds new activity in several feeds/lists. {} is a comma-separated list of names.
                say(_("New activity: {}").format(", ".join(names)))
        if self._mainWindow is None or not isActive:
            return
        # Only reload the visible tab: rebuilding a hidden panel (ChatWindow's tree) can steal
        # focus, and a hidden panel re-reads the DB in onTabActivated anyway.
        activeIndex = self._mainWindow.notebook.GetSelection()
        activePanel = self._mainWindow.notebook.GetPage(activeIndex) if activeIndex != wx.NOT_FOUND else None
        if activePanel is None or not self._panelMatchesCategory(activePanel, category):
            return
        reload = getattr(activePanel, "_reloadAfterBulkCheck", None)
        if callable(reload):
            try:
                reload(moveFocus=False)
            except Exception as e:
                log.error(f"NVSky: panel reload after background sync failed: {e}")

    def _panelMatchesCategory(self, panel, category):
        tabKey = getattr(panel, "TAB_KEY", None)
        tempType = getattr(panel, "TAB_TEMP_TYPE", None)
        if category == "home":
            return tabKey == "home"
        if category == "notifications":
            return tabKey == "notifications"
        if category == "saved":
            return tabKey in ("saved", "likes")
        if category == "chat":
            return tabKey == "chat" or tempType == "conversation"
        if category == "lists":
            return tabKey == "lists" or tempType == "list"
        if category == "search":
            return tempType == "search_preview"
        if category == "profile":
            return tempType in ("user_list", "user_timeline")
        if category == "thread":
            return tempType == "thread"
        return False

    @uiutil.safe_ui_callback(check_app_closing=False)
    def _onBgSyncAllDone(self):
        self._bgSyncRunning = False

    def script_openFeed(self, gesture):
        if self._mainWindow is not None:
            modal = next((w for w in wx.GetTopLevelWindows() if isinstance(w, wx.Dialog) and w.IsModal()), None)
            (modal or self._mainWindow).Raise()
            return

        if db.get_active_account() is None:
            # Skip building/showing MainWindow entirely in this case --
            # every empty tab speaking "No active account" and grabbing
            # focus right before LoginDialog popped up couldn't be fixed
            # by any amount of delay, since MainWindow was already fully
            # visible by then either way. Go straight to LoginDialog
            # instead. Still deferred via CallAfter (not called
            # synchronously here) -- ShowModal() directly from an NVDA
            # gesture handler's own call stack has crashed NVDA before
            # (see compose.py's ComposeDialog docstring).
            wx.CallAfter(self._promptFirstLogin)
            return

        self._openMainWindow()

    def _promptFirstLogin(self):
        gui.mainFrame.prePopup()
        dlg = LoginDialog(gui.mainFrame)
        result = dlg.ShowModal()
        loggedInAccount = dlg.result
        dlg.Destroy()
        gui.mainFrame.postPopup()
        if result == wx.ID_OK and loggedInAccount:
            self._openMainWindow()
            self._runInitialFullSync()
        else:
            self.onOpenSettings(None)

    def _openMainWindow(self):
        gui.mainFrame.prePopup()
        self._mainWindow = MainWindow(gui.mainFrame)
        self._mainWindow.Bind(wx.EVT_CLOSE, self._onMainWindowClosed)

        account = self._buildTabs()

        # Reopen on whichever tab (permanent OR temp -- e.g. a
        # conversation popped into its own tab) was last active for
        # this account (Home/index 0 by default, or the first time
        # ever). Temp tabs referenced here were already reconstructed
        # by _buildTabs(), so they're available for
        # findTabIndexByIdentity() to match against.
        lastTabRaw = db.get_ui_state(f"last_active_tab:{account['id']}") if account is not None else None
        lastTabIdentity = None
        if lastTabRaw:
            try:
                lastTabIdentity = json.loads(lastTabRaw)
            except (ValueError, TypeError):
                # Pre-upgrade format: a bare permanent TAB_KEY string
                # (e.g. "chat"), not yet the {"kind", "key"} shape.
                lastTabIdentity = {"kind": "permanent", "key": lastTabRaw}
        targetIndex = self._mainWindow.findTabIndexByIdentity(lastTabIdentity)
        self._mainWindow.activateInitialTab(targetIndex)
        self._mainWindow.Show()
        soundpack.play("main_open")

    def _runInitialFullSync(self):
        # Full sync of every category, ignoring per-category interval
        # settings entirely (unlike the periodic tick) -- a brand new
        # account should populate every tab right away, not just the
        # ones with a nonzero interval.
        account = db.get_active_account()
        if account is None:
            return
        # Translators: Announced while syncing a freshly logged-in account for the first time.
        nvdaUi.message(_("Syncing your account, please wait..."))

        def worker():
            import datetime
            try:
                atprotoClient = client.get_client_for_active_account()
            except Exception as e:
                log.error(f"NVSky: initial full sync login failed: {e}")
                wx.CallAfter(self._onInitialFullSyncDone, [])
                return
            changedCategories = []
            try:
                for category, (syncFn, needsMyDid) in bgsync.SYNC_FUNCTIONS.items():
                    try:
                        if needsMyDid:
                            changed, _names = syncFn(atprotoClient, account["id"], account["did"])
                        else:
                            changed, _names = syncFn(atprotoClient, account["id"])
                    except Exception as e:
                        log.error(f"NVSky: initial full sync failed for {category}: {e}")
                        changed = False
                    nowIso = datetime.datetime.now(datetime.timezone.utc).isoformat()
                    db.set_bg_sync_last(account["id"], category, nowIso)
                    if changed:
                        changedCategories.append(category)
            finally:
                db.close_all_connections()
            wx.CallAfter(self._onInitialFullSyncDone, changedCategories)

        uiutil.start_worker(worker)

    @uiutil.safe_ui_callback(check_app_closing=False)
    def _onInitialFullSyncDone(self, changedCategories):
        # Reloads EVERY open tab matching a changed category, not just
        # whichever one is currently visible (periodic sync only does
        # the visible one -- see _onBgSyncCategoryDone) -- some tabs
        # may be closed by default and only get built once real data
        # exists.
        if self._mainWindow is None:
            return
        for category in changedCategories:
            for panel in self._mainWindow.getOpenTabs():
                if self._panelMatchesCategory(panel, category):
                    reload = getattr(panel, "_reloadAfterBulkCheck", None)
                    if callable(reload):
                        try:
                            reload(moveFocus=False)
                        except Exception as e:
                            log.error(f"NVSky: panel reload after initial sync failed: {e}")
        soundpack.play("ready")
        # Translators: Announced after the first-login full sync finishes.
        nvdaUi.message(_("Sync complete."))

    def _rebuildTabs(self, focus=False):
        window = self._mainWindow
        # AddPage makes wx activate the window being filled: while another window has focus, disable it meanwhile.
        shield = window is not None and not focus and not window.IsActive()
        if shield:
            window.Disable()
        try:
            self._rebuildTabsNow(focus)
        finally:
            if shield and self._mainWindow is window:
                window.Enable()

    def _rebuildTabsNow(self, focus=False):
        """
        Called via the module-level rebuild_main_window_tabs() when the
        active account changes (Settings > Accounts) while MainWindow
        is already open. Tears down every tab and rebuilds from
        scratch instead of trying to patch each panel in place --
        deliberately simpler than reconciling which temp tabs (a
        conversation, a pinned list) still make sense under a
        different account, or whether the Chat tab itself needs to
        appear/disappear because chat_supported changed.

        Deliberately does NOT grab real focus or speak anything --
        this always runs while Settings > Accounts still has the
        user's attention. MainWindow's tabs are refreshed silently
        underneath; whatever state they end up in (including empty)
        is just what's there once Settings closes.
        """
        if self._mainWindow is None:
            return
        notebook = self._mainWindow.notebook
        previousIndex = notebook.GetSelection()
        previousIdentity = (
            self._mainWindow._getTabIdentity(notebook.GetPage(previousIndex)) if previousIndex != wx.NOT_FOUND else None
        )
        self._mainWindow._noFocusGrab = not focus
        self._mainWindow._activationSuppressed = True
        for i in range(notebook.GetPageCount()):
            for value in vars(notebook.GetPage(i)).values():
                if isinstance(value, wx.Timer):
                    value.Stop()
        notebook.DeleteAllPages()
        self._buildTabs()
        targetIndex = self._mainWindow.findTabIndexByIdentity(previousIdentity)
        if focus:
            self._mainWindow.activateInitialTab(targetIndex)
        else:
            if targetIndex != notebook.GetSelection():
                notebook.SetSelection(targetIndex)
            self._mainWindow._activationSuppressed = False
            self._mainWindow._updateRemoveTabButton()
        wx.CallAfter(setattr, self._mainWindow, "_noFocusGrab", False)

    def _onMainWindowClosed(self, evt):
        self._mainWindow = None
        gui.mainFrame.postPopup()
        if not self._terminating:
            soundpack.play("main_close")
        evt.Skip()

    script_openFeed.__doc__ = _("Open the NVSky main window")

    def script_quickNewPost(self, gesture):
        # ComposeDialog is shown non-modally (Show(), never ShowModal()) --
        # calling ShowModal() straight from an NVDA gesture can crash NVDA
        # outright (same class of bug hit before in YoutubePlus).
        # postPopup() must fire when the dialog closes, not right after Show() (which returns at
        # once).
        gui.mainFrame.prePopup()
        dlg = ComposeDialog(gui.mainFrame, onClosed=None)
        dlg.Bind(wx.EVT_CLOSE, self._onQuickComposeClosed)
        dlg.Show()

    def _onQuickComposeClosed(self, evt):
        gui.mainFrame.postPopup()
        evt.Skip()

    script_quickNewPost.__doc__ = _("Open a quick new post window")

    def script_toggleAutoRead(self, gesture):
        self._autoReader.toggle()

    # Translators: Description of the auto read command in NVDA's Input gestures dialog (it has no default shortcut).
    script_toggleAutoRead.__doc__ = _("Start or stop auto read, which reads the current NVSky list tab row by row")

    def _startJetstream(self):
        if self._jetstreamClient is not None:
            return
        account = db.get_active_account()
        if account is None:
            return

        def worker():
            try:
                atprotoClient = client.get_client_for_active_account()
                follows = client.get_follows(atprotoClient, account["did"])
                dids = [f["did"] for f in follows]
                listUris = {
                    l["list_uri"] for l in db.get_lists(account["id"])
                    if l["purpose"] == client.LIST_PURPOSE_CURATE
                }
                for entry in db.get_open_temp_tabs(account["id"]):
                    if entry.get("type") == "list" and entry.get("list_uri"):
                        listUris.add(entry["list_uri"])
                listMembers = {}
                for listUri in listUris:
                    try:
                        info = client.get_list(atprotoClient, listUri)
                    except Exception as e:
                        log.error(f"NVSky: jetstream -- loading members of {listUri} failed: {e}")
                        continue
                    for member in info["members"]:
                        listMembers.setdefault(member["did"], set()).add(listUri)
                error = None
            except Exception as e:
                dids = None
                listMembers = {}
                error = str(e)
            finally:
                db.close_all_connections()
            wx.CallAfter(self._onJetstreamFollowsReady, account["id"], dids, listMembers, error)

        uiutil.start_worker(worker, progress=False)

    @uiutil.safe_ui_callback(check_app_closing=False)
    def _onJetstreamFollowsReady(self, account_id, dids, listMembers, error):
        if error:
            log.error(f"NVSky: jetstream -- fetching follows failed: {error}")
            # Translators: Announced when real-time (Jetstream) updates fail to start. {} is the error message.
            nvdaUi.message(_("Could not start real-time updates: {}").format(error))
            return
        # Own posts/reposts already appear in the real Home/Following
        # feed (getTimeline includes your own activity regardless of
        # any actual follow record) -- Jetstream's wantedDids is a hard
        # filter we control, so it needs the account's own did added
        # explicitly to match that behavior.
        account = db.get_active_account()
        if account is not None and account["did"] not in dids:
            dids = dids + [account["did"]]
        homeDids = set(dids)
        extraDids = [d for d in listMembers if d not in homeDids]
        dids = dids + extraDids
        # Jetstream's documented wantedDids cap (not tested with a real oversized list).
        JETSTREAM_MAX_DIDS = 10000
        if len(dids) > JETSTREAM_MAX_DIDS:
            log.info(f"NVSky: jetstream -- following list ({len(dids)}) exceeds cap, truncating")
            dids = dids[:JETSTREAM_MAX_DIDS]
        if not jetstream.can_watch(["app.bsky.feed.post", "app.bsky.feed.repost"], dids):
            log.info(f"NVSky: jetstream -- {len(dids)} accounts do not fit in one request, not starting")
            # Translators: Announced when real-time updates can't start because too many accounts would need watching.
            nvdaUi.message(_("Real-time updates can't watch this many accounts. NVSky keeps using scheduled checks instead."))
            return
        self._jetstreamAccountId = account_id
        self._jetstreamHomeDids = homeDids
        self._jetstreamListDids = listMembers
        self._jetstreamSeenUris = {}
        self._jetstreamQueue = queue.Queue()
        self._jetstreamWorkerThread = threading.Thread(
            target=self._jetstreamWorkerMain, args=(account_id,), daemon=True
        )
        self._jetstreamWorkerThread.start()

        storedCursor = db.get_jetstream_cursor(account_id)
        self._jetstreamClient = jetstream.JetstreamClient(
            on_event=self._onJetstreamEvent,
            on_cursor=lambda timeUs: db.set_jetstream_cursor(account_id, timeUs),
            wanted_collections=["app.bsky.feed.post", "app.bsky.feed.repost"],
            wanted_dids=dids,
            cursor=storedCursor,
        )
        self._jetstreamClient.start()

    def _onJetstreamEvent(self, event):
        # Runs on Jetstream's asyncio thread: keep it cheap (lookups + queue.put).
        # Resolving/storing happens in _jetstreamWorkerLoop. Deletes not handled.
        parsed = jetstream.parse_commit_event(event)
        if parsed is None:
            return
        uri, _cid, operation, collection = parsed
        if operation != "create" or collection not in ("app.bsky.feed.post", "app.bsky.feed.repost"):
            return
        if uri in self._jetstreamSeenUris:
            # A reconnect with a cursor replays the event at that cursor; skip repeats.
            return
        self._jetstreamSeenUris[uri] = True
        if len(self._jetstreamSeenUris) > 500:
            oldest = next(iter(self._jetstreamSeenUris))
            del self._jetstreamSeenUris[oldest]

        eventDid = event.get("did")
        if collection == "app.bsky.feed.post":
            feedKeys = []
            if eventDid in self._jetstreamHomeDids:
                feedKeys.append("home")
            feedKeys.extend(sorted(self._jetstreamListDids.get(eventDid, ())))
            if feedKeys:
                self._jetstreamQueue.put(("post", uri, feedKeys))
            return
        if eventDid not in self._jetstreamHomeDids:
            return
        repostInfo = jetstream.parse_repost_subject(event)
        if repostInfo is None:
            return
        subjectUri, subjectCid, reposterDid, createdAt = repostInfo
        self._jetstreamQueue.put(("repost", subjectUri, subjectCid, reposterDid, createdAt))

    def _jetstreamWorkerMain(self, accountId):
        with db.account_context(accountId):
            self._jetstreamWorkerLoop()

    def _jetstreamWorkerLoop(self):
        accountId = db.current_account_id()
        pendingKeys = set()
        try:
            while True:
                item = self._jetstreamQueue.get()
                if item is None:
                    break
                kind = item[0]
                try:
                    atprotoClient = client.get_client_for_active_account()
                    if kind == "post":
                        uri = item[1]
                        resolved = client.resolve_posts(atprotoClient, accountId, [uri])
                        if uri not in resolved:
                            continue
                        postRow = db.get_post(uri)
                        if postRow is None:
                            continue
                        for feedKey in item[2]:
                            db.upsert_feed_item(accountId, feedKey, uri, postRow["indexed_at"])
                            pendingKeys.add(feedKey)
                    else:
                        _kind, subjectUri, subjectCid, reposterDid, createdAt = item
                        client.store_jetstream_repost(
                            atprotoClient, accountId, subjectUri, subjectCid, reposterDid, createdAt
                        )
                        pendingKeys.add("home")
                except Exception as e:
                    log.error(f"NVSky: jetstream -- processing a {kind} event failed: {e}")
                    continue
                # A reconnect after sleep/shutdown replays every missed
                # event at once -- notify/reload once per burst.
                if self._jetstreamQueue.empty():
                    wx.CallAfter(self._onJetstreamPostAdded, frozenset(pendingKeys))
                    pendingKeys.clear()
        finally:
            db.close_all_connections()

    @uiutil.safe_ui_callback(check_app_closing=False)
    def _onJetstreamPostAdded(self, feedKeys=frozenset()):
        soundpack.play("notification")
        self._refreshTray()
        if self._mainWindow is None:
            return
        activeIndex = self._mainWindow.notebook.GetSelection()
        activePanel = self._mainWindow.notebook.GetPage(activeIndex) if activeIndex != wx.NOT_FOUND else None
        # Only feed-backed panels (Home, a Lists curation timeline, a
        # list tab) qualify; FeedListMixin's own reload is used directly
        # so ListsWindow doesn't rebuild its whole tree (focus risk).
        if activePanel is None or not hasattr(activePanel, "_dbGetPage"):
            return
        if getattr(activePanel, "_feedKey", None) not in feedKeys:
            return
        try:
            FeedListMixin._reloadAfterBulkCheck(activePanel, moveFocus=False)
        except Exception as e:
            log.error(f"NVSky: jetstream -- feed tab reload failed: {e}")

    def _stopJetstream(self):
        if self._jetstreamClient is not None:
            self._jetstreamClient.stop()
            self._jetstreamClient = None
        if self._jetstreamQueue is not None:
            self._jetstreamQueue.put(None)
        if self._jetstreamWorkerThread is not None:
            self._jetstreamWorkerThread.join(timeout=5)
            self._jetstreamWorkerThread = None

    def _chatUnreadTotal(self, accountId):
        return db.get_total_unread_message_count(accountId)

    def _panelUnread(self, panel, accountId):
        """Unread count a tab reports, or None for tabs that don't track one."""
        tabKey = getattr(panel, "TAB_KEY", None)
        if tabKey == "chat":
            return self._chatUnreadTotal(accountId)
        if tabKey == "lists":
            return sum(
                db.get_unread_count(accountId, l["list_uri"])
                for l in db.get_lists(accountId) if l["purpose"] == client.LIST_PURPOSE_CURATE
            )
        if getattr(panel, "TAB_TEMP_TYPE", None) == "conversation":
            return db.get_unread_message_count(accountId, panel._convo["convo_id"])
        if getattr(panel, "_tracksUnread", True) is False:
            return None
        countFn = getattr(panel, "_dbGetUnreadCount", None)
        return countFn() if callable(countFn) else None

    def _unreadSummary(self):
        account = db.get_active_account()
        if account is None:
            return _("No active account.")
        accountId = account["id"]
        parts = []
        if self._mainWindow is not None:
            for panel in self._mainWindow.getOpenTabs():
                try:
                    count = self._panelUnread(panel, accountId)
                except Exception as e:
                    log.error(f"NVSky: reading a tab's unread count failed: {e}")
                    continue
                if count:
                    parts.append(f"{getattr(panel, 'TAB_NAME', '')} {count}")
        else:
            enabledTabs = db.get_enabled_tabs()
            counts = [(_("Home"), db.get_unread_count(accountId, db.get_home_active_filter(accountId)))]
            if "notifications" in enabledTabs:
                counts.append((_("Notifications"), db.get_unread_notification_count(accountId)))
            if "chat" in enabledTabs and account.get("chat_supported", 1):
                counts.append((_("Chat"), self._chatUnreadTotal(accountId)))
            parts = [f"{name} {count}" for name, count in counts if count]
        if not parts:
            # Translators: Spoken by the "read unread counts" command when nothing is unread.
            return _("NVSky: no unread")
        # Translators: Spoken by the "read unread counts" command. {} is a list such as "Home 3, Chat 1".
        return _("NVSky unread: {}").format(", ".join(parts))

    def _homeUnread(self, accountId):
        """Unread posts of the Home feed in use, counting only what the filter of the Home tab shows."""
        feedKey = db.get_home_active_filter(accountId)
        state = postFilter.clean(db.get_tab_profile({"kind": "permanent", "key": "home"}).get("filter"))
        if not postFilter.active(state):
            return db.get_unread_count(accountId, feedKey)
        return sum(
            1 for p in db.get_feed_page(accountId, feedKey)
            if not p.get("is_read") and _label_visibility(p) != "hide" and postFilter.passes(p, state)
        )

    def _trayCounts(self, account):
        accountId = account["id"]
        wanted = db.get_tray_categories()
        labels = tray.category_labels()
        counts = []
        if "home" in wanted:
            counts.append(("home", self._homeUnread(accountId)))
        if "notifications" in wanted:
            counts.append(("notifications", db.get_unread_notification_count(accountId)))
        if "chat" in wanted and account.get("chat_supported", 1):
            counts.append(("chat", self._chatUnreadTotal(accountId)))
        return [(labels[key], n) for key, n in counts if n]

    def _refreshTray(self):
        if self._terminating:
            return
        try:
            account = db.get_active_account()
            if account is None or not db.get_tray_enabled():
                self._removeTray()
                return
            counts = self._trayCounts(account)
            if self._trayIcon is None:
                self._trayIcon = tray.TrayIcon(
                    on_open=lambda: self.script_openFeed(None),
                    on_settings=lambda: self.onOpenSettings(None),
                    counts=counts,
                    per_tab=db.get_tray_per_tab(),
                    accounts=self._trayAccountChoices,
                    on_account=lambda accountId: self.switch_account(accountId, after_menu=True),
                )
            else:
                self._trayIcon.set_counts(counts, db.get_tray_per_tab())
        except Exception as e:
            log.error(f"NVSky: updating the notification area icon failed: {e}")

    def _trayAccountChoices(self):
        choices = []
        for i, acc in enumerate(db.get_all_accounts(), start=1):
            try:
                with db.account_context(acc["id"]):  # the tray categories are this account's own setting
                    unread = sum(n for _name, n in self._trayCounts(acc))
            except Exception as e:
                log.error(f"NVSky: counting unread items for a tray menu entry failed: {e}")
                unread = 0
            label = acc["handle"]
            if unread:
                # Translators: Account entry in the tray menu when it has unread items. First {} is the handle, second {} is the unread count.
                label = _("{}, {} unread").format(label, unread)
            if acc["is_active"]:
                # Translators: Account entry of the active account in the tray menu. {} is the entry text.
                label = _("{} (active)").format(label)
            choices.append((acc["id"], f"&{i} {label}" if i < 10 else f"{i} {label}"))
        return choices

    def _removeTray(self):
        if self._trayIcon is not None:
            try:
                self._trayIcon.cleanup()
            except Exception as e:
                log.error(f"NVSky: removing the notification area icon failed: {e}")
            self._trayIcon = None

    def _autoStartJetstream(self):
        if self._terminating or not db.get_jetstream_enabled():
            return
        self._startJetstream()

    def _restartJetstreamIfRunning(self):
        # Called after an account switch/add/remove (see
        # _onSettingsAccountChanged) -- the running subscription's
        # wantedDids belongs to whichever account was active when it
        # started, so it must restart under the new one rather than
        # keep silently updating the old account's cache.
        self._stopJetstream()
        if db.get_jetstream_enabled() and db.get_active_account() is not None:
            self._startJetstream()