# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for Ilham Download Manager
Build with:  pyinstaller build_exe.spec
"""

import os
import sys
from PyInstaller.utils.hooks import collect_all

block_cipher = None
PROJ = os.path.dirname(os.path.abspath(SPEC))

# ─── Collect CustomTkinter + yt-dlp data files & hidden imports ──────
ctk_datas, ctk_binaries, ctk_hiddens = collect_all("customtkinter")
ytdlp_datas, ytdlp_binaries, ytdlp_hiddens = collect_all("yt_dlp")

a = Analysis(
    [os.path.join(PROJ, "app.py")],
    pathex=[PROJ],
    binaries=ytdlp_binaries + ctk_binaries,
    datas=(
        ctk_datas
        + ytdlp_datas
        + [
            (os.path.join(PROJ, "app_icon.ico"), "."),
            (os.path.join(PROJ, "app_logo.png"), "."),
            (os.path.join(PROJ, "app_mascot.png"), "."),
            (os.path.join(PROJ, "mascot_badge.png"), "."),
        ]
    ),
    hiddenimports=[
        "flask",
        "flask_cors",
        "requests",
        "PIL",
        "PIL.Image",
        "PIL.ImageTk",
        "pystray",
        "pystray._win32",
        "winsound",
        *ctk_hiddens,
        *ytdlp_hiddens,
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter.test", "unittest", "test", "numpy"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="IlhamDownloadManager",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,                   # --noconsole / --windowed
    disable_windowed_traceback=False,
    icon=os.path.join(PROJ, "app_icon.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="IlhamDownloadManager",
)
