"""
Ilham Download Manager - Shared Core Logic
Handles browser detection, cookie fallback strategies, format/codec selection
(preventing unplayable AV1 by default), yt-dlp JS runtime setup, and FFmpeg post-check.
"""

import base64
import copy
import email.utils
import http.cookiejar
import mimetypes
import os
import re
import shutil
import subprocess
import time
from urllib.parse import parse_qs, unquote, urlparse

try:
    import requests
except ImportError:
    requests = None

try:
    from PIL import Image
except ImportError:
    Image = None

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
_INVALID_FILENAME_RE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_NON_GENERIC_IES = None

QUALITY_OPTIONS = [
    "Best (4K / 2160p)",
    "2K (1440p)",
    "Best (1080p)",
    "720p",
    "480p",
    "360p",
    "Audio Only (MP3)",
    "Audio Only (M4A)",
    "Audio Only (WAV)",
]

FORMAT_OPTIONS = [
    "MP4 (H.264)",
    "MP4 (Auto)",
    "MKV (H.264)",
    "MKV (Auto)",
    "WEBM",
]

IMAGE_FORMAT_OPTIONS = [
    "Original",
    "PNG (.png)",
    "JPG (.jpg)",
    "WEBP (.webp)",
    "BMP (.bmp)",
    "ICO (.ico)",
    "GIF (.gif)",
]

AUDIO_FORMAT_OPTIONS = [
    "Original",
    "MP3 (.mp3)",
    "M4A (.m4a)",
    "WAV (.wav)",
    "FLAC (.flac)",
    "OGG (.ogg)",
]

IMAGE_EXTENSIONS = {"jpg", "jpeg", "png", "webp", "gif", "bmp", "ico", "avif", "tiff", "tif", "svg"}
AUDIO_EXTENSIONS = {"mp3", "m4a", "wav", "flac", "ogg", "aac", "opus", "wma"}
VIDEO_EXTENSIONS = {"mp4", "mkv", "webm", "mov", "avi", "flv", "m4v", "wmv", "ogv", "3gp"}
STREAM_EXTENSIONS = {"m3u8", "mpd"}
DOCUMENT_EXTENSIONS = {"pdf", "doc", "docx", "xls", "xlsx", "ppt", "pptx", "txt", "csv", "md", "rtf", "odt", "ods", "odp", "epub", "json", "xml"}
ARCHIVE_EXTENSIONS = {"zip", "rar", "7z", "tar", "gz", "bz2", "xz", "iso", "exe", "msi", "apk", "dmg", "deb", "rpm", "appimage", "bin"}

_MIME_TO_EXT = {
    "image/jpeg": "jpg",
    "image/jpg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
    "image/gif": "gif",
    "image/bmp": "bmp",
    "image/x-ms-bmp": "bmp",
    "image/x-icon": "ico",
    "image/vnd.microsoft.icon": "ico",
    "image/avif": "avif",
    "image/tiff": "tiff",
    "image/svg+xml": "svg",
    "audio/mpeg": "mp3",
    "audio/mp3": "mp3",
    "audio/mp4": "m4a",
    "audio/x-m4a": "m4a",
    "audio/aac": "aac",
    "audio/wav": "wav",
    "audio/x-wav": "wav",
    "audio/flac": "flac",
    "audio/ogg": "ogg",
    "audio/opus": "opus",
    "video/mp4": "mp4",
    "video/webm": "webm",
    "video/x-matroska": "mkv",
    "video/quicktime": "mov",
    "application/pdf": "pdf",
    "application/zip": "zip",
    "application/x-zip-compressed": "zip",
    "application/x-7z-compressed": "7z",
    "application/x-rar-compressed": "rar",
    "application/vnd.rar": "rar",
    "application/gzip": "gz",
    "application/x-gzip": "gz",
    "application/x-tar": "tar",
    "application/x-msdownload": "exe",
    "application/x-msi": "msi",
    "application/vnd.android.package-archive": "apk",
    "application/json": "json",
    "application/xml": "xml",
    "text/plain": "txt",
    "text/csv": "csv",
    "text/markdown": "md",
}

_IMAGE_FMT_TO_EXT = {
    "png (.png)": "png",
    "png": "png",
    "jpg (.jpg)": "jpg",
    "jpg": "jpg",
    "jpeg": "jpg",
    "webp (.webp)": "webp",
    "webp": "webp",
    "bmp (.bmp)": "bmp",
    "bmp": "bmp",
    "ico (.ico)": "ico",
    "ico": "ico",
    "gif (.gif)": "gif",
    "gif": "gif",
}

_AUDIO_FMT_TO_EXT = {
    "mp3 (.mp3)": "mp3",
    "mp3": "mp3",
    "m4a (.m4a)": "m4a",
    "m4a": "m4a",
    "wav (.wav)": "wav",
    "wav": "wav",
    "flac (.flac)": "flac",
    "flac": "flac",
    "ogg (.ogg)": "ogg",
    "ogg": "ogg",
}

_QUALITY_ALIASES = {
    "best (4k / 2160p)": "2160",
    "4k": "2160",
    "2160": "2160",
    "2160p": "2160",
    "2k (1440p)": "1440",
    "2k": "1440",
    "1440": "1440",
    "1440p": "1440",
    "best (1080p)": "1080",
    "best": "1080",
    "1080": "1080",
    "1080p": "1080",
    "720p": "720",
    "720": "720",
    "480p": "480",
    "480": "480",
    "360p": "360",
    "360": "360",
    "audio only (mp3)": "audio_mp3",
    "audio_mp3": "audio_mp3",
    "mp3": "audio_mp3",
    "audio only (m4a)": "audio_m4a",
    "audio_m4a": "audio_m4a",
    "m4a": "audio_m4a",
    "audio only (wav)": "audio_wav",
    "audio_wav": "audio_wav",
    "wav": "audio_wav",
}

_FORMAT_ALIASES = {
    "mp4 (h.264)": "mp4_h264",
    "mp4_h264": "mp4_h264",
    "h264": "mp4_h264",
    "mp4 (auto)": "mp4_auto",
    "mp4 (auto codec)": "mp4_auto",
    "mp4_auto": "mp4_auto",
    "mp4": "mp4_auto",
    "mkv (h.264)": "mkv_h264",
    "mkv_h264": "mkv_h264",
    "mkv (auto)": "mkv_auto",
    "mkv (auto codec)": "mkv_auto",
    "mkv": "mkv_auto",
    "mkv_auto": "mkv_auto",
    "webm": "webm",
}


def normalize_quality(quality: str) -> str:
    """Normalize GUI label or API code into canonical quality code."""
    key = (quality or "1080").strip().lower()
    return _QUALITY_ALIASES.get(key, "1080")


def normalize_format(fmt: str) -> str:
    """Normalize GUI label or API code into canonical format code."""
    key = (fmt or "mp4_h264").strip().lower()
    return _FORMAT_ALIASES.get(key, "mp4_h264")


_CODE_TO_QUALITY_LABEL = {
    "2160": "Best (4K / 2160p)",
    "1440": "2K (1440p)",
    "1080": "Best (1080p)",
    "720": "720p",
    "480": "480p",
    "360": "360p",
    "audio_mp3": "Audio Only (MP3)",
    "audio_m4a": "Audio Only (M4A)",
    "audio_wav": "Audio Only (WAV)",
}

_CODE_TO_FORMAT_LABEL = {
    "mp4_h264": "MP4 (H.264)",
    "mp4_auto": "MP4 (Auto)",
    "mkv_h264": "MKV (H.264)",
    "mkv_auto": "MKV (Auto)",
    "webm": "WEBM",
}


def quality_to_label(quality: str) -> str:
    """Convert API quality code or label into a valid QUALITY_OPTIONS label."""
    if quality in QUALITY_OPTIONS:
        return quality
    return _CODE_TO_QUALITY_LABEL.get(normalize_quality(quality), "Best (1080p)")


def format_to_label(fmt: str) -> str:
    """Convert API format code or label into a valid FORMAT_OPTIONS label."""
    if fmt in FORMAT_OPTIONS:
        return fmt
    return _CODE_TO_FORMAT_LABEL.get(normalize_format(fmt), "MP4 (H.264)")


def strip_ansi(text: str) -> str:
    """Remove terminal ANSI color escape sequences."""
    return _ANSI_RE.sub("", str(text or "")).strip()


def sanitize_filename(name: str, max_len: int = 160) -> str:
    """Sanitize a filename so it is valid on Windows filesystems."""
    cleaned = _INVALID_FILENAME_RE.sub("_", (name or "").strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" .")
    if len(cleaned) > max_len:
        cleaned = cleaned[:max_len].strip(" .")
    return cleaned


def format_bytes(num_bytes: float | int | None) -> str:
    """Format byte count into human-readable KB/MB/GB string."""
    if not num_bytes or num_bytes <= 0:
        return "Unknown"
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            if unit in ("B", "KB"):
                return f"{size:.0f} {unit}"
            return f"{size:.2f} {unit}"
        size /= 1024.0
    return f"{size:.2f} TB"


def format_duration(seconds: float | int | None) -> str:
    """Format seconds into MM:SS or HH:MM:SS."""
    if seconds is None or seconds < 0:
        return "--:--"
    total = int(round(seconds))
    hrs, rem = divmod(total, 3600)
    mins, secs = divmod(rem, 60)
    if hrs > 0:
        return f"{hrs:02d}:{mins:02d}:{secs:02d}"
    return f"{mins:02d}:{secs:02d}"


def estimate_filesize_from_info(info: dict) -> int:
    """Return exact or estimated total size in bytes from yt-dlp info dict."""
    if not info:
        return 0
    req = info.get("requested_formats")
    if req and isinstance(req, list):
        total = 0
        for f in req:
            sz = f.get("filesize") or f.get("filesize_approx") or 0
            if not sz and f.get("tbr") and info.get("duration"):
                sz = int(f["tbr"] * 1000 / 8 * info["duration"])
            total += int(sz or 0)
        if total > 0:
            return total

    sz = info.get("filesize") or info.get("filesize_approx") or 0
    if not sz and info.get("tbr") and info.get("duration"):
        sz = int(info["tbr"] * 1000 / 8 * info["duration"])
    return int(sz or 0)


def describe_stream_from_info(info: dict) -> str:
    """Return concise codec/resolution summary from yt-dlp info dict."""
    if not info:
        return ""
    req = info.get("requested_formats")
    if req and isinstance(req, list):
        parts = []
        for f in req:
            vc = (f.get("vcodec") or "").split(".")[0]
            ac = (f.get("acodec") or "").split(".")[0]
            h = f.get("height")
            if vc and vc != "none":
                parts.append(f"{h}p {vc}" if h else vc)
            elif ac and ac != "none":
                parts.append(ac)
        if parts:
            return " + ".join(parts)

    vc = (info.get("vcodec") or "").split(".")[0]
    ac = (info.get("acodec") or "").split(".")[0]
    h = info.get("height")
    items = []
    if vc and vc != "none":
        items.append(f"{h}p {vc}" if h else vc)
    if ac and ac != "none":
        items.append(ac)
    return " + ".join(items)


_SELECTED_FORMAT_KEYS = (
    "requested_formats",
    "requested_subtitles",
    "requested_entries",
    "format_id",
    "format",
    "format_note",
    "ext",
    "vcodec",
    "acodec",
    "width",
    "height",
    "resolution",
    "fps",
    "tbr",
    "abr",
    "vbr",
    "filesize",
    "filesize_approx",
    "url",
    "manifest_url",
    "__files_to_merge",
    "__postprocessors",
    "_filename",
    "filepath",
)


def reselect_format_from_info(raw_info: dict, quality: str, out_format: str) -> dict:
    """
    Re-evaluate target format selection and filesize in memory against a cached
    yt-dlp info dict when the user changes Quality or Format in the IDM dialog.
    """
    if not raw_info or not isinstance(raw_info, dict):
        return raw_info
    if not raw_info.get("formats"):
        return raw_info

    try:
        import yt_dlp
        fmt_spec = build_ytdlp_format(quality, out_format)
        opts = {
            "quiet": True,
            "no_warnings": True,
            "simulate": True,
            "color": "no_color",
            "format": fmt_spec["format"],
        }
        if fmt_spec["format_sort"]:
            opts["format_sort"] = fmt_spec["format_sort"]

        clone = copy.deepcopy(raw_info)
        for key in _SELECTED_FORMAT_KEYS:
            clone.pop(key, None)

        with yt_dlp.YoutubeDL(opts) as ydl:
            selected = ydl.process_ie_result(clone, download=False)
        return selected or raw_info
    except Exception:
        return raw_info


def has_dedicated_extractor(url: str) -> bool:
    """Return True if yt-dlp has a dedicated (non-generic) extractor for url."""
    global _NON_GENERIC_IES
    if not url or not url.startswith(("http://", "https://")):
        return False
    try:
        import yt_dlp
        if _NON_GENERIC_IES is None:
            _NON_GENERIC_IES = [
                ie for ie in yt_dlp.extractor.gen_extractors()
                if getattr(ie, "IE_NAME", "") != "generic"
            ]
        return any(ie.suitable(url) for ie in _NON_GENERIC_IES)
    except Exception:
        return False


def resolve_download_candidates(url: str, media_url: str = "") -> list[str]:
    """
    Order candidate URLs for yt-dlp:
    - Dedicated sites (YouTube, TikTok, IG, X, etc.): try page URL first, then media_url fallback.
    - Generic websites with HTML5/HLS/MP4 players: try captured media_url first, then page URL fallback.
    """
    clean_url = (url or "").strip()
    clean_media = (media_url or "").strip()
    if clean_media.startswith("blob:") or clean_media.startswith("data:"):
        clean_media = ""

    candidates = []
    if clean_media and clean_media != clean_url and not has_dedicated_extractor(clean_url):
        candidates.append(clean_media)
        if clean_url:
            candidates.append(clean_url)
    else:
        if clean_url:
            candidates.append(clean_url)
        if clean_media and clean_media != clean_url:
            candidates.append(clean_media)
    return candidates


def build_http_headers(target_url: str, referer: str = "", user_agent: str = "") -> dict | None:
    """Build Referer/Origin/User-Agent headers for generic/CDN media downloads."""
    host = (urlparse(target_url or "").hostname or "").lower()
    if any(yt in host for yt in ("youtube.com", "youtu.be", "googlevideo.com")):
        return None
    headers = {}
    if referer and referer.startswith(("http://", "https://")):
        headers["Referer"] = referer
        parsed = urlparse(referer)
        if parsed.scheme and parsed.netloc:
            headers["Origin"] = f"{parsed.scheme}://{parsed.netloc}"
    if user_agent:
        headers["User-Agent"] = user_agent
    return headers or None


def pick_best_title(extracted_title: str, page_title: str = "", media_url: str = "") -> str:
    """Prefer meaningful page_title when raw stream URLs produce generic names like 'master'."""
    t = (extracted_title or "").strip()
    pt = (page_title or "").strip()
    generic_names = {"", "unknown", "master", "index", "playlist", "manifest", "video", "stream", "media", "chunklist"}
    url_stem = ""
    if media_url:
        path = urlparse(media_url).path.rstrip("/")
        if path:
            url_stem = os.path.splitext(os.path.basename(path))[0].lower()
    if pt and (t.lower() in generic_names or (url_stem and t.lower() == url_stem)):
        return pt
    return t or pt or "Unknown"


def detect_browsers() -> list[str]:
    """Auto-detect installed browsers on Linux (native, Flatpak, and Snap paths)."""
    home = os.path.expanduser("~")
    xdg_cfg = os.environ.get("XDG_CONFIG_HOME", os.path.join(home, ".config"))

    browser_paths = {
        "brave": [
            os.path.join(xdg_cfg, "BraveSoftware", "Brave-Browser"),
            os.path.join(home, ".var", "app", "com.brave.Browser", "config", "BraveSoftware", "Brave-Browser"),
            os.path.join(home, "snap", "brave", "current", ".config", "BraveSoftware", "Brave-Browser"),
        ],
        "chrome": [
            os.path.join(xdg_cfg, "google-chrome"),
            os.path.join(home, ".var", "app", "com.google.Chrome", "config", "google-chrome"),
        ],
        "chromium": [
            os.path.join(xdg_cfg, "chromium"),
            os.path.join(home, "snap", "chromium", "common", "chromium"),
            os.path.join(home, ".var", "app", "org.chromium.Chromium", "config", "chromium"),
        ],
        "edge": [
            os.path.join(xdg_cfg, "microsoft-edge"),
            os.path.join(home, ".var", "app", "com.microsoft.Edge", "config", "microsoft-edge"),
        ],
        "firefox": [
            os.path.join(home, ".mozilla", "firefox"),
            os.path.join(home, "snap", "firefox", "common", ".mozilla", "firefox"),
            os.path.join(home, ".var", "app", "org.mozilla.firefox", ".mozilla", "firefox"),
        ],
        "opera": [
            os.path.join(xdg_cfg, "opera"),
            os.path.join(home, "snap", "opera", "current", ".config", "opera"),
        ],
    }

    found = []
    for name, paths in browser_paths.items():
        for p in paths:
            if p and os.path.isdir(p):
                found.append(name)
                break
    return found


def get_default_browser() -> str | None:
    """Detect the user's default Linux web browser via xdg-settings."""
    try:
        xdg_settings = shutil.which("xdg-settings")
        if xdg_settings:
            res = subprocess.run(
                [xdg_settings, "get", "default-web-browser"],
                capture_output=True,
                text=True,
                timeout=2,
            )
            desktop_id = (res.stdout or "").strip().lower()
            mapping = {
                "brave": "brave",
                "google-chrome": "chrome",
                "chrome": "chrome",
                "chromium": "chromium",
                "firefox": "firefox",
                "microsoft-edge": "edge",
                "edge": "edge",
                "opera": "opera",
            }
            for keyword, name in mapping.items():
                if keyword in desktop_id:
                    return name
    except Exception:
        pass

    detected = detect_browsers()
    return detected[0] if detected else None


def build_js_runtimes() -> dict:
    """Enable installed JS runtimes (node, deno, bun, quickjs) for yt-dlp YouTube extraction."""
    runtimes = {}
    for rt in ("deno", "node", "bun", "quickjs"):
        if shutil.which(rt):
            runtimes[rt] = {}
    if not runtimes:
        runtimes["deno"] = {}
    return runtimes


class DownloadPausedError(Exception):
    """Raised inside progress_hook when user pauses a download."""


class DownloadCancelledError(Exception):
    """Raised inside progress_hook when user cancels a download."""


def get_resumable_ydl_opts(is_resume: bool = False) -> dict:
    """Return yt-dlp options configured for safe resume and flaky-network retries."""
    return {
        "color": "no_color",
        "continuedl": True,
        "nopart": False,
        "overwrites": not is_resume,
        "retries": 10,
        "fragment_retries": 10,
        "extractor_retries": 5,
        "file_access_retries": 5,
        "socket_timeout": 20,
    }


def get_base_ydl_extras() -> dict:
    """Return extra yt-dlp options required for modern YouTube EJS/auth extraction."""
    extras = {
        "js_runtimes": build_js_runtimes(),
        "remote_components": ["ejs:github"],
    }
    try:
        from app_paths import get_ffmpeg_location
        ffmpeg_dir = get_ffmpeg_location()
        if ffmpeg_dir:
            extras["ffmpeg_location"] = ffmpeg_dir
    except Exception:
        pass
    return extras


def write_cookies_txt(cookies_text: str, base_dir: str) -> tuple[bool, int]:
    """
    Validate and atomically write Netscape cookies.txt into base_dir.
    Returns (success, cookie_count).
    """
    if not cookies_text or not isinstance(cookies_text, str):
        return False, 0

    lines = [line for line in cookies_text.splitlines() if line.strip()]
    cookie_lines = [line for line in lines if not line.startswith("#") and "\t" in line]
    if not cookie_lines:
        return False, 0

    header = "# Netscape HTTP Cookie File\n# Synced by Ilham Download Manager\n"
    content = header + "\n".join(cookie_lines) + "\n"

    target = os.path.join(base_dir, "cookies.txt")
    tmp_path = os.path.join(base_dir, "cookies.txt.tmp")
    with open(tmp_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(content)
    os.replace(tmp_path, target)
    return True, len(cookie_lines)


def get_cookies_status(base_dir: str) -> tuple[bool, int]:
    """Return (exists_and_valid, cookie_count) for cookies.txt in base_dir."""
    cookies_txt = os.path.join(base_dir, "cookies.txt")
    if not os.path.isfile(cookies_txt):
        return False, 0
    try:
        with open(cookies_txt, "r", encoding="utf-8", errors="ignore") as f:
            count = sum(
                1 for line in f
                if line.strip() and not line.lstrip().startswith("#") and "\t" in line
            )
        return count > 0, count
    except OSError:
        return False, 0


def build_ytdlp_format(quality: str, out_format: str = "mp4_h264") -> dict:
    """Build yt-dlp format selector, merge format, postprocessors, and sort order."""
    q_code = normalize_quality(quality)
    f_code = normalize_format(out_format)

    if q_code == "audio_mp3":
        return {
            "format": "bestaudio/best",
            "merge_output_format": None,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "mp3",
                "preferredquality": "320",
            }],
            "format_sort": None,
            "force_h264": False,
            "is_audio": True,
            "target_height": 0,
        }

    if q_code == "audio_m4a":
        return {
            "format": "bestaudio[acodec^=mp4a]/bestaudio[ext=m4a]/bestaudio/best",
            "merge_output_format": None,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "m4a",
            }],
            "format_sort": None,
            "force_h264": False,
            "is_audio": True,
            "target_height": 0,
        }

    if q_code == "audio_wav":
        return {
            "format": "bestaudio/best",
            "merge_output_format": None,
            "postprocessors": [{
                "key": "FFmpegExtractAudio",
                "preferredcodec": "wav",
            }],
            "format_sort": None,
            "force_h264": False,
            "is_audio": True,
            "target_height": 0,
        }

    height = int(q_code) if q_code.isdigit() else 1080

    if f_code == "webm":
        return {
            "format": (
                f"bestvideo[height<={height}][ext=webm]+bestaudio[ext=webm]/"
                f"bestvideo[height<={height}][vcodec^=vp]+bestaudio[acodec^=opus]/"
                f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
            ),
            "merge_output_format": "webm",
            "postprocessors": [],
            "format_sort": ["vcodec:vp9", "acodec:opus"],
            "force_h264": False,
            "is_audio": False,
            "target_height": height,
        }

    merge_ext = "mkv" if f_code.startswith("mkv") else "mp4"
    force_h264 = f_code.endswith("_h264")

    if force_h264:
        if height <= 1080:
            fmt = (
                f"bestvideo[height<={height}][vcodec^=avc]+bestaudio[acodec^=mp4a]/"
                f"bestvideo[height<={height}][vcodec^=avc]+bestaudio/"
                f"best[height<={height}][vcodec^=avc]/"
                f"bestvideo[height<={height}][vcodec^=h264]+bestaudio[acodec^=mp4a]/"
                f"bestvideo[height<={height}][vcodec^=h264]+bestaudio/"
                f"best[height<={height}][vcodec^=h264]/"
                f"bestvideo[height<={height}][vcodec!^=av01]+bestaudio[acodec^=mp4a]/"
                f"bestvideo[height<={height}][vcodec!^=av01]+bestaudio/"
                f"best[height<={height}][vcodec!^=av01]/"
                f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
            )
            format_sort = ["vcodec:h264", "acodec:aac"]
        else:
            fmt = (
                f"bestvideo[height<={height}][vcodec!^=av01]+bestaudio[acodec^=mp4a]/"
                f"bestvideo[height<={height}][vcodec!^=av01]+bestaudio/"
                f"best[height<={height}][vcodec!^=av01]/"
                f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
            )
            format_sort = ["res", "vcodec:h264", "acodec:aac"]
    else:
        fmt = f"bestvideo[height<={height}]+bestaudio/best[height<={height}]/best"
        format_sort = None

    return {
        "format": fmt,
        "merge_output_format": merge_ext,
        "postprocessors": [],
        "format_sort": format_sort,
        "force_h264": force_h264,
        "is_audio": False,
        "target_height": height,
    }


def build_cookie_strategies(browser: str | None, base_dir: str) -> list[tuple[str, dict]]:
    """Build ordered cookie strategies with automatic fallback across cookies.txt and browsers."""
    cookies_txt = os.path.join(base_dir, "cookies.txt")
    has_cookies_txt, _ = get_cookies_status(base_dir)
    installed = detect_browsers()
    default_br = get_default_browser()

    b_norm = (browser or "auto").strip()
    b_lower = b_norm.lower()

    if b_lower == "none":
        return [("no cookies", {})]

    strategies = []

    if "auto" in b_lower:
        if has_cookies_txt:
            strategies.append(("cookies.txt", {"cookiefile": cookies_txt}))
        if "firefox" in installed:
            strategies.append(("firefox", {"cookiesfrombrowser": ("firefox",)}))
        if default_br and default_br in installed and default_br != "firefox":
            strategies.append((default_br, {"cookiesfrombrowser": (default_br,)}))
        for br in installed:
            if br not in ("firefox", default_br):
                strategies.append((br, {"cookiesfrombrowser": (br,)}))
        strategies.append(("no cookies", {}))
        return strategies

    if "cookies.txt" in b_lower:
        if has_cookies_txt:
            strategies.append(("cookies.txt", {"cookiefile": cookies_txt}))
        strategies.append(("no cookies", {}))
        return strategies

    # Specific browser selected — still prefer synced cookies.txt if browser fails DPAPI
    strategies.append((b_lower, {"cookiesfrombrowser": (b_lower,)}))
    if has_cookies_txt:
        strategies.append(("cookies.txt (fallback)", {"cookiefile": cookies_txt}))
    if b_lower != "firefox" and "firefox" in installed:
        strategies.append(("firefox (fallback)", {"cookiesfrombrowser": ("firefox",)}))
    strategies.append(("no cookies", {}))
    return strategies


def is_cookie_or_auth_error(err_str: str) -> bool:
    """Return True if an exception message indicates cookie/DPAPI/membership auth failure."""
    low = err_str.lower()
    keywords = [
        "dpapi",
        "cookie",
        "decrypt",
        "could not find",
        "members-only",
        "join this channel",
        "sign in to",
        "login required",
    ]
    return any(kw in low for kw in keywords)


def is_dpapi_error(err_str: str) -> bool:
    """Return True when browser cookie decryption (DPAPI / App-Bound Encryption) failed."""
    low = err_str.lower()
    return "dpapi" in low or "decrypt" in low


def format_auth_failure_message(
    last_error: Exception | None,
    had_dpapi_error: bool,
    had_valid_cookies_file: bool,
) -> str:
    """Build a clear, actionable error message when all cookie strategies fail."""
    err_str = str(last_error) if last_error else "All cookie methods failed"
    low = err_str.lower()
    is_members_error = any(
        kw in low for kw in ("members-only", "join this channel", "sign in to")
    )

    if is_members_error and had_dpapi_error and not had_valid_cookies_file:
        return (
            "Your browser blocked direct cookie decryption (keyring). "
            "Reload the extension in your browser, open the page, or click Download via the extension button so cookies sync automatically."
        )
    if is_members_error and had_valid_cookies_file:
        return (
            "YouTube rejected membership access even though cookies.txt is present. "
            "Make sure your browser tab is signed in to an account with channel membership, refresh the page, and try again."
        )
    return err_str


class MultiStreamProgressTracker:
    """Accumulates progress and byte sizes across split video + audio streams."""

    def __init__(self, initial_total: int = 0):
        self.totals: dict[str, int] = {}
        self.downloaded: dict[str, int] = {}
        self.initial_total = int(initial_total or 0)

    def reset(self, initial_total: int = 0):
        self.totals.clear()
        self.downloaded.clear()
        self.initial_total = int(initial_total or 0)

    def seed_from_info(self, info: dict):
        self.totals.clear()
        self.downloaded.clear()
        self.initial_total = estimate_filesize_from_info(info)
        req = info.get("requested_formats")
        if req and isinstance(req, list):
            duration = info.get("duration") or 0
            for idx, fmt in enumerate(req):
                key = str(fmt.get("format_id") or f"stream_{idx}")
                sz = fmt.get("filesize") or fmt.get("filesize_approx") or 0
                if not sz and fmt.get("tbr") and duration:
                    sz = int(fmt["tbr"] * 1000 / 8 * duration)
                if sz:
                    self.totals[key] = int(sz)
                    self.downloaded[key] = 0

    def update(self, d: dict) -> tuple[float, int, int]:
        d_info = d.get("info_dict") or {}
        key = str(d_info.get("format_id") or d.get("filename") or "main")
        total = int(d.get("total_bytes") or d.get("total_bytes_estimate") or 0)
        dl = int(d.get("downloaded_bytes") or 0)

        if d.get("status") == "finished" and total == 0 and dl > 0:
            total = dl
        if total > 0:
            self.totals[key] = total
        if dl > 0:
            self.downloaded[key] = dl
            if key in self.totals and d.get("status") == "finished":
                self.totals[key] = max(self.totals[key], dl)

        combined_total = max(sum(self.totals.values()), self.initial_total)
        combined_dl = sum(self.downloaded.values())
        if combined_total > 0:
            combined_dl = min(combined_dl, combined_total)
            pct = (combined_dl / combined_total) * 100.0
        else:
            pct = 0.0
        return pct, combined_dl, combined_total


def resolve_output_path(ydl, info: dict, merge_ext: str | None, postprocessed_files: list, downloaded_files: list) -> str:
    """Resolve the exact final merged/converted file path on disk."""
    for candidate in reversed(postprocessed_files):
        if candidate and os.path.isfile(candidate):
            return candidate
    try:
        prepared = ydl.prepare_filename(info)
        base_stem = os.path.splitext(prepared)[0]
        if merge_ext:
            merged = f"{base_stem}.{merge_ext}"
            if os.path.isfile(merged):
                return merged
        for ext in ("mp4", "mkv", "webm", "mp3", "m4a", "wav"):
            cand = f"{base_stem}.{ext}"
            if os.path.isfile(cand):
                return cand
        if os.path.isfile(prepared):
            return prepared
    except Exception:
        pass
    for candidate in reversed(downloaded_files):
        if candidate:
            stem = re.sub(r"\.f\d+$", "", os.path.splitext(candidate)[0])
            for ext in ([merge_ext] if merge_ext else []) + ["mp4", "mkv", "webm", "mp3", "m4a", "wav"]:
                if ext and os.path.isfile(f"{stem}.{ext}"):
                    return f"{stem}.{ext}"
        if candidate and os.path.isfile(candidate):
            return candidate
    return ""


def get_selected_codecs(info: dict) -> tuple[str, str]:
    """Extract selected video and audio codec strings from yt-dlp info dict."""
    req = info.get("requested_formats")
    if req and isinstance(req, list):
        vcodec = ""
        acodec = ""
        for f in req:
            vc = (f.get("vcodec") or "").lower()
            ac = (f.get("acodec") or "").lower()
            if vc and vc != "none" and not vcodec:
                vcodec = vc
            if ac and ac != "none" and not acodec:
                acodec = ac
        return vcodec, acodec

    vcodec = (info.get("vcodec") or "").lower()
    acodec = (info.get("acodec") or "").lower()
    if vcodec == "none":
        vcodec = ""
    if acodec == "none":
        acodec = ""
    return vcodec, acodec


def ensure_compatible_video(
    filepath: str,
    info: dict,
    force_h264: bool,
    merge_ext: str | None,
    target_height: int = 1080,
    on_status=None,
) -> None:
    """
    If force_h264 is enabled and the downloaded file ended up using AV1 (or an
    incompatible video/audio codec in MP4 <=1080p), transcode with FFmpeg so
    Windows Media Player and standard players can play it reliably.
    """
    if not force_h264 or not filepath or not os.path.isfile(filepath):
        return
    if not shutil.which("ffmpeg"):
        return

    vcodec, acodec = get_selected_codecs(info)
    is_av1 = vcodec.startswith("av01") or vcodec.startswith("av1")
    is_h264 = vcodec.startswith("avc") or vcodec.startswith("h264")
    is_aac = acodec.startswith("mp4a") or acodec.startswith("aac")

    need_video_transcode = is_av1 or (
        merge_ext == "mp4" and target_height <= 1080 and bool(vcodec) and not is_h264
    )
    need_audio_transcode = merge_ext == "mp4" and bool(acodec) and not is_aac

    if not need_video_transcode and not need_audio_transcode:
        return

    if on_status:
        if need_video_transcode:
            on_status("⚙️ Converting video to H.264 (FFmpeg)...")
        else:
            on_status("⚙️ Converting audio to AAC (FFmpeg)...")

    root, ext = os.path.splitext(filepath)
    temp_path = f"{root}.h264_tmp{ext}"

    cmd = ["ffmpeg", "-y", "-i", filepath]
    if need_video_transcode:
        cmd += ["-c:v", "libx264", "-preset", "fast", "-crf", "20"]
    else:
        cmd += ["-c:v", "copy"]

    if need_audio_transcode:
        cmd += ["-c:a", "aac", "-b:a", "192k"]
    else:
        cmd += ["-c:a", "copy"]

    if merge_ext == "mp4":
        cmd += ["-movflags", "+faststart"]
    cmd.append(temp_path)

    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        subprocess.run(
            cmd,
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=creationflags,
        )
        os.replace(temp_path, filepath)
    except Exception:
        if os.path.isfile(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass


# ─── Universal Media Classification & Direct HTTP Download ───


def _clean_ext(ext: str) -> str:
    ext = (ext or "").strip().lstrip(".").lower()
    if ext == "jpeg":
        return "jpg"
    return ext


def _ext_from_url_path(url: str) -> str:
    if not url:
        return ""
    if url.startswith("data:"):
        header = url.split(",", 1)[0].lower()
        mime = header[5:].split(";", 1)[0].strip()
        return _MIME_TO_EXT.get(mime, "")
    parsed = urlparse(url)
    path = unquote(parsed.path or "").rstrip("/")
    _, raw_ext = os.path.splitext(os.path.basename(path))
    ext = _clean_ext(raw_ext)
    if ext and len(ext) <= 10 and ext.isalnum():
        return ext
    # Support popular image CDNs using query hints like ?format=png or ?fm=webp,
    # never mistaking query params on video domains as direct image/file links.
    host = (parsed.hostname or "").lower()
    if any(vh in host for vh in ("youtube.com", "youtu.be", "tiktok.com", "vimeo.com", "twitch.tv", "dailymotion.com", "bilibili.com")):
        return ""
    qs = parse_qs(parsed.query)
    for key in ("format", "fm", "ext"):
        vals = qs.get(key)
        if vals:
            cand = _clean_ext(vals[0])
            if cand in (IMAGE_EXTENSIONS | AUDIO_EXTENSIONS | DOCUMENT_EXTENSIONS | ARCHIVE_EXTENSIONS):
                return cand
    return ""


def category_from_extension(ext: str) -> str:
    ext = _clean_ext(ext)
    if ext in IMAGE_EXTENSIONS:
        return "image"
    if ext in AUDIO_EXTENSIONS:
        return "audio"
    if ext in VIDEO_EXTENSIONS or ext in STREAM_EXTENSIONS:
        return "video"
    if ext in DOCUMENT_EXTENSIONS:
        return "document"
    if ext in ARCHIVE_EXTENSIONS:
        return "archive"
    return "unknown"


def _path_only_ext(url: str) -> str:
    """Return file extension strictly from URL path (ignoring query parameters)."""
    if not url or not url.startswith(("http://", "https://")):
        return ""
    path = unquote(urlparse(url).path or "").rstrip("/")
    _, raw_ext = os.path.splitext(os.path.basename(path))
    ext = _clean_ext(raw_ext)
    if ext and len(ext) <= 10 and ext.isalnum():
        return ext
    return ""


def classify_media_url(url: str, media_url: str = "") -> tuple[str, str]:
    """
    Fast classification from URL / captured media URL without network calls.
    Video hosts with dedicated extractors always classify as 'video' unless the
    URL path itself directly points to a static non-video asset.
    """
    clean_url = (url or "").strip()
    clean_media = (media_url or "").strip()

    for raw in (clean_url, clean_media):
        if raw.startswith("data:image/"):
            return "image", _ext_from_url_path(raw) or "png"
        if raw.startswith("data:audio/"):
            return "audio", _ext_from_url_path(raw) or "mp3"

    # Dedicated video sites (YouTube, TikTok, X, Instagram, etc.) stay 'video'
    # unless the URL path itself explicitly ends in a non-video file extension.
    if clean_url and has_dedicated_extractor(clean_url):
        direct_path_ext = _path_only_ext(clean_url)
        direct_path_cat = category_from_extension(direct_path_ext) if direct_path_ext else "unknown"
        if direct_path_cat in ("image", "audio", "document", "archive"):
            return direct_path_cat, direct_path_ext
        return "video", ""

    for raw in (clean_url, clean_media):
        if not raw:
            continue
        ext = _ext_from_url_path(raw)
        if ext and ext not in ("html", "htm", "php", "asp", "aspx", "jsp"):
            cat = category_from_extension(ext)
            if cat != "unknown":
                return cat, ext

    return "unknown", ""


def classify_mime_type(mime: str, ext: str = "", content_disposition: str = "") -> tuple[str, str]:
    """Classify HTTP Content-Type + extension + Content-Disposition into media category and extension."""
    clean_mime = (mime or "").split(";", 1)[0].strip().lower()
    resolved_ext = _clean_ext(ext)
    if not resolved_ext or resolved_ext in ("php", "asp", "aspx", "jsp", "cgi"):
        mime_ext = _MIME_TO_EXT.get(clean_mime, "")
        if not mime_ext and clean_mime:
            guessed = mimetypes.guess_extension(clean_mime) or ""
            mime_ext = _clean_ext(guessed)
        if mime_ext:
            resolved_ext = mime_ext

    cd_low = (content_disposition or "").lower()
    is_attachment = "attachment" in cd_low

    if clean_mime.startswith("image/") or resolved_ext in IMAGE_EXTENSIONS:
        return "image", resolved_ext or "jpg"
    if clean_mime.startswith("audio/") or resolved_ext in AUDIO_EXTENSIONS:
        return "audio", resolved_ext or "mp3"
    if clean_mime.startswith("video/") or "mpegurl" in clean_mime or "dash+xml" in clean_mime or resolved_ext in VIDEO_EXTENSIONS or resolved_ext in STREAM_EXTENSIONS:
        return "video", resolved_ext or "mp4"
    if "html" in clean_mime and not is_attachment:
        return "webpage", resolved_ext or "html"
    if resolved_ext in DOCUMENT_EXTENSIONS or clean_mime == "application/pdf" or (clean_mime.startswith("text/") and "html" not in clean_mime):
        return "document", resolved_ext or "txt"
    if resolved_ext in ARCHIVE_EXTENSIONS or clean_mime in (
        "application/zip",
        "application/x-zip-compressed",
        "application/x-7z-compressed",
        "application/x-rar-compressed",
        "application/vnd.rar",
        "application/x-msdownload",
        "application/vnd.android.package-archive",
    ):
        return "archive", resolved_ext or "zip"
    if is_attachment or clean_mime == "application/octet-stream" or clean_mime.startswith("application/"):
        return "file", resolved_ext or "bin"
    return "unknown", resolved_ext


def get_format_options_for_category(category: str, detected_ext: str = "") -> list[str]:
    """Return user-selectable output format labels matching the detected media category."""
    cat = (category or "video").lower()
    ext = _clean_ext(detected_ext)
    if cat == "video":
        return list(FORMAT_OPTIONS)
    if cat == "image":
        if ext == "svg":
            return ["Original (SVG)"]
        return list(IMAGE_FORMAT_OPTIONS)
    if cat == "audio":
        return list(AUDIO_FORMAT_OPTIONS)
    return [f"Original ({ext.upper()})"] if ext else ["Original"]


def get_default_format_for_category(category: str, detected_ext: str = "", video_default: str = "MP4 (H.264)") -> str:
    """Return sensible default output format label for category."""
    cat = (category or "video").lower()
    ext = _clean_ext(detected_ext)
    if cat == "video":
        return video_default if video_default in FORMAT_OPTIONS else "MP4 (H.264)"
    if cat == "image":
        return "Original (SVG)" if ext == "svg" else "Original"
    if cat == "audio":
        return "Original"
    return f"Original ({ext.upper()})" if ext else "Original"


def normalize_output_ext(category: str, out_format: str, detected_ext: str = "") -> str:
    """Resolve final target file extension for a non-video download."""
    cat = (category or "file").lower()
    low = (out_format or "original").strip().lower()
    fallback_ext = _clean_ext(detected_ext)

    if cat == "image":
        if fallback_ext == "svg" or low.startswith("original") or low == "auto":
            return fallback_ext or "jpg"
        return _IMAGE_FMT_TO_EXT.get(low, fallback_ext or "png")
    if cat == "audio":
        if low.startswith("original") or low == "auto":
            return fallback_ext or "mp3"
        return _AUDIO_FMT_TO_EXT.get(low, fallback_ext or "mp3")
    if low.startswith("original") and "(" in low and ")" in low:
        inside = _clean_ext(low.split("(", 1)[1].split(")", 1)[0])
        if inside and inside.isalnum():
            return inside
    return fallback_ext or "bin"


def format_category_badge(category: str, ext: str = "") -> str:
    """Short human-friendly category badge/description."""
    ext_up = _clean_ext(ext).upper()
    cat = (category or "file").lower()
    if cat == "image":
        return f"Gambar {ext_up}" if ext_up else "Gambar"
    if cat == "audio":
        return f"Audio {ext_up}" if ext_up else "Audio"
    if cat == "document":
        return f"Dokumen {ext_up}" if ext_up else "Dokumen"
    if cat == "archive":
        return f"Arsip / Aplikasi {ext_up}" if ext_up else "Arsip / File"
    if cat == "video":
        return f"Video {ext_up}" if ext_up else "Video"
    return f"File {ext_up}" if ext_up else "File"


def _parse_content_disposition_filename(cd: str) -> str:
    if not cd:
        return ""
    m_star = re.search(r"filename\*\s*=\s*([^;]+)", cd, flags=re.IGNORECASE)
    if m_star:
        raw = m_star.group(1).strip().strip('"\'')
        if "''" in raw:
            raw = raw.split("''", 1)[1]
        name = unquote(raw)
        if name:
            return os.path.basename(name)
    m_plain = re.search(r'filename\s*=\s*"([^"]+)"|filename\s*=\s*([^;\s]+)', cd, flags=re.IGNORECASE)
    if m_plain:
        name = (m_plain.group(1) or m_plain.group(2) or "").strip()
        if name:
            return os.path.basename(unquote(name))
    return ""


def _build_requests_session(base_dir: str = "", referer: str = "", user_agent: str = ""):
    if requests is None:
        return None
    sess = requests.Session()
    sess.headers["User-Agent"] = user_agent or (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    )
    if referer and referer.startswith(("http://", "https://")):
        sess.headers["Referer"] = referer
        p = urlparse(referer)
        if p.scheme and p.netloc:
            sess.headers["Origin"] = f"{p.scheme}://{p.netloc}"

    if base_dir:
        cookies_txt = os.path.join(base_dir, "cookies.txt")
        if os.path.isfile(cookies_txt):
            try:
                cj = http.cookiejar.MozillaCookieJar()
                cj.load(cookies_txt, ignore_discard=True, ignore_expires=True)
                sess.cookies.update(cj)
            except Exception:
                try:
                    with open(cookies_txt, "r", encoding="utf-8", errors="ignore") as f:
                        for line in f:
                            line = line.rstrip("\r\n")
                            if not line or line.startswith("#") or "\t" not in line:
                                continue
                            parts = line.split("\t")
                            if len(parts) >= 7:
                                sess.cookies.set(
                                    parts[5],
                                    parts[6],
                                    domain=parts[0],
                                    path=parts[2],
                                    secure=parts[3].upper() == "TRUE",
                                )
                except Exception:
                    pass
    return sess


def probe_http_resource(
    url: str,
    base_dir: str = "",
    referer: str = "",
    user_agent: str = "",
    timeout: int = 10,
) -> dict:
    """
    Inspect remote URL headers (Content-Type, Content-Length, Content-Disposition)
    so images, audio, documents, archives, installers, and generic files are detected accurately.
    """
    raw_url = (url or "").strip()
    if raw_url.startswith("data:"):
        header = raw_url.split(",", 1)[0]
        mime = header[5:].split(";", 1)[0].strip().lower()
        cat, ext = classify_mime_type(mime)
        approx_size = 0
        if "," in raw_url and ";base64" in header.lower():
            approx_size = int(len(raw_url.split(",", 1)[1]) * 3 / 4)
        return {
            "ok": True,
            "url": raw_url,
            "status_code": 200,
            "category": cat if cat != "unknown" else "file",
            "ext": ext or "bin",
            "filename": f"download_{int(time.time())}",
            "content_type": mime,
            "content_length": approx_size,
            "accept_ranges": False,
            "description": format_category_badge(cat, ext),
        }

    if not raw_url.startswith(("http://", "https://")) or requests is None:
        return {"ok": False}

    sess = _build_requests_session(base_dir, referer=referer, user_agent=user_agent)
    resp = None
    try:
        resp = sess.head(raw_url, allow_redirects=True, timeout=timeout)
        need_get = resp.status_code in (403, 405, 501) or (
            not resp.headers.get("Content-Type") and not resp.headers.get("Content-Length")
        )
        if need_get:
            resp.close()
            resp = sess.get(raw_url, stream=True, allow_redirects=True, timeout=timeout)
    except Exception:
        try:
            if resp is not None:
                resp.close()
            resp = sess.get(raw_url, stream=True, allow_redirects=True, timeout=timeout)
        except Exception:
            return {"ok": False}

    try:
        if resp.status_code >= 400:
            return {"ok": False, "status_code": resp.status_code}

        final_url = resp.url or raw_url
        ct = resp.headers.get("Content-Type", "")
        cd = resp.headers.get("Content-Disposition", "")
        accept_ranges = "bytes" in (resp.headers.get("Accept-Ranges", "")).lower()

        size_int = 0
        try:
            size_int = int(resp.headers.get("Content-Length") or 0)
        except (TypeError, ValueError):
            size_int = 0

        cd_name = _parse_content_disposition_filename(cd)
        url_basename = os.path.basename(unquote(urlparse(final_url).path or "").rstrip("/"))
        raw_filename = cd_name or url_basename
        stem, raw_ext = os.path.splitext(raw_filename)
        if not raw_ext:
            raw_ext = _ext_from_url_path(final_url)

        cat, resolved_ext = classify_mime_type(ct, raw_ext, cd)
        clean_stem = sanitize_filename(stem) or sanitize_filename(url_basename) or "download"

        return {
            "ok": True,
            "url": final_url,
            "status_code": resp.status_code,
            "category": cat,
            "ext": resolved_ext,
            "filename": clean_stem,
            "content_type": ct.split(";", 1)[0].strip().lower(),
            "content_length": size_int,
            "accept_ranges": accept_ranges,
            "description": format_category_badge(cat, resolved_ext),
        }
    finally:
        try:
            resp.close()
        except Exception:
            pass


def pick_direct_filename(probe_filename: str = "", page_title: str = "", target_url: str = "") -> str:
    """Prefer actual server/URL filename over generic HTML page title for direct file downloads."""
    generic = {"", "download", "dl", "file", "files", "get", "getfile", "attachment", "index", "asset", "media", "blob", "untitled"}
    pf = sanitize_filename(probe_filename)
    if pf and pf.lower() not in generic:
        return pf

    if target_url and target_url.startswith(("http://", "https://")):
        path = unquote(urlparse(target_url).path or "").rstrip("/")
        if path:
            url_stem = sanitize_filename(os.path.splitext(os.path.basename(path))[0])
            if url_stem and url_stem.lower() not in generic:
                return url_stem

    pt = sanitize_filename(page_title)
    if pt:
        return pt
    return pf or "download"


def convert_image_file(src_path: str, dst_path: str, target_ext: str) -> str:
    """Convert raster image to chosen target format using Pillow."""
    if not src_path or not os.path.isfile(src_path):
        return src_path
    ext = _clean_ext(target_ext)
    if ext == "svg" or Image is None:
        return src_path

    pil_format_map = {
        "png": "PNG",
        "jpg": "JPEG",
        "webp": "WEBP",
        "bmp": "BMP",
        "ico": "ICO",
        "gif": "GIF",
    }
    pil_fmt = pil_format_map.get(ext)
    if not pil_fmt:
        return src_path

    with Image.open(src_path) as img:
        if pil_fmt in ("JPEG", "BMP"):
            if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
                bg = Image.new("RGB", img.size, (255, 255, 255))
                rgba = img.convert("RGBA")
                bg.paste(rgba, mask=rgba.split()[3])
                out_img = bg
            else:
                out_img = img.convert("RGB")
            save_kwargs = {"quality": 95} if pil_fmt == "JPEG" else {}
            out_img.save(dst_path, format=pil_fmt, **save_kwargs)
        elif pil_fmt == "ICO":
            rgba = img.convert("RGBA")
            rgba.save(dst_path, format="ICO", sizes=[(256, 256), (128, 128), (64, 64), (32, 32), (16, 16)])
        elif pil_fmt == "WEBP":
            img.save(dst_path, format="WEBP", quality=92)
        else:
            img.save(dst_path, format=pil_fmt)
    return dst_path


def download_direct_file(
    url: str,
    save_folder: str,
    custom_filename: str = "",
    category: str = "file",
    out_format: str = "Original",
    detected_ext: str = "",
    base_dir: str = "",
    referer: str = "",
    user_agent: str = "",
    is_resume: bool = False,
    check_control=None,
    on_progress=None,
    on_status=None,
    on_postprocess=None,
) -> str:
    """
    Download any direct file (image, audio, PDF, archive, exe, etc.) with
    live speed/ETA/progress, HTTP Range resume (.part), retry, and optional image/audio conversion.
    """
    os.makedirs(save_folder, exist_ok=True)
    raw_url = (url or "").strip()

    if raw_url.startswith("data:"):
        if "," not in raw_url:
            raise ValueError("Invalid data URI")
        header, payload = raw_url.split(",", 1)
        mime = header[5:].split(";", 1)[0].strip().lower()
        _, src_ext = classify_mime_type(mime, detected_ext)
        src_ext = src_ext or "bin"
        stem = sanitize_filename(custom_filename) or f"download_{int(time.time())}"
        raw_path = os.path.join(save_folder, f"{stem}.{src_ext}")
        raw_bytes = base64.b64decode(payload) if ";base64" in header.lower() else unquote(payload).encode("utf-8")
        with open(raw_path, "wb") as f:
            f.write(raw_bytes)
        total = len(raw_bytes)
        if on_progress:
            on_progress(100.0, "--", "00:00", total, total, "Downloading...")
        final_ext = normalize_output_ext(category, out_format, src_ext)
        return _postprocess_direct_file(
            raw_path, save_folder, stem, src_ext, final_ext, category, on_postprocess
        )

    if requests is None:
        raise RuntimeError("The 'requests' module is unavailable for direct downloads.")

    sess = _build_requests_session(base_dir, referer=referer, user_agent=user_agent)
    src_ext = _clean_ext(detected_ext)
    stem = sanitize_filename(custom_filename)

    if not src_ext or not stem:
        probe = probe_http_resource(raw_url, base_dir=base_dir, referer=referer, user_agent=user_agent)
        if probe.get("ok"):
            src_ext = src_ext or _clean_ext(probe.get("ext", ""))
            stem = stem or probe.get("filename", "")
            if category in ("", "unknown", "file") and probe.get("category") not in ("", "unknown", "webpage"):
                category = probe["category"]

    src_ext = src_ext or _ext_from_url_path(raw_url) or "bin"
    stem = stem or "download"
    target_ext = normalize_output_ext(category, out_format, src_ext)

    need_convert = (
        target_ext != src_ext
        and (
            (category == "image" and src_ext != "svg")
            or (category == "audio" and bool(shutil.which("ffmpeg")))
        )
    )
    raw_dest = os.path.join(save_folder, f"{stem}.{src_ext}") if need_convert else os.path.join(save_folder, f"{stem}.{target_ext}")
    part_path = f"{raw_dest}.part"

    if not is_resume and os.path.isfile(part_path):
        try:
            os.remove(part_path)
        except OSError:
            pass

    stage_label = {
        "image": "Downloading Image...",
        "audio": "Downloading Audio...",
        "document": "Downloading Document...",
        "archive": "Downloading File...",
    }.get(category, "Downloading File...")

    if on_status:
        on_status("fetching_info", "🔗 Menghubungkan ke server...")

    last_err = None
    for attempt in range(6):
        if check_control:
            check_control()
        existing = os.path.getsize(part_path) if os.path.isfile(part_path) else 0
        req_headers = {"Range": f"bytes={existing}-"} if existing > 0 else {}

        try:
            with sess.get(raw_url, headers=req_headers, stream=True, allow_redirects=True, timeout=25) as resp:
                if resp.status_code == 416 and existing > 0:
                    os.replace(part_path, raw_dest)
                    return _postprocess_direct_file(
                        raw_dest, save_folder, stem, src_ext, target_ext, category, on_postprocess
                    )

                resp.raise_for_status()
                is_partial = resp.status_code == 206 and existing > 0
                mode = "ab" if is_partial else "wb"
                downloaded = existing if is_partial else 0

                total_bytes = 0
                cr = resp.headers.get("Content-Range", "")
                m_cr = re.search(r"/(\d+)$", cr)
                if m_cr:
                    total_bytes = int(m_cr.group(1))
                elif resp.headers.get("Content-Length"):
                    try:
                        cl = int(resp.headers["Content-Length"])
                        total_bytes = existing + cl if is_partial else cl
                    except ValueError:
                        total_bytes = 0

                start_ts = time.monotonic()
                session_start_bytes = downloaded
                last_emit = 0.0

                with open(part_path, mode) as f:
                    for chunk in resp.iter_content(chunk_size=65536):
                        if check_control:
                            check_control()
                        if not chunk:
                            continue
                        f.write(chunk)
                        downloaded += len(chunk)

                        now = time.monotonic()
                        if now - last_emit >= 0.1:
                            last_emit = now
                            elapsed = max(0.05, now - start_ts)
                            speed_bps = (downloaded - session_start_bytes) / elapsed
                            speed_str = f"{format_bytes(speed_bps)}/s" if speed_bps > 0 else "--"
                            eta_str = (
                                format_duration((total_bytes - downloaded) / speed_bps)
                                if (total_bytes > downloaded and speed_bps > 0)
                                else "--:--"
                            )
                            pct = (downloaded / total_bytes * 100.0) if total_bytes > 0 else 0.0
                            if on_progress:
                                on_progress(pct, speed_str, eta_str, downloaded, total_bytes, stage_label)

                final_total = max(total_bytes, downloaded)
                if on_progress:
                    on_progress(100.0, "--", "00:00", final_total, final_total, stage_label)

            os.replace(part_path, raw_dest)
            return _postprocess_direct_file(
                raw_dest, save_folder, stem, src_ext, target_ext, category, on_postprocess
            )

        except (DownloadPausedError, DownloadCancelledError):
            raise
        except Exception as exc:
            last_err = exc
            if check_control:
                check_control()
            if attempt >= 5:
                raise
            time.sleep(min(2.5, 0.5 * (attempt + 1)))

    raise last_err or RuntimeError("Direct download failed")


def _postprocess_direct_file(
    raw_path: str,
    save_folder: str,
    stem: str,
    src_ext: str,
    target_ext: str,
    category: str,
    on_postprocess=None,
) -> str:
    """Convert downloaded image or audio to requested output format if needed."""
    if not target_ext or target_ext == src_ext:
        return raw_path

    dst_path = os.path.join(save_folder, f"{stem}.{target_ext}")
    if category == "image" and src_ext != "svg" and Image is not None:
        if on_postprocess:
            on_postprocess(f"🎨 Mengonversi gambar ke {target_ext.upper()}...")
        out = convert_image_file(raw_path, dst_path, target_ext)
        if out != raw_path and os.path.isfile(out) and os.path.abspath(raw_path) != os.path.abspath(out):
            try:
                os.remove(raw_path)
            except OSError:
                pass
        return out

    if category == "audio" and shutil.which("ffmpeg"):
        if on_postprocess:
            on_postprocess(f"🎵 Mengonversi audio ke {target_ext.upper()}...")
        codec_args = {
            "mp3": ["-c:a", "libmp3lame", "-b:a", "320k"],
            "m4a": ["-c:a", "aac", "-b:a", "256k"],
            "wav": ["-c:a", "pcm_s16le"],
            "flac": ["-c:a", "flac"],
            "ogg": ["-c:a", "libvorbis", "-q:a", "6"],
        }.get(target_ext)
        if codec_args:
            tmp_dst = f"{dst_path}.conv_tmp.{target_ext}"
            creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
            try:
                subprocess.run(
                    ["ffmpeg", "-y", "-i", raw_path, *codec_args, tmp_dst],
                    check=True,
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=creationflags,
                )
                os.replace(tmp_dst, dst_path)
                if os.path.abspath(raw_path) != os.path.abspath(dst_path):
                    try:
                        os.remove(raw_path)
                    except OSError:
                        pass
                return dst_path
            except Exception:
                if os.path.isfile(tmp_dst):
                    try:
                        os.remove(tmp_dst)
                    except OSError:
                        pass

    return raw_path

