"""
Ilham Download Manager (Linux) - Path & Desktop Integration Helpers
Centralizes XDG data paths, bundled FFmpeg lookup, PNG icon loading,
and Linux desktop open/reveal actions for both source and frozen builds.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

# ─── Frozen detection ──────────────────────────────────────────────────────
IS_FROZEN = getattr(sys, "frozen", False)
_MEIPASS = getattr(sys, "_MEIPASS", "")


def get_app_dir() -> str:
    """
    Return directory containing the executable (frozen) or source files (dev).
    """
    if IS_FROZEN:
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def get_data_dir() -> str:
    """
    Return the persistent user-data directory for settings, queue, cookies, lock.

    • Frozen or non-writable install dir → $XDG_DATA_HOME/IlhamDownloadManager
      (defaults to ~/.local/share/IlhamDownloadManager)
    • Writable dev checkout → same directory as the source files
    """
    app_dir = os.path.dirname(os.path.abspath(__file__))
    if IS_FROZEN or not os.access(app_dir, os.W_OK):
        xdg_data = os.environ.get(
            "XDG_DATA_HOME",
            os.path.join(os.path.expanduser("~"), ".local", "share"),
        )
        d = os.path.join(xdg_data, "IlhamDownloadManager")
        os.makedirs(d, exist_ok=True)
        return d
    return app_dir


def get_resource_dir() -> str:
    """Return directory for bundled read-only resources (icons, extension)."""
    if IS_FROZEN and _MEIPASS:
        return _MEIPASS
    return get_app_dir()


def get_bundled_bin_dir() -> str:
    """Return path to bundled FFmpeg / FFprobe directory if present."""
    candidates = [
        os.path.join(get_app_dir(), "bin"),
        os.path.join(get_resource_dir(), "bin"),
    ]
    for c in candidates:
        if os.path.isfile(os.path.join(c, "ffmpeg")):
            return c
    return candidates[0]


def get_icon_path() -> str:
    """Return full path to app_icon.png (fallback extension icon128.png)."""
    candidates = [
        os.path.join(get_resource_dir(), "app_icon.png"),
        os.path.join(get_app_dir(), "app_icon.png"),
        os.path.join(get_extension_dir(), "icons", "icon128.png"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return candidates[0]


def get_extension_dir() -> str:
    """Return full path to the bundled browser-extension folder."""
    candidates = [
        os.path.join(get_app_dir(), "browser-extension"),
        os.path.join(get_resource_dir(), "browser-extension"),
    ]
    for p in candidates:
        if os.path.isdir(p):
            return p
    return candidates[0]


def ensure_stdout_stderr():
    """Redirect sys.stdout / sys.stderr to /dev/null if launched detached with None."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8", errors="replace")
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8", errors="replace")


def setup_ffmpeg_path():
    """Prepend bundled bin directories to PATH so shutil.which('ffmpeg') finds them."""
    current_path = os.environ.get("PATH", "")
    path_parts = [p for p in current_path.split(os.pathsep) if p]
    for d in (
        os.path.join(get_app_dir(), "bin"),
        os.path.join(get_resource_dir(), "bin"),
    ):
        if os.path.isdir(d) and d not in path_parts:
            path_parts.insert(0, d)
    os.environ["PATH"] = os.pathsep.join(path_parts)


def get_ffmpeg_location() -> str | None:
    """Return directory containing ffmpeg binary if available."""
    bin_dir = get_bundled_bin_dir()
    if os.path.isfile(os.path.join(bin_dir, "ffmpeg")):
        return bin_dir
    found = shutil.which("ffmpeg")
    return os.path.dirname(found) if found else None


def set_window_icon(window, apply_all: bool = False):
    """Apply app_icon.png to a Tkinter/CustomTkinter window cleanly on Linux."""
    try:
        import tkinter as tk

        icon_path = get_icon_path()
        if not os.path.isfile(icon_path):
            return
        photo = tk.PhotoImage(file=icon_path)
        window._app_icon_photo = photo  # prevent GC
        window.iconphoto(apply_all, photo)
    except Exception:
        pass


def open_in_desktop(target_path: str):
    """Open a file or folder using the Linux desktop default handler (xdg-open)."""
    if not target_path or not os.path.exists(target_path):
        return
    try:
        if sys.platform.startswith("win") and hasattr(os, "startfile"):
            os.startfile(target_path)
            return
        opener = shutil.which("xdg-open") or shutil.which("gio")
        if opener:
            args = [opener, "open", target_path] if opener.endswith("gio") else [opener, target_path]
            subprocess.Popen(
                args,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
    except Exception:
        pass


def reveal_in_file_manager(file_path: str, fallback_folder: str = ""):
    """Highlight a file in the Linux file manager via DBus or open its parent folder."""
    folder = fallback_folder or (os.path.dirname(file_path) if file_path else "")
    if file_path and os.path.isfile(file_path) and not sys.platform.startswith("win"):
        dbus_send = shutil.which("dbus-send")
        if dbus_send:
            try:
                uri = Path(os.path.abspath(file_path)).as_uri()
                subprocess.Popen(
                    [
                        dbus_send,
                        "--session",
                        "--type=method_call",
                        "--dest=org.freedesktop.FileManager1",
                        "/org/freedesktop/FileManager1",
                        "org.freedesktop.FileManager1.ShowItems",
                        f"array:string:{uri}",
                        "string:",
                    ],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    start_new_session=True,
                )
                return
            except Exception:
                pass
    if folder and os.path.isdir(folder):
        open_in_desktop(folder)
