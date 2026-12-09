# attachments.py for NVSky NVDA add-on

"""
Attachment-opening helpers for NVSky's "View embed" action.

Downloads happen over plain HTTP(S) via urllib -- Bluesky's CDN
(cdn.bsky.app / video.bsky.app) serves media publicly, no auth needed,
so this deliberately does NOT go through the atproto client.

Sending a file to Be My Eyes uses the same ShellExecute trick Explorer
uses for "Open with" on a UWP app: targeting shell:appsFolder\\<AUMID>
with the file path as the parameter.
"""

import ctypes
import os
import re
import shutil
import tempfile
import time
import urllib.parse
import urllib.request

import wx
from logHandler import log

from ..base import db

BEMYEYES_AUMID = "BeMyEyes.BeMyEyes_7yeb8xxw19svt!App"


def _temp_dir() -> str:
    path = os.path.join(tempfile.gettempdir(), "NVSky")
    os.makedirs(path, exist_ok=True)
    return path


def cleanup_old_temp_files(max_age_seconds: int = 86400):
    # Best effort; files still open in another app just fail to delete.
    try:
        folder = _temp_dir()
        cutoff = time.time() - max_age_seconds
        for name in os.listdir(folder):
            full = os.path.join(folder, name)
            try:
                if os.path.isfile(full) and os.path.getmtime(full) < cutoff:
                    os.remove(full)
            except OSError:
                pass
    except OSError:
        pass

def download_to_temp(url: str, suffix: str = "") -> str:
    """
    Downloads `url` to a temp file and returns its path, or raises. Sends a
    browser-like User-Agent and a bsky.app Referer (the CDN can return an
    error page without it); Content-Type is checked against `suffix` so that
    surfaces here with a clear message. WebP is converted to PNG.
    """
    if urllib.parse.urlparse(url).scheme.lower() not in ("http", "https"):
        # Translators: Shown when a download address isn't http or https.
        raise OSError(_("Only http and https addresses can be downloaded."))
    request = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
            "Accept": "*/*",
            "Referer": "https://bsky.app/",
        },
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        status = getattr(response, "status", 200)
        content_type = response.headers.get("Content-Type", "")
        data = response.read()

    if status >= 400:
        # Translators: Shown when a download fails. First {} is the HTTP status, second {} is the response size in bytes.
        raise OSError(_("Download failed: HTTP {} ({} bytes)").format(status, len(data)))

    if suffix in (".jpg", ".jpeg", ".png", ".gif", ".webp") and not content_type.startswith("image/"):
        snippet = data[:200].decode("utf-8", errors="replace")
        # Translators: Shown when a downloaded "image" isn't one. First {} is the Content-Type, second {} is the start of the response.
        raise OSError(_("Expected an image, got Content-Type '{}': {}").format(content_type, snippet))

    # Force suffix to .webp if the server actually sent WebP (even if
    # the caller originally asked for .jpg).
    if content_type.startswith("image/webp"):
        suffix = ".webp"

    fd, path = tempfile.mkstemp(suffix=suffix, dir=_temp_dir())
    os.close(fd)
    
    with open(path, "wb") as f:
        f.write(data)

    # Convert WebP to PNG using the Pillow copy bundled with NVDA.
    if suffix == ".webp" or content_type.startswith("image/webp"):
        try:
            from PIL import Image
            
            new_path = path + ".png"
            with Image.open(path) as img:
                img.save(new_path, "PNG")
            
            # Remove the original WebP file to avoid littering Temp.
            try:
                os.remove(path)
            except OSError:
                pass
                
            return new_path
            
        except Exception as e:
            log.error(f"NVSky: Failed to convert WebP to PNG using Pillow: {e}")
            try:
                os.remove(path)
            except OSError:
                pass
            # Translators: Shown when a WebP image can't be converted for display. {} is the error message.
            raise OSError(_("Could not convert WebP image for GUI display: {}").format(e))

    return path    

def download_video_playlist_to_temp(url: str) -> str:
    """
    Downloads an HLS (.m3u8) playlist and rewrites any relative segment/
    variant-playlist URIs to absolute ones before saving locally. A raw
    m3u8 saved as-is breaks when opened from disk: its URI lines are
    relative to the ORIGINAL remote location, and a media player
    resolves them relative to the local temp folder instead once the
    manifest is on disk -- the app launches fine (proving the open call
    itself works) but can't find any of the actual segments.
    """
    request = urllib.request.Request(
        url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        status = getattr(response, "status", 200)
        text = response.read().decode("utf-8", errors="replace")

    if status >= 400:
        # Translators: Shown when a video playlist download fails. {} is the HTTP status.
        raise OSError(_("Download failed: HTTP {}").format(status))

    rewritten_lines = []
    for line in text.splitlines():
        stripped = line.strip()
        if stripped and not stripped.startswith("#") and not stripped.startswith("http"):
            line = urllib.parse.urljoin(url, stripped)
        rewritten_lines.append(line)

    fd, path = tempfile.mkstemp(suffix=".m3u8", dir=_temp_dir())
    os.close(fd)
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(rewritten_lines))
    return path
    

def open_with_default_app(file_path: str):
    os.startfile(file_path)


def default_download_folder() -> str:
    return os.path.join(os.path.expanduser("~"), "Downloads")


def download_folder() -> str:
    return db.get_download_folder() or default_download_folder()


def _safe_name(text, limit=80):
    text = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", text or "")
    text = " ".join(text.split()).strip(" .")
    return text[:limit].rstrip(" .") or "NVSky"


def readable_name(post: dict) -> str:
    """File name base for the media of a post: author and the start of its text."""
    return _safe_name(f"{post.get('handle') or post.get('author_did') or ''} {post.get('text') or ''}")


def _unique_path(folder, base, ext):
    path = os.path.join(folder, base + ext)
    number = 2
    while os.path.exists(path):
        path = os.path.join(folder, f"{base} ({number}){ext}")
        number += 1
    return path


def save_to_download_folder(temp_path: str, base_name: str) -> str:
    """Copies a downloaded temp file into the download folder under a readable name; returns the new path."""
    folder = download_folder()
    os.makedirs(folder, exist_ok=True)
    destination = _unique_path(folder, _safe_name(base_name), os.path.splitext(temp_path)[1])
    shutil.copy2(temp_path, destination)
    return destination


def _fetch_bytes(url: str, timeout: int = 60) -> bytes:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"})
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return response.read()


def _playlist_seconds(lines) -> float:
    total = 0.0
    for line in lines:
        found = re.match(r"#EXTINF:([\d.]+)", line.strip())
        if found:
            total += float(found.group(1))
    return total


def fetch_video_duration(playlist_url: str):
    """Length in whole seconds of an HLS video, added up from its playlist (Bluesky gives no length); None when unknown."""
    if urllib.parse.urlparse(playlist_url).scheme.lower() not in ("http", "https"):
        return None
    lines = _fetch_bytes(playlist_url, 15).decode("utf-8", errors="replace").splitlines()
    variant = next(
        (lines[i + 1].strip() for i, line in enumerate(lines) if line.startswith("#EXT-X-STREAM-INF") and i + 1 < len(lines)),
        None,
    )
    if variant:
        lines = _fetch_bytes(urllib.parse.urljoin(playlist_url, variant), 15).decode("utf-8", errors="replace").splitlines()
    seconds = _playlist_seconds(lines)
    return int(round(seconds)) if seconds > 0 else None


def _download_video(playlist_url: str, folder: str, base_name: str) -> str:
    """
    Downloads an HLS video (the best variant) as one file in `folder`: the segments are joined one
    after the other (.mp4 when the stream has an init segment, else .ts). Returns its path.
    """
    if urllib.parse.urlparse(playlist_url).scheme.lower() not in ("http", "https"):
        # Translators: Shown when a download address isn't http or https.
        raise OSError(_("Only http and https addresses can be downloaded."))
    playlist = playlist_url
    lines = _fetch_bytes(playlist).decode("utf-8", errors="replace").splitlines()
    lines = [line.strip() for line in lines]
    if any(line.startswith("#EXT-X-STREAM-INF") for line in lines):
        best, bestBandwidth = None, -1
        for index, line in enumerate(lines):
            if line.startswith("#EXT-X-STREAM-INF") and index + 1 < len(lines):
                found = re.search(r"BANDWIDTH=(\d+)", line)
                bandwidth = int(found.group(1)) if found else 0
                target = lines[index + 1]
                if target and not target.startswith("#") and bandwidth > bestBandwidth:
                    best, bestBandwidth = target, bandwidth
        if best is None:
            # Translators: Shown when a video's playlist lists nothing to download.
            raise OSError(_("The video has nothing to download."))
        playlist = urllib.parse.urljoin(playlist, best)
        lines = [line.strip() for line in _fetch_bytes(playlist).decode("utf-8", errors="replace").splitlines()]
    segments = [urllib.parse.urljoin(playlist, line) for line in lines if line and not line.startswith("#")]
    initSegment = None
    for line in lines:
        found = re.match(r'#EXT-X-MAP:.*URI="([^"]+)"', line)
        if found:
            initSegment = urllib.parse.urljoin(playlist, found.group(1))
            break
    if not segments:
        # Translators: Shown when a video's playlist lists nothing to download.
        raise OSError(_("The video has nothing to download."))
    os.makedirs(folder, exist_ok=True)
    destination = _unique_path(folder, _safe_name(base_name), ".mp4" if initSegment else ".ts")
    try:
        with open(destination, "wb") as output:
            if initSegment:
                output.write(_fetch_bytes(initSegment))
            for segment in segments:
                output.write(_fetch_bytes(segment))
    except Exception:
        try:
            os.remove(destination)
        except OSError:
            pass
        raise
    return destination


_temp_videos = {}  # playlist url -> the full video in the temp folder (from Open video), kept for Download


def temp_video_path(playlist_url: str):
    """The full video of this playlist if Open video left it in the temp folder and it is still there, else None."""
    path = _temp_videos.get(playlist_url)
    if path and os.path.isfile(path):
        return path
    _temp_videos.pop(playlist_url, None)
    return None


def download_video_to_temp(playlist_url: str, base_name: str) -> str:
    """The full video as one named file in the temp folder (downloaded once; asked again, the same file). Returns its path."""
    path = temp_video_path(playlist_url)
    if path:
        return path
    path = _download_video(playlist_url, _temp_dir(), base_name)
    _temp_videos[playlist_url] = path
    return path


def download_video_to_folder(playlist_url: str, base_name: str) -> str:
    """
    The full video in the download folder, under a readable name. A copy left in the temp folder by
    Open video is moved there instead of being downloaded again. Returns the new path.
    """
    cached = temp_video_path(playlist_url)
    if cached is None:
        return _download_video(playlist_url, download_folder(), base_name)
    folder = download_folder()
    os.makedirs(folder, exist_ok=True)
    destination = _unique_path(folder, _safe_name(base_name), os.path.splitext(cached)[1])
    try:
        shutil.move(cached, destination)
    except OSError:
        # The player may still hold the file: keep it in temp and copy.
        shutil.copy2(cached, destination)
    else:
        _temp_videos.pop(playlist_url, None)
    return destination


def copy_image_to_clipboard(file_path: str) -> bool:
    image = wx.Image(file_path)
    if not image.IsOk():
        return False
    bitmap = wx.Bitmap(image)
    if wx.TheClipboard.Open():
        wx.TheClipboard.SetData(wx.BitmapDataObject(bitmap))
        wx.TheClipboard.Close()
        return True
    return False


def send_to_bemyeyes(file_path: str) -> bool:
    """
    Launches Be My Eyes with `file_path` via ShellExecute against
    shell:appsFolder\\<AUMID>, passing the file path as the parameter --
    this is the same mechanism Explorer uses for "Open with" on a UWP
    app. Returns False if the app isn't installed or launch failed
    (ShellExecute returns a value > 32 on success, an error code
    otherwise).
    """
    target = f"shell:appsFolder\\{BEMYEYES_AUMID}"
    result = ctypes.windll.shell32.ShellExecuteW(None, "open", target, file_path, None, 1)
    return result > 32
