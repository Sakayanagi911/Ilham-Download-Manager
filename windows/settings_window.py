"""
Ilham Download Manager - Luxury Settings Dialog
Allows users to configure interface language (English default, Indonesian, Japanese, Spanish),
color theme, download defaults, sound/tray/history/startup behavior, and data utilities.
"""

import os
import customtkinter as ctk
from tkinter import filedialog, messagebox

from app_paths import (
    get_extension_dir,
    get_icon_path,
    get_windows_startup_enabled,
    set_windows_startup,
)
from downloader_core import QUALITY_OPTIONS, FORMAT_OPTIONS
from i18n import LANGUAGE_OPTIONS, lang_label, normalize_lang, t
from ui_effects import THEME, SoundFX, animate_fade_in, load_brand_logo, load_mascot_image


class SettingsWindow(ctk.CTkToplevel):
    """Modal luxury settings panel synced immediately with the main App."""

    def __init__(
        self,
        master,
        current_settings: dict,
        browser_values: list[str],
        app_dir: str,
        on_apply=None,
        on_clear_cookies=None,
    ):
        super().__init__(master)
        self.configure(fg_color=THEME["bg"])
        self.current_settings = dict(current_settings or {})
        self.browser_values = list(browser_values or ["Auto (recommended)"])
        self.app_dir = app_dir
        self.on_apply = on_apply
        self.on_clear_cookies = on_clear_cookies

        self.lang = normalize_lang(self.current_settings.get("language", "en"))

        self.title(t("set_win_title", self.lang))
        self.geometry("660x690")
        self.minsize(630, 600)
        self.resizable(True, True)

        try:
            ico = get_icon_path()
            if os.path.isfile(ico):
                self.after(140, lambda p=ico: self.winfo_exists() and self.iconbitmap(p))
        except Exception:
            pass

        self.lang_var = ctk.StringVar(value=lang_label(self.lang))
        self.theme_var = ctk.StringVar(value=self.current_settings.get("theme", "Light"))
        self.folder_var = ctk.StringVar(value=self.current_settings.get("download_folder", ""))
        self.quality_var = ctk.StringVar(value=self.current_settings.get("resolution", "Best (1080p)"))
        self.format_var = ctk.StringVar(value=self.current_settings.get("format", "MP4 (H.264)"))
        self.browser_var = ctk.StringVar(value=self.current_settings.get("browser", "Auto (recommended)"))

        self.tray_var = ctk.BooleanVar(value=bool(self.current_settings.get("minimize_to_tray", True)))
        self.sound_var = ctk.BooleanVar(value=bool(self.current_settings.get("sound_enabled", True)))
        self.history_var = ctk.BooleanVar(value=bool(self.current_settings.get("save_history", True)))
        self.auto_idm_var = ctk.BooleanVar(value=bool(self.current_settings.get("auto_open_idm", True)))
        self.startup_var = ctk.BooleanVar(value=get_windows_startup_enabled())

        self._build_ui()
        try:
            self.transient(master)
            self.grab_set()
            self.lift()
            self.focus_force()
        except Exception:
            pass
        animate_fade_in(self, duration_ms=140)
        SoundFX.play("popup")

    def _build_ui(self):
        # Header
        hdr = ctk.CTkFrame(self, fg_color=THEME["header"], height=64, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        hdr_inner = ctk.CTkFrame(hdr, fg_color="transparent")
        hdr_inner.pack(side="left", padx=18, pady=10)

        self._logo = load_mascot_image(ctk, (36, 36), badge=True) or load_brand_logo(ctk, (30, 30))
        if self._logo is not None:
            try:
                ctk.CTkLabel(hdr_inner, image=self._logo, text="").pack(side="left", padx=(0, 10))
            except Exception:
                self._logo = None

        txt_col = ctk.CTkFrame(hdr_inner, fg_color="transparent")
        txt_col.pack(side="left")
        ctk.CTkLabel(
            txt_col,
            text=t("set_header", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=16, weight="bold"),
            text_color="white",
        ).pack(anchor="w")
        ctk.CTkLabel(
            txt_col,
            text=t("set_sub", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color="#CBD5E1",
        ).pack(anchor="w")

        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=16, pady=(12, 8))

        # Section 1: Language & Appearance
        sec1 = self._make_section(scroll, t("set_sec_general", self.lang))
        g1 = ctk.CTkFrame(sec1, fg_color="transparent")
        g1.pack(fill="x", padx=14, pady=(0, 6))
        g1.grid_columnconfigure((0, 1), weight=1, uniform="g1")

        c_lang = ctk.CTkFrame(g1, fg_color="transparent")
        c_lang.grid(row=0, column=0, sticky="new", padx=(0, 10))
        ctk.CTkLabel(
            c_lang, text=t("set_lang", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=THEME["text"],
        ).pack(anchor="w")
        ctk.CTkOptionMenu(
            c_lang,
            variable=self.lang_var,
            values=[lbl for _, lbl in LANGUAGE_OPTIONS],
            height=36,
            corner_radius=9,
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            fg_color=THEME["primary"],
            button_color=THEME["primary_hover"],
            button_hover_color=THEME["primary_hover"],
        ).pack(fill="x", pady=(5, 0))

        c_theme = ctk.CTkFrame(g1, fg_color="transparent")
        c_theme.grid(row=0, column=1, sticky="new", padx=(10, 2))
        ctk.CTkLabel(
            c_theme, text=t("set_theme", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=THEME["text"],
        ).pack(anchor="w")
        ctk.CTkSegmentedButton(
            c_theme,
            variable=self.theme_var,
            values=["Light", "Dark", "System"],
            height=36,
            corner_radius=9,
            fg_color=THEME["tab_bg"],
            selected_color=THEME["primary"],
            selected_hover_color=THEME["primary_hover"],
            unselected_color=THEME["tab_bg"],
            unselected_hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["text"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
        ).pack(fill="x", pady=(5, 0))

        ctk.CTkLabel(
            sec1,
            text=t("set_lang_hint", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=10),
            text_color=THEME["text_muted"],
            anchor="w",
            justify="left",
        ).pack(fill="x", padx=14, pady=(2, 12))

        # Section 2: Download Defaults
        sec2 = self._make_section(scroll, t("set_sec_downloads", self.lang))
        f_wrap = ctk.CTkFrame(sec2, fg_color="transparent")
        f_wrap.pack(fill="x", padx=14, pady=(0, 10))
        ctk.CTkLabel(
            f_wrap, text=t("set_folder", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=THEME["text"],
        ).pack(anchor="w")
        f_row = ctk.CTkFrame(f_wrap, fg_color="transparent")
        f_row.pack(fill="x", pady=(4, 0))
        ctk.CTkEntry(
            f_row, textvariable=self.folder_var, height=36, corner_radius=9,
            font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color=THEME["input_bg"], border_color=THEME["border"],
            text_color=THEME["text"],
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkButton(
            f_row, text=t("idm_browse", self.lang), width=106, height=36, corner_radius=9,
            border_width=1, border_color=THEME["border"],
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            command=self._browse_folder,
        ).pack(side="left")

        g2 = ctk.CTkFrame(sec2, fg_color="transparent")
        g2.pack(fill="x", padx=14, pady=(2, 14))
        g2.grid_columnconfigure((0, 1, 2), weight=1, uniform="g2")

        for col_idx, (lbl_key, var, vals) in enumerate([
            ("set_quality", self.quality_var, QUALITY_OPTIONS),
            ("set_format", self.format_var, FORMAT_OPTIONS),
            ("set_cookies", self.browser_var, self.browser_values),
        ]):
            col = ctk.CTkFrame(g2, fg_color="transparent")
            col.grid(row=0, column=col_idx, sticky="ew", padx=(0 if col_idx == 0 else 4, 0 if col_idx == 2 else 4))
            ctk.CTkLabel(
                col, text=t(lbl_key, self.lang),
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                text_color=THEME["text_muted"],
            ).pack(anchor="w")
            ctk.CTkOptionMenu(
                col, variable=var, values=vals, height=34, corner_radius=9,
                font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
                fg_color=THEME["primary"], button_color=THEME["primary_hover"],
                button_hover_color=THEME["primary_hover"],
            ).pack(fill="x", pady=(3, 0))

        # Section 3: Behavior & Integration
        sec3 = self._make_section(scroll, t("set_sec_behavior", self.lang))
        beh_wrap = ctk.CTkFrame(sec3, fg_color="transparent")
        beh_wrap.pack(fill="x", padx=14, pady=(0, 12))

        for var, key in (
            (self.tray_var, "set_tray"),
            (self.sound_var, "set_sound"),
            (self.history_var, "set_history"),
            (self.auto_idm_var, "set_auto_idm"),
            (self.startup_var, "set_startup"),
        ):
            ctk.CTkSwitch(
                beh_wrap,
                text=t(key, self.lang),
                variable=var,
                font=ctk.CTkFont(family="Segoe UI", size=12),
                text_color=THEME["text"],
                progress_color=THEME["primary"],
            ).pack(anchor="w", pady=5)

        # Section 4: Utilities & Data
        sec4 = self._make_section(scroll, t("set_sec_tools", self.lang))
        util_grid = ctk.CTkFrame(sec4, fg_color="transparent")
        util_grid.pack(fill="x", padx=14, pady=(0, 14))
        util_grid.grid_columnconfigure((0, 1), weight=1, uniform="util")

        util_buttons = [
            ("set_open_data", self._open_data_dir),
            ("set_open_ext", self._open_ext_dir),
            ("set_clear_cookies", self._clear_cookies),
            ("set_reset", self._reset_defaults),
        ]
        for idx, (txt_key, cmd) in enumerate(util_buttons):
            row_idx, col_idx = divmod(idx, 2)
            ctk.CTkButton(
                util_grid,
                text=t(txt_key, self.lang),
                height=38,
                corner_radius=10,
                border_width=1,
                border_color=THEME["border"],
                fg_color=THEME["neutral_btn"],
                hover_color=THEME["neutral_btn_hover"],
                text_color=THEME["neutral_btn_text"],
                font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                command=cmd,
            ).grid(
                row=row_idx,
                column=col_idx,
                sticky="ew",
                padx=(0 if col_idx == 0 else 5, 5 if col_idx == 0 else 0),
                pady=(0 if row_idx == 0 else 5, 5 if row_idx == 0 else 0),
            )

        # Bottom Save / Close bar
        footer = ctk.CTkFrame(self, fg_color="transparent")
        footer.pack(fill="x", padx=16, pady=(4, 14))

        ctk.CTkButton(
            footer,
            text=t("set_save", self.lang),
            height=42,
            corner_radius=11,
            fg_color=THEME["success"],
            hover_color=THEME["success_hover"],
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            command=self._save_and_close,
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            footer,
            text=t("set_cancel", self.lang),
            width=110,
            height=42,
            corner_radius=11,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["neutral_btn"],
            hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._close,
        ).pack(side="left")

    def _make_section(self, parent, title: str):
        card = ctk.CTkFrame(
            parent,
            fg_color=THEME["surface"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=13,
        )
        card.pack(fill="x", pady=(0, 10))
        ctk.CTkLabel(
            card,
            text=title,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            text_color=THEME["primary"],
        ).pack(anchor="w", padx=14, pady=(11, 8))
        return card

    def _browse_folder(self):
        SoundFX.play("click")
        cur = self.folder_var.get().strip() or os.path.expanduser("~")
        chosen = filedialog.askdirectory(initialdir=cur if os.path.isdir(cur) else os.path.expanduser("~"))
        if chosen:
            self.folder_var.set(chosen)

    def _open_data_dir(self):
        SoundFX.play("click")
        if os.path.isdir(self.app_dir):
            os.startfile(self.app_dir)

    def _open_ext_dir(self):
        SoundFX.play("click")
        ext_dir = get_extension_dir()
        if os.path.isdir(ext_dir):
            os.startfile(ext_dir)

    def _clear_cookies(self):
        SoundFX.play("click")
        cookies_path = os.path.join(self.app_dir, "cookies.txt")
        if os.path.isfile(cookies_path):
            try:
                os.remove(cookies_path)
            except OSError:
                pass
        if self.on_clear_cookies:
            self.on_clear_cookies()
        messagebox.showinfo(t("warn_title", self.lang), t("set_cookies_cleared", self.lang), parent=self)

    def _reset_defaults(self):
        SoundFX.play("click")
        if not messagebox.askyesno(t("warn_title", self.lang), t("set_reset_confirm", self.lang), parent=self):
            return
        self.lang_var.set(lang_label("en"))
        self.theme_var.set("Light")
        self.folder_var.set(os.path.join(os.path.expanduser("~"), "Downloads"))
        self.quality_var.set("Best (1080p)")
        self.format_var.set("MP4 (H.264)")
        self.browser_var.set("Auto (recommended)")
        self.tray_var.set(True)
        self.sound_var.set(True)
        self.history_var.set(True)
        self.auto_idm_var.set(True)
        self.startup_var.set(False)

    def _save_and_close(self):
        SoundFX.play("click")
        new_folder = self.folder_var.get().strip() or os.path.join(os.path.expanduser("~"), "Downloads")
        if not os.path.isdir(new_folder):
            try:
                os.makedirs(new_folder, exist_ok=True)
            except OSError:
                new_folder = os.path.join(os.path.expanduser("~"), "Downloads")

        set_windows_startup(self.startup_var.get())

        payload = {
            "language": normalize_lang(self.lang_var.get()),
            "theme": self.theme_var.get(),
            "download_folder": new_folder,
            "resolution": self.quality_var.get(),
            "format": self.format_var.get(),
            "browser": self.browser_var.get(),
            "minimize_to_tray": bool(self.tray_var.get()),
            "sound_enabled": bool(self.sound_var.get()),
            "save_history": bool(self.history_var.get()),
            "auto_open_idm": bool(self.auto_idm_var.get()),
        }
        if self.on_apply:
            self.on_apply(payload)
        self.destroy()

    def _close(self):
        SoundFX.play("click")
        self.destroy()
