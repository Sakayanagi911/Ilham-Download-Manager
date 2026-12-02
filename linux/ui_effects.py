"""
Ilham Download Manager (Linux) - UI Theme Palette, Animations & Soft Sound Effects
Provides a crisp, bright modern color palette (with seamless Dark mode),
smooth Tkinter/CustomTkinter animation helpers, and gentle WAV chimes played
asynchronously via Linux audio backends (PipeWire / PulseAudio / ALSA / FFplay).
"""

import io
import math
import os
import shutil
import struct
import subprocess
import sys
import tempfile
import wave

try:
    import winsound
except ImportError:
    winsound = None

try:
    from PIL import Image
except ImportError:
    Image = None


# ─── Luxury Pearl (Light) + Obsidian Sapphire (Dark) Palette ───
# Each tuple is (light_color, dark_color)
THEME = {
    "bg": ("#F3F6FC", "#090D16"),
    "surface": ("#FFFFFF", "#111827"),
    "surface_alt": ("#F8FAFF", "#161F30"),
    "border": ("#E2E8F0", "#1F2937"),
    "header": ("#0B1120", "#060913"),
    "header_accent": ("#172554", "#111827"),
    "gold": ("#D97706", "#FBBF24"),
    "text": ("#0F172A", "#F8FAFC"),
    "text_muted": ("#64748B", "#94A3B8"),
    "primary": ("#2563EB", "#3B82F6"),
    "primary_hover": ("#1D4ED8", "#2563EB"),
    "success": ("#059669", "#10B981"),
    "success_hover": ("#047857", "#059669"),
    "warning": ("#D97706", "#F59E0B"),
    "warning_hover": ("#B45309", "#D97706"),
    "danger": ("#DC2626", "#EF4444"),
    "danger_hover": ("#B91C1C", "#DC2626"),
    "neutral_btn": ("#E8EEF7", "#1E293B"),
    "neutral_btn_hover": ("#D6E1F0", "#334155"),
    "neutral_btn_text": ("#0F172A", "#F1F5F9"),
    "progress_track": ("#E2E8F0", "#1F2937"),
    "progress_fill": ("#2563EB", "#3B82F6"),
    "input_bg": ("#F8FAFF", "#0D1422"),
    "tab_bg": ("#E6ECF5", "#111827"),
    "tab_active": ("#FFFFFF", "#1E293B"),
}

SPINNER_FRAMES = ("◐", "◓", "◑", "◒")


def load_brand_logo(ctk_module, size: tuple[int, int] = (32, 32)):
    """Load crisp HiDPI CTkImage for header branding without raising on missing assets."""
    if Image is None:
        return None
    try:
        from app_paths import get_logo_path
        logo_path = get_logo_path()
        if not os.path.isfile(logo_path):
            return None
        pil_img = Image.open(logo_path).convert("RGBA")
        return ctk_module.CTkImage(light_image=pil_img, dark_image=pil_img, size=size)
    except Exception:
        return None


def load_mascot_image(ctk_module, size: tuple[int, int] = (116, 116), badge: bool = False):
    """Load crisp HiDPI CTkImage for the chibi anime mascot (full-body or circular badge)."""
    if Image is None:
        return None
    try:
        from app_paths import get_mascot_badge_path, get_mascot_path
        img_path = get_mascot_badge_path() if badge else get_mascot_path()
        if not os.path.isfile(img_path):
            return None
        pil_img = Image.open(img_path).convert("RGBA")
        return ctk_module.CTkImage(light_image=pil_img, dark_image=pil_img, size=size)
    except Exception:
        return None


def _synthesize_chime_wav(notes: list[tuple[float, float, float]], sample_rate: int = 22050) -> bytes:
    """
    Generate a soft, pleasant sine-bell WAV byte buffer in memory.
    notes: list of (frequency_hz, duration_sec, volume_0_to_1)
    """
    frames = bytearray()
    for freq, dur, vol in notes:
        total_samples = max(1, int(sample_rate * dur))
        attack = max(1, int(sample_rate * 0.008))
        for i in range(total_samples):
            t = i / sample_rate
            fade_in = min(1.0, i / attack)
            decay = math.exp(-t * (15.0 / max(0.06, dur)))
            sample = (
                0.82 * math.sin(2.0 * math.pi * freq * t)
                + 0.18 * math.sin(2.0 * math.pi * (freq * 2.0) * t)
            )
            amp = int(32767 * vol * fade_in * decay * sample)
            amp = max(-32768, min(32767, amp))
            frames += struct.pack("<h", amp)

    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(frames))
    return buf.getvalue()


class SoundFX:
    """Non-blocking toggleable soft UI chimes for Linux (PipeWire/PulseAudio/ALSA/FFplay)."""

    _cache: dict[str, bytes] = {}
    _file_cache: dict[str, str] = {}
    _linux_player: list[str] | None = None
    _player_checked: bool = False
    enabled: bool = True

    @classmethod
    def set_enabled(cls, value: bool):
        cls.enabled = bool(value)

    @classmethod
    def _ensure_cache(cls):
        if cls._cache:
            return
        specs = {
            "click": [(783.99, 0.05, 0.10)],
            "popup": [(587.33, 0.065, 0.12), (880.0, 0.12, 0.12)],
            "start": [(523.25, 0.06, 0.13), (659.25, 0.06, 0.13), (1046.50, 0.16, 0.14)],
            "pause": [(523.25, 0.07, 0.11), (392.00, 0.13, 0.11)],
            "resume": [(440.00, 0.06, 0.12), (659.25, 0.06, 0.12), (880.00, 0.14, 0.13)],
            "merging": [(659.25, 0.06, 0.11), (783.99, 0.12, 0.11)],
            "complete": [
                (523.25, 0.07, 0.13),
                (659.25, 0.07, 0.14),
                (783.99, 0.07, 0.14),
                (1046.50, 0.24, 0.16),
            ],
            "error": [(329.63, 0.09, 0.12), (246.94, 0.17, 0.12)],
        }
        for name, notes in specs.items():
            cls._cache[name] = _synthesize_chime_wav(notes)

    @classmethod
    def _detect_linux_player(cls) -> list[str] | None:
        if cls._player_checked:
            return cls._linux_player
        cls._player_checked = True
        for cmd in (
            ["pw-play"],
            ["paplay"],
            ["aplay", "-q"],
            ["ffplay", "-nodisp", "-autoexit", "-loglevel", "quiet"],
        ):
            exe = shutil.which(cmd[0])
            if exe:
                cls._linux_player = [exe, *cmd[1:]]
                break
        return cls._linux_player

    @classmethod
    def _ensure_wav_file(cls, name: str) -> str | None:
        cached = cls._file_cache.get(name)
        if cached and os.path.isfile(cached):
            return cached
        cls._ensure_cache()
        wav_data = cls._cache.get(name)
        if not wav_data:
            return None
        try:
            uid = getattr(os, "getuid", lambda: 0)()
            sfx_dir = os.path.join(tempfile.gettempdir(), f"ilham_dm_sfx_{uid}")
            os.makedirs(sfx_dir, exist_ok=True)
            path = os.path.join(sfx_dir, f"{name}.wav")
            if not os.path.isfile(path) or os.path.getsize(path) != len(wav_data):
                with open(path, "wb") as f:
                    f.write(wav_data)
            cls._file_cache[name] = path
            return path
        except Exception:
            return None

    @classmethod
    def play(cls, name: str):
        if not cls.enabled:
            return
        if sys.platform.startswith("win") and winsound is not None:
            try:
                cls._ensure_cache()
                wav_data = cls._cache.get(name)
                if wav_data:
                    winsound.PlaySound(wav_data, winsound.SND_MEMORY | winsound.SND_ASYNC)
            except Exception:
                pass
            return

        player = cls._detect_linux_player()
        if not player:
            return
        wav_path = cls._ensure_wav_file(name)
        if not wav_path:
            return
        try:
            subprocess.Popen(
                [*player, wav_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except Exception:
            pass


def animate_fade_in(window, duration_ms: int = 160, steps: int = 8):
    """Smoothly fade a Tk/CTk window from transparent to opaque when WM supports alpha."""
    try:
        window.attributes("-alpha", 0.08)
    except Exception:
        return

    delay = max(12, int(duration_ms / max(1, steps)))
    gen = getattr(window, "_fade_gen", 0) + 1
    window._fade_gen = gen

    def _step(idx: int):
        try:
            if not window.winfo_exists() or getattr(window, "_fade_gen", 0) != gen:
                return
            progress = min(1.0, idx / max(1, steps))
            eased = 1.0 - (1.0 - progress) ** 3
            window.attributes("-alpha", 0.08 + 0.92 * eased)
            if idx < steps:
                window.after(delay, _step, idx + 1)
        except Exception:
            try:
                window.attributes("-alpha", 1.0)
            except Exception:
                pass

    try:
        window.after(10, _step, 1)
    except Exception:
        try:
            window.attributes("-alpha", 1.0)
        except Exception:
            pass


def flash_widget_border(widget, flash_color, rest_color, duration_ms: int = 950):
    """Briefly highlight a card border, then restore its resting border color."""
    try:
        if not widget.winfo_exists():
            return
        gen = getattr(widget, "_border_flash_gen", 0) + 1
        widget._border_flash_gen = gen
        widget.configure(border_color=flash_color, border_width=2)

        def _restore():
            try:
                if widget.winfo_exists() and getattr(widget, "_border_flash_gen", 0) == gen:
                    widget.configure(border_color=rest_color, border_width=1)
            except Exception:
                pass

        widget.after(duration_ms, _restore)
    except Exception:
        pass


def bind_card_hover(card, hover_color, rest_color):
    """Highlight card border gently on hover without child-widget leave flicker."""
    def _on_enter(_event=None):
        try:
            if card.winfo_exists():
                card.configure(border_color=hover_color)
        except Exception:
            pass

    def _on_leave(event=None):
        try:
            if not card.winfo_exists():
                return
            if event is not None:
                rx, ry = card.winfo_rootx(), card.winfo_rooty()
                w, h = card.winfo_width(), card.winfo_height()
                if rx <= event.x_root <= rx + w and ry <= event.y_root <= ry + h:
                    return
            card.configure(border_color=rest_color)
        except Exception:
            pass

    try:
        card.bind("<Enter>", _on_enter, add="+")
        card.bind("<Leave>", _on_leave, add="+")
    except Exception:
        pass


class SmoothProgressController:
    """Smoothly ease a CTkProgressBar toward incoming target values."""

    def __init__(self, widget, progress_bar, initial: float = 0.0):
        self.widget = widget
        self.progress_bar = progress_bar
        self.current = max(0.0, min(1.0, float(initial)))
        self.target = self.current
        self._after_id = None

    def set_target(self, fraction: float, immediate: bool = False):
        target = max(0.0, min(1.0, float(fraction)))
        self.target = target
        if immediate or abs(target - self.current) < 0.004:
            self._cancel_loop()
            self.current = target
            self._apply(target)
            return
        if self._after_id is None:
            self._schedule_tick()

    def _apply(self, value: float):
        try:
            if self.widget.winfo_exists():
                self.progress_bar.set(value)
        except Exception:
            pass

    def _cancel_loop(self):
        if self._after_id is not None:
            try:
                self.widget.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _schedule_tick(self):
        try:
            if self.widget.winfo_exists():
                self._after_id = self.widget.after(22, self._tick)
        except Exception:
            self._after_id = None

    def _tick(self):
        self._after_id = None
        try:
            if not self.widget.winfo_exists():
                return
        except Exception:
            return
        diff = self.target - self.current
        if abs(diff) <= 0.004:
            self.current = self.target
            self._apply(self.current)
            return
        self.current += diff * 0.34
        self._apply(self.current)
        self._schedule_tick()
