"""
Per-tab filter of post rows by kind (reposts, replies, quote posts, images, videos, GIFs, links,
content-warned). A kind is set to "hide" (posts of that kind are dropped), "only" (only posts of an
"only" kind stay; several "only" kinds add up) or left out (shown). Hide wins over only.
"""
import json

from ..bsky import client
from . import postText

KIND_KEYS = ("reposts", "replies", "quotes", "images", "videos", "gifs", "links", "warned")
SETTINGS = ("hide", "only")


def clean(state):
    """Only the known kinds set to hide/only, as a new dict."""
    if not isinstance(state, dict):
        return {}
    return {k: v for k, v in state.items() if k in KIND_KEYS and v in SETTINGS}


def active(state):
    return bool(state)


def post_kinds(post):
    """The set of kinds a post row has (kept on the row, which is rebuilt from the database on every load)."""
    cached = post.get("_kinds")
    if cached is not None:
        return cached
    try:
        embed = json.loads(post.get("embed_json") or "{}")
    except (ValueError, TypeError):
        embed = {}
    if not isinstance(embed, dict):
        embed = {}
    embedType = embed.get("$type") or ""
    linkUrl = embed.get("link_url")
    try:
        labels = json.loads(post.get("labels_json") or "[]")
    except (ValueError, TypeError):
        labels = []
    kinds = set()
    if post.get("is_repost"):
        kinds.add("reposts")
    if post.get("reply_parent_uri"):
        kinds.add("replies")
    if "record" in embedType:
        kinds.add("quotes")
    if embed.get("images"):
        kinds.add("images")
    if embed.get("video_url") or embed.get("video_alt") is not None or "video" in embedType:
        kinds.add("videos")
    if linkUrl:
        kinds.add("gifs" if postText._is_gif_url(linkUrl) else "links")
    if isinstance(labels, list) and any(label in client.CONTENT_LABEL_KEYS for label in labels):
        kinds.add("warned")
    result = frozenset(kinds)
    post["_kinds"] = result
    return result


def passes(post, state):
    """True when the post stays visible under `state` (a clean() result)."""
    if not state:
        return True
    kinds = post_kinds(post)
    hidden = {k for k, v in state.items() if v == "hide"}
    only = {k for k, v in state.items() if v == "only"}
    if kinds & hidden:
        return False
    return not only or bool(kinds & only)
