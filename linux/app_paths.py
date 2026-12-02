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


def get_logo_path() -> str:
    """Return full path to high-DPI app_logo.png (fallback app_icon.png)."""
    candidates = [
        os.path.join(get_resource_dir(), "app_logo.png"),
        os.path.join(get_app_dir(), "app_logo.png"),
        os.path.join(get_icon_path()),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return candidates[0]


def get_mascot_path() -> str:
    """Return full path to full-body transparent chibi mascot (app_mascot.png)."""
    candidates = [
        os.path.join(get_resource_dir(), "app_mascot.png"),
        os.path.join(get_app_dir(), "app_mascot.png"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return get_logo_path()


def get_mascot_badge_path() -> str:
    """Return full path to circular sapphire-gold chibi mascot avatar (mascot_badge.png)."""
    candidates = [
        os.path.join(get_resource_dir(), "mascot_badge.png"),
        os.path.join(get_app_dir(), "mascot_badge.png"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return get_logo_path()


def _autostart_desktop_path() -> str:
    xdg_cfg = os.environ.get("XDG_CONFIG_HOME", os.path.join(os.path.expanduser("~"), ".config"))
    return os.path.join(xdg_cfg, "autostart", "ilham-download-manager.desktop")


def get_startup_enabled() -> bool:
    """Return True if XDG autostart desktop entry exists on Linux."""
    return os.path.isfile(_autostart_desktop_path())


def set_startup_enabled(enabled: bool) -> bool:
    """Create or remove XDG autostart desktop entry on Linux."""
    path = _autostart_desktop_path()
    try:
        if enabled:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            if IS_FROZEN:
                exec_cmd = f'"{sys.executable}" --minimized --tray-on-close'
            else:
                start_sh = os.path.join(get_app_dir(), "start.sh")
                if os.path.isfile(start_sh):
                    exec_cmd = f'"{start_sh}" --minimized --tray-on-close'
                else:
                    app_py = os.path.join(get_app_dir(), "app.py")
                    exec_cmd = f'"{sys.executable}" "{app_py}" --minimized --tray-on-close'
            icon = get_icon_path()
            content = (
                "[Desktop Entry]\n"
                "Type=Application\n"
                "Name=Ilham Download Manager\n"
                "Comment=Ilham Download Manager Background Tray\n"
                f"Exec={exec_cmd}\n"
                f"Icon={icon}\n"
                "Terminal=false\n"
                "X-GNOME-Autostart-enabled=true\n"
            )
            with open(path, "w", encoding="utf-8") as f:
                f.write(content)
        else:
            if os.path.isfile(path):
                os.remove(path)
        return True
    except Exception:
        return False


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
