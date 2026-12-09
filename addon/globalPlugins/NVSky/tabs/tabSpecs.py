"""
What the Edit this tab dialog offers for each kind of NVSky tab: the template variables of a post
row and how to fill them, the default columns, presets and the kinds of posts to filter.
"""
import datetime
import json

from ..posts import postText
from ..base import rowFormat
from . import tabEditor
from ..base import uiutil


def _count(post, key):
    return str(post[key]) if post.get(key) else ""


def post_values(post):
    """Variable values of one post row (a dict from db.get_feed_page). A content-warned post shows no content."""
    warned = postText._label_visibility(post) == "warn"
    authorHandle = post.get("handle") or post.get("author_did") or ""
    authorName = post.get("display_name") or authorHandle
    reposterHandle = post.get("reposted_by_handle") if post.get("is_repost") else None
    reposterName = (post.get("reposted_by_display_name") or reposterHandle) if reposterHandle else ""
    try:
        embed = json.loads(post.get("embed_json") or "{}")
    except (ValueError, TypeError):
        embed = {}
    if not isinstance(embed, dict):
        embed = {}
    alts = [img.get("alt") for img in embed.get("images") or [] if img.get("alt")]
    if embed.get("video_alt"):
        alts.append(embed["video_alt"])
    if warned:
        text = postText.CONTENT_WARNING_MESSAGE_TEXT.format(postText._matched_label_names(post))
    else:
        text = uiutil.single_line(post.get("text") or "")
    return {
        "user": reposterName or authorName,
        "userhandle": reposterHandle or authorHandle,
        "author": authorName,
        "authorhandle": authorHandle,
        "reposter": reposterName,
        "replyto": (post.get("reply_to_handle") or "") if post.get("reply_parent_uri") else "",
        "text": text,
        "message": postText._visible_message_text(post),
        "quote": "" if warned else uiutil.single_line(post.get("quoted_text") or ""),
        "quoteauthor": "" if warned else (post.get("quoted_author_handle") or ""),
        "embed": postText._visible_embed_text(post),
        "alt": "" if warned else "; ".join(alts),
        "link": "" if warned else (embed.get("link_url") or ""),
        "when": postText._format_post_time(post.get("indexed_at")),
        "likes": _count(post, "like_count"),
        "reposts": _count(post, "repost_count"),
        "replies": _count(post, "reply_count"),
        "quotes": _count(post, "quote_count"),
    }


def _sample_post():
    fiveMinutesAgo = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=5)
    return {
        "uri": "at://sample/app.bsky.feed.post/1", "handle": "alice.bsky.social", "display_name": "Alice",
        "text": "Thanks, will do!", "reply_parent_uri": "at://sample/app.bsky.feed.post/0",
        "reply_to_handle": "bob.bsky.social", "like_count": 3,
        "embed_json": json.dumps({"$type": "app.bsky.embed.images", "images": [{"alt": "A cat"}, {"alt": "A dog"}]}),
        "indexed_at": fiveMinutesAgo.strftime("%Y-%m-%dT%H:%M:%S.000Z"),
    }


def _variables():
    return [
        # Translators: Description of a template variable. Shown next to its name in the Insert variable list.
        ("user", _("who the post is shown under: the reposter, else the author (display name)")),
        # Translators: Description of a template variable.
        ("userhandle", _("the same person as @handle, without the @")),
        # Translators: Description of a template variable.
        ("author", _("the author of the post (display name)")),
        # Translators: Description of a template variable.
        ("authorhandle", _("the author's handle, without the @")),
        # Translators: Description of a template variable.
        ("reposter", _("who reposted it, empty if nobody did")),
        # Translators: Description of a template variable.
        ("replyto", _("the handle being replied to, empty if it is not a reply")),
        # Translators: Description of a template variable.
        ("text", _("the text of the post")),
        # Translators: Description of a template variable.
        ("message", _("the text with its reply, repost and quote wording, as in the Message column")),
        # Translators: Description of a template variable.
        ("quote", _("the text of the quoted post")),
        # Translators: Description of a template variable.
        ("quoteauthor", _("the handle of the quoted post's author")),
        # Translators: Description of a template variable.
        ("embed", _("what is attached: images with their descriptions, video, link, quote")),
        # Translators: Description of a template variable.
        ("alt", _("only the descriptions of the images and video")),
        # Translators: Description of a template variable.
        ("link", _("the address of the link preview")),
        # Translators: Description of a template variable.
        ("when", _("when it was posted, in the time format chosen in Settings")),
        # Translators: Description of a template variable.
        ("likes", _("number of likes, empty when none")),
        # Translators: Description of a template variable.
        ("reposts", _("number of reposts, empty when none")),
        # Translators: Description of a template variable.
        ("replies", _("number of replies, empty when none")),
        # Translators: Description of a template variable.
        ("quotes", _("number of quotes, empty when none")),
    ]


DEFAULT_POST_TEMPLATE = "$embed | $user | $message | $when"

# Kinds of rows that have a template: post (feeds), notification, message (chat), user (people lists).
DEFAULT_TEMPLATES = {
    "post": DEFAULT_POST_TEMPLATE,
    "notification": "$user | $notification | $when",
    "message": "$reactions | $from | $message | $more | $when",
    "user": "$handle | $name | $bio",
}


def effective_template(profile, kind="post"):
    """The row template of a tab: its own when it holds one that can be read, else the default of its kind."""
    template = (profile or {}).get("template")
    if isinstance(template, str) and template.strip() and rowFormat.split_columns(template):
        return template
    return DEFAULT_TEMPLATES[kind]


def notification_values(notif):
    from . import notificationsWindow
    return {
        "user": postText._author_label(notif),
        "userhandle": notif.get("handle") or notif.get("author_did") or "",
        "reason": notificationsWindow._describe_notification({"reason": notif.get("reason")}),
        "subject": uiutil.single_line(notif.get("subject_text") or "").strip(),
        "subjecthandle": notif.get("subject_author_handle") or "",
        "notification": notificationsWindow._describe_notification(notif),
        "when": postText._format_post_time(notif.get("indexed_at")),
    }


def user_values(user):
    handle = user.get("handle") or ""
    return {
        "handle": f"@{handle}" if handle else "",
        "name": user.get("display_name") or "",
        "bio": uiutil.single_line(user.get("description") or ""),
    }


def values_for(kind, item):
    """Variable values of one row of a kind that is built from a stored item (chat messages are built by the chat tabs)."""
    if kind == "notification":
        return notification_values(item)
    if kind == "user":
        return user_values(item)
    return post_values(item)


def row_cells(item, template, kind="post"):
    """The cells of one row: one text per column of the template."""
    return rowFormat.render_cells(template, values_for(kind, item))


def _notification_variables():
    return [
        # Translators: Description of a template variable. Shown next to its name in the Insert variable list.
        ("user", _("who the notification is from (display name)")),
        # Translators: Description of a template variable.
        ("userhandle", _("the same person as a handle, without the @")),
        # Translators: Description of a template variable.
        ("reason", _("what happened, such as Liked or Replied")),
        # Translators: Description of a template variable.
        ("subject", _("the text of the post the notification is about")),
        # Translators: Description of a template variable.
        ("subjecthandle", _("the handle of the author of that post")),
        # Translators: Description of a template variable.
        ("notification", _("the reason and the post text together, as in the Notification column")),
        # Translators: Description of a template variable.
        ("when", _("when it was received, in the time format chosen in Settings")),
    ]


def _message_variables():
    return [
        # Translators: Description of a template variable. Shown next to its name in the Insert variable list.
        ("reactions", _("the emoji reactions on the message")),
        # Translators: Description of a template variable.
        ("from", _("who sent the message")),
        # Translators: Description of a template variable. $more is another variable and must stay as it is.
        ("message", _("the message with its reply and shared post wording; a long message is cut in two and the rest is in $more")),
        # Translators: Description of a template variable.
        ("more", _("the rest of a long message, empty for a short one: put it in the next column")),
        # Translators: Description of a template variable.
        ("text", _("only the text of the message")),
        # Translators: Description of a template variable.
        ("replyto", _("the start of the message this one replies to")),
        # Translators: Description of a template variable.
        ("shared", _("the post shared in the message")),
        # Translators: Description of a template variable.
        ("when", _("when it was sent, in the time format chosen in Settings")),
    ]


def _user_variables():
    return [
        # Translators: Description of a template variable. Shown next to its name in the Insert variable list.
        ("handle", _("the handle, with its @")),
        # Translators: Description of a template variable.
        ("name", _("the display name, empty when there is none")),
        # Translators: Description of a template variable.
        ("bio", _("the bio on one line")),
    ]


def variables_for(kind):
    """[(name, description)] usable in the template of a kind."""
    return {
        "notification": _notification_variables, "message": _message_variables, "user": _user_variables,
    }.get(kind, _variables)()


def _headers_for(kind):
    if kind == "notification":
        return {
            # Translators: Column header of a notification list column that holds only who the notification is from.
            "user": _("Author"),
            # Translators: Column header of a notification list column that holds only the handle of who it is from.
            "userhandle": _("Handle"),
            # Translators: Column header of a notification list column that holds only what happened (Liked, Replied...).
            "reason": _("Type"),
            # Translators: Column header of a notification list column that holds only the text of the post it is about.
            "subject": _("Post"),
            # Translators: Column header of a notification list column that holds only the handle of that post's author.
            "subjecthandle": _("Post author"),
            # Translators: Column header of a notification list column that holds only the reason and the post text together.
            "notification": _("Notification"),
            # Translators: Column header of a notification list column that holds only when it was received.
            "when": _("Received"),
        }
    if kind == "message":
        return {
            # Translators: Column header of a chat message column that holds only the emoji reactions.
            "reactions": _("Reactions"),
            # Translators: Column header of a chat message column that holds only who sent the message.
            "from": _("From"),
            # Translators: Column header of a chat message column that holds only the message.
            "message": _("Message"),
            # Translators: Column header of a chat message column that holds only the rest of a long message.
            "more": _("Message (more)"),
            # Translators: Column header of a chat message column that holds only the plain text of the message.
            "text": _("Text"),
            # Translators: Column header of a chat message column that holds only the start of the message replied to.
            "replyto": _("Reply to"),
            # Translators: Column header of a chat message column that holds only the post shared in the message.
            "shared": _("Shared post"),
            # Translators: Column header of a chat message column that holds only when the message was sent.
            "when": _("Sent"),
        }
    if kind == "user":
        return {
            # Translators: Column header of a user list column that holds only the handle.
            "handle": _("Handle"),
            # Translators: Column header of a user list column that holds only the display name.
            "name": _("Display name"),
            # Translators: Column header of a user list column that holds only the bio.
            "bio": _("Bio"),
        }
    return _variable_headers()


def _single_header(kind):
    """Header of a list whose template has one column holding several things."""
    if kind == "notification":
        # Translators: Column header of a notification list that has a single column holding several things.
        return _("Notification")
    if kind == "message":
        # Translators: Column header of a chat message list that has a single column holding several things.
        return _("Message")
    if kind == "user":
        # Translators: Column header of a user list that has a single column holding several things.
        return _("User")
    # Translators: Column header of a post list that has a single column holding several things.
    return _("Post")


_VARIABLE_WIDTHS = {
    "embed": 140, "user": 180, "userhandle": 180, "author": 180, "authorhandle": 180, "reposter": 180,
    "text": 330, "message": 330, "when": 140,
}


_KIND_WIDTHS = {
    "post": _VARIABLE_WIDTHS,
    "notification": {
        "user": 180, "userhandle": 180, "reason": 140, "subject": 400, "subjecthandle": 180,
        "notification": 400, "when": 140,
    },
    "message": {
        "reactions": 100, "from": 140, "message": 350, "more": 250, "text": 350, "replyto": 250,
        "shared": 250, "when": 140,
    },
    "user": {"handle": 180, "name": 180, "bio": 300},
}


def _variable_headers():
    return {
        # Translators: Column header of a post list column that holds only what is attached to the post (image/video/link/quote).
        "embed": _("Embed"),
        # Translators: Column header of a post list column that holds only who the post is shown under.
        "user": _("Author"),
        # Translators: Column header of a post list column that holds only the handle of who the post is shown under.
        "userhandle": _("Handle"),
        # Translators: Column header of a post list column that holds only the author of the post.
        "author": _("Author"),
        # Translators: Column header of a post list column that holds only the handle of the author.
        "authorhandle": _("Handle"),
        # Translators: Column header of a post list column that holds only who reposted the post.
        "reposter": _("Reposted by"),
        # Translators: Column header of a post list column that holds only the handle a post replies to.
        "replyto": _("Reply to"),
        # Translators: Column header of a post list column that holds only the text of the post.
        "text": _("Text"),
        # Translators: Column header of a post list column that holds only the post text with its reply, repost and quote wording.
        "message": _("Message"),
        # Translators: Column header of a post list column that holds only the text of the quoted post.
        "quote": _("Quote"),
        # Translators: Column header of a post list column that holds only the handle of the quoted post's author.
        "quoteauthor": _("Quote author"),
        # Translators: Column header of a post list column that holds only the descriptions of the images and video.
        "alt": _("Description"),
        # Translators: Column header of a post list column that holds only the address of the link preview.
        "link": _("Link"),
        # Translators: Column header of a post list column that holds only when the post was posted.
        "when": _("Posted"),
        # Translators: Column header of a post list column that holds only the number of likes.
        "likes": _("Likes"),
        # Translators: Column header of a post list column that holds only the number of reposts.
        "reposts": _("Reposts"),
        # Translators: Column header of a post list column that holds only the number of replies.
        "replies": _("Replies"),
        # Translators: Column header of a post list column that holds only the number of quotes.
        "quotes": _("Quotes"),
    }


def column_headers(template, kind="post"):
    """Header of each column: the variable's header for a column that is one variable, else "Column N" (or one name for a single column)."""
    columns = rowFormat.split_columns(template) or rowFormat.split_columns(DEFAULT_TEMPLATES[kind])
    names = [rowFormat.sole_variable(column) for column in columns]
    if len(columns) == 1 and names[0] is None:
        return [_single_header(kind)]
    known = _headers_for(kind)
    headers = []
    for index, name in enumerate(names):
        if name in known:
            headers.append(known[name])
        else:
            # Translators: Column header of a post list column that holds several things. {} is the column number.
            headers.append(_("Column {}").format(index + 1))
    return headers


def column_widths(template, kind="post"):
    columns = rowFormat.split_columns(template) or rowFormat.split_columns(DEFAULT_TEMPLATES[kind])
    if len(columns) == 1:
        return [600]
    widths = _KIND_WIDTHS[kind]
    return [widths.get(rowFormat.sole_variable(column), 200) for column in columns]


def time_columns(template):
    """Indexes of the columns that show the time (their text changes as the minutes pass)."""
    return [i for i, column in enumerate(rowFormat.split_columns(template)) if "when" in rowFormat.variables_used(column)]


def text_column(template):
    """Index of the column that holds the post text, where a prefix such as "Pinned:" goes."""
    columns = rowFormat.split_columns(template)
    for wanted in ("message", "text"):
        for index, column in enumerate(columns):
            if wanted in rowFormat.variables_used(column):
                return index
    return 0


def _post_filter_kinds():
    return [
        # Translators: A kind of post in the filter page.
        ("reposts", _("Reposts")),
        # Translators: A kind of post in the filter page.
        ("replies", _("Replies")),
        # Translators: A kind of post in the filter page.
        ("quotes", _("Quote posts")),
        # Translators: A kind of post in the filter page.
        ("images", _("Posts with images")),
        # Translators: A kind of post in the filter page.
        ("videos", _("Posts with videos")),
        # Translators: A kind of post in the filter page.
        ("gifs", _("Posts with animated GIFs")),
        # Translators: A kind of post in the filter page.
        ("links", _("Posts with links")),
        # Translators: A kind of post in the filter page.
        ("warned", _("Posts with a content warning")),
    ]


def _iso_minutes_ago(minutes):
    then = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(minutes=minutes)
    return then.strftime("%Y-%m-%dT%H:%M:%S.000Z")


def _sample_notification():
    return {
        "reason": "reply", "subject_text": "Thanks, will do!", "subject_author_handle": "bob.bsky.social",
        "handle": "alice.bsky.social", "display_name": "Alice", "author_did": "did:plc:sample",
        "indexed_at": _iso_minutes_ago(5),
    }


def _sample_user():
    return {"handle": "alice.bsky.social", "display_name": "Alice", "description": "Writes about gardens and trains."}


def _sample_message_values():
    return {
        "reactions": "\U0001F44D", "from": "Alice",
        # Translators: Reply-preview prefix on a chat message row. First {} is a preview of the original, second {} is this message's own text.
        "message": _("(Reply to: {}) {}").format("Are you coming?", "Thanks, will do!"),
        "more": "", "text": "Thanks, will do!", "replyto": "Are you coming?", "shared": "",
        "when": postText._format_post_time(_iso_minutes_ago(5)),
    }


def sample_values(kind):
    """Values of a made-up row, for the preview when a tab has no row to show."""
    if kind == "message":
        return _sample_message_values()
    return values_for(kind, {"notification": _sample_notification, "user": _sample_user}.get(kind, _sample_post)())


# The tab method that returns the focused item of a kind.
_FOCUSED_ITEM = {"post": "_getFocusedPost", "notification": "_getFocusedPost", "user": "_getFocusedUser"}


def build_spec(panel):
    spec = tabEditor.TabSpec(getattr(panel, "TAB_NAME", ""), renamable=getattr(panel, "TAB_REMOVABLE", True))
    getParams = getattr(panel, "searchParams", None)
    if callable(getParams):
        spec.searchParams = getParams()
    kind = getattr(panel, "TEMPLATE_KIND", None)
    if kind not in DEFAULT_TEMPLATES or not getattr(panel, "USES_ROW_TEMPLATE", True):
        return spec

    def sample():
        try:
            if kind == "message":
                values = panel._focusedMessageValues()
            else:
                item = getattr(panel, _FOCUSED_ITEM[kind])()
                values = values_for(kind, item) if item is not None else None
            if values:
                return values
        except Exception:
            pass
        return sample_values(kind)

    profile = panel._getProfile()
    spec.variables = variables_for(kind)
    spec.defaultTemplate = DEFAULT_TEMPLATES[kind]
    spec.currentTemplate = profile.get("template")
    spec.sampleValues = sample
    if kind == "post" and getattr(panel, "USES_POST_FILTER", True):
        spec.filterKinds = _post_filter_kinds()
        spec.currentFilter = profile.get("filter")
        # Translators: Label above the list of kinds of posts in the filter page.
        spec.filterLabel = _("&Kinds of posts (Space or Enter changes the setting):")
    return spec
