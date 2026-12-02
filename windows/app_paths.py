"""
Ilham Download Manager - Path Helpers for Frozen (PyInstaller) & Dev Mode
Centralises all path resolution and Windows startup integration so the app works
both when run as a .py script and when packaged as a standalone .exe.
"""

import os
import shutil
import sys

# ─── Frozen detection ──────────────────────────────────────────────────────
IS_FROZEN = getattr(sys, "frozen", False)

# PyInstaller unpacks data into sys._MEIPASS (one-file or _internal in one-dir)
_MEIPASS = getattr(sys, "_MEIPASS", "")

_RUN_REG_PATH = r"Software\Microsoft\Windows\CurrentVersion\Run"
_RUN_VALUE_NAME = "IlhamDownloadManager"


def get_app_dir() -> str:
    """Return the directory that contains the executable (frozen) or source files (dev)."""
    if IS_FROZEN:
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def get_data_dir() -> str:
    """
    Return the persistent user-data directory for settings, queue, history, cookies.

    • Frozen → %LOCALAPPDATA%\\IlhamDownloadManager
    • Dev    → same directory as the source files
    """
    if IS_FROZEN:
        base = os.environ.get("LOCALAPPDATA", os.path.expanduser("~"))
        d = os.path.join(base, "IlhamDownloadManager")
        os.makedirs(d, exist_ok=True)
        return d
    return os.path.dirname(os.path.abspath(__file__))


def get_resource_dir() -> str:
    """Return the directory for bundled read-only resources."""
    if IS_FROZEN and _MEIPASS:
        return _MEIPASS
    return get_app_dir()


def get_bundled_bin_dir() -> str:
    """Return the path to the bundled FFmpeg / FFprobe directory if present."""
    candidates = [
        os.path.join(get_app_dir(), "bin"),
        os.path.join(get_resource_dir(), "bin"),
    ]
    for c in candidates:
        if os.path.isfile(os.path.join(c, "ffmpeg.exe")):
            return c
    return candidates[0]


def get_icon_path() -> str:
    """Return full path to app_icon.ico across dev and frozen layouts."""
    candidates = [
        os.path.join(get_resource_dir(), "app_icon.ico"),
        os.path.join(get_app_dir(), "app_icon.ico"),
    ]
    for p in candidates:
        if os.path.isfile(p):
            return p
    return candidates[0]


def get_logo_path() -> str:
    """Return full path to high-DPI app_logo.png (fallback extension icon128.png)."""
    candidates = [
        os.path.join(get_resource_dir(), "app_logo.png"),
        os.path.join(get_app_dir(), "app_logo.png"),
        os.path.join(get_extension_dir(), "icons", "icon128.png"),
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
    """Redirect sys.stdout / sys.stderr to devnull when None in --noconsole builds."""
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
        get_app_dir(),
    ):
        if os.path.isdir(d) and d not in path_parts:
            path_parts.insert(0, d)
    os.environ["PATH"] = os.pathsep.join(path_parts)


def get_ffmpeg_location() -> str | None:
    """Return directory containing ffmpeg binary, if available."""
    bin_dir = get_bundled_bin_dir()
    if os.path.isfile(os.path.join(bin_dir, "ffmpeg.exe")):
        return bin_dir
    found = shutil.which("ffmpeg")
    return os.path.dirname(found) if found else None


def get_windows_startup_enabled() -> bool:
    """Return True if HKCU Run registry entry is present for Ilham Download Manager."""
    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_REG_PATH, 0, winreg.KEY_READ) as key:
            winreg.QueryValueEx(key, _RUN_VALUE_NAME)
            return True
    except Exception:
        return False


def set_windows_startup(enabled: bool) -> bool:
    """Enable or disable automatic Windows startup (HKCU Run) when running frozen .exe."""
    if not sys.platform.startswith("win"):
        return False
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_REG_PATH, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                if IS_FROZEN:
                    cmd = f'"{sys.executable}" --minimized'
                else:
                    pyw = sys.executable.replace("python.exe", "pythonw.exe")
                    target_py = pyw if os.path.isfile(pyw) else sys.executable
                    app_py = os.path.join(get_app_dir(), "app.py")
                    cmd = f'"{target_py}" "{app_py}" --minimized'
                winreg.SetValueEx(key, _RUN_VALUE_NAME, 0, winreg.REG_SZ, cmd)
            else:
                try:
                    winreg.DeleteValue(key, _RUN_VALUE_NAME)
                except FileNotFoundError:
                    pass
        return True
    except Exception:
        return False
