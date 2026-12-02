"""
Ilham Download Manager - IDM-Style Download Window
Two-phase popup window inspired by Internet Download Manager:
  Phase 1: Save location, filename, quality/format, and file info preview
  Phase 2: Live progress bar, speed, file size, downloaded bytes, ETA,
           elapsed time, resume capability, Pause/Resume/Cancel, and Open File/Folder
"""

import os
import subprocess
import threading
import time
import customtkinter as ctk
from tkinter import filedialog

try:
    import yt_dlp
except ImportError:
    yt_dlp = None

from ui_effects import (
    THEME,
    SoundFX,
    SPINNER_FRAMES,
    SmoothProgressController,
    animate_fade_in,
    flash_widget_border,
    load_brand_logo,
    load_mascot_image,
)
from i18n import t, DEFAULT_LANGUAGE
from downloader_core import (
    QUALITY_OPTIONS,
    FORMAT_OPTIONS,
    build_cookie_strategies,
    build_http_headers,
    build_ytdlp_format,
    classify_media_url,
    describe_stream_from_info,
    estimate_filesize_from_info,
    format_bytes,
    format_category_badge,
    format_duration,
    get_base_ydl_extras,
    get_default_format_for_category,
    get_format_options_for_category,
    has_dedicated_extractor,
    is_cookie_or_auth_error,
    pick_best_title,
    pick_direct_filename,
    probe_http_resource,
    reselect_format_from_info,
    resolve_download_candidates,
    sanitize_filename,
    IMAGE_EXTENSIONS,
    AUDIO_EXTENSIONS,
    VIDEO_EXTENSIONS,
    DOCUMENT_EXTENSIONS,
    ARCHIVE_EXTENSIONS,
)


class IDMDownloadWindow(ctk.CTkToplevel):
    """IDM-style Save Dialog + Live Download Progress Window."""

    def __init__(
        self,
        master,
        url: str,
        default_folder: str,
        default_quality: str = "Best (1080p)",
        default_format: str = "MP4 (H.264)",
        default_browser: str = "Auto (recommended)",
        app_dir: str = "",
        media_url: str = "",
        page_title: str = "",
        referer: str = "",
        user_agent: str = "",
        media_category: str = "",
        detected_ext: str = "",
        language: str = DEFAULT_LANGUAGE,
        existing_item=None,
        on_start_download=None,
        on_download_later=None,
        on_cancel_dialog=None,
    ):
        super().__init__(master)
        self.configure(fg_color=THEME["bg"])
        self.lang = language or DEFAULT_LANGUAGE

        self.url = url
        from app_paths import get_data_dir
        self.app_dir = app_dir or get_data_dir()
        self.default_browser = default_browser
        self.media_url = media_url
        self.page_title = page_title
        self.referer = referer
        self.user_agent = user_agent
        self.existing_item = existing_item
        self.on_start_download = on_start_download
        self.on_download_later = on_download_later
        self.on_cancel_dialog = on_cancel_dialog

        guessed_cat, guessed_ext = classify_media_url(url, media_url)
        raw_cat = (media_category or "").strip().lower()
        if existing_item:
            self.media_category = getattr(existing_item, "media_category", "video") or "video"
            self.detected_ext = getattr(existing_item, "detected_ext", "") or guessed_ext
            self.category_locked = bool(getattr(existing_item, "category_locked", self.media_category == "video"))
        else:
            self.category_locked = bool(raw_cat == "video" or (raw_cat == "" and guessed_cat == "video"))
            if raw_cat and raw_cat != "unknown":
                self.media_category = raw_cat
            elif guessed_cat != "unknown":
                self.media_category = guessed_cat
            else:
                self.media_category = "video"
            self.detected_ext = (detected_ext or guessed_ext or "").strip().lower()

        self.phase = "progress" if existing_item else "prompt"
        self.save_folder = existing_item.download_folder if existing_item else default_folder
        self.quality_var = ctk.StringVar(
            value=existing_item.resolution if existing_item else default_quality
        )

        if existing_item:
            init_fmt = existing_item.out_format
        else:
            valid_fmts = get_format_options_for_category(self.media_category, self.detected_ext)
            init_fmt = (
                default_format
                if default_format in valid_fmts
                else get_default_format_for_category(self.media_category, self.detected_ext, default_format)
            )
        self.format_var = ctk.StringVar(value=init_fmt)
        self.close_on_complete_var = ctk.BooleanVar(value=False)

        if existing_item:
            self.preview_title = existing_item.title_text
        elif self.media_category != "video":
            self.preview_title = pick_direct_filename("", page_title, media_url or url)
        else:
            self.preview_title = page_title or ""
        self.preview_size_bytes = existing_item.total_bytes if existing_item else 0
        self.preview_stream = existing_item.stream_info if existing_item else ""
        self.preview_duration = None
        self.raw_info = None
        self.filename_edited_by_user = False
        self.preview_cancelled = False

        self.elapsed_seconds = 0.0
        self._active_started_at = None
        self._timer_after_id = None
        self._spinner_idx = 0
        self._celebrated_complete = False
        self._progress_anim = None
        self.main_card = None

        self.title(t("idm_prompt_win", self.lang) if self.phase == "prompt" else t("idm_progress_win", self.lang))
        self.geometry("650x525")
        self.minsize(590, 480)
        self.resizable(True, False)
        try:
            from app_paths import get_icon_path
            ico = get_icon_path()
            if os.path.isfile(ico):
                self.after(150, lambda p=ico: self.winfo_exists() and self.iconbitmap(p))
        except Exception:
            pass

        self.container = ctk.CTkFrame(self, fg_color="transparent")
        self.container.pack(fill="both", expand=True)

        self.protocol("WM_DELETE_WINDOW", self._on_window_x)

        if self.phase == "prompt":
            self._build_prompt_ui()
            self._bring_to_front()
            animate_fade_in(self, duration_ms=150)
            self._start_preview_fetch()
            SoundFX.play("popup")
        else:
            self._build_progress_ui()
            self._sync_from_item(existing_item)
            self._bring_to_front()
            animate_fade_in(self, duration_ms=150)
            SoundFX.play("click")

    def _bring_to_front(self):
        """Surface the dialog cleanly above browser/desktop windows."""
        try:
            self.deiconify()
            self.lift()
            self.focus_force()
            self.attributes("-topmost", True)
            self.after(250, lambda: self.winfo_exists() and self.attributes("-topmost", False))
        except Exception:
            pass

    def _clear_container(self):
        for w in self.container.winfo_children():
            w.destroy()

    def _on_window_x(self):
        if self.phase == "prompt":
            self._handle_prompt_cancel()
        else:
            SoundFX.play("click")
            self.withdraw()

    # ═══════════════════════════════════════════════════════════
    #  PHASE 1: IDM "Download File Info" (Save Location Prompt)
    # ═══════════════════════════════════════════════════════════

    def _build_prompt_ui(self):
        self._clear_container()

        hdr = ctk.CTkFrame(self.container, fg_color=THEME["header"], height=54, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)

        brand_wrap = ctk.CTkFrame(hdr, fg_color="transparent")
        brand_wrap.pack(side="left", padx=16)
        self._hdr_logo_img = load_mascot_image(ctk, (28, 28), badge=True) or load_brand_logo(ctk, (26, 26))
        if self._hdr_logo_img is not None:
            try:
                ctk.CTkLabel(brand_wrap, image=self._hdr_logo_img, text="").pack(side="left", padx=(0, 9))
            except Exception:
                self._hdr_logo_img = None
        ctk.CTkLabel(
            brand_wrap, text=t("idm_hdr_info", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"), text_color="white"
        ).pack(side="left")

        self.prompt_pill = ctk.CTkLabel(
            hdr, text=t("idm_hdr_pill", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            fg_color="#1E3A8A", text_color="#E0E7FF", corner_radius=12, padx=11, pady=3
        )
        self.prompt_pill.pack(side="right", padx=16)

        card = ctk.CTkFrame(
            self.container,
            fg_color=THEME["surface"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=14,
        )
        card.pack(fill="both", expand=True, padx=16, pady=(14, 10))

        body = ctk.CTkFrame(card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=15)

        # URL
        ctk.CTkLabel(
            body, text=t("idm_media_link", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color=THEME["text_muted"]
        ).pack(anchor="w")
        url_entry = ctk.CTkEntry(
            body, height=34, font=ctk.CTkFont(family="Segoe UI", size=11),
            fg_color=THEME["input_bg"], border_color=THEME["border"],
            text_color=THEME["text_muted"], corner_radius=9
        )
        url_entry.insert(0, self.url)
        url_entry.configure(state="readonly")
        url_entry.pack(fill="x", pady=(3, 9))

        # Info preview strip
        self.preview_pill = ctk.CTkFrame(
            body, fg_color=THEME["surface_alt"], border_width=1,
            border_color=THEME["border"], corner_radius=9
        )
        self.preview_pill.pack(fill="x", pady=(0, 10))

        self.preview_info_label = ctk.CTkLabel(
            self.preview_pill,
            text=t("idm_fetching_info", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=11, weight="bold"),
            text_color="#D97706",
            anchor="w",
        )
        self.preview_info_label.pack(fill="x", padx=12, pady=7)

        # Filename
        ctk.CTkLabel(
            body, text=t("idm_filename", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=THEME["text"]
        ).pack(anchor="w")
        self.filename_entry = ctk.CTkEntry(
            body, placeholder_text=t("idm_filename_ph", self.lang),
            height=36, corner_radius=9, font=ctk.CTkFont(family="Segoe UI", size=12),
            fg_color=THEME["input_bg"], border_color=THEME["border"],
            text_color=THEME["text"]
        )
        self.filename_entry.pack(fill="x", pady=(3, 10))
        self.filename_entry.bind("<KeyRelease>", self._mark_filename_edited)
        if self.preview_title:
            safe_init = sanitize_filename(self.preview_title)
            if safe_init:
                self.filename_entry.insert(0, safe_init)

        # Save To Folder
        ctk.CTkLabel(
            body, text=t("idm_save_folder", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=THEME["text"]
        ).pack(anchor="w")
        folder_row = ctk.CTkFrame(body, fg_color="transparent")
        folder_row.pack(fill="x", pady=(3, 12))

        self.folder_entry = ctk.CTkEntry(
            folder_row, height=36, corner_radius=9, font=ctk.CTkFont(family="Segoe UI", size=12),
            fg_color=THEME["input_bg"], border_color=THEME["border"],
            text_color=THEME["text"]
        )
        self.folder_entry.insert(0, self.save_folder)
        self.folder_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            folder_row, text=t("idm_browse", self.lang), width=116, height=36, corner_radius=9,
            border_width=1, border_color=THEME["border"],
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"], font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._browse_folder
        ).pack(side="left")

        # Quality + Format Row (Quality auto-hidden for non-video media/files)
        self.prompt_opts_row = ctk.CTkFrame(body, fg_color="transparent")
        self.prompt_opts_row.pack(fill="x")

        self.prompt_q_col = ctk.CTkFrame(self.prompt_opts_row, fg_color="transparent")
        self.prompt_q_col.pack(side="left", fill="x", expand=True, padx=(0, 8))
        ctk.CTkLabel(
            self.prompt_q_col, text=t("quality_label", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=THEME["text"]
        ).pack(anchor="w")
        self.prompt_quality_menu = ctk.CTkOptionMenu(
            self.prompt_q_col, variable=self.quality_var, values=QUALITY_OPTIONS,
            height=36, corner_radius=9, font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            fg_color=THEME["primary"], button_color=THEME["primary_hover"],
            button_hover_color=THEME["primary_hover"],
            command=self._on_prompt_option_change
        )
        self.prompt_quality_menu.pack(fill="x", pady=(3, 0))

        self.prompt_f_col = ctk.CTkFrame(self.prompt_opts_row, fg_color="transparent")
        self.prompt_f_col.pack(side="left", fill="x", expand=True, padx=(8, 0))
        self.prompt_format_title = ctk.CTkLabel(
            self.prompt_f_col, text=t("idm_output_format", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            text_color=THEME["text"]
        )
        self.prompt_format_title.pack(anchor="w")
        self.prompt_format_menu = ctk.CTkOptionMenu(
            self.prompt_f_col, variable=self.format_var, values=FORMAT_OPTIONS,
            height=36, corner_radius=9, font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            fg_color=THEME["primary"], button_color=THEME["primary_hover"],
            button_hover_color=THEME["primary_hover"],
            command=self._on_prompt_option_change
        )
        self.prompt_format_menu.pack(fill="x", pady=(3, 0))

        self._apply_media_category_ui()

        # Bottom Buttons
        btns = ctk.CTkFrame(self.container, fg_color="transparent")
        btns.pack(fill="x", padx=16, pady=(0, 14))

        ctk.CTkButton(
            btns, text=t("idm_start_dl", self.lang), height=44, corner_radius=11,
            font=ctk.CTkFont(family="Segoe UI", size=13, weight="bold"),
            fg_color=THEME["success"], hover_color=THEME["success_hover"],
            command=self._handle_start_download
        ).pack(side="left", fill="x", expand=True, padx=(0, 8))

        ctk.CTkButton(
            btns, text=t("idm_dl_later", self.lang), width=142, height=44, corner_radius=11,
            fg_color=THEME["primary"], hover_color=THEME["primary_hover"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._handle_download_later
        ).pack(side="left", padx=(0, 8))

        ctk.CTkButton(
            btns, text=t("idm_cancel", self.lang), width=98, height=44, corner_radius=11,
            border_width=1, border_color=THEME["border"],
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"], font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._handle_prompt_cancel
        ).pack(side="left")

    def _mark_filename_edited(self, _event=None):
        self.filename_edited_by_user = bool(self.filename_entry.get().strip())

    def _sync_prompt_format_state(self):
        if self.media_category == "video":
            if "Audio Only" in self.quality_var.get():
                self.prompt_format_menu.configure(state="disabled")
            else:
                self.prompt_format_menu.configure(state="normal")
        elif self.media_category in ("image", "audio"):
            self.prompt_format_menu.configure(
                state="disabled" if self.detected_ext == "svg" else "normal"
            )
        else:
            self.prompt_format_menu.configure(state="disabled")

    def _apply_media_category_ui(self):
        """Show Video Quality+Format for video; hide Video Quality and show category-specific formats otherwise."""
        if self.phase != "prompt" or not self.winfo_exists():
            return
        cat = self.media_category
        fmt_opts = get_format_options_for_category(cat, self.detected_ext)
        self.prompt_format_menu.configure(values=fmt_opts)
        if self.format_var.get() not in fmt_opts:
            self.format_var.set(
                get_default_format_for_category(cat, self.detected_ext, self.format_var.get())
            )

        if cat == "video":
            if self.prompt_q_col.winfo_manager() != "pack":
                self.prompt_q_col.pack(side="left", fill="x", expand=True, padx=(0, 8), before=self.prompt_f_col)
            self.prompt_f_col.pack_configure(padx=(8, 0))
            self.prompt_format_title.configure(text=t("idm_output_format", self.lang))
            self.prompt_pill.configure(text=t("idm_cat_video", self.lang), fg_color="#1D4ED8")
        else:
            if self.prompt_q_col.winfo_manager() == "pack":
                self.prompt_q_col.pack_forget()
            self.prompt_f_col.pack_configure(padx=(0, 0))
            if cat == "image":
                self.prompt_format_title.configure(text=t("format_image", self.lang))
                self.prompt_pill.configure(text=t("idm_cat_image", self.lang), fg_color="#059669")
            elif cat == "audio":
                self.prompt_format_title.configure(text=t("format_audio", self.lang))
                self.prompt_pill.configure(text=t("idm_cat_audio", self.lang), fg_color="#7C3AED")
            else:
                self.prompt_format_title.configure(text=t("format_file", self.lang))
                badge = format_category_badge(cat, self.detected_ext)
                self.prompt_pill.configure(text=f"📦 {badge}", fg_color="#0F766E")

        self._sync_prompt_format_state()

    def _apply_direct_probe_result(self, probe: dict):
        """Update Prompt UI with probed direct file info (size, title, non-video or video format)."""
        if self.phase != "prompt" or not self.winfo_exists():
            return
        cat = probe.get("category") or self.media_category
        if cat in ("video", "image", "audio", "document", "archive", "file"):
            self.media_category = cat
        if probe.get("ext"):
            self.detected_ext = probe["ext"]
        self._apply_media_category_ui()

        title = pick_direct_filename(
            probe.get("filename", ""),
            self.page_title,
            probe.get("url") or self.media_url or self.url,
        )
        est_bytes = int(probe.get("content_length") or 0)
        desc = probe.get("description") or format_category_badge(self.media_category, self.detected_ext)
        self.preview_title = title
        self.preview_size_bytes = est_bytes
        self.preview_stream = desc

        size_txt = format_bytes(est_bytes)
        self.preview_info_label.configure(
            text=f"📦 {size_txt}  •  📎 {desc}",
            text_color="#059669",
        )
        if not self.filename_edited_by_user:
            safe = sanitize_filename(title)
            if safe:
                self.filename_entry.delete(0, "end")
                self.filename_entry.insert(0, safe)

    def _on_prompt_option_change(self, _=None):
        SoundFX.play("click")
        self._sync_prompt_format_state()
        if self.phase != "prompt":
            return
        if self.media_category != "video":
            return
        if self.raw_info is not None:
            self._recalculate_preview_from_cache()
        elif hasattr(self, "preview_info_label") and self.preview_info_label.winfo_exists():
            self.preview_info_label.configure(
                text=t("idm_fetching_size", self.lang, quality=self.quality_var.get()),
                text_color="#D97706",
            )

    def _recalculate_preview_from_cache(self):
        """Immediately update estimated target file size & stream info for newly chosen quality/format."""
        if not self.raw_info or self.phase != "prompt" or not self.winfo_exists():
            return
        q = self.quality_var.get()
        f = self.format_var.get()
        selected = reselect_format_from_info(self.raw_info, q, f)
        est_bytes = estimate_filesize_from_info(selected)
        stream = describe_stream_from_info(selected)
        dur = format_duration(self.preview_duration)
        title = self.preview_title or pick_best_title(selected.get("title", ""), self.page_title, self.media_url)
        self.preview_title = title
        self.preview_size_bytes = est_bytes
        self.preview_stream = stream
        self._apply_preview_info(title, est_bytes, dur, stream)

    def _browse_folder(self):
        SoundFX.play("click")
        current = self.folder_entry.get().strip() or self.save_folder
        folder = filedialog.askdirectory(initialdir=current if os.path.isdir(current) else os.path.expanduser("~"))
        if folder:
            self.save_folder = folder
            self.folder_entry.delete(0, "end")
            self.folder_entry.insert(0, folder)

    def _collect_prompt_params(self) -> dict:
        folder = self.folder_entry.get().strip() or self.save_folder
        os.makedirs(folder, exist_ok=True)
        raw_name = self.filename_entry.get().strip()
        known_exts = IMAGE_EXTENSIONS | AUDIO_EXTENSIONS | VIDEO_EXTENSIONS | DOCUMENT_EXTENSIONS | ARCHIVE_EXTENSIONS
        stem_check, tail_ext = os.path.splitext(raw_name)
        if tail_ext and tail_ext.lstrip(".").lower() in known_exts and stem_check:
            raw_name = stem_check
        custom_name = sanitize_filename(raw_name) if self.filename_edited_by_user and raw_name else ""
        return {
            "url": self.url,
            "media_url": self.media_url,
            "page_title": self.page_title,
            "referer": self.referer,
            "user_agent": self.user_agent,
            "media_category": self.media_category,
            "detected_ext": self.detected_ext,
            "category_locked": self.category_locked,
            "save_folder": folder,
            "custom_filename": custom_name,
            "quality": self.quality_var.get() if self.media_category == "video" else "",
            "format": self.format_var.get(),
            "title": self.preview_title or custom_name or "Fetching info...",
            "estimated_size": self.preview_size_bytes,
            "stream_info": self.preview_stream,
        }

    def _handle_start_download(self):
        self.preview_cancelled = True
        SoundFX.play("start")
        params = self._collect_prompt_params()
        self.save_folder = params["save_folder"]
        self.phase = "progress"
        self._build_progress_ui()
        if self.on_start_download:
            self.existing_item = self.on_start_download(self, params)
            if self.existing_item:
                self._sync_from_item(self.existing_item)

    def _handle_download_later(self):
        self.preview_cancelled = True
        SoundFX.play("click")
        params = self._collect_prompt_params()
        if self.on_download_later:
            self.on_download_later(params)
        self.destroy()

    def _handle_prompt_cancel(self):
        self.preview_cancelled = True
        SoundFX.play("click")
        if self.on_cancel_dialog:
            self.on_cancel_dialog()
        self.destroy()

    def _start_preview_fetch(self):
        """Detect file category (image/audio/doc/archive/video) and fetch size/title without blocking UI."""

        def _worker():
            candidates = resolve_download_candidates(self.url, self.media_url)

            # 1. Fast HTTP probe for non-video links or unlocked generic URLs without dedicated extractors
            if not self.category_locked:
                for cand_url in candidates:
                    if self.preview_cancelled:
                        return
                    is_direct_non_video = self.media_category in ("image", "audio", "document", "archive", "file")
                    if is_direct_non_video or not has_dedicated_extractor(cand_url):
                        probe = probe_http_resource(
                            cand_url,
                            base_dir=self.app_dir,
                            referer=self.referer or self.url,
                            user_agent=self.user_agent,
                        )
                        if probe.get("ok") and probe.get("category") in ("image", "audio", "document", "archive", "file"):
                            if not self.preview_cancelled:
                                self.after(0, lambda p=probe: self._apply_direct_probe_result(p))
                            return
                        if probe.get("ok") and probe.get("category") == "video":
                            self.media_category = "video"
                            if not self.detected_ext and probe.get("ext"):
                                self.detected_ext = probe["ext"]
                            self.after(0, self._apply_media_category_ui)
                        if is_direct_non_video:
                            break

            if yt_dlp is None:
                if not self.preview_cancelled:
                    self.after(0, self._apply_preview_fallback)
                return

            fmt_spec = build_ytdlp_format(self.quality_var.get(), self.format_var.get())
            strategies = build_cookie_strategies(self.default_browser, self.app_dir)
            base_opts = {
                **get_base_ydl_extras(),
                "color": "no_color",
                "format": fmt_spec["format"],
                "quiet": True,
                "no_warnings": True,
                "socket_timeout": 12,
            }
            for cand_url in candidates:
                headers = build_http_headers(cand_url, self.referer or self.url, self.user_agent)
                for _, cookie_opts in strategies:
                    if self.preview_cancelled:
                        return
                    try:
                        opts = {**base_opts, **cookie_opts}
                        if headers:
                            opts["http_headers"] = headers
                        with yt_dlp.YoutubeDL(opts) as ydl:
                            info = ydl.extract_info(cand_url, download=False)
                        if self.preview_cancelled:
                            return
                        self.raw_info = info
                        self.preview_duration = info.get("duration")
                        title = pick_best_title(info.get("title", ""), self.page_title, self.media_url)
                        self.preview_title = title
                        # Evaluate against whatever Quality/Format is currently selected right now
                        self.after(0, self._recalculate_preview_from_cache)
                        return
                    except Exception as e:
                        if is_cookie_or_auth_error(str(e)):
                            continue
                        break

            # Final direct HTTP fallback if unlocked extractor returned unsupported/unknown
            if not self.category_locked:
                for cand_url in candidates:
                    if self.preview_cancelled:
                        return
                    probe = probe_http_resource(
                        cand_url,
                        base_dir=self.app_dir,
                        referer=self.referer or self.url,
                        user_agent=self.user_agent,
                    )
                    if probe.get("ok") and probe.get("category") not in ("unknown", "webpage"):
                        self.after(0, lambda p=probe: self._apply_direct_probe_result(p))
                        return

            if not self.preview_cancelled:
                self.after(0, self._apply_preview_fallback)

        threading.Thread(target=_worker, daemon=True).start()

    def _apply_preview_info(self, title: str, est_bytes: int, dur: str, stream: str):
        if self.phase != "prompt" or not self.winfo_exists():
            return
        size_txt = format_bytes(est_bytes)
        parts = [f"📦 {size_txt}", f"⏱️ {dur}"]
        if stream:
            parts.append(f"🎞️ {stream}")
        self.preview_info_label.configure(text="  •  ".join(parts), text_color="#059669")
        if not self.filename_edited_by_user:
            safe = sanitize_filename(title)
            if safe:
                self.filename_entry.delete(0, "end")
                self.filename_entry.insert(0, safe)

    def _apply_preview_fallback(self):
        if self.phase != "prompt" or not self.winfo_exists():
            return
        self.preview_info_label.configure(
            text=t("idm_preview_fallback", self.lang),
            text_color=THEME["text_muted"],
        )

    # ═══════════════════════════════════════════════════════════
    #  PHASE 2: IDM Live Download Progress Window
    # ═══════════════════════════════════════════════════════════

    def _build_progress_ui(self):
        self._clear_container()
        self.title(t("idm_progress_win", self.lang))
        self.geometry("650x530")

        hdr = ctk.CTkFrame(self.container, fg_color=THEME["header"], height=54, corner_radius=0)
        hdr.pack(fill="x")
        hdr.pack_propagate(False)
        prog_brand = ctk.CTkFrame(hdr, fg_color="transparent")
        prog_brand.pack(side="left", padx=16)
        self._prog_logo_img = load_mascot_image(ctk, (28, 28), badge=True) or load_brand_logo(ctk, (26, 26))
        if self._prog_logo_img is not None:
            try:
                ctk.CTkLabel(prog_brand, image=self._prog_logo_img, text="").pack(side="left", padx=(0, 9))
            except Exception:
                self._prog_logo_img = None
        self.hdr_label = ctk.CTkLabel(
            prog_brand, text=t("idm_prog_hdr", self.lang),
            font=ctk.CTkFont(family="Segoe UI", size=15, weight="bold"), text_color="white"
        )
        self.hdr_label.pack(side="left")

        self.hdr_badge = ctk.CTkLabel(
            hdr, text="ACTIVE", font=ctk.CTkFont(family="Segoe UI", size=10, weight="bold"),
            fg_color="#1E3A8A", text_color="white", corner_radius=12, padx=11, pady=3
        )
        self.hdr_badge.pack(side="right", padx=16)

        self.main_card = ctk.CTkFrame(
            self.container,
            fg_color=THEME["surface"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=14,
        )
        self.main_card.pack(fill="both", expand=True, padx=16, pady=(12, 10))

        body = ctk.CTkFrame(self.main_card, fg_color="transparent")
        body.pack(fill="both", expand=True, padx=18, pady=15)

        # Title + URL
        self.win_title_label = ctk.CTkLabel(
            body, text=self.preview_title or "Fetching info...",
            font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"), text_color=THEME["text"],
            anchor="w", wraplength=575
        )
        self.win_title_label.pack(fill="x", pady=(0, 2))

        self.win_url_label = ctk.CTkLabel(
            body, text=self.url, font=ctk.CTkFont(family="Segoe UI", size=10),
            text_color=THEME["text_muted"], anchor="w", wraplength=575
        )
        self.win_url_label.pack(fill="x", pady=(0, 10))

        # Progress bar + Percent
        prog_row = ctk.CTkFrame(body, fg_color="transparent")
        prog_row.pack(fill="x", pady=(0, 10))

        self.win_progress_bar = ctk.CTkProgressBar(
            prog_row, height=16, corner_radius=8,
            fg_color=THEME["progress_track"], progress_color=THEME["progress_fill"]
        )
        self.win_progress_bar.set(0)
        self.win_progress_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self._progress_anim = SmoothProgressController(self, self.win_progress_bar, initial=0.0)

        self.win_percent_label = ctk.CTkLabel(
            prog_row, text="0.0%", font=ctk.CTkFont(family="Segoe UI", size=14, weight="bold"),
            text_color=THEME["primary"], width=64
        )
        self.win_percent_label.pack(side="left")

        # IDM Stats Card
        stats_card = ctk.CTkFrame(
            body, fg_color=THEME["surface_alt"],
            border_width=1, border_color=THEME["border"], corner_radius=10
        )
        stats_card.pack(fill="x", pady=(0, 10))
        stats_card.grid_columnconfigure(1, weight=1)
        stats_card.grid_columnconfigure(3, weight=1)

        self.stat_vars = {}
        rows = [
            (t("idm_stat_status", self.lang), "status", t("idm_stat_speed", self.lang), "speed"),
            (t("idm_stat_size", self.lang), "file_size", t("idm_stat_eta", self.lang), "eta"),
            (t("idm_stat_dl", self.lang), "downloaded", t("idm_stat_elapsed", self.lang), "elapsed"),
            (t("idm_stat_fmt", self.lang), "quality_fmt", t("idm_stat_resume", self.lang), "resume"),
        ]

        for r_idx, (l1, k1, l2, k2) in enumerate(rows):
            ctk.CTkLabel(
                stats_card, text=f"{l1}:", font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color=THEME["text_muted"], anchor="w"
            ).grid(row=r_idx, column=0, sticky="w", padx=(12, 6), pady=6)
            v1 = ctk.CTkLabel(
                stats_card, text="-", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                text_color=THEME["text"], anchor="w"
            )
            v1.grid(row=r_idx, column=1, sticky="w", padx=(0, 14), pady=6)
            self.stat_vars[k1] = v1

            ctk.CTkLabel(
                stats_card, text=f"{l2}:", font=ctk.CTkFont(family="Segoe UI", size=11),
                text_color=THEME["text_muted"], anchor="w"
            ).grid(row=r_idx, column=2, sticky="w", padx=(6, 6), pady=6)
            v2 = ctk.CTkLabel(
                stats_card, text="-", font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
                text_color=THEME["text"], anchor="w"
            )
            v2.grid(row=r_idx, column=3, sticky="w", padx=(0, 12), pady=6)
            self.stat_vars[k2] = v2

        # Save path row
        ctk.CTkLabel(
            stats_card, text=f"{t('idm_save_to', self.lang)}:", font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=THEME["text_muted"], anchor="w"
        ).grid(row=4, column=0, sticky="w", padx=(12, 6), pady=(4, 10))
        self.win_save_label = ctk.CTkLabel(
            stats_card, text=self.save_folder, font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=THEME["text"], anchor="w", wraplength=470
        )
        self.win_save_label.grid(row=4, column=1, columnspan=3, sticky="w", padx=(0, 12), pady=(4, 10))

        # Notice label
        self.win_notice_label = ctk.CTkLabel(
            body, text="", font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=THEME["text_muted"], anchor="w", wraplength=575, justify="left"
        )
        self.win_notice_label.pack(fill="x", pady=(0, 6))

        # Auto-close checkbox
        ctk.CTkCheckBox(
            body, text=t("idm_auto_close", self.lang),
            variable=self.close_on_complete_var, font=ctk.CTkFont(family="Segoe UI", size=11),
            text_color=THEME["text_muted"]
        ).pack(anchor="w", pady=(2, 2))

        # Action Buttons Bar
        btn_bar = ctk.CTkFrame(self.container, fg_color="transparent")
        btn_bar.pack(fill="x", padx=16, pady=(0, 14))

        self.win_pause_btn = ctk.CTkButton(
            btn_bar, text=t("item_pause", self.lang), width=116, height=40, corner_radius=10,
            fg_color=THEME["warning"], hover_color=THEME["warning_hover"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._on_pause_resume_click
        )
        self.win_pause_btn.pack(side="left", padx=(0, 6))

        self.win_cancel_btn = ctk.CTkButton(
            btn_bar, text=t("idm_cancel", self.lang), width=96, height=40, corner_radius=10,
            fg_color=THEME["danger"], hover_color=THEME["danger_hover"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._on_cancel_click
        )
        self.win_cancel_btn.pack(side="left", padx=(0, 6))

        self.win_open_file_btn = ctk.CTkButton(
            btn_bar, text=t("idm_open_file", self.lang), width=118, height=40, corner_radius=10,
            fg_color=THEME["success"], hover_color=THEME["success_hover"],
            font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            state="disabled",
            command=self._on_open_file_click
        )
        self.win_open_file_btn.pack(side="left", padx=(0, 6))

        self.win_open_folder_btn = ctk.CTkButton(
            btn_bar, text=t("idm_folder", self.lang), width=106, height=40, corner_radius=10,
            border_width=1, border_color=THEME["border"],
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"], font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=self._on_open_folder_click
        )
        self.win_open_folder_btn.pack(side="left", padx=(0, 6))

        ctk.CTkButton(
            btn_bar, text=t("idm_hide", self.lang), width=76, height=40, corner_radius=10,
            border_width=1, border_color=THEME["border"],
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"], font=ctk.CTkFont(family="Segoe UI", size=12, weight="bold"),
            command=lambda: (SoundFX.play("click"), self.withdraw())
        ).pack(side="right")

        if self.media_category == "video":
            self.stat_vars["quality_fmt"].configure(
                text=f"{self.quality_var.get()} • {self.format_var.get()}"
            )
        else:
            self.stat_vars["quality_fmt"].configure(text=self.format_var.get())
        self.stat_vars["resume"].configure(text="Yes (.part)", text_color="#10B981")
        self._start_elapsed_timer()

    def _start_elapsed_timer(self):
        if self._timer_after_id:
            try:
                self.after_cancel(self._timer_after_id)
            except Exception:
                pass
            self._timer_after_id = None

        def _tick():
            if not self.winfo_exists() or self.phase != "progress":
                return
            st = self.existing_item.status if self.existing_item else ""
            is_active = st in ("queued", "fetching_info", "downloading", "processing", "converting")
            if is_active:
                if self._active_started_at is None:
                    self._active_started_at = time.monotonic() - self.elapsed_seconds
                self.elapsed_seconds = time.monotonic() - self._active_started_at
                self._spinner_idx = (self._spinner_idx + 1) % len(SPINNER_FRAMES)
                spin = SPINNER_FRAMES[self._spinner_idx]
                if st in ("processing", "converting"):
                    self.hdr_badge.configure(text=f"{spin} PROCESSING")
                elif st == "downloading":
                    self.hdr_badge.configure(text=f"{spin} DOWNLOADING")
                else:
                    self.hdr_badge.configure(text=f"{spin} PREPARING")
            else:
                self._active_started_at = None

            if "elapsed" in self.stat_vars:
                self.stat_vars["elapsed"].configure(text=format_duration(self.elapsed_seconds))
            self._timer_after_id = self.after(280 if is_active else 850, _tick)

        _tick()

    def _on_pause_resume_click(self):
        item = self.existing_item
        if not item:
            return
        if item.status in ("pending", "queued", "fetching_info", "downloading"):
            item.pause_download()
        elif item.status in ("paused", "error", "cancelled"):
            if item.on_resume:
                item.on_resume(item)

    def _on_cancel_click(self):
        item = self.existing_item
        if not item:
            self.destroy()
            return
        if item.status in ("pending", "queued", "fetching_info", "downloading"):
            item.cancel_download()
        else:
            SoundFX.play("click")
            self.withdraw()

    def _on_open_file_click(self):
        SoundFX.play("click")
        item = self.existing_item
        path = item.output_path if item else ""
        if path and os.path.isfile(path):
            os.startfile(path)

    def _on_open_folder_click(self):
        SoundFX.play("click")
        item = self.existing_item
        path = item.output_path if item else ""
        folder = (item.download_folder if item else "") or self.save_folder
        if path and os.path.isfile(path):
            subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        elif folder and os.path.isdir(folder):
            os.startfile(folder)

    def sync_from_item(self, item):
        """Public wrapper to refresh progress UI from a DownloadItem."""
        self.existing_item = item
        if self.phase == "progress" and self.winfo_exists():
            self._sync_from_item(item)

    def _sync_from_item(self, item):
        if not item or not self.winfo_exists():
            return

        self.title(f"{item.last_percent:.1f}% — {item.title_text}")
        self.win_title_label.configure(text=item.title_text or "Fetching info...")
        self.win_url_label.configure(text=item.url)
        frac = max(0.0, min(1.0, item.last_percent / 100.0))
        if self._progress_anim:
            self._progress_anim.set_target(frac)
        else:
            self.win_progress_bar.set(frac)
        self.win_percent_label.configure(text=f"{item.last_percent:.1f}%")

        dest_display = item.output_path if (item.output_path and os.path.isfile(item.output_path)) else item.download_folder
        self.win_save_label.configure(text=dest_display)

        total_str = format_bytes(item.total_bytes) if item.total_bytes else "Unknown"
        dl_str = format_bytes(item.downloaded_bytes) if item.downloaded_bytes else "0 B"
        if item.total_bytes:
            dl_str = f"{dl_str} ({item.last_percent:.1f}%)"

        self.stat_vars["file_size"].configure(text=total_str)
        self.stat_vars["downloaded"].configure(text=dl_str)
        self.stat_vars["speed"].configure(text=item.current_speed or "--")
        self.stat_vars["eta"].configure(text=item.current_eta or "--:--")
        item_cat = getattr(item, "media_category", "video") or "video"
        if item_cat == "video":
            self.stat_vars["quality_fmt"].configure(text=f"{item.resolution} • {item.out_format}")
        else:
            self.stat_vars["quality_fmt"].configure(text=item.out_format)

        st = item.status
        if st in ("pending", "queued", "fetching_info"):
            self.hdr_badge.configure(text="PREPARING", fg_color="#D97706")
            self.win_progress_bar.configure(progress_color=THEME["primary"])
            self.stat_vars["status"].configure(text=item.stage_text or "Fetching info...", text_color="#D97706")
            self.win_notice_label.configure(text="")
            self.win_pause_btn.configure(
                state="normal", text=t("item_pause", self.lang), fg_color=THEME["warning"], hover_color=THEME["warning_hover"]
            )
            self.win_cancel_btn.configure(state="normal", text=t("idm_cancel", self.lang))
            self.win_open_file_btn.configure(state="disabled")
        elif st == "downloading":
            self.hdr_badge.configure(text="DOWNLOADING", fg_color="#2563EB")
            self.win_progress_bar.configure(progress_color=THEME["primary"])
            self.stat_vars["status"].configure(text=item.stage_text or "Downloading...", text_color="#2563EB")
            self.win_notice_label.configure(text="")
            self.win_pause_btn.configure(
                state="normal", text=t("item_pause", self.lang), fg_color=THEME["warning"], hover_color=THEME["warning_hover"]
            )
            self.win_cancel_btn.configure(state="normal", text=t("idm_cancel", self.lang))
            self.win_open_file_btn.configure(state="disabled")
        elif st in ("processing", "converting"):
            self.hdr_badge.configure(text="PROCESSING", fg_color="#D97706")
            self.stat_vars["status"].configure(text=item.stage_text or "Merging (FFmpeg)...", text_color="#D97706")
            self.win_notice_label.configure(
                text=t("idm_merging_notice", self.lang),
                text_color="#D97706",
            )
            self.win_pause_btn.configure(state="disabled")
            self.win_cancel_btn.configure(state="disabled")
        elif st == "paused":
            self.hdr_badge.configure(text="PAUSED", fg_color="#D97706")
            self.win_progress_bar.configure(progress_color=THEME["warning"])
            self.stat_vars["status"].configure(text="Paused", text_color="#D97706")
            self.win_notice_label.configure(
                text=t("idm_paused_notice", self.lang),
                text_color="#D97706",
            )
            self.win_pause_btn.configure(
                state="normal", text=t("item_resume", self.lang), fg_color=THEME["success"], hover_color=THEME["success_hover"]
            )
            self.win_cancel_btn.configure(state="normal", text=t("idm_close", self.lang))
        elif st == "error":
            self.hdr_badge.configure(text="ERROR", fg_color="#DC2626")
            self.win_progress_bar.configure(progress_color=THEME["danger"])
            self.stat_vars["status"].configure(text="Error (Resumable)", text_color="#EF4444")
            self.win_notice_label.configure(
                text=t("idm_error_notice", self.lang, msg=item.error_message or "Connection interrupted."),
                text_color="#EF4444",
            )
            self.win_pause_btn.configure(
                state="normal", text=t("item_resume", self.lang), fg_color=THEME["success"], hover_color=THEME["success_hover"]
            )
            self.win_cancel_btn.configure(state="normal", text=t("idm_close", self.lang))
        elif st == "cancelled":
            self.hdr_badge.configure(text="CANCELLED", fg_color="#64748B")
            self.stat_vars["status"].configure(text="Cancelled", text_color="#EF4444")
            self.win_notice_label.configure(
                text=t("idm_cancelled_notice", self.lang),
                text_color="#EF4444",
            )
            self.win_pause_btn.configure(
                state="normal", text=t("item_retry", self.lang), fg_color=THEME["primary"], hover_color=THEME["primary_hover"]
            )
            self.win_cancel_btn.configure(state="normal", text=t("idm_close", self.lang))
        elif st == "complete":
            self.hdr_badge.configure(text="✓ COMPLETE", fg_color="#059669")
            self.win_progress_bar.configure(progress_color=THEME["success"])
            if self._progress_anim:
                self._progress_anim.set_target(1.0)
            self.win_percent_label.configure(text_color=THEME["success"])
            self.stat_vars["status"].configure(text="Complete!", text_color="#059669")
            self.stat_vars["speed"].configure(text="--")
            self.stat_vars["eta"].configure(text="00:00")
            self.win_notice_label.configure(text=t("idm_complete_notice", self.lang), text_color="#059669")
            self.win_pause_btn.configure(state="disabled", text=t("item_done", self.lang), fg_color=THEME["neutral_btn"])
            self.win_cancel_btn.configure(state="normal", text=t("idm_close", self.lang))
            if item.output_path and os.path.isfile(item.output_path):
                self.win_open_file_btn.configure(state="normal")
            if not self._celebrated_complete:
                self._celebrated_complete = True
                if self.main_card:
                    flash_widget_border(self.main_card, THEME["success"], THEME["border"], duration_ms=1100)
            if self.close_on_complete_var.get():
                self.after(600, lambda: self.winfo_exists() and self.withdraw())
