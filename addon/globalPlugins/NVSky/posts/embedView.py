"""
EmbedViewMixin for NVSky: the shared "Embed..." submenu and its
open/send/copy handlers for images, video, and links.
"""
import json
import os
import webbrowser

import wx
import core
import speech

import ui as nvdaUi
from logHandler import log

from ..base import db
from ..base import soundpack
from ..base import uiutil
from ..bsky import attachments
from . import postText


class EmbedViewMixin:
    """
    Shared "Embed..." submenu + open/send/copy handlers, mixed into every
    tab that shows posts.
    """

    def _buildViewEmbedMenu(self, post):
        embed_json = post.get("embed_json")
        if not embed_json:
            return None
        try:
            embed = json.loads(embed_json)
        except (ValueError, TypeError):
            return None

        menu = wx.Menu()
        added = False

        images = [img for img in (embed.get("images") or []) if img.get("fullsize_url")]
        if len(images) == 1:
            url = images[0]["fullsize_url"]
            # Translators: Context menu item to open an attached image in the default viewer.
            self._addMenuItem(menu, _("&Open image"), lambda: self._openEmbedImage(url))
            # Translators: Context menu item to send an attached image to the Be My Eyes app.
            self._addMenuItem(menu, _("&Send image to Be My Eyes"), lambda: self._sendEmbedImageToBeMyEyes(url))
            # Translators: Context menu item to copy an attached image to the clipboard.
            self._addMenuItem(menu, _("&Copy image to clipboard"), lambda: self._copyEmbedImageToClipboard(url))
            # Translators: Context menu item to save an attached image in the download folder.
            self._addMenuItem(menu, _("Do&wnload image"), lambda: self._downloadMedia([("image", url)], post))
            added = True
        elif len(images) > 1:
            for i, img in enumerate(images):
                url = img["fullsize_url"]
                # "&" forces the digit itself as the access key -- the
                # default would use the first letter ("I") for every
                # item, since they'd all start with "Image".
                # Translators: Submenu label for one of several attached images. {} is the image's 1-based index.
                label = _("Image &{}").format(i + 1)
                imageMenu = wx.Menu()
                # Translators: Context menu item to open an attached image in the default viewer.
                self._addMenuItem(imageMenu, _("&Open"), lambda url=url: self._openEmbedImage(url))
                # Translators: Context menu item to send an attached image to the Be My Eyes app.
                self._addMenuItem(imageMenu, _("&Send to Be My Eyes"), lambda url=url: self._sendEmbedImageToBeMyEyes(url))
                # Translators: Context menu item to copy an attached image to the clipboard.
                self._addMenuItem(imageMenu, _("&Copy to clipboard"), lambda url=url: self._copyEmbedImageToClipboard(url))
                # Translators: Context menu item to save an attached image in the download folder.
                self._addMenuItem(imageMenu, _("Do&wnload"), lambda url=url: self._downloadMedia([("image", url)], post))
                menu.AppendSubMenu(imageMenu, label)
                added = True
            # Translators: Context menu item to save every attached image in the download folder.
            self._addMenuItem(menu, _("&Download all images"), lambda: self._downloadMedia(self._downloadItems(post), post))

        videoUrl = embed.get("video_url")
        if videoUrl:
            # Translators: Context menu item to open an attached video in the default player.
            self._addMenuItem(menu, _("Open &video"), lambda: self._openEmbedVideo(videoUrl, post))
            # Translators: Context menu item to copy an attached video's URL.
            self._addMenuItem(menu, _("Copy video &URL"), lambda: self._copyEmbedUrl(videoUrl, _("Video URL")))
            # Translators: Context menu item to save an attached video in the download folder.
            self._addMenuItem(menu, _("&Download video"), lambda: self._downloadMedia([("video", videoUrl)], post))
            added = True
        elif embed.get("$type") == "app.bsky.embed.video":
            # compose.py's optimistic insert only knows the embed type, not
            # the playlist URL (that arrives with the next sync).
            self._addMenuItem(
                menu,
                # Translators: Disabled-looking menu item shown when a just-posted video hasn't finished processing on the server yet.
                _("Video not ready yet (Check for updates first)"),
                # Translators: Announced when trying to view a video embed that hasn't finished processing yet.
                lambda: nvdaUi.message(_("This video was just posted -- check for updates, then try again.")),
            )
            added = True

        linkUrl = embed.get("link_url")
        if linkUrl and postText._is_gif_url(linkUrl):
            # Translators: Context menu item to open a post's animated GIF in a browser.
            self._addMenuItem(menu, _("Open &GIF"), lambda: self._openWebLink(linkUrl))
            # Translators: Context menu item to copy a post's animated GIF address.
            self._addMenuItem(menu, _("Copy GIF &URL"), lambda: self._copyEmbedUrl(linkUrl, _("GIF URL")))
            # Translators: Context menu item to save an animated GIF in the download folder.
            self._addMenuItem(menu, _("&Download GIF"), lambda: self._downloadMedia([("gif", linkUrl)], post))
            added = True
        elif linkUrl:
            title = embed.get("link_title") or linkUrl
            # Translators: Context menu item to open a post's link preview in a browser. {} is the link's title or URL.
            self._addMenuItem(menu, _("Open &link: {}").format(title), lambda: self._openWebLink(linkUrl))
            # Translators: Context menu item to copy a post's link-preview URL.
            self._addMenuItem(menu, _("Copy link &URL"), lambda: self._copyEmbedUrl(linkUrl, _("Link URL")))
            added = True

        if not added:
            menu.Destroy()
            return None
        return menu

    def _openPostInBrowser(self, post):
        url = postText._post_web_url(post.get("uri"), post.get("handle") or post.get("author_did"))
        if not url:
            return
        # Translators: Announced when a post is opened on bsky.app in the browser.
        postText._announce_now(_("Opening the post in the browser."))
        self._openWebLink(url)

    def _openPostLinks(self, post):
        links = postText._post_links(post)
        if not links:
            # Translators: Announced when a post has no links.
            postText._announce_now(_("This post has no links."))
            return
        if len(links) == 1:
            self._openWebLink(links[0])
            return
        # Translators: Prompt and title of the dialog that picks which link of a post to open.
        dlg = wx.SingleChoiceDialog(self, _("Open which link?"), _("Open link"), links)
        chosen = dlg.GetStringSelection() if dlg.ShowModal() == wx.ID_OK else None
        dlg.Destroy()
        if chosen:
            self._openWebLink(chosen)

    def _openHashtags(self, post):
        tags = postText._post_tags(post)
        if not tags:
            # Translators: Announced when a post has no hashtags.
            postText._announce_now(_("This post has no hashtags."))
            return
        if len(tags) == 1:
            self._openHashtagSearch(tags[0])
            return
        # Translators: Prompt and title of the dialog that picks which hashtag of a post to search.
        dlg = wx.SingleChoiceDialog(self, _("Search which hashtag?"), _("Hashtags"), [f"#{t}" for t in tags])
        index = dlg.GetSelection() if dlg.ShowModal() == wx.ID_OK else None
        dlg.Destroy()
        if index is not None:
            self._openHashtagSearch(tags[index])

    def _openHashtagSearch(self, tag):
        from .. import get_main_window
        from ..tabs import feedTabs
        mainWindow = get_main_window()
        account = db.get_active_account()
        if mainWindow is None or account is None:
            # Translators: Announced when an action needs MainWindow but it isn't open.
            nvdaUi.message(_("Open NVSky's main window first."))
            return
        query = f"#{tag}"
        filters = {}
        feedKey = postText._search_feed_key(query, filters)
        if mainWindow.focusTabByIdentity({"kind": "search_preview", "key": feedKey}):
            return
        # Translators: Tab title for a Posts search opened in its own tab. {} is the search query.
        name = _("Search: {}").format(query)
        originKey = mainWindow.currentOriginKey()
        panel = feedTabs.FeedPreviewTabWindow(
            mainWindow.notebook, name, "search", query, filters=filters, feed_key=feedKey, origin_key=originKey
        )
        mainWindow.addTab(panel, name, select=True, removable=True)
        db.add_open_temp_tab(account["id"], {
            "type": "search_preview", "key": feedKey, "kind": "search", "source_key": query,
            "name": name, "filters": filters, "origin_key": originKey,
        })

    def _downloadItems(self, post):
        """[(kind, url)] of the media of a post that can be downloaded."""
        try:
            embed = json.loads(post.get("embed_json") or "{}")
        except (ValueError, TypeError):
            return []
        if not isinstance(embed, dict):
            return []
        items = [("image", img["fullsize_url"]) for img in embed.get("images") or [] if img.get("fullsize_url")]
        if embed.get("video_url"):
            items.append(("video", embed["video_url"]))
        link = embed.get("link_url")
        if link and postText._is_gif_url(link):
            items.append(("gif", link))
        return items

    def _downloadPostMedia(self, post):
        items = self._downloadItems(post)
        if not items:
            # Translators: Announced when a post has no media that can be downloaded.
            postText._announce_now(_("This post has no media to download."))
            return
        self._downloadMedia(items, post)

    def _downloadMedia(self, items, post):
        base = attachments.readable_name(post)
        # Translators: Announced while media is downloaded to the download folder.
        postText._announce_now(_("Downloading, please wait..."))

        def worker():
            saved = []
            try:
                for index, (kind, url) in enumerate(items, 1):
                    name = base if len(items) == 1 else f"{base} {index}"
                    if kind == "video":
                        saved.append(attachments.download_video_to_folder(url, name))
                    else:
                        tempPath = attachments.download_to_temp(url, suffix=".gif" if kind == "gif" else ".jpg")
                        saved.append(attachments.save_to_download_folder(tempPath, name))
                error = None
            except Exception as e:
                error = str(e)
            message = None
            if not error:
                folder = os.path.dirname(saved[0])
                if len(saved) == 1:
                    # Translators: Announced after a file was downloaded. {} is the folder it was saved in.
                    message = _("Saved to {}.").format(folder)
                else:
                    # Translators: Announced after several files were downloaded. First {} is how many, second {} is the folder.
                    message = _("Saved {} files to {}.").format(len(saved), folder)
            wx.CallAfter(self._onActionDone, message, error)

        uiutil.start_worker(worker)

    def _openWebLink(self, url):
        # Web links only -- never hand an arbitrary URI scheme to the shell.
        if not str(url).lower().startswith(("http://", "https://")):
            # Translators: Announced when a post's link uses a scheme other than http/https and is refused.
            postText._announce_now(_("Only http and https links can be opened."))
            return
        webbrowser.open(url)

    def _copyEmbedUrl(self, url, label):
        self._copyToClipboard(url)
        # Translators: Announced after copying an embed's URL to the clipboard. {} is already-translated (e.g. "Video URL").
        postText._announce_now(_("{} copied to clipboard.").format(label))

    def _openEmbedImage(self, url):
        # Translators: Announced while downloading an image to open it.
        postText._announce_now(_("Downloading image, please wait..."))

        def worker():
            try:
                path = attachments.download_to_temp(url, suffix=".jpg")
                attachments.open_with_default_app(path)
                error = None
            except Exception as e:
                error = str(e)
            # Translators: Announced after an image finishes opening.
            wx.CallAfter(self._onActionDone, _("Image opened.") if not error else None, error)

        uiutil.start_worker(worker)

    def _sendEmbedImageToBeMyEyes(self, url):
        # Translators: Announced while downloading an image to send it to Be My Eyes.
        postText._announce_now(_("Downloading image, please wait..."))

        def worker():
            try:
                path = attachments.download_to_temp(url, suffix=".jpg")
                ok = attachments.send_to_bemyeyes(path)
                # Translators: Error shown when Be My Eyes can't be launched.
                error = None if ok else _("Could not launch Be My Eyes. Is it installed?")
            except Exception as e:
                error = str(e)
            # Translators: Announced after an image is sent to Be My Eyes.
            wx.CallAfter(self._onActionDone, _("Sent to Be My Eyes.") if not error else None, error)

        uiutil.start_worker(worker)

    def _copyEmbedImageToClipboard(self, url):
        def announce_start():
            speech.cancelSpeech()
            # Translators: Announced while downloading an image to copy it to the clipboard.
            nvdaUi.message(_("Downloading image, please wait..."))

        core.callLater(150, announce_start)

        def copy_and_notify(path):
            try:
                ok = attachments.copy_image_to_clipboard(path)
                # Translators: Error shown when the downloaded image file can't be read for clipboard copy.
                error = None if ok else _("Could not read the downloaded image.")
                # Translators: Announced after an image is copied to the clipboard.
                self._onActionDone(_("Image copied to clipboard.") if not error else None, error)
            except Exception as e:
                self._onActionDone(None, str(e))

        def worker():
            try:
                path = attachments.download_to_temp(url, suffix=".jpg")
                wx.CallAfter(copy_and_notify, path)
            except Exception as e:
                wx.CallAfter(self._onActionDone, None, str(e))

        uiutil.start_worker(worker)

    def _openEmbedVideo(self, url, post):
        # Translators: Announced while downloading a video to open it.
        postText._announce_now(_("Downloading video, please wait..."))
        base = attachments.readable_name(post)

        def worker():
            try:
                path = attachments.download_video_to_temp(url, base)
                attachments.open_with_default_app(path)
                error = None
            except Exception as e:
                error = str(e)
            # Translators: Announced after a video finishes opening.
            wx.CallAfter(self._onActionDone, _("Video opened.") if not error else None, error)

        uiutil.start_worker(worker)

    @uiutil.safe_ui_callback
    def _onLikeSynced(self, post, message, error):
        self._onActionDone(message, error)
        if error:
            return
        soundpack.play("like" if post.get("viewer_like_uri") else "unlike")
        account = db.get_active_account()
        if account is not None:
            postText.sync_like_state(post, account["id"])

    @uiutil.safe_ui_callback
    def _onActionDone(self, message, error):
        def announce_immediately(text):
            speech.cancelSpeech()  # cuts off the ListCtrl's own focus announcement
            nvdaUi.message(text)   # speak ours instead

        if error:
            log.error(f"NVSky: action failed: {error}")
            # Translators: Announced when an embed action (open/copy/send) fails. {} is the error message.
            core.callLater(200, announce_immediately, _("Action failed: {}").format(error))
            return

        if message:
            core.callLater(200, announce_immediately, message)
