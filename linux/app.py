"""
Ilham Download Manager - Desktop GUI Application
Modern bright UI (with Dark toggle), subtle synthesized UI sound effects,
IDM-style Save Location & Download Progress Window, universal site support,
live extension cookie sync (anti-DPAPI), H.264 anti-AV1 output, Pause/Resume & Retry.
"""

import os
import sys

# ─── Frozen-mode bootstrap (must run before any other import) ───
from app_paths import (
    IS_FROZEN,
    ensure_stdout_stderr,
    setup_ffmpeg_path,
    get_data_dir,
    get_app_dir,
    get_icon_path,
    get_extension_dir,
    set_window_icon,
    open_in_desktop,
    reveal_in_file_manager,
)

ensure_stdout_stderr()   # prevent NoneType stdout in --noconsole
setup_ffmpeg_path()      # find bundled ffmpeg/ffprobe

import customtkinter as ctk
import threading
import socket
import time
import json
import uuid
import subprocess
from tkinter import filedialog, messagebox
from datetime import datetime

# ─── yt-dlp import ───
try:
    import yt_dlp
except ImportError:
    if not IS_FROZEN:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "yt-dlp"])
        import yt_dlp
    else:
        raise RuntimeError("yt-dlp is not bundled in this build")

import server as backend_server
from idm_window import IDMDownloadWindow
from settings_window import SettingsWindow
from i18n import APP_VERSION, DEFAULT_LANGUAGE, normalize_lang, t
from ui_effects import (
    THEME,
    SoundFX,
    SPINNER_FRAMES,
    SmoothProgressController,
    animate_fade_in,
    bind_card_hover,
    flash_widget_border,
    load_brand_logo,
    load_mascot_image,
)

APP_FONT = "Segoe UI" if sys.platform.startswith("win") else "DejaVu Sans"
from downloader_core import (
    QUALITY_OPTIONS,
    FORMAT_OPTIONS,
    DownloadPausedError,
    DownloadCancelledError,
    detect_browsers,
    get_base_ydl_extras,
    get_resumable_ydl_opts,
    get_cookies_status,
    build_ytdlp_format,
    build_cookie_strategies,
    build_http_headers,
    resolve_download_candidates,
    pick_best_title,
    pick_direct_filename,
    sanitize_filename,
    is_cookie_or_auth_error,
    is_dpapi_error,
    format_auth_failure_message,
    ensure_compatible_video,
    estimate_filesize_from_info,
    describe_stream_from_info,
    MultiStreamProgressTracker,
    resolve_output_path,
    format_bytes,
    format_duration,
    quality_to_label,
    format_to_label,
    strip_ansi,
    classify_media_url,
    probe_http_resource,
    download_direct_file,
    has_dedicated_extractor,
    get_format_options_for_category,
    get_default_format_for_category,
    format_category_badge,
)


def _is_port_in_use(host: str = "127.0.0.1", port: int = 5000) -> bool:
    """Return True if a local server is already listening on host:port."""
    try:
        with socket.create_connection((host, port), timeout=0.2):
            return True
    except OSError:
        return False


class DownloadItem(ctk.CTkFrame):
    """Single download item card in the Queue, linked to an IDMDownloadWindow."""

    def __init__(
        self,
        master,
        url,
        resolution="Best (1080p)",
        out_format="MP4 (H.264)",
        browser="Auto (recommended)",
        download_folder="",
        custom_filename="",
        media_url="",
        page_title="",
        referer="",
        user_agent="",
        media_category="video",
        detected_ext="",
        category_locked=False,
        title="Fetching info...",
        item_id=None,
        initial_status="pending",
        initial_percent=0.0,
        total_bytes=0,
        stream_info="",
        output_path="",
        server_download_id=None,
        idm_window=None,
        on_resume=None,
        on_remove=None,
        on_open_window=None,
        on_state_change=None,
        get_lang=None,
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        self.configure(
            fg_color=THEME["surface"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=13,
        )

        self._get_lang = get_lang or (lambda: DEFAULT_LANGUAGE)
        self.item_id = item_id or uuid.uuid4().hex[:10]
        self.url = url
        self.resolution = resolution
        self.out_format = out_format
        self.browser = browser
        self.download_folder = download_folder
        self.custom_filename = custom_filename
        self.media_url = media_url
        self.page_title = page_title
        self.referer = referer
        self.user_agent = user_agent
        self.media_category = (media_category or "video").lower()
        self.detected_ext = (detected_ext or "").lower()
        self.category_locked = bool(category_locked)
        self.title_text = title

        self.status = initial_status
        self.last_percent = float(initial_percent or 0.0)
        self.total_bytes = int(total_bytes or 0)
        self.downloaded_bytes = 0
        self.current_speed = ""
        self.current_eta = ""
        self.stage_text = t("item_waiting", self._lang())
        self.stream_info = stream_info
        self.error_message = ""
        self.output_path = output_path

        self.server_download_id = server_download_id
        self.idm_window = idm_window
        self._last_server_sync = 0.0

        self.pause_flag = False
        self.cancel_flag = False

        self.on_resume = on_resume
        self.on_remove = on_remove
        self.on_open_window = on_open_window
        self.on_state_change = on_state_change

        # Top Row: Title + Pill Badge
        top_row = ctk.CTkFrame(self, fg_color="transparent")
        top_row.pack(fill="x", padx=14, pady=(11, 2))

        self.title_label = ctk.CTkLabel(
            top_row, text=title, font=ctk.CTkFont(family=APP_FONT, size=13, weight="bold"),
            text_color=THEME["text"], anchor="w", wraplength=520
        )
        self.title_label.pack(side="left", fill="x", expand=True)

        self.badge_label = ctk.CTkLabel(
            top_row, text="QUEUED", font=ctk.CTkFont(family=APP_FONT, size=10, weight="bold"),
            fg_color="#E2E8F0", text_color="#475569", corner_radius=9, padx=9, pady=2
        )
        self.badge_label.pack(side="right", padx=(8, 0))

        # Subtitle row
        if self.media_category == "video":
            meta_text = f"{resolution} • {out_format}  |  {url}"
        else:
            meta_text = f"{format_category_badge(self.media_category, self.detected_ext)} ({out_format})  |  {url}"
        self.url_label = ctk.CTkLabel(
            self, text=meta_text, font=ctk.CTkFont(family=APP_FONT, size=10),
            text_color=THEME["text_muted"], anchor="w", wraplength=600
        )
        self.url_label.pack(fill="x", padx=14, pady=(0, 6))

        # Progress bar row
        prog_frame = ctk.CTkFrame(self, fg_color="transparent")
        prog_frame.pack(fill="x", padx=14, pady=(0, 6))

        self.progress_bar = ctk.CTkProgressBar(
            prog_frame, height=11, corner_radius=6,
            fg_color=THEME["progress_track"], progress_color=THEME["progress_fill"]
        )
        init_frac = max(0.0, min(1.0, self.last_percent / 100.0))
        self.progress_bar.set(init_frac)
        self.progress_bar.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self._progress_anim = SmoothProgressController(self, self.progress_bar, initial=init_frac)
        self._spinner_idx = 0

        self.percent_label = ctk.CTkLabel(
            prog_frame, text=f"{self.last_percent:.1f}%",
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"), text_color=THEME["primary"], width=52
        )
        self.percent_label.pack(side="left")

        # Bottom controls row
        status_frame = ctk.CTkFrame(self, fg_color="transparent")
        status_frame.pack(fill="x", padx=14, pady=(0, 11))

        self.status_label = ctk.CTkLabel(
            status_frame, text=t("item_waiting", self._lang()),
            font=ctk.CTkFont(family=APP_FONT, size=11), text_color=THEME["text_muted"], anchor="w",
            wraplength=420, justify="left"
        )
        self.status_label.pack(side="left", fill="x", expand=True)

        self.speed_label = ctk.CTkLabel(
            status_frame, text="", font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            text_color=THEME["primary"], anchor="e"
        )
        self.speed_label.pack(side="right", padx=(4, 8))

        self.window_btn = ctk.CTkButton(
            status_frame, text="🪟", width=34, height=29, corner_radius=9,
            border_width=1, border_color=THEME["border"],
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family=APP_FONT, size=11),
            command=self._on_open_win_click
        )
        self.window_btn.pack(side="right", padx=(4, 0))

        self.action_btn = ctk.CTkButton(
            status_frame, text=t("item_pause", self._lang()), width=96, height=29, corner_radius=9,
            fg_color=THEME["warning"], hover_color=THEME["warning_hover"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=self._on_action_click
        )
        self.action_btn.pack(side="right", padx=(4, 0))

        self.cancel_btn = ctk.CTkButton(
            status_frame, text="✕", width=34, height=29, corner_radius=9,
            fg_color=THEME["danger"], hover_color=THEME["danger_hover"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=self._on_cancel_or_remove
        )
        self.cancel_btn.pack(side="right", padx=(4, 0))

        bind_card_hover(self, THEME["primary"], THEME["border"])
        self._apply_initial_visual_state()

    def _lang(self) -> str:
        return normalize_lang(self._get_lang())

    def _apply_initial_visual_state(self):
        if self.status == "paused":
            self.set_paused(notify=False, play_sound=False)
        elif self.status == "error":
            self.set_error("Previous attempt failed", notify=False, play_sound=False)
        elif self.status == "complete":
            self.set_complete(notify=False, play_sound=False)
        elif self.status == "cancelled":
            self.set_cancelled(notify=False, play_sound=False)

    def _sync_window(self):
        if self.idm_window and self.idm_window.winfo_exists():
            self.idm_window.sync_from_item(self)

    def _sync_server(self, force=False):
        if self.server_download_id is None:
            return
        now = time.monotonic()
        if not force and (now - self._last_server_sync) < 0.45:
            return
        self._last_server_sync = now
        backend_server.sync_gui_state(
            self.server_download_id,
            title=self.title_text,
            status=self.status,
            percent=round(self.last_percent, 1),
            speed=self.current_speed,
            eta=self.current_eta,
            error=self.error_message,
        )

    def _notify_state(self):
        if self.on_state_change:
            self.on_state_change()

    def _on_open_win_click(self):
        SoundFX.play("click")
        if self.on_open_window:
            self.on_open_window(self)

    def _on_action_click(self):
        if self.status in ("pending", "queued", "fetching_info", "downloading"):
            self.pause_download()
        elif self.status in ("paused", "error", "cancelled"):
            if self.on_resume:
                self.on_resume(self)

    def _on_cancel_or_remove(self):
        if self.status in ("pending", "queued", "fetching_info", "downloading"):
            self.cancel_download()
        else:
            SoundFX.play("click")
            if self.on_remove:
                self.on_remove(self)

    def pause_download(self):
        if self.status not in ("pending", "queued", "fetching_info", "downloading"):
            return
        SoundFX.play("click")
        self.pause_flag = True
        self.action_btn.configure(state="disabled", text=t("item_pausing", self._lang()))
        self.status_label.configure(text=t("item_pausing", self._lang()), text_color="#D97706")
        self._sync_window()

    def cancel_download(self):
        self.cancel_flag = True
        self.set_cancelled()

    def prepare_resume(self):
        SoundFX.play("resume")
        self.pause_flag = False
        self.cancel_flag = False
        self.error_message = ""
        self.status = "queued"
        self.stage_text = f"Resuming from {self.last_percent:.1f}%..."
        self.current_speed = ""
        self.current_eta = ""
        self.speed_label.configure(text="")
        self.badge_label.configure(text="RESUMING", fg_color="#DBEAFE", text_color="#1D4ED8")
        self.progress_bar.configure(progress_color=THEME["primary"])
        self.status_label.configure(
            text=f"🔄 Resuming from {self.last_percent:.1f}%...", text_color=THEME["primary"]
        )
        self.action_btn.configure(
            state="normal", text=t("item_pause", self._lang()),
            fg_color=THEME["warning"], hover_color=THEME["warning_hover"]
        )
        self.cancel_btn.configure(
            state="normal", text="✕",
            fg_color=THEME["danger"], hover_color=THEME["danger_hover"]
        )
        self._sync_window()
        self._sync_server(force=True)
        self._notify_state()

    def set_stage(self, status_key: str, text: str, color: str = "#D97706"):
        if self.cancel_flag or self.pause_flag:
            return
        self.status = status_key
        self.stage_text = text
        self.badge_label.configure(text="INFO", fg_color="#FEF3C7", text_color="#B45309")
        self.status_label.configure(text=text, text_color=color)
        self._sync_window()
        self._sync_server(force=True)

    def update_progress(
        self,
        percent: float,
        speed: str = "",
        eta: str = "",
        downloaded_bytes: int = 0,
        total_bytes: int = 0,
        stage_text: str = "Downloading...",
    ):
        if self.cancel_flag or self.pause_flag:
            return
        self.last_percent = float(percent)
        if downloaded_bytes:
            self.downloaded_bytes = int(downloaded_bytes)
        if total_bytes:
            self.total_bytes = int(total_bytes)
        self.current_speed = speed or ""
        self.current_eta = eta or ""
        self.stage_text = stage_text
        self.status = "downloading"

        self.progress_bar.configure(progress_color=THEME["primary"])
        self._progress_anim.set_target(percent / 100.0)
        self._spinner_idx = (self._spinner_idx + 1) % len(SPINNER_FRAMES)
        self.percent_label.configure(text=f"{percent:.1f}%", text_color=THEME["primary"])
        self.badge_label.configure(
            text=f"{SPINNER_FRAMES[self._spinner_idx]} ACTIVE",
            fg_color="#DBEAFE", text_color="#1D4ED8",
        )

        size_hint = f"{format_bytes(self.downloaded_bytes)} / {format_bytes(self.total_bytes)}" if self.total_bytes else ""
        status_parts = [f"⬇️ {stage_text}"]
        if size_hint:
            status_parts.append(size_hint)
        if self.current_eta:
            status_parts.append(f"ETA {self.current_eta}")
        self.speed_label.configure(text=self.current_speed)
        self.status_label.configure(text="  •  ".join(status_parts), text_color=THEME["primary"])
        self.action_btn.configure(
            state="normal", text=t("item_pause", self._lang()),
            fg_color=THEME["warning"], hover_color=THEME["warning_hover"]
        )
        self.cancel_btn.configure(state="normal", text="✕")

        self._sync_window()
        self._sync_server(force=False)

    def set_paused(self, notify=True, play_sound=True):
        if play_sound:
            SoundFX.play("pause")
        self.status = "paused"
        self.stage_text = "Paused"
        self.current_speed = ""
        self.current_eta = ""
        self.speed_label.configure(text="")
        self.badge_label.configure(text="PAUSED", fg_color="#FEF3C7", text_color="#B45309")
        self.progress_bar.configure(progress_color=THEME["warning"])
        self._progress_anim.set_target(self.last_percent / 100.0, immediate=not play_sound)
        self.percent_label.configure(text=f"{self.last_percent:.1f}%", text_color="#D97706")
        self.status_label.configure(
            text=t("item_paused_hint", self._lang(), pct=self.last_percent),
            text_color="#D97706",
        )
        self.action_btn.configure(
            state="normal", text=t("item_resume", self._lang()),
            fg_color=THEME["success"], hover_color=THEME["success_hover"]
        )
        self.cancel_btn.configure(
            state="normal", text="🗑️",
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"]
        )
        self._sync_window()
        self._sync_server(force=True)
        if notify:
            self._notify_state()

    def set_cancelled(self, notify=True, play_sound=True):
        if play_sound:
            SoundFX.play("click")
        self.status = "cancelled"
        self.stage_text = "Cancelled"
        self.current_speed = ""
        self.current_eta = ""
        self.speed_label.configure(text="")
        self.badge_label.configure(text="CANCELLED", fg_color="#FEE2E2", text_color="#B91C1C")
        self.status_label.configure(
            text=t("item_cancelled_hint", self._lang(), pct=self.last_percent), text_color="#DC2626"
        )
        self.action_btn.configure(
            state="normal", text=t("item_retry", self._lang()),
            fg_color=THEME["primary"], hover_color=THEME["primary_hover"]
        )
        self.cancel_btn.configure(
            state="normal", text="🗑️",
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"]
        )
        self._sync_window()
        self._sync_server(force=True)
        if notify:
            self._notify_state()

    def set_complete(self, output_path="", notify=True, play_sound=True):
        if play_sound:
            SoundFX.play("complete")
        if output_path:
            self.output_path = output_path
        self.last_percent = 100.0
        if self.output_path and os.path.isfile(self.output_path):
            try:
                actual_size = os.path.getsize(self.output_path)
                if actual_size > 0:
                    self.total_bytes = actual_size
            except OSError:
                pass
        if self.total_bytes:
            self.downloaded_bytes = self.total_bytes
        self.status = "complete"
        self.stage_text = "Complete!"
        self.current_speed = ""
        self.current_eta = "00:00"
        self.progress_bar.configure(progress_color=THEME["success"])
        self._progress_anim.set_target(1.0, immediate=not play_sound)
        self.percent_label.configure(text="100%", text_color="#059669")
        self.badge_label.configure(text="✓ DONE", fg_color="#D1FAE5", text_color="#047857")
        done_size = f" ({format_bytes(self.total_bytes)})" if self.total_bytes else ""
        self.status_label.configure(text=t("item_done_hint", self._lang(), size=done_size), text_color="#059669")
        self.speed_label.configure(text="")
        self.action_btn.configure(
            state="disabled", text=t("item_done", self._lang()),
            fg_color=THEME["neutral_btn"], text_color=THEME["neutral_btn_text"]
        )
        self.cancel_btn.configure(
            state="normal", text="🗑️",
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"]
        )
        if notify:
            flash_widget_border(self, THEME["success"], THEME["border"], duration_ms=1100)
        self._sync_window()
        self._sync_server(force=True)
        if notify:
            self._notify_state()

    def set_error(self, msg, notify=True, play_sound=True):
        if play_sound:
            SoundFX.play("error")
        self.status = "error"
        self.stage_text = "Error"
        self.error_message = strip_ansi(msg)
        self.current_speed = ""
        self.current_eta = ""
        self.speed_label.configure(text="")
        self.badge_label.configure(text="ERROR", fg_color="#FEE2E2", text_color="#B91C1C")
        self.progress_bar.configure(progress_color=THEME["danger"])
        self._progress_anim.set_target(self.last_percent / 100.0, immediate=not play_sound)
        self.percent_label.configure(text=f"{self.last_percent:.1f}%", text_color="#DC2626")
        self.status_label.configure(
            text=t("item_error_hint", self._lang(), pct=self.last_percent, msg=self.error_message),
            text_color="#DC2626",
        )
        self.action_btn.configure(
            state="normal", text=t("item_resume", self._lang()),
            fg_color=THEME["success"], hover_color=THEME["success_hover"]
        )
        self.cancel_btn.configure(
            state="normal", text="🗑️",
            fg_color=THEME["neutral_btn"], hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"]
        )
        self._sync_window()
        self._sync_server(force=True)
        if notify:
            self._notify_state()

    def set_title(self, title):
        self.title_text = title
        self.title_label.configure(text=title)
        self._sync_window()
        self._sync_server(force=True)

    def set_postprocessing(self, text="⚙️ Merging audio+video (FFmpeg)..."):
        prev_status = self.status
        self.status = "processing"
        self.stage_text = text
        self.current_speed = ""
        if prev_status not in ("processing", "converting"):
            SoundFX.play("merging")
        self.badge_label.configure(text="⚙️ MERGING", fg_color="#FEF3C7", text_color="#B45309")
        self.status_label.configure(text=text, text_color="#D97706")
        self.action_btn.configure(state="disabled")
        self.cancel_btn.configure(state="disabled")
        self._sync_window()
        self._sync_server(force=True)

    def refresh_language(self):
        """Re-apply localized status/button text after Settings language change."""
        lang = self._lang()
        if self.status == "paused":
            self.status_label.configure(text=t("item_paused_hint", lang, pct=self.last_percent))
            self.action_btn.configure(text=t("item_resume", lang))
        elif self.status == "cancelled":
            self.status_label.configure(text=t("item_cancelled_hint", lang, pct=self.last_percent))
            self.action_btn.configure(text=t("item_retry", lang))
        elif self.status == "complete":
            done_size = f" ({format_bytes(self.total_bytes)})" if self.total_bytes else ""
            self.status_label.configure(text=t("item_done_hint", lang, size=done_size))
            self.action_btn.configure(text=t("item_done", lang))
        elif self.status == "error":
            self.status_label.configure(
                text=t("item_error_hint", lang, pct=self.last_percent, msg=self.error_message)
            )
            self.action_btn.configure(text=t("item_resume", lang))
        elif self.status in ("pending", "queued"):
            self.status_label.configure(text=t("item_waiting", lang))
            self.action_btn.configure(text=t("item_pause", lang))
        else:
            self.action_btn.configure(text=t("item_pause", lang))

    def to_dict(self) -> dict:
        persisted_status = self.status
        if persisted_status in ("pending", "queued", "fetching_info", "downloading", "processing", "converting"):
            persisted_status = "paused"
        return {
            "item_id": self.item_id,
            "url": self.url,
            "title": self.title_text,
            "resolution": self.resolution,
            "out_format": self.out_format,
            "browser": self.browser,
            "download_folder": self.download_folder,
            "custom_filename": self.custom_filename,
            "media_url": self.media_url,
            "page_title": self.page_title,
            "referer": self.referer,
            "user_agent": self.user_agent,
            "media_category": self.media_category,
            "detected_ext": self.detected_ext,
            "status": persisted_status,
            "percent": round(self.last_percent, 1),
            "total_bytes": self.total_bytes,
            "stream_info": self.stream_info,
            "output_path": self.output_path,
        }


class HistoryItemCard(ctk.CTkFrame):
    """Single completed download record card shown inside the History tab."""

    def __init__(
        self,
        master,
        entry: dict,
        lang: str = DEFAULT_LANGUAGE,
        on_open_file=None,
        on_open_folder=None,
        on_redownload=None,
        on_copy_url=None,
        on_delete=None,
        **kwargs,
    ):
        super().__init__(master, **kwargs)
        self.entry = entry
        self.configure(
            fg_color=THEME["surface"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=13,
        )

        title = entry.get("title") or "Downloaded File"
        url = entry.get("url") or ""
        out_format = entry.get("format") or ""
        quality = entry.get("quality") or ""
        category = (entry.get("category") or "video").lower()
        size_bytes = int(entry.get("size_bytes") or 0)
        out_path = entry.get("output_path") or ""
        raw_time = entry.get("time") or ""
        try:
            dt = datetime.fromisoformat(raw_time)
            time_str = dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            time_str = raw_time[:16].replace("T", " ")

        top_row = ctk.CTkFrame(self, fg_color="transparent")
        top_row.pack(fill="x", padx=14, pady=(10, 2))

        ctk.CTkLabel(
            top_row,
            text=title,
            font=ctk.CTkFont(family=APP_FONT, size=13, weight="bold"),
            text_color=THEME["text"],
            anchor="w",
            wraplength=540,
        ).pack(side="left", fill="x", expand=True)

        badge_text = out_format or category.upper()
        ctk.CTkLabel(
            top_row,
            text=badge_text,
            font=ctk.CTkFont(family=APP_FONT, size=10, weight="bold"),
            fg_color="#DBEAFE",
            text_color="#1D4ED8",
            corner_radius=9,
            padx=9,
            pady=2,
        ).pack(side="right", padx=(8, 0))

        meta_parts = []
        if quality:
            meta_parts.append(str(quality))
        if size_bytes > 0:
            meta_parts.append(format_bytes(size_bytes))
        if time_str:
            meta_parts.append(time_str)
        if url:
            meta_parts.append(url if len(url) <= 72 else url[:69] + "...")

        ctk.CTkLabel(
            self,
            text="  •  ".join(meta_parts),
            font=ctk.CTkFont(family=APP_FONT, size=10),
            text_color=THEME["text_muted"],
            anchor="w",
            wraplength=760,
        ).pack(fill="x", padx=14, pady=(0, 7))

        btn_row = ctk.CTkFrame(self, fg_color="transparent")
        btn_row.pack(fill="x", padx=14, pady=(0, 10))

        file_exists = bool(out_path and os.path.isfile(out_path))
        path_hint = out_path if file_exists else (os.path.dirname(out_path) if out_path else "")
        if path_hint:
            ctk.CTkLabel(
                btn_row,
                text=path_hint if len(path_hint) <= 58 else "..." + path_hint[-55:],
                font=ctk.CTkFont(family=APP_FONT, size=10),
                text_color=THEME["success"] if file_exists else THEME["text_muted"],
                anchor="w",
            ).pack(side="left", fill="x", expand=True)

        ctk.CTkButton(
            btn_row,
            text="✕",
            width=32,
            height=28,
            corner_radius=9,
            fg_color=THEME["danger"],
            hover_color=THEME["danger_hover"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=lambda e=entry: on_delete and on_delete(e),
        ).pack(side="right", padx=(4, 0))

        ctk.CTkButton(
            btn_row,
            text=t("history_copy_url", lang),
            width=90,
            height=28,
            corner_radius=9,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["neutral_btn"],
            hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=lambda e=entry: on_copy_url and on_copy_url(e),
        ).pack(side="right", padx=(4, 0))

        ctk.CTkButton(
            btn_row,
            text=t("history_redownload", lang),
            width=78,
            height=28,
            corner_radius=9,
            fg_color=THEME["primary"],
            hover_color=THEME["primary_hover"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=lambda e=entry: on_redownload and on_redownload(e),
        ).pack(side="right", padx=(4, 0))

        ctk.CTkButton(
            btn_row,
            text=t("history_open_folder", lang),
            width=82,
            height=28,
            corner_radius=9,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["neutral_btn"],
            hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=lambda e=entry: on_open_folder and on_open_folder(e),
        ).pack(side="right", padx=(4, 0))

        open_btn = ctk.CTkButton(
            btn_row,
            text=t("history_open_file", lang),
            width=78,
            height=28,
            corner_radius=9,
            fg_color=THEME["success"] if file_exists else THEME["neutral_btn"],
            hover_color=THEME["success_hover"] if file_exists else THEME["neutral_btn_hover"],
            text_color="white" if file_exists else THEME["text_muted"],
            state="normal" if file_exists else "disabled",
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=lambda e=entry: on_open_file and on_open_file(e),
        )
        open_btn.pack(side="right", padx=(4, 0))

        bind_card_hover(self, THEME["primary"], THEME["border"])


class App(ctk.CTk):
    """Main application window."""

    def __init__(self):
        super().__init__()

        self.language = DEFAULT_LANGUAGE
        self.theme_mode = "Light"
        self.minimize_to_tray = bool(IS_FROZEN or "--tray-on-close" in sys.argv)
        self.sound_enabled = True
        self.save_history = True
        self.auto_open_idm = True
        self._active_tab = "queue"
        self._history_dirty = False

        self.title(t("app_title", self.language))
        self.geometry("910x820")
        self.minsize(760, 630)

        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        self.configure(fg_color=THEME["bg"])

        self.app_dir = get_data_dir()
        self.download_items: list[DownloadItem] = []
        self.server_items: dict[int, DownloadItem] = {}
        self._open_prompts: dict[int, IDMDownloadWindow] = {}
        self.download_folder = os.path.join(os.path.expanduser("~"), "Downloads")
        self.history: list[dict] = []
        self._tray_icon = None
        self._tray_notified = False

        set_window_icon(self, apply_all=True)

        self._pill_base_text = t("port_active", self.language)
        self._pill_pulse = False

        self._build_ui()
        self._load_settings()
        self._load_history()
        self._load_queue()
        self._apply_language()
        self._refresh_queue_summary()
        self._start_integrated_server()
        self._refresh_cookie_status()
        self._pulse_header_pill()
        animate_fade_in(self, duration_ms=170)

        self.protocol("WM_DELETE_WINDOW", self._on_close)

    def _start_integrated_server(self):
        """Start Flask backend on port 5000 with GUI dialog hooks registered."""
        backend_server.set_gui_handlers(
            download_handler=self._on_extension_download,
            control_handler=self._on_extension_control,
        )
        if _is_port_in_use():
            self.statusbar.configure(text=t("status_port_conflict", self.language))
            return
        try:
            thr = threading.Thread(
                target=lambda: backend_server.app.run(
                    host="127.0.0.1", port=5000, debug=False, use_reloader=False
                ),
                daemon=True,
            )
            thr.start()
        except Exception:
            pass

    def _build_ui(self):
        """Construct luxury Obsidian & Pearl modern UI layout."""

        # ─── Top Luxury Header Banner ───
        header = ctk.CTkFrame(self, fg_color=THEME["header"], height=66, corner_radius=0)
        header.pack(fill="x")
        header.pack_propagate(False)

        title_wrap = ctk.CTkFrame(header, fg_color="transparent")
        title_wrap.pack(side="left", padx=18)

        self._header_logo = load_mascot_image(ctk, (36, 36), badge=True) or load_brand_logo(ctk, (34, 34))
        logo_ok = False
        if self._header_logo is not None:
            try:
                ctk.CTkLabel(title_wrap, image=self._header_logo, text="").pack(side="left", padx=(0, 10))
                logo_ok = True
            except Exception:
                self._header_logo = None
        if not logo_ok:
            ctk.CTkLabel(
                title_wrap, text="⬇️",
                font=ctk.CTkFont(family=APP_FONT, size=20, weight="bold"), text_color="white"
            ).pack(side="left", padx=(0, 8))

        self.hdr_title_label = ctk.CTkLabel(
            title_wrap,
            text=t("app_title", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=19, weight="bold"),
            text_color="white",
        )
        self.hdr_title_label.pack(side="left")

        self.hdr_version_badge = ctk.CTkLabel(
            title_wrap,
            text=t("version_badge", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=10, weight="bold"),
            fg_color="#172554",
            text_color="#FDE68A",
            corner_radius=10,
            padx=10,
            pady=3,
        )
        self.hdr_version_badge.pack(side="left", padx=(10, 0))

        # Header right controls: Settings, Theme toggle, Server pill
        right_hdr = ctk.CTkFrame(header, fg_color="transparent")
        right_hdr.pack(side="right", padx=16)

        self.settings_btn = ctk.CTkButton(
            right_hdr,
            text=t("settings_btn", self.language),
            width=102,
            height=33,
            corner_radius=16,
            border_width=1,
            border_color="#334155",
            fg_color="#1E293B",
            hover_color="#334155",
            text_color="white",
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=self._open_settings,
        )
        self.settings_btn.pack(side="right", padx=(6, 0))

        self.theme_btn = ctk.CTkButton(
            right_hdr,
            text=t("theme_dark", self.language),
            width=82,
            height=33,
            corner_radius=16,
            fg_color="#1E40AF",
            hover_color="#1E3A8A",
            text_color="white",
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=self._toggle_theme,
        )
        self.theme_btn.pack(side="right", padx=(6, 0))

        self.header_cookie_pill = ctk.CTkLabel(
            right_hdr,
            text=f"● {t('port_active', self.language)}",
            font=ctk.CTkFont(family=APP_FONT, size=10, weight="bold"),
            fg_color="#0F766E",
            text_color="white",
            corner_radius=12,
            padx=10,
            pady=3,
        )
        self.header_cookie_pill.pack(side="right", padx=(0, 4))

        # Subtle champagne-gold trim accent below header
        ctk.CTkFrame(self, fg_color=THEME["gold"], height=2, corner_radius=0).pack(fill="x")

        # ─── URL & Options Card ───
        input_card = ctk.CTkFrame(
            self,
            fg_color=THEME["surface"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=14,
        )
        input_card.pack(fill="x", padx=18, pady=(14, 10))

        card_inner = ctk.CTkFrame(input_card, fg_color="transparent")
        card_inner.pack(fill="x", padx=16, pady=14)

        self.url_card_title = ctk.CTkLabel(
            card_inner,
            text=t("url_section_title", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            text_color=THEME["text"],
        )
        self.url_card_title.pack(anchor="w", pady=(0, 6))

        url_row = ctk.CTkFrame(card_inner, fg_color="transparent")
        url_row.pack(fill="x", pady=(0, 12))

        self.url_entry = ctk.CTkEntry(
            url_row,
            placeholder_text=t("url_placeholder", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=13),
            height=42,
            corner_radius=11,
            fg_color=THEME["input_bg"],
            border_color=THEME["border"],
            text_color=THEME["text"],
        )
        self.url_entry.pack(side="left", fill="x", expand=True, padx=(0, 8))
        self.url_entry.bind("<Return>", lambda _e: self._start_download())
        self.url_entry.bind("<KeyRelease>", self._schedule_main_mode_sync)

        self._main_category = "video"
        self._main_detected_ext = ""
        self._saved_video_quality = "Best (1080p)"
        self._saved_video_format = "MP4 (H.264)"
        self._mode_after_id = None

        self.paste_btn = ctk.CTkButton(
            url_row,
            text=t("paste_btn", self.language),
            width=90,
            height=42,
            corner_radius=11,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["neutral_btn"],
            hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            command=self._paste_url,
        )
        self.paste_btn.pack(side="left", padx=(0, 6))

        self.clear_url_btn = ctk.CTkButton(
            url_row,
            text="✕",
            width=42,
            height=42,
            corner_radius=11,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["neutral_btn"],
            hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            command=self._clear_url,
        )
        self.clear_url_btn.pack(side="left")

        # ─── Neatly Aligned 3-Column Options Grid ───
        grid_opts = ctk.CTkFrame(card_inner, fg_color="transparent")
        grid_opts.pack(fill="x", pady=(0, 12))
        grid_opts.grid_columnconfigure((0, 1, 2), weight=1, uniform="opts")

        # Col 0: Quality (auto-hidden when downloading non-video media/files)
        self.c0 = ctk.CTkFrame(grid_opts, fg_color="transparent")
        self.c0.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.quality_col_label = ctk.CTkLabel(
            self.c0,
            text=t("quality_label", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            text_color=THEME["text_muted"],
        )
        self.quality_col_label.pack(anchor="w")
        self.resolution_var = ctk.StringVar(value="Best (1080p)")
        self.resolution_menu = ctk.CTkOptionMenu(
            self.c0,
            variable=self.resolution_var,
            values=QUALITY_OPTIONS,
            height=35,
            corner_radius=9,
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            fg_color=THEME["primary"],
            button_color=THEME["primary_hover"],
            button_hover_color=THEME["primary_hover"],
            command=self._on_option_changed,
        )
        self.resolution_menu.pack(fill="x", pady=(3, 0))

        # Col 1: Format
        self.c1 = ctk.CTkFrame(grid_opts, fg_color="transparent")
        self.c1.grid(row=0, column=1, sticky="ew", padx=4)
        fmt_lbl_row = ctk.CTkFrame(self.c1, fg_color="transparent")
        fmt_lbl_row.pack(fill="x")
        self.main_format_title = ctk.CTkLabel(
            fmt_lbl_row,
            text=t("format_label", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            text_color=THEME["text_muted"],
        )
        self.main_format_title.pack(side="left")
        self.format_hint_label = ctk.CTkLabel(
            fmt_lbl_row,
            text=t("hint_anti_av1", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=10, weight="bold"),
            text_color="#059669",
        )
        self.format_hint_label.pack(side="right")

        self.format_var = ctk.StringVar(value="MP4 (H.264)")
        self.format_menu = ctk.CTkOptionMenu(
            self.c1,
            variable=self.format_var,
            values=FORMAT_OPTIONS,
            height=35,
            corner_radius=9,
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            fg_color=THEME["primary"],
            button_color=THEME["primary_hover"],
            button_hover_color=THEME["primary_hover"],
            command=self._on_option_changed,
        )
        self.format_menu.pack(fill="x", pady=(3, 0))

        # Col 2: Cookies
        c2 = ctk.CTkFrame(grid_opts, fg_color="transparent")
        c2.grid(row=0, column=2, sticky="ew", padx=(8, 0))
        self.browser_col_label = ctk.CTkLabel(
            c2,
            text=t("cookies_label", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            text_color=THEME["text_muted"],
        )
        self.browser_col_label.pack(anchor="w")

        detected = detect_browsers()
        browser_list = ["Auto (recommended)"] + detected + ["cookies.txt", "None"]
        self.browser_var = ctk.StringVar(value="Auto (recommended)")
        self.browser_menu = ctk.CTkOptionMenu(
            c2,
            variable=self.browser_var,
            values=browser_list,
            height=35,
            corner_radius=9,
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            fg_color=THEME["primary"],
            button_color=THEME["primary_hover"],
            button_hover_color=THEME["primary_hover"],
            command=self._on_option_changed,
        )
        self.browser_menu.pack(fill="x", pady=(3, 0))

        # ─── Primary Action Bar ───
        btn_row = ctk.CTkFrame(card_inner, fg_color="transparent")
        btn_row.pack(fill="x", pady=(0, 8))

        self.download_btn = ctk.CTkButton(
            btn_row,
            text=t("download_now", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=14, weight="bold"),
            height=43,
            corner_radius=11,
            fg_color=THEME["success"],
            hover_color=THEME["success_hover"],
            command=self._start_download,
        )
        self.download_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

        self.folder_btn = ctk.CTkButton(
            btn_row,
            text=t("choose_folder", self.language),
            width=128,
            height=43,
            corner_radius=11,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["neutral_btn"],
            hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            command=self._choose_folder,
        )
        self.folder_btn.pack(side="left", padx=(0, 8))

        self.open_folder_btn = ctk.CTkButton(
            btn_row,
            text=t("open_folder", self.language),
            width=124,
            height=43,
            corner_radius=11,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["neutral_btn"],
            hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            command=self._open_folder,
        )
        self.open_folder_btn.pack(side="left")

        # Subtle info footer inside input card
        info_footer = ctk.CTkFrame(card_inner, fg_color="transparent")
        info_footer.pack(fill="x")

        self.folder_label = ctk.CTkLabel(
            info_footer,
            text=t("default_folder_lbl", self.language, folder=self.download_folder),
            font=ctk.CTkFont(family=APP_FONT, size=11),
            text_color=THEME["text_muted"],
            anchor="w",
        )
        self.folder_label.pack(side="left")

        self.cookies_status_label = ctk.CTkLabel(
            info_footer,
            text="",
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            text_color=THEME["text_muted"],
            anchor="e",
        )
        self.cookies_status_label.pack(side="right")

        # ─── Segmented Navigation Bar: Active Queue | History ───
        nav_row = ctk.CTkFrame(self, fg_color="transparent")
        nav_row.pack(fill="x", padx=18, pady=(0, 6))

        tab_track = ctk.CTkFrame(
            nav_row,
            fg_color=THEME["tab_bg"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=12,
        )
        tab_track.pack(side="left")

        self.tab_queue_btn = ctk.CTkButton(
            tab_track,
            text=t("tab_queue", self.language, count=0),
            width=165,
            height=33,
            corner_radius=10,
            fg_color=THEME["tab_active"],
            hover_color=THEME["tab_active"],
            text_color=THEME["primary"],
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            command=lambda: self._switch_tab("queue"),
        )
        self.tab_queue_btn.pack(side="left", padx=(4, 2), pady=4)

        self.tab_history_btn = ctk.CTkButton(
            tab_track,
            text=t("tab_history", self.language, count=0),
            width=155,
            height=33,
            corner_radius=10,
            fg_color="transparent",
            hover_color=THEME["tab_active"],
            text_color=THEME["text_muted"],
            font=ctk.CTkFont(family=APP_FONT, size=12, weight="bold"),
            command=lambda: self._switch_tab("history"),
        )
        self.tab_history_btn.pack(side="left", padx=(2, 4), pady=4)

        # ─── View Container (Queue View / History View) ───
        self.content_host = ctk.CTkFrame(self, fg_color="transparent")
        self.content_host.pack(fill="both", expand=True, padx=18, pady=(0, 6))

        # --- Queue View ---
        self.queue_view = ctk.CTkFrame(self.content_host, fg_color="transparent")
        self.queue_view.pack(fill="both", expand=True)

        queue_header = ctk.CTkFrame(self.queue_view, fg_color="transparent")
        queue_header.pack(fill="x", padx=2, pady=(2, 6))

        self.queue_title_label = ctk.CTkLabel(
            queue_header,
            text=t("queue_summary", self.language, total=0, active=0, done=0),
            font=ctk.CTkFont(family=APP_FONT, size=13, weight="bold"),
            text_color=THEME["text"],
            anchor="w",
        )
        self.queue_title_label.pack(side="left")

        self.clear_done_btn = ctk.CTkButton(
            queue_header,
            text=t("clear_done", self.language),
            width=108,
            height=30,
            corner_radius=9,
            border_width=1,
            border_color=THEME["border"],
            fg_color=THEME["neutral_btn"],
            hover_color=THEME["neutral_btn_hover"],
            text_color=THEME["neutral_btn_text"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=self._clear_done_items,
        )
        self.clear_done_btn.pack(side="right", padx=(6, 0))

        self.resume_all_btn = ctk.CTkButton(
            queue_header,
            text=t("resume_all", self.language),
            width=108,
            height=30,
            corner_radius=9,
            fg_color=THEME["success"],
            hover_color=THEME["success_hover"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=self._resume_all_items,
        )
        self.resume_all_btn.pack(side="right", padx=(6, 0))

        self.pause_all_btn = ctk.CTkButton(
            queue_header,
            text=t("pause_all", self.language),
            width=102,
            height=30,
            corner_radius=9,
            fg_color=THEME["warning"],
            hover_color=THEME["warning_hover"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=self._pause_all_items,
        )
        self.pause_all_btn.pack(side="right")

        self.queue_box = ctk.CTkFrame(
            self.queue_view,
            fg_color=THEME["surface_alt"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=14,
        )
        self.queue_box.pack(fill="both", expand=True)

        self.queue_frame = ctk.CTkScrollableFrame(
            self.queue_box,
            fg_color="transparent",
            border_width=0,
            corner_radius=12,
        )
        self.queue_frame.pack(fill="both", expand=True, padx=4, pady=4)

        self.empty_state_frame = ctk.CTkFrame(self.queue_box, fg_color="transparent")
        self._queue_mascot_img = load_mascot_image(ctk, (118, 118), badge=False)
        q_mascot_ok = False
        if self._queue_mascot_img is not None:
            try:
                ctk.CTkLabel(
                    self.empty_state_frame,
                    image=self._queue_mascot_img,
                    text="",
                    anchor="center",
                ).pack(pady=(0, 8), anchor="center")
                q_mascot_ok = True
            except Exception:
                self._queue_mascot_img = None
        if not q_mascot_ok:
            ctk.CTkLabel(
                self.empty_state_frame, text="⬇️",
                font=ctk.CTkFont(family=APP_FONT, size=34), anchor="center"
            ).pack(pady=(0, 8), anchor="center")
        self.queue_empty_title_lbl = ctk.CTkLabel(
            self.empty_state_frame,
            text=t("queue_empty_title", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=14, weight="bold"),
            text_color=THEME["text"],
            anchor="center",
            justify="center",
        )
        self.queue_empty_title_lbl.pack(anchor="center")
        self.queue_empty_sub_lbl = ctk.CTkLabel(
            self.empty_state_frame,
            text=t("queue_empty_sub", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=11),
            text_color=THEME["text_muted"],
            anchor="center",
            justify="center",
            wraplength=460,
        )
        self.queue_empty_sub_lbl.pack(pady=(4, 0), anchor="center")

        # --- History View (hidden until tab switched) ---
        self.history_view = ctk.CTkFrame(self.content_host, fg_color="transparent")

        hist_header = ctk.CTkFrame(self.history_view, fg_color="transparent")
        hist_header.pack(fill="x", padx=2, pady=(2, 6))

        self.history_title_label = ctk.CTkLabel(
            hist_header,
            text=t("history_title", self.language, count=0),
            font=ctk.CTkFont(family=APP_FONT, size=13, weight="bold"),
            text_color=THEME["text"],
            anchor="w",
        )
        self.history_title_label.pack(side="left", padx=(0, 10))

        self.history_clear_btn = ctk.CTkButton(
            hist_header,
            text=t("history_clear", self.language),
            width=116,
            height=32,
            corner_radius=9,
            fg_color=THEME["danger"],
            hover_color=THEME["danger_hover"],
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            command=self._clear_history,
        )
        self.history_clear_btn.pack(side="right", padx=(6, 0))

        self.history_filter_var = ctk.StringVar(value=t("history_filter_all", self.language))
        self.history_filter_menu = ctk.CTkOptionMenu(
            hist_header,
            variable=self.history_filter_var,
            values=[t("history_filter_all", self.language), "Video", "Image", "Audio", "File"],
            width=112,
            height=32,
            corner_radius=9,
            font=ctk.CTkFont(family=APP_FONT, size=11, weight="bold"),
            fg_color=THEME["primary"],
            button_color=THEME["primary_hover"],
            button_hover_color=THEME["primary_hover"],
            command=lambda _v: self._render_history(),
        )
        self.history_filter_menu.pack(side="right", padx=(6, 0))

        self.history_search_var = ctk.StringVar(value="")
        self.history_search_entry = ctk.CTkEntry(
            hist_header,
            textvariable=self.history_search_var,
            placeholder_text=t("history_search_ph", self.language),
            width=230,
            height=32,
            corner_radius=9,
            font=ctk.CTkFont(family=APP_FONT, size=11),
            fg_color=THEME["input_bg"],
            border_color=THEME["border"],
            text_color=THEME["text"],
        )
        self.history_search_entry.pack(side="right")
        self.history_search_entry.bind("<KeyRelease>", lambda _e: self._render_history())

        self.history_box = ctk.CTkFrame(
            self.history_view,
            fg_color=THEME["surface_alt"],
            border_width=1,
            border_color=THEME["border"],
            corner_radius=14,
        )
        self.history_box.pack(fill="both", expand=True)

        self.history_frame = ctk.CTkScrollableFrame(
            self.history_box,
            fg_color="transparent",
            border_width=0,
            corner_radius=12,
        )
        self.history_frame.pack(fill="both", expand=True, padx=4, pady=4)

        self.history_empty_frame = ctk.CTkFrame(self.history_box, fg_color="transparent")
        self._history_mascot_img = load_mascot_image(ctk, (118, 118), badge=False)
        h_mascot_ok = False
        if self._history_mascot_img is not None:
            try:
                ctk.CTkLabel(
                    self.history_empty_frame,
                    image=self._history_mascot_img,
                    text="",
                    anchor="center",
                ).pack(pady=(0, 8), anchor="center")
                h_mascot_ok = True
            except Exception:
                self._history_mascot_img = None
        if not h_mascot_ok:
            ctk.CTkLabel(
                self.history_empty_frame, text="🕘",
                font=ctk.CTkFont(family=APP_FONT, size=34), anchor="center"
            ).pack(pady=(0, 8), anchor="center")
        self.history_empty_title_lbl = ctk.CTkLabel(
            self.history_empty_frame,
            text=t("history_empty_title", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=14, weight="bold"),
            text_color=THEME["text"],
            anchor="center",
            justify="center",
        )
        self.history_empty_title_lbl.pack(anchor="center")
        self.history_empty_sub_lbl = ctk.CTkLabel(
            self.history_empty_frame,
            text=t("history_empty_sub", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=11),
            text_color=THEME["text_muted"],
            anchor="center",
            justify="center",
            wraplength=460,
        )
        self.history_empty_sub_lbl.pack(pady=(4, 0), anchor="center")

        # ─── Status Bar ───
        self.statusbar = ctk.CTkLabel(
            self,
            text=t("status_ready", self.language),
            font=ctk.CTkFont(family=APP_FONT, size=11),
            text_color=THEME["text_muted"],
            anchor="w",
            height=24,
        )
        self.statusbar.pack(fill="x", padx=20, pady=(0, 8))

        self._sync_format_ui()

    # ─── UI helpers ───

    def _refresh_queue_summary(self):
        lang = self.language
        total = len(self.download_items)
        active = sum(
            1 for i in self.download_items
            if i.status in ("pending", "queued", "fetching_info", "downloading", "processing", "converting")
        )
        done = sum(1 for i in self.download_items if i.status == "complete")
        if total == 0:
            self.queue_title_label.configure(text=t("queue_summary", lang, total=0, active=0, done=0))
            self.empty_state_frame.place(relx=0.5, rely=0.47, anchor="center")
            self.empty_state_frame.lift()
        else:
            self.empty_state_frame.place_forget()
            self.queue_title_label.configure(
                text=t("queue_summary", lang, total=total, active=active, done=done)
            )
        self.tab_queue_btn.configure(text=t("tab_queue", lang, count=total))
        self.tab_history_btn.configure(text=t("tab_history", lang, count=len(self.history)))

    def _refresh_cookie_status(self, reschedule: bool = True):
        """Periodically reflect whether extension-synced cookies.txt is ready."""
        lang = self.language
        has_cookies, count = get_cookies_status(self.app_dir)
        dot = "◉" if self._pill_pulse else "●"
        if has_cookies:
            self._pill_base_text = t("ready_cookies", lang, count=count)
            self.cookies_status_label.configure(
                text=t("cookies_synced", lang, count=count),
                text_color="#059669",
            )
            self.header_cookie_pill.configure(
                text=f"{dot} {self._pill_base_text}", fg_color="#059669"
            )
        else:
            detected = detect_browsers()
            detected_text = ", ".join(detected) if detected else "none"
            self._pill_base_text = t("port_active", lang)
            self.cookies_status_label.configure(
                text=t("cookies_browser_hint", lang, browsers=detected_text),
                text_color=THEME["text_muted"],
            )
            self.header_cookie_pill.configure(
                text=f"{dot} {self._pill_base_text}", fg_color="#0F766E"
            )
        if reschedule:
            self.after(5000, self._refresh_cookie_status)

    def _pulse_header_pill(self):
        """Subtle breathing pulse on the live server indicator pill."""
        if not self.winfo_exists():
            return
        self._pill_pulse = not self._pill_pulse
        dot = "◉" if self._pill_pulse else "●"
        self.header_cookie_pill.configure(text=f"{dot} {self._pill_base_text}")
        self.after(950, self._pulse_header_pill)

    def _sync_format_ui(self):
        """Enable/disable format selector and update hint according to detected media category."""
        lang = self.language
        cat = self._main_category
        res = self.resolution_var.get()
        fmt = self.format_var.get()
        if cat == "video":
            self.main_format_title.configure(text=t("format_label", lang))
            if "Audio Only" in res:
                self.format_menu.configure(state="disabled")
                self.format_hint_label.configure(text=t("hint_audio", lang), text_color=THEME["text_muted"])
            else:
                self.format_menu.configure(state="normal")
                if "H.264" in fmt:
                    self.format_hint_label.configure(text=t("hint_anti_av1", lang), text_color="#059669")
                elif "WEBM" in fmt:
                    self.format_hint_label.configure(text="VP9/Opus", text_color=THEME["text_muted"])
                else:
                    self.format_hint_label.configure(text="Auto Codec", text_color=THEME["text_muted"])
        elif cat == "image":
            self.main_format_title.configure(text=t("format_image", lang))
            self.format_menu.configure(state="disabled" if self._main_detected_ext == "svg" else "normal")
            self.format_hint_label.configure(text=t("hint_image", lang), text_color="#059669")
        elif cat == "audio":
            self.main_format_title.configure(text=t("format_audio", lang))
            self.format_menu.configure(state="normal")
            self.format_hint_label.configure(text=f"🎵 {t('hint_audio', lang)}", text_color="#7C3AED")
        else:
            self.main_format_title.configure(text=t("format_file", lang))
            self.format_menu.configure(state="disabled")
            self.format_hint_label.configure(text=t("hint_file", lang), text_color="#0F766E")

    def _apply_language(self):
        """Refresh every visible label, button, placeholder, and card to match self.language."""
        lang = self.language
        self.title(t("app_title", lang))
        self.hdr_title_label.configure(text=t("app_title", lang))
        self.hdr_version_badge.configure(text=t("version_badge", lang))
        self.settings_btn.configure(text=t("settings_btn", lang))
        cur_appearance = ctk.get_appearance_mode()
        self.theme_btn.configure(
            text=t("theme_light", lang) if cur_appearance == "Dark" else t("theme_dark", lang)
        )
        self.url_card_title.configure(text=t("url_section_title", lang))
        try:
            self.url_entry.configure(placeholder_text=t("url_placeholder", lang))
            self.history_search_entry.configure(placeholder_text=t("history_search_ph", lang))
        except Exception:
            pass
        self.paste_btn.configure(text=t("paste_btn", lang))
        self.quality_col_label.configure(text=t("quality_label", lang))
        self.browser_col_label.configure(text=t("cookies_label", lang))
        self.download_btn.configure(text=t("download_now", lang))
        self.folder_btn.configure(text=t("choose_folder", lang))
        self.open_folder_btn.configure(text=t("open_folder", lang))
        self.folder_label.configure(text=t("default_folder_lbl", lang, folder=self.download_folder))

        self.clear_done_btn.configure(text=t("clear_done", lang))
        self.resume_all_btn.configure(text=t("resume_all", lang))
        self.pause_all_btn.configure(text=t("pause_all", lang))
        self.queue_empty_title_lbl.configure(text=t("queue_empty_title", lang))
        self.queue_empty_sub_lbl.configure(text=t("queue_empty_sub", lang))

        # Preserve category selection when updating filter dropdown values
        prev_cat = self._selected_history_filter()
        all_lbl = t("history_filter_all", lang)
        filter_values = [all_lbl, "Video", "Image", "Audio", "File"]
        self.history_filter_menu.configure(values=filter_values)
        if prev_cat == "all":
            self.history_filter_var.set(all_lbl)

        self.history_clear_btn.configure(text=t("history_clear", lang))
        self.history_empty_title_lbl.configure(text=t("history_empty_title", lang))
        self.history_empty_sub_lbl.configure(text=t("history_empty_sub", lang))

        self._sync_format_ui()
        self._refresh_queue_summary()
        self._refresh_cookie_status(reschedule=False)

        for item in self.download_items:
            item.refresh_language()

        if self._active_tab == "history":
            self._render_history()
        else:
            self._history_dirty = True

        if _is_port_in_use():
            pass
        else:
            self.statusbar.configure(text=t("status_ready", lang))

    def _switch_tab(self, tab_name: str, silent: bool = False):
        """Switch main view cleanly between Active Queue and Download History."""
        if not silent:
            SoundFX.play("click")
        self._active_tab = "history" if tab_name == "history" else "queue"
        if self._active_tab == "queue":
            self.history_view.pack_forget()
            self.queue_view.pack(fill="both", expand=True)
            self.tab_queue_btn.configure(fg_color=THEME["tab_active"], text_color=THEME["primary"])
            self.tab_history_btn.configure(fg_color="transparent", text_color=THEME["text_muted"])
        else:
            self.queue_view.pack_forget()
            self.history_view.pack(fill="both", expand=True)
            self.tab_history_btn.configure(fg_color=THEME["tab_active"], text_color=THEME["primary"])
            self.tab_queue_btn.configure(fg_color="transparent", text_color=THEME["text_muted"])
            if self._history_dirty or not self.history_frame.winfo_children():
                self._render_history()

    def _open_settings(self):
        """Open Settings modal dialog synced cleanly with the main App."""
        SoundFX.play("click")
        current = {
            "language": self.language,
            "theme": self.theme_mode,
            "download_folder": self.download_folder,
            "resolution": self._saved_video_quality if self._main_category != "video" else self.resolution_var.get(),
            "format": self._saved_video_format if self._main_category != "video" else self.format_var.get(),
            "browser": self.browser_var.get(),
            "minimize_to_tray": self.minimize_to_tray,
            "sound_enabled": self.sound_enabled,
            "save_history": self.save_history,
            "auto_open_idm": self.auto_open_idm,
        }
        SettingsWindow(
            self,
            current_settings=current,
            browser_values=list(self.browser_menu.cget("values")),
            app_dir=self.app_dir,
            on_apply=self._apply_settings_payload,
            on_clear_cookies=self._clear_synced_cookies,
        )

    def _apply_settings_payload(self, payload: dict):
        """Apply updated settings payload immediately and persist."""
        self.language = normalize_lang(payload.get("language", self.language))

        new_theme = payload.get("theme", self.theme_mode)
        if new_theme in ("Light", "Dark", "System"):
            self.theme_mode = new_theme
            ctk.set_appearance_mode(new_theme)

        folder = payload.get("download_folder", "")
        if folder and os.path.isdir(folder):
            self.download_folder = folder

        res = payload.get("resolution")
        if res in QUALITY_OPTIONS:
            self._saved_video_quality = res
            if self._main_category == "video":
                self.resolution_var.set(res)

        fmt = payload.get("format")
        if fmt in FORMAT_OPTIONS:
            self._saved_video_format = fmt
            if self._main_category == "video":
                self.format_var.set(fmt)

        br = payload.get("browser")
        if br in self.browser_menu.cget("values"):
            self.browser_var.set(br)

        self.minimize_to_tray = bool(payload.get("minimize_to_tray", self.minimize_to_tray))
        self.sound_enabled = bool(payload.get("sound_enabled", True))
        SoundFX.set_enabled(self.sound_enabled)
        self.save_history = bool(payload.get("save_history", True))
        self.auto_open_idm = bool(payload.get("auto_open_idm", True))

        self._save_settings()
        self._apply_language()
        self.statusbar.configure(text=t("set_saved_status", self.language))

    def _clear_synced_cookies(self):
        cookies_file = os.path.join(self.app_dir, "cookies.txt")
        try:
            if os.path.isfile(cookies_file):
                os.remove(cookies_file)
        except Exception:
            pass
        self._refresh_cookie_status(reschedule=False)
        self.statusbar.configure(text=t("set_cookies_cleared", self.language))

    # ─── Persistent Download History ───

    def _history_path(self) -> str:
        return os.path.join(self.app_dir, "history.json")

    def _load_history(self):
        try:
            if not os.path.isfile(self._history_path()):
                self.history = []
                return
            with open(self._history_path(), "r", encoding="utf-8") as f:
                items = json.load(f)
            if isinstance(items, list):
                self.history = items
        except Exception:
            self.history = []

    def _save_history(self):
        try:
            tmp_path = self._history_path() + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(self.history[:500], f, indent=2)
            os.replace(tmp_path, self._history_path())
        except Exception:
            pass

    def _record_history(
        self,
        url: str,
        title: str,
        quality: str,
        out_format: str,
        output_path: str = "",
        media_category: str = "video",
        total_bytes: int = 0,
    ):
        if not self.save_history:
            return
        size = int(total_bytes or 0)
        if output_path and os.path.isfile(output_path):
            try:
                size = os.path.getsize(output_path) or size
            except OSError:
                pass
        entry = {
            "id": uuid.uuid4().hex[:10],
            "url": url,
            "title": title or os.path.basename(output_path or "") or url,
            "time": datetime.now().isoformat(),
            "quality": quality,
            "format": out_format,
            "category": (media_category or "video").lower(),
            "output_path": output_path,
            "size_bytes": size,
        }
        self.history.insert(0, entry)
        self.history = self.history[:500]
        self._save_history()
        self._refresh_queue_summary()
        if self._active_tab == "history":
            self._render_history()
        else:
            self._history_dirty = True

    def _selected_history_filter(self) -> str:
        val = (self.history_filter_var.get() or "").strip()
        if val == "Video":
            return "video"
        if val == "Image":
            return "image"
        if val == "Audio":
            return "audio"
        if val == "File":
            return "file"
        return "all"

    def _render_history(self):
        self._history_dirty = False
        lang = self.language
        for child in list(self.history_frame.winfo_children()):
            child.destroy()

        query = (self.history_search_var.get() or "").strip().lower()
        cat_filter = self._selected_history_filter()

        filtered = []
        for entry in self.history:
            cat = (entry.get("category") or "video").lower()
            if cat_filter == "file":
                if cat in ("video", "image", "audio"):
                    continue
            elif cat_filter != "all" and cat != cat_filter:
                continue

            if query:
                hay = " ".join([
                    str(entry.get("title", "")),
                    str(entry.get("format", "")),
                    str(entry.get("quality", "")),
                    str(entry.get("url", "")),
                ]).lower()
                if query not in hay:
                    continue
            filtered.append(entry)

        self.history_title_label.configure(text=t("history_title", lang, count=len(filtered)))
        self.tab_history_btn.configure(text=t("tab_history", lang, count=len(self.history)))

        if not filtered:
            self.history_empty_frame.place(relx=0.5, rely=0.47, anchor="center")
            self.history_empty_frame.lift()
            return

        self.history_empty_frame.place_forget()

        for entry in filtered[:120]:
            card = HistoryItemCard(
                self.history_frame,
                entry=entry,
                lang=lang,
                on_open_file=self._open_history_file,
                on_open_folder=self._open_history_folder,
                on_redownload=self._redownload_history_entry,
                on_copy_url=self._copy_history_url,
                on_delete=self._delete_history_entry,
            )
            card.pack(fill="x", pady=5, padx=6)

    def _clear_history(self):
        SoundFX.play("click")
        if not self.history:
            return
        if not messagebox.askyesno(
            t("app_title", self.language),
            t("history_clear_confirm", self.language),
            parent=self,
        ):
            return
        self.history.clear()
        self._save_history()
        self._refresh_queue_summary()
        self._render_history()

    def _delete_history_entry(self, entry: dict):
        SoundFX.play("click")
        target_id = entry.get("id")
        self.history = [
            e for e in self.history
            if (target_id and e.get("id") != target_id) or (not target_id and e is not entry)
        ]
        self._save_history()
        self._refresh_queue_summary()
        self._render_history()

    def _open_history_file(self, entry: dict):
        SoundFX.play("click")
        path = entry.get("output_path") or ""
        if path and os.path.isfile(path):
            open_in_desktop(path)

    def _open_history_folder(self, entry: dict):
        SoundFX.play("click")
        path = entry.get("output_path") or ""
        folder = (os.path.dirname(path) if path else "") or self.download_folder
        reveal_in_file_manager(path, folder)

    def _redownload_history_entry(self, entry: dict):
        SoundFX.play("click")
        url = entry.get("url") or ""
        if not url:
            return
        cat = (entry.get("category") or "").lower()
        q = entry.get("quality") or self.resolution_var.get()
        fmt = entry.get("format") or self.format_var.get()
        self._open_idm_prompt(
            url=url,
            quality=q if q in QUALITY_OPTIONS else self.resolution_var.get(),
            out_format=fmt if cat == "video" else fmt,
            browser=self.browser_var.get(),
            server_download_id=None,
            clear_entry=False,
            media_category=cat if cat in ("image", "audio", "document", "archive", "file") else "",
        )

    def _copy_history_url(self, entry: dict):
        SoundFX.play("click")
        url = entry.get("url") or ""
        if url:
            try:
                self.clipboard_clear()
                self.clipboard_append(url)
                self.statusbar.configure(text=t("history_copied", self.language))
            except Exception:
                pass

    def _schedule_main_mode_sync(self, _event=None):
        if self._mode_after_id:
            try:
                self.after_cancel(self._mode_after_id)
            except Exception:
                pass
        self._mode_after_id = self.after(180, self._sync_main_media_mode)

    def _sync_main_media_mode(self):
        """Hide Video Quality selector automatically when URL points to non-video media/files."""
        self._mode_after_id = None
        url = self.url_entry.get().strip()
        if not url:
            cat, ext = "video", ""
        else:
            cat, ext = classify_media_url(url)
            if cat == "unknown":
                cat = "video"

        if cat == self._main_category and ext == self._main_detected_ext:
            return

        if self._main_category == "video" and cat != "video":
            if self.resolution_var.get() in QUALITY_OPTIONS:
                self._saved_video_quality = self.resolution_var.get()
            if self.format_var.get() in FORMAT_OPTIONS:
                self._saved_video_format = self.format_var.get()

        self._main_category = cat
        self._main_detected_ext = ext
        fmt_opts = get_format_options_for_category(cat, ext)
        self.format_menu.configure(values=fmt_opts)

        if cat == "video":
            self.c0.grid(row=0, column=0, sticky="ew", padx=(0, 8))
            self.c1.grid(row=0, column=1, columnspan=1, sticky="ew", padx=4)
            self.resolution_var.set(self._saved_video_quality)
            self.format_var.set(self._saved_video_format)
        else:
            self.c0.grid_remove()
            self.c1.grid(row=0, column=0, columnspan=2, sticky="ew", padx=(0, 8))
            self.format_var.set(get_default_format_for_category(cat, ext))

        self._sync_format_ui()

    def _on_option_changed(self, _=None):
        SoundFX.play("click")
        if self._main_category == "video":
            if self.resolution_var.get() in QUALITY_OPTIONS:
                self._saved_video_quality = self.resolution_var.get()
            if self.format_var.get() in FORMAT_OPTIONS:
                self._saved_video_format = self.format_var.get()
        self._sync_format_ui()
        self._save_settings()

    # ─── Extension Integration Hooks ───

    def _on_extension_download(
        self,
        download_id: int,
        url: str,
        quality: str,
        out_format: str,
        browser: str | None,
        media_url: str = "",
        page_title: str = "",
        referer: str = "",
        user_agent: str = "",
        media_category: str = "",
        detected_ext: str = "",
    ):
        """Called from Flask server thread when user clicks Download in browser extension."""
        guessed_cat, guessed_ext = classify_media_url(url, media_url)
        cat = (media_category or (guessed_cat if guessed_cat != "unknown" else "") or "video").lower()
        ext = (detected_ext or guessed_ext or "").lower()
        q_label = quality_to_label(quality)
        if cat == "video":
            f_label = format_to_label(out_format)
        else:
            opts = get_format_options_for_category(cat, ext)
            f_label = out_format if out_format in opts else get_default_format_for_category(cat, ext)
        b_choice = browser or self.browser_var.get()
        self.after(0, lambda: self._open_idm_prompt(
            url=url,
            quality=q_label,
            out_format=f_label,
            browser=b_choice,
            server_download_id=download_id,
            clear_entry=False,
            media_url=media_url,
            page_title=page_title,
            referer=referer,
            user_agent=user_agent,
            media_category=cat if (media_category or guessed_cat != "unknown") else "",
            detected_ext=ext,
        ))

    def _on_extension_control(self, download_id: int | None, action: str):
        """Called from Flask server thread when extension triggers control actions or wakeup."""
        def _dispatch():
            if action == "wakeup":
                self._do_show()
                return
            if download_id is None:
                return
            if action == "dismiss_prompt":
                win = self._open_prompts.pop(download_id, None)
                if win and win.winfo_exists():
                    try:
                        win.destroy()
                    except Exception:
                        pass
                return
            item = self.server_items.get(download_id)
            if not item:
                return
            if action == "pause":
                item.pause_download()
            elif action == "resume":
                self._resume_item(item)
            elif action == "cancel":
                item.cancel_download()
            elif action == "remove":
                self._remove_item(item)

        self.after(0, _dispatch)

    # ─── Actions & IDM Popup Flow ───

    def _paste_url(self):
        SoundFX.play("click")
        try:
            clip = self.clipboard_get()
            self.url_entry.delete(0, "end")
            self.url_entry.insert(0, clip.strip())
            self._sync_main_media_mode()
        except Exception:
            pass

    def _clear_url(self):
        SoundFX.play("click")
        self.url_entry.delete(0, "end")
        self._sync_main_media_mode()

    def _choose_folder(self):
        SoundFX.play("click")
        folder = filedialog.askdirectory(initialdir=self.download_folder)
        if folder:
            self.download_folder = folder
            self.folder_label.configure(
                text=t("default_folder_lbl", self.language, folder=self.download_folder)
            )
            self._save_settings()

    def _open_folder(self):
        SoundFX.play("click")
        open_in_desktop(self.download_folder)

    def _toggle_theme(self):
        SoundFX.play("click")
        current = ctk.get_appearance_mode()
        new_mode = "Dark" if current == "Light" else "Light"
        self.theme_mode = new_mode
        ctk.set_appearance_mode(new_mode)
        self.theme_btn.configure(
            text=t("theme_light", self.language) if new_mode == "Dark" else t("theme_dark", self.language)
        )
        self._save_settings()

    def _start_download(self):
        url = self.url_entry.get().strip()
        if not url:
            SoundFX.play("error")
            messagebox.showwarning(t("warn_title", self.language), t("warn_enter_url", self.language))
            return

        self._save_settings()
        self._open_idm_prompt(
            url=url,
            quality=self._saved_video_quality if self._main_category != "video" else self.resolution_var.get(),
            out_format=self.format_var.get(),
            browser=self.browser_var.get(),
            server_download_id=None,
            clear_entry=True,
            media_category=self._main_category if self._main_category != "video" else "",
            detected_ext=self._main_detected_ext,
        )

    def _open_idm_prompt(
        self,
        url: str,
        quality: str,
        out_format: str,
        browser: str,
        server_download_id: int | None = None,
        clear_entry: bool = False,
        media_url: str = "",
        page_title: str = "",
        referer: str = "",
        user_agent: str = "",
        media_category: str = "",
        detected_ext: str = "",
    ):
        """Open IDM Save Location dialog, then transition into IDM Download Progress Window."""

        def on_confirm_start(win: IDMDownloadWindow, params: dict) -> DownloadItem:
            if server_download_id is not None:
                self._open_prompts.pop(server_download_id, None)
            if clear_entry:
                self.url_entry.delete(0, "end")
                self._sync_main_media_mode()

            chosen_folder = params["save_folder"]
            if chosen_folder and os.path.isdir(chosen_folder):
                self.download_folder = chosen_folder
                self.folder_label.configure(
                    text=t("default_folder_lbl", self.language, folder=self.download_folder)
                )
                self._save_settings()

            item = DownloadItem(
                self.queue_frame,
                url=params["url"],
                resolution=params["quality"],
                out_format=params["format"],
                browser=browser,
                download_folder=chosen_folder,
                custom_filename=params["custom_filename"],
                media_url=params.get("media_url", media_url),
                page_title=params.get("page_title", page_title),
                referer=params.get("referer", referer),
                user_agent=params.get("user_agent", user_agent),
                media_category=params.get("media_category", "video"),
                detected_ext=params.get("detected_ext", ""),
                category_locked=params.get("category_locked", False),
                title=params["title"],
                total_bytes=params["estimated_size"],
                stream_info=params["stream_info"],
                server_download_id=server_download_id,
                idm_window=win,
                on_resume=self._resume_item,
                on_remove=self._remove_item,
                on_open_window=self._open_item_window,
                on_state_change=self._on_queue_state_changed,
                get_lang=lambda: self.language,
            )
            item.pack(fill="x", pady=5, padx=6)
            flash_widget_border(item, THEME["primary"], THEME["border"], duration_ms=700)
            self.download_items.append(item)
            if server_download_id is not None:
                self.server_items[server_download_id] = item
                backend_server.sync_gui_state(
                    server_download_id,
                    status="queued",
                    title=item.title_text,
                    save_folder=chosen_folder,
                )
            self._on_queue_state_changed()
            self._launch_download_thread(item, is_resume=False)
            return item

        def on_download_later(params: dict):
            if server_download_id is not None:
                self._open_prompts.pop(server_download_id, None)
            if clear_entry:
                self.url_entry.delete(0, "end")
                self._sync_main_media_mode()
            item = DownloadItem(
                self.queue_frame,
                url=params["url"],
                resolution=params["quality"],
                out_format=params["format"],
                browser=browser,
                download_folder=params["save_folder"],
                custom_filename=params["custom_filename"],
                media_url=params.get("media_url", media_url),
                page_title=params.get("page_title", page_title),
                referer=params.get("referer", referer),
                user_agent=params.get("user_agent", user_agent),
                media_category=params.get("media_category", "video"),
                detected_ext=params.get("detected_ext", ""),
                category_locked=params.get("category_locked", False),
                title=params["title"],
                initial_status="paused",
                total_bytes=params["estimated_size"],
                stream_info=params["stream_info"],
                server_download_id=server_download_id,
                on_resume=self._resume_item,
                on_remove=self._remove_item,
                on_open_window=self._open_item_window,
                on_state_change=self._on_queue_state_changed,
                get_lang=lambda: self.language,
            )
            item.pack(fill="x", pady=5, padx=6)
            flash_widget_border(item, THEME["primary"], THEME["border"], duration_ms=700)
            self.download_items.append(item)
            if server_download_id is not None:
                self.server_items[server_download_id] = item
                backend_server.sync_gui_state(
                    server_download_id,
                    status="paused",
                    title=item.title_text,
                    save_folder=params["save_folder"],
                )
            self._on_queue_state_changed()

        def on_cancel_dialog():
            if server_download_id is not None:
                self._open_prompts.pop(server_download_id, None)
                backend_server.remove_server_entry(server_download_id)

        win = IDMDownloadWindow(
            self,
            url=url,
            default_folder=self.download_folder,
            default_quality=quality,
            default_format=out_format,
            default_browser=browser,
            app_dir=self.app_dir,
            media_url=media_url,
            page_title=page_title,
            referer=referer,
            user_agent=user_agent,
            media_category=media_category,
            detected_ext=detected_ext,
            on_start_download=on_confirm_start,
            on_download_later=on_download_later,
            on_cancel_dialog=on_cancel_dialog,
            language=self.language,
        )
        if server_download_id is not None:
            self._open_prompts[server_download_id] = win

    def _on_queue_state_changed(self):
        self._refresh_queue_summary()
        self._save_queue()

    def _open_item_window(self, item: DownloadItem):
        """Show existing IDM window for item, or recreate one if previously closed."""
        if item.idm_window and item.idm_window.winfo_exists():
            item.idm_window.deiconify()
            item.idm_window.lift()
            item.idm_window.focus_force()
            item.idm_window.sync_from_item(item)
            return

        win = IDMDownloadWindow(
            self,
            url=item.url,
            default_folder=item.download_folder or self.download_folder,
            default_quality=item.resolution,
            default_format=item.out_format,
            default_browser=item.browser,
            app_dir=self.app_dir,
            media_url=item.media_url,
            page_title=item.page_title,
            referer=item.referer,
            user_agent=item.user_agent,
            existing_item=item,
            language=self.language,
        )
        item.idm_window = win
        win.sync_from_item(item)

    def _resume_item(self, item: DownloadItem):
        """Resume or retry a paused/errored/cancelled DownloadItem."""
        if item.status in ("queued", "fetching_info", "downloading", "processing", "converting"):
            return
        item.browser = self.browser_var.get()
        if not item.download_folder or not os.path.isdir(item.download_folder):
            item.download_folder = self.download_folder
        item.prepare_resume()
        self._launch_download_thread(item, is_resume=True)

    def _remove_item(self, item: DownloadItem):
        """Remove a non-active item from the queue list."""
        if item.idm_window and item.idm_window.winfo_exists():
            try:
                item.idm_window.destroy()
            except Exception:
                pass
        if item.server_download_id is not None:
            self.server_items.pop(item.server_download_id, None)
            backend_server.remove_server_entry(item.server_download_id)
        if item in self.download_items:
            self.download_items.remove(item)
        item.destroy()
        self._on_queue_state_changed()

    def _pause_all_items(self):
        SoundFX.play("click")
        for item in self.download_items:
            if item.status in ("pending", "queued", "fetching_info", "downloading"):
                item.pause_download()

    def _resume_all_items(self):
        SoundFX.play("click")
        for item in self.download_items:
            if item.status in ("paused", "error"):
                self._resume_item(item)

    def _clear_done_items(self):
        SoundFX.play("click")
        for item in list(self.download_items):
            if item.status in ("complete", "cancelled"):
                self._remove_item(item)

    def _launch_download_thread(self, item: DownloadItem, is_resume: bool):
        thread = threading.Thread(
            target=self._download_thread,
            args=(item, is_resume),
            daemon=True,
        )
        thread.start()

    def _download_thread(self, item: DownloadItem, is_resume: bool = False):
        """Run download in background: direct HTTP downloader for images/audio/docs/files or yt-dlp for videos."""
        url = item.url
        resolution = item.resolution
        out_format = item.out_format
        browser = item.browser
        save_folder = item.download_folder or self.download_folder

        candidates = resolve_download_candidates(url, item.media_url)

        def check_control():
            if item.cancel_flag:
                raise DownloadCancelledError("Download cancelled by user")
            if item.pause_flag:
                raise DownloadPausedError("Download paused by user")

        def run_direct(target_url: str, direct_cat: str, direct_ext: str):
            def on_direct_progress(pct, speed_str, eta_str, dl_bytes, tot_bytes, stage_lbl):
                self.after(
                    0,
                    item.update_progress,
                    pct,
                    speed_str,
                    eta_str,
                    dl_bytes,
                    tot_bytes,
                    stage_lbl,
                )

            def on_direct_status(st_key, msg):
                self.after(0, lambda: item.set_stage(st_key, msg, "#D97706"))

            def on_direct_postprocess(msg):
                self.after(0, item.set_postprocessing, msg)

            final_path = download_direct_file(
                target_url,
                save_folder=save_folder,
                custom_filename=item.custom_filename,
                category=direct_cat,
                out_format=out_format,
                detected_ext=direct_ext,
                base_dir=self.app_dir,
                referer=item.referer or url,
                user_agent=item.user_agent,
                is_resume=is_resume,
                check_control=check_control,
                on_progress=on_direct_progress,
                on_status=on_direct_status,
                on_postprocess=on_direct_postprocess,
            )
            final_name = item.title_text if item.title_text not in ("", "Fetching info...") else os.path.basename(final_path)
            self.after(0, item.set_title, final_name)
            self.after(0, lambda fp=final_path: item.set_complete(output_path=fp))
            self.after(0, lambda: self.statusbar.configure(text=t("status_complete", self.language)))
            self.after(0, lambda u=url, fn=final_name, dc=direct_cat, fmt=out_format, fp=final_path: self._record_history(
                url=u, title=fn, quality=dc, out_format=fmt, output_path=fp, media_category=dc
            ))

        def run_direct_safe(target_url: str, direct_cat: str, direct_ext: str) -> bool:
            try:
                run_direct(target_url, direct_cat, direct_ext)
            except Exception as e:
                if isinstance(e, DownloadCancelledError) or item.cancel_flag:
                    self.after(0, item.set_cancelled)
                    self.after(0, lambda: self.statusbar.configure(text=t("status_cancelled", self.language)))
                    return True
                if isinstance(e, DownloadPausedError) or item.pause_flag:
                    self.after(0, item.set_paused)
                    self.after(0, lambda: self.statusbar.configure(text=t("status_paused", self.language)))
                    return True
                self.after(0, item.set_error, strip_ansi(str(e))[:220])
                self.after(0, lambda: self.statusbar.configure(text=t("status_error", self.language)))
            return True

        # Direct non-video path (image, audio, document, archive, generic file)
        item_cat = (getattr(item, "media_category", "video") or "video").lower()
        if item_cat in ("image", "audio", "document", "archive", "file"):
            run_direct_safe(candidates[0] if candidates else url, item_cat, getattr(item, "detected_ext", ""))
            return

        # Probe generic URLs lacking explicit video lock or dedicated extractor
        if not item.category_locked:
            for cand_url in candidates:
                if not has_dedicated_extractor(cand_url):
                    probe = probe_http_resource(
                        cand_url,
                        base_dir=self.app_dir,
                        referer=item.referer or url,
                        user_agent=item.user_agent,
                    )
                    if probe.get("ok") and probe.get("category") in ("image", "audio", "document", "archive", "file"):
                        item.media_category = probe["category"]
                        item.detected_ext = probe.get("ext", "")
                        if probe.get("content_length"):
                            item.total_bytes = probe["content_length"]
                        title_pick = pick_direct_filename(
                            probe.get("filename", ""),
                            item.page_title,
                            probe.get("url") or cand_url,
                        )
                        if title_pick:
                            self.after(0, item.set_title, title_pick)
                        run_direct_safe(probe.get("url") or cand_url, item.media_category, item.detected_ext)
                        return

        fmt_spec = build_ytdlp_format(resolution, out_format)
        strategies = build_cookie_strategies(browser, self.app_dir)
        has_cookies_txt, _ = get_cookies_status(self.app_dir)

        postprocessed_files = []
        downloaded_files = []
        tracker = MultiStreamProgressTracker(item.total_bytes)

        def progress_hook(d):
            check_control()
            if d["status"] == "downloading":
                percent, combined_dl, combined_total = tracker.update(d)

                speed_bps = d.get("speed")
                if speed_bps and speed_bps > 0:
                    speed_str = f"{format_bytes(speed_bps)}/s"
                else:
                    speed_str = strip_ansi(d.get("_speed_str", ""))

                eta_sec = d.get("eta")
                if eta_sec is not None and eta_sec >= 0:
                    eta_str = format_duration(eta_sec)
                else:
                    eta_str = strip_ansi(d.get("_eta_str", ""))

                d_info = d.get("info_dict") or {}
                vc = (d_info.get("vcodec") or "").lower()
                ac = (d_info.get("acodec") or "").lower()
                if vc and vc != "none" and (not ac or ac == "none"):
                    stage = "Downloading Video..."
                elif ac and ac != "none" and (not vc or vc == "none"):
                    stage = "Downloading Audio..."
                else:
                    stage = "Downloading..."

                self.after(
                    0,
                    item.update_progress,
                    percent,
                    speed_str,
                    eta_str,
                    combined_dl,
                    combined_total,
                    stage,
                )
            elif d["status"] == "finished":
                tracker.update(d)
                fn = d.get("filename")
                if fn:
                    downloaded_files.append(fn)
                self.after(0, item.set_postprocessing)

        def postprocessor_hook(d):
            if d["status"] == "started":
                self.after(0, item.set_postprocessing, "⚙️ Post-processing (FFmpeg)...")
            elif d["status"] == "finished":
                fp = d.get("info_dict", {}).get("filepath")
                if fp:
                    postprocessed_files.append(fp)

        name_tmpl = f"{item.custom_filename}.%(ext)s" if item.custom_filename else "%(title)s.%(ext)s"

        base_opts = {
            **get_base_ydl_extras(),
            **get_resumable_ydl_opts(is_resume=is_resume),
            "format": fmt_spec["format"],
            "outtmpl": os.path.join(save_folder, name_tmpl),
            "progress_hooks": [progress_hook],
            "postprocessor_hooks": [postprocessor_hook],
            "quiet": True,
            "no_warnings": True,
            "postprocessors": fmt_spec["postprocessors"],
        }

        if fmt_spec["merge_output_format"]:
            base_opts["merge_output_format"] = fmt_spec["merge_output_format"]
        if fmt_spec["format_sort"]:
            base_opts["format_sort"] = fmt_spec["format_sort"]

        last_error = None
        had_dpapi_error = False

        for cand_url in candidates:
            headers = build_http_headers(cand_url, item.referer or url, item.user_agent)
            for name, cookie_opts in strategies:
                postprocessed_files.clear()
                downloaded_files.clear()
                try:
                    check_control()
                    attempt_opts = {**base_opts, **cookie_opts}
                    if headers:
                        attempt_opts["http_headers"] = headers
                    self.after(0, lambda n=name: item.set_stage(
                        "fetching_info", f"🔑 Trying cookies: {n}...", "#D97706"
                    ))

                    with yt_dlp.YoutubeDL(attempt_opts) as ydl:
                        self.after(0, lambda: item.set_stage(
                            "fetching_info", "🔍 Fetching media info...", "#D97706"
                        ))
                        info = ydl.extract_info(cand_url, download=False)
                        check_control()

                        tracker.seed_from_info(info)
                        title = pick_best_title(info.get("title", ""), item.page_title, item.media_url)
                        if not item.custom_filename and title != info.get("title"):
                            safe = sanitize_filename(title)
                            if safe:
                                attempt_opts["outtmpl"] = os.path.join(save_folder, f"{safe}.%(ext)s")

                        est_total = estimate_filesize_from_info(info)
                        stream_desc = describe_stream_from_info(info)
                        if est_total:
                            item.total_bytes = est_total
                        if stream_desc:
                            item.stream_info = stream_desc

                        self.after(0, item.set_title, title)
                        self.after(0, lambda ttl=title: self.statusbar.configure(
                            text=t("status_downloading", self.language, title=ttl)
                        ))
                        self.after(0, self._save_queue)

                        if attempt_opts["outtmpl"] != base_opts["outtmpl"]:
                            with yt_dlp.YoutubeDL(attempt_opts) as ydl2:
                                ydl2.download([cand_url])
                                final_path = resolve_output_path(
                                    ydl2, info, fmt_spec["merge_output_format"],
                                    postprocessed_files, downloaded_files
                                )
                        else:
                            ydl.download([cand_url])
                            final_path = resolve_output_path(
                                ydl, info, fmt_spec["merge_output_format"],
                                postprocessed_files, downloaded_files
                            )

                    ensure_compatible_video(
                        final_path,
                        info,
                        force_h264=fmt_spec["force_h264"],
                        merge_ext=fmt_spec["merge_output_format"],
                        target_height=fmt_spec["target_height"],
                        on_status=lambda msg: self.after(0, item.set_postprocessing, msg),
                    )

                    self.after(0, lambda fp=final_path: item.set_complete(output_path=fp))
                    self.after(0, lambda: self.statusbar.configure(text=t("status_complete", self.language)))
                    self.after(0, lambda u=url, ttl=title, q=resolution, fmt=out_format, fp=final_path, cat=item_cat, sz=item.total_bytes: self._record_history(
                        url=u, title=ttl, quality=q, out_format=fmt, output_path=fp, media_category=cat, total_bytes=sz
                    ))
                    return

                except Exception as e:
                    if isinstance(e, DownloadCancelledError) or item.cancel_flag:
                        self.after(0, item.set_cancelled)
                        self.after(0, lambda: self.statusbar.configure(text=t("status_cancelled", self.language)))
                        return

                    if isinstance(e, DownloadPausedError) or item.pause_flag:
                        self.after(0, item.set_paused)
                        self.after(0, lambda: self.statusbar.configure(text=t("status_paused", self.language)))
                        return

                    err_str = strip_ansi(str(e))
                    if is_dpapi_error(err_str):
                        had_dpapi_error = True
                    last_error = e
                    if is_cookie_or_auth_error(err_str):
                        self.after(0, lambda n=name: item.set_stage(
                            "fetching_info", f"⚠️ {n} failed, trying next option...", "#D97706"
                        ))
                        continue
                    break

        err_msg = format_auth_failure_message(last_error, had_dpapi_error, has_cookies_txt)
        self.after(0, item.set_error, strip_ansi(err_msg)[:220])
        self.after(0, lambda: self.statusbar.configure(text=t("status_error", self.language)))

    # ─── Persistence (Settings & Queue) ───

    def _settings_path(self):
        return os.path.join(self.app_dir, "settings.json")

    def _queue_path(self):
        return os.path.join(self.app_dir, "queue.json")

    def _save_settings(self):
        try:
            res_save = self._saved_video_quality if self._main_category != "video" else self.resolution_var.get()
            fmt_save = self._saved_video_format if self._main_category != "video" else self.format_var.get()
            data = {
                "download_folder": self.download_folder,
                "browser": self.browser_var.get(),
                "resolution": res_save,
                "format": fmt_save,
                "theme": self.theme_mode,
                "language": self.language,
                "minimize_to_tray": bool(self.minimize_to_tray),
                "sound_enabled": bool(self.sound_enabled),
                "save_history": bool(self.save_history),
                "auto_open_idm": bool(self.auto_open_idm),
            }
            with open(self._settings_path(), "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def _load_settings(self):
        try:
            with open(self._settings_path(), "r", encoding="utf-8") as f:
                data = json.load(f)
            self.language = normalize_lang(data.get("language", DEFAULT_LANGUAGE))
            self.sound_enabled = bool(data.get("sound_enabled", True))
            SoundFX.set_enabled(self.sound_enabled)
            self.minimize_to_tray = bool(
                data.get("minimize_to_tray", bool(IS_FROZEN or "--tray-on-close" in sys.argv))
            )
            self.save_history = bool(data.get("save_history", True))
            self.auto_open_idm = bool(data.get("auto_open_idm", True))

            if "download_folder" in data and os.path.isdir(data["download_folder"]):
                self.download_folder = data["download_folder"]
            if "browser" in data:
                valid_browsers = self.browser_menu.cget("values")
                if data["browser"] in valid_browsers:
                    self.browser_var.set(data["browser"])
            if "resolution" in data and data["resolution"] in QUALITY_OPTIONS:
                self._saved_video_quality = data["resolution"]
                self.resolution_var.set(data["resolution"])
            if "format" in data:
                fmt = data["format"]
                if fmt == "MP4 (auto codec)":
                    fmt = "MP4 (Auto)"
                elif fmt == "MKV":
                    fmt = "MKV (Auto)"
                if fmt in FORMAT_OPTIONS:
                    self._saved_video_format = fmt
                    self.format_var.set(fmt)
            if data.get("theme") in ("Light", "Dark", "System"):
                self.theme_mode = data["theme"]
                ctk.set_appearance_mode(self.theme_mode)
            self._sync_format_ui()
        except Exception:
            SoundFX.set_enabled(self.sound_enabled)

    def _save_queue(self):
        """Persist download queue to queue.json so paused/errored items survive app restart."""
        try:
            unfinished = [i.to_dict() for i in self.download_items if i.status != "complete"]
            finished = [i.to_dict() for i in self.download_items if i.status == "complete"][-10:]
            payload = unfinished + finished
            tmp_path = self._queue_path() + ".tmp"
            with open(tmp_path, "w", encoding="utf-8") as f:
                json.dump(payload, f, indent=2)
            os.replace(tmp_path, self._queue_path())
        except Exception:
            pass

    def _load_queue(self):
        """Restore saved queue items from previous session."""
        try:
            if not os.path.isfile(self._queue_path()):
                return
            with open(self._queue_path(), "r", encoding="utf-8") as f:
                items = json.load(f)
            if not isinstance(items, list):
                return
            for entry in items:
                status = entry.get("status", "paused")
                if status in ("pending", "queued", "fetching_info", "downloading", "processing", "converting"):
                    status = "paused"
                out_path = entry.get("output_path", "")
                tot_bytes = entry.get("total_bytes", 0)
                if status == "complete" and out_path and os.path.isfile(out_path):
                    try:
                        tot_bytes = os.path.getsize(out_path) or tot_bytes
                    except OSError:
                        pass
                item = DownloadItem(
                    self.queue_frame,
                    url=entry.get("url", ""),
                    resolution=entry.get("resolution", "Best (1080p)"),
                    out_format=entry.get("out_format", "MP4 (H.264)"),
                    browser=entry.get("browser", "Auto (recommended)"),
                    download_folder=entry.get("download_folder", self.download_folder),
                    custom_filename=entry.get("custom_filename", ""),
                    media_url=entry.get("media_url", ""),
                    page_title=entry.get("page_title", ""),
                    referer=entry.get("referer", ""),
                    user_agent=entry.get("user_agent", ""),
                    media_category=entry.get("media_category", "video"),
                    detected_ext=entry.get("detected_ext", ""),
                    title=entry.get("title", "Saved download"),
                    item_id=entry.get("item_id"),
                    initial_status=status,
                    initial_percent=entry.get("percent", 0.0),
                    total_bytes=tot_bytes,
                    stream_info=entry.get("stream_info", ""),
                    output_path=out_path,
                    on_resume=self._resume_item,
                    on_remove=self._remove_item,
                    on_open_window=self._open_item_window,
                    on_state_change=self._on_queue_state_changed,
                    get_lang=lambda: self.language,
                )
                item.pack(fill="x", pady=5, padx=6)
                self.download_items.append(item)
        except Exception:
            pass

    def _on_close(self):
        """Minimize to system tray when enabled, otherwise quit cleanly."""
        if self.minimize_to_tray:
            self._minimize_to_tray()
        else:
            self._quit_app()

    def _minimize_to_tray(self):
        """Hide window and show system-tray icon on Linux desktop environments."""
        if hasattr(self, "_tray_icon") and self._tray_icon is not None:
            self.withdraw()
            return  # already in tray
        try:
            import pystray
            from PIL import Image as PILImage

            icon_path = get_icon_path()
            if os.path.isfile(icon_path):
                img = PILImage.open(icon_path)
            else:
                img = PILImage.new("RGBA", (64, 64), (37, 99, 235, 255))

            lang = self.language
            menu = pystray.Menu(
                pystray.MenuItem(t("tray_show", lang), self._tray_show, default=True),
                pystray.MenuItem(t("tray_settings", lang), self._tray_settings),
                pystray.MenuItem(t("tray_open_ext", lang), self._tray_open_ext),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem(t("tray_quit", lang), self._tray_quit),
            )
            icon_obj = pystray.Icon(
                "ilham-download-manager", img, f"{t('app_title', lang)} ({t('port_active', lang)})", menu
            )
        except Exception:
            self._quit_app()
            return

        self._tray_icon = icon_obj
        self.withdraw()

        def _run_tray():
            try:
                icon_obj.run()
            except Exception:
                if self.winfo_exists():
                    self.after(0, self._quit_app)

        threading.Thread(target=_run_tray, daemon=True).start()
        if not self._tray_notified:
            self._tray_notified = True
            try:
                icon_obj.notify(
                    t("tray_notify", lang),
                    t("app_title", lang),
                )
            except Exception:
                pass

    def _tray_settings(self, icon=None, item=None):
        """Restore window from tray and open Settings dialog."""
        self.after(0, lambda: (self._do_show(), self._open_settings()))

    def _tray_open_ext(self, icon=None, item=None):
        """Open bundled browser-extension folder for easy Chromium/Brave/Edge sideloading."""
        ext_dir = get_extension_dir()
        if os.path.isdir(ext_dir):
            open_in_desktop(ext_dir)

    def _tray_show(self, icon=None, item=None):
        """Restore window from tray."""
        self.after(0, self._do_show)

    def _do_show(self):
        self.deiconify()
        self.lift()
        self.focus_force()
        try:
            self.attributes("-topmost", True)
            self.after(200, lambda: self.winfo_exists() and self.attributes("-topmost", False))
        except Exception:
            pass
        if hasattr(self, "_tray_icon") and self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None

    def _tray_quit(self, icon=None, item=None):
        """Fully quit from system tray."""
        if hasattr(self, "_tray_icon") and self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None
        self.after(0, self._quit_app)

    def _quit_app(self):
        """Clean shutdown: pause active downloads, save state, destroy window."""
        if hasattr(self, "_tray_icon") and self._tray_icon is not None:
            try:
                self._tray_icon.stop()
            except Exception:
                pass
            self._tray_icon = None
        for item in self.download_items:
            if item.status in ("pending", "queued", "fetching_info", "downloading"):
                item.pause_flag = True
        self._save_settings()
        self._save_queue()
        self.destroy()


def _acquire_single_instance_lock():
    """
    Prevent duplicate GUI/Server instances using fcntl.flock on Linux (or Windows mutex fallback).
    Returns lock handle when acquired, or None if another instance is active.
    """
    if sys.platform.startswith("win"):
        import ctypes
        m = ctypes.windll.kernel32.CreateMutexW(None, False, "IlhamDownloadManager_SingleInstance")
        if ctypes.windll.kernel32.GetLastError() == 183:
            return None
        return m

    import fcntl
    lock_path = os.path.join(get_data_dir(), "ilham-download-manager.lock")
    fp = open(lock_path, "w", encoding="utf-8")
    try:
        fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fp.write(str(os.getpid()))
        fp.flush()
        return fp
    except BlockingIOError:
        fp.close()
        return None


if __name__ == "__main__":
    # ─── Single-instance lock (active across source, venv, AppImage, & .deb) ───
    _instance_lock = _acquire_single_instance_lock()
    if _instance_lock is None:
        # Another instance is running — wake its window and exit cleanly
        try:
            import urllib.request
            req = urllib.request.Request("http://127.0.0.1:5000/wakeup", method="POST", data=b"")
            urllib.request.urlopen(req, timeout=1.5)
        except Exception:
            pass
        sys.exit(0)

    app = App()
    if "--minimized" in sys.argv or "--tray" in sys.argv:
        app.after(200, app._minimize_to_tray)
    app.mainloop()
