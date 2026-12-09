"""
Friday Settings Window — macOS Split-Pane Standalone Architecture (Polished & Soft Edition)
Provides a dedicated, ultra-smooth Apple-style settings interface for configuring Friday's subsystems.
Features smooth animated toggle switches, custom soft sliders, focus-ring entries, and live hot-reloading.
"""

import os
import sys
import json
import time
import math
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from typing import Optional, Callable, Dict, Any

from config import load_config, save_config, DEFAULT_CONFIG

try:
    from island_style import AppleEyesEngine
except ImportError:
    try:
        from App.island_style import AppleEyesEngine
    except ImportError:
        AppleEyesEngine = None

# Soft, Refined Apple Dark Mode Palette
THEME = {
    "bg_main": "#121214",           # Deep obsidian background
    "bg_sidebar": "#18181C",        # Soft dark sidebar
    "bg_card": "#212126",           # Elevated card surface
    "bg_card_inner": "#1C1C21",     # Sub-card inner background
    "border_card": "#2E2E35",       # Soft hairline border
    "border_focus": "#0A84FF",      # Apple accent focus ring
    "text_primary": "#FFFFFF",      # High-contrast readable white
    "text_secondary": "#A0A0A7",    # Softer secondary body
    "text_muted": "#6A6A72",        # Muted hints and labels
    "accent_blue": "#0A84FF",       # Apple system blue
    "accent_green": "#30D158",      # Apple vibrant green
    "accent_red": "#FF453A",        # Apple system red
    "accent_orange": "#FF9F0A",     # Warm amber
    "accent_purple": "#BF5AF2",     # Royal purple
    "btn_secondary": "#2C2C33",     # Card button fill
    "btn_secondary_hover": "#383842",# Hover state
    "entry_bg": "#18181C",          # Input text fill
    "entry_border": "#34343C",      # Input border
    "track_bg": "#2C2C32",          # Slider track background
}


def blend_color(c1: str, c2: str, t: float) -> str:
    """Linearly interpolates between two hex colors."""
    t = max(0.0, min(1.0, t))
    r1, g1, b1 = int(c1[1:3], 16), int(c1[3:5], 16), int(c1[5:7], 16)
    r2, g2, b2 = int(c2[1:3], 16), int(c2[3:5], 16), int(c2[5:7], 16)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return f"#{r:02x}{g:02x}{b:02x}"


class AppleToggle(tk.Canvas):
    """
    Animated Apple-Style Pill Toggle Switch.
    Features 60 FPS smooth cubic ease-out knob animation and color blending.
    """
    def __init__(self, parent, variable: tk.BooleanVar, command: Optional[Callable[[bool], None]] = None,
                 width=46, height=26, active_color=THEME["accent_green"], inactive_color="#393940", bg=THEME["bg_card"]):
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, cursor="hand2")
        self.var = variable
        self.command = command
        self.w = width
        self.h = height
        self.r = height / 2.0
        self.active_color = active_color
        self.inactive_color = inactive_color
        self.card_bg = bg

        # Animation state (0.0 = fully OFF, 1.0 = fully ON)
        self.progress = 1.0 if bool(variable.get()) else 0.0
        self._animating = False
        self._hover = False

        self.bind("<Button-1>", self._on_click)
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.draw()

    def _set_hover(self, h: bool):
        self._hover = h
        self.draw()

    def _on_click(self, event=None):
        new_val = not self.var.get()
        self.var.set(new_val)
        self.draw()
        self._animate_to(1.0 if new_val else 0.0)
        if self.command:
            try:
                self.command(new_val)
            except Exception:
                pass

    def _animate_to(self, target: float):
        self._animating = True
        start_val = self.progress
        start_t = time.perf_counter()
        dur = 0.14  # 140ms snappy Apple glide

        def _step():
            elapsed = time.perf_counter() - start_t
            t = min(1.0, elapsed / dur)
            # Smooth cubic ease-out
            ease = 1.0 - math.pow(1.0 - t, 3)
            self.progress = start_val + (target - start_val) * ease
            self.draw()
            if t < 1.0:
                self.after(14, _step)
            else:
                self.progress = target
                self._animating = False
                self.draw()

        _step()

    def draw(self):
        self.delete("all")
        # Interpolated fill color
        fill_col = blend_color(self.inactive_color, self.active_color, self.progress)
        border_col = blend_color("#464650", "#28A745", self.progress) if not self._hover else blend_color("#5A5A66", "#34D399", self.progress)

        # Smooth rounded pill capsule body with hairline border
        self.create_arc(0, 0, self.h, self.h, start=90, extent=180, fill=fill_col, outline=border_col, width=1.0)
        self.create_arc(self.w - self.h, 0, self.w, self.h, start=270, extent=180, fill=fill_col, outline=border_col, width=1.0)
        self.create_rectangle(self.r, 0, self.w - self.r, self.h, fill=fill_col, outline=fill_col)
        # Top and bottom hairline borders
        self.create_line(self.r, 0, self.w - self.r, 0, fill=border_col, width=1.0)
        self.create_line(self.r, self.h - 1, self.w - self.r, self.h - 1, fill=border_col, width=1.0)

        # Interpolated knob position with soft ease
        knob_r = self.r - 2.5
        min_kx = self.r
        max_kx = self.w - self.r
        kx = min_kx + (max_kx - min_kx) * self.progress
        ky = self.r

        # Subtle knob drop shadow
        self.create_oval(kx - knob_r, ky - knob_r + 1.2, kx + knob_r, ky + knob_r + 1.2, fill="#101012", outline="")
        # White circular knob with crisp anti-aliased border
        self.create_oval(kx - knob_r, ky - knob_r, kx + knob_r, ky + knob_r, fill="#FFFFFF", outline="#E8E8ED", width=0.8)


class AppleSlider(tk.Canvas):
    """
    Custom Soft Slider with Rounded Pill Track, Glowing Active Bar, and Hover Ring.
    Replaces blocky native Tkinter Scale widgets with responsive macOS glide aesthetics.
    """
    def __init__(self, parent, variable, from_: float, to: float, resolution: float = 1.0,
                 width=140, height=24, active_color=THEME["accent_blue"], bg=THEME["bg_card"],
                 on_change: Optional[Callable[[float], None]] = None):
        super().__init__(parent, width=width, height=height, bg=bg, highlightthickness=0, cursor="hand2")
        self.var = variable
        self.min_val = float(from_)
        self.max_val = float(to)
        self.res = resolution
        self.w = width
        self.h = height
        self.active_color = active_color
        self.card_bg = bg
        self.on_change = on_change

        self.padding_x = 10.0
        self.track_h = 5.0
        self.knob_r = 7.5
        self._hover = False
        self._dragging = False

        self.bind("<Button-1>", self._on_press)
        self.bind("<B1-Motion>", self._on_drag)
        self.bind("<ButtonRelease-1>", self._on_release)
        self.bind("<Enter>", lambda e: self._set_hover(True))
        self.bind("<Leave>", lambda e: self._set_hover(False))
        self.bind("<MouseWheel>", self._on_wheel)
        self.draw()

    def _set_hover(self, h: bool):
        self._hover = h
        self.draw()

    def _on_press(self, event):
        self._dragging = True
        self._on_drag(event)

    def _on_release(self, event):
        self._dragging = False
        self.draw()

    def _get_val_ratio(self) -> float:
        val = float(self.var.get())
        if self.max_val == self.min_val:
            return 0.0
        return max(0.0, min(1.0, (val - self.min_val) / (self.max_val - self.min_val)))

    def _set_val_from_ratio(self, ratio: float):
        ratio = max(0.0, min(1.0, ratio))
        raw_val = self.min_val + (self.max_val - self.min_val) * ratio
        steps = round((raw_val - self.min_val) / self.res)
        val = self.min_val + steps * self.res
        val = round(val, 2)
        if isinstance(self.var, tk.IntVar):
            self.var.set(int(val))
        else:
            self.var.set(val)
        self.draw()
        if self.on_change:
            try:
                self.on_change(val)
            except Exception:
                pass

    def _on_drag(self, event):
        usable_w = self.w - 2.0 * self.padding_x
        ratio = (event.x - self.padding_x) / usable_w
        self._set_val_from_ratio(ratio)

    def _on_wheel(self, event):
        delta = self.res if event.delta > 0 else -self.res
        cur = float(self.var.get())
        new_val = max(self.min_val, min(self.max_val, cur + delta))
        if isinstance(self.var, tk.IntVar):
            self.var.set(int(new_val))
        else:
            self.var.set(round(new_val, 2))
        self.draw()
        if self.on_change:
            try:
                self.on_change(new_val)
            except Exception:
                pass

    def draw(self):
        self.delete("all")
        cy = self.h / 2.0
        t_top = cy - self.track_h / 2.0
        t_bot = cy + self.track_h / 2.0
        left_x = self.padding_x
        right_x = self.w - self.padding_x

        # Inactive background track (soft rounded pill)
        track_bg = THEME["track_bg"] if not self._hover else "#363640"
        self.create_rectangle(left_x, t_top, right_x, t_bot, fill=track_bg, outline="")
        self.create_oval(left_x - self.track_h/2.0, t_top, left_x + self.track_h/2.0, t_bot, fill=track_bg, outline="")
        self.create_oval(right_x - self.track_h/2.0, t_top, right_x + self.track_h/2.0, t_bot, fill=track_bg, outline="")

        # Active glowing progress track
        ratio = self._get_val_ratio()
        usable_w = right_x - left_x
        kx = left_x + usable_w * ratio

        active_fill = self.active_color
        if kx > left_x:
            self.create_rectangle(left_x, t_top, kx, t_bot, fill=active_fill, outline="")
            self.create_oval(left_x - self.track_h/2.0, t_top, left_x + self.track_h/2.0, t_bot, fill=active_fill, outline="")

        # Knob radius expands on hover or drag
        cur_r = self.knob_r + (1.2 if (self._hover or self._dragging) else 0.0)

        # Subtle knob drop shadow
        self.create_oval(kx - cur_r, cy - cur_r + 1.2, kx + cur_r, cy + cur_r + 1.2, fill="#101012", outline="")

        # Halo outline and white circular knob
        halo_outline = self.active_color if (self._hover or self._dragging) else "#E5E5EA"
        halo_width = 1.4 if (self._hover or self._dragging) else 0.8
        self.create_oval(kx - cur_r, cy - cur_r, kx + cur_r, cy + cur_r, fill="#FFFFFF", outline=halo_outline, width=halo_width)


class SettingsWindow:
    """
    Dedicated Standalone Settings Window for Friday.
    macOS Split-Pane Architecture: Left sidebar categories, Right card content panel.
    """
    _instance: Optional['SettingsWindow'] = None

    @classmethod
    def open_or_focus(cls, parent: Optional[tk.Misc] = None, on_save_callback: Optional[Callable[[Dict[str, Any]], None]] = None, initial_category: Optional[str] = None) -> 'SettingsWindow':
        """Opens the Settings Window, or brings the existing instance to the front."""
        if cls._instance is not None:
            try:
                if cls._instance.window.winfo_exists():
                    cls._instance.window.deiconify()
                    cls._instance.window.lift()
                    cls._instance.window.focus_force()
                    if initial_category:
                        cls._instance._select_category(initial_category)
                    return cls._instance
            except Exception:
                pass
            cls._instance = None

        inst = cls(parent=parent, on_save_callback=on_save_callback, initial_category=initial_category or "audio")
        cls._instance = inst
        return inst

    def __init__(self, parent: Optional[tk.Misc] = None, on_save_callback: Optional[Callable[[Dict[str, Any]], None]] = None, initial_category: str = "audio"):
        self.parent = parent
        self.on_save_callback = on_save_callback
        self.cfg = load_config()

        # Create window: Toplevel if running under Island mainloop, else Tk
        if parent is not None:
            self.window = tk.Toplevel(parent)
        else:
            self.window = tk.Tk()

        self.window.title("Friday Settings — BruceB AI System")
        self.window.geometry("830x620")
        self.window.minsize(780, 540)
        self.window.configure(bg=THEME["bg_main"])

        # Enable Windows 10/11 Dark Titlebar
        self._apply_dark_titlebar()

        # Apply dark ttk scrollbar styling
        self._setup_ttk_styles()

        # Data model variables
        self._init_variables()

        # Sidebar navigation items: (id, label, subtitle)
        self.categories = [
            ("audio", "🎙️ Audio & Voice", "Voice volume, neural speech, microphone & sound"),
            ("permissions", "🛡️ Permissions & Security", "Control what actions Friday is authorized to execute"),
            ("ai", "🧠 AI Intelligence", "Groq Cloud LLM, models & local Ollama"),
            ("telegram", "📱 Telegram Remote", "Bot connection, user authorization & sentinel"),
            ("island", "🎨 Dynamic Island", "Interface styles, accents & eye animations"),
            ("hotkeys", "⌨️ Hotkeys & Shortcuts", "Global summon, hide & window hotkeys"),
            ("battery", "🔋 Battery & Alerts", "Charge protection limits & sound notices"),
            ("system", "🚀 System & Boot", "Windows autostart, background daemon & cache"),
        ]
        self.current_category = initial_category if any(c[0] == initial_category for c in self.categories) else "audio"
        self.sidebar_buttons = {}
        self.sidebar_items = {}
        self.sidebar_indicators = {}

        # Smooth scrolling & preview state
        self._scroll_target = 0.0
        self._scroll_anim_id = None
        self._preview_timer = None
        self._preview_engine = None
        if AppleEyesEngine:
            try:
                self._preview_engine = AppleEyesEngine(
                    accent=self.cfg.get("ui_accent", "#64D2FF"),
                    style=self.cfg.get("eye_style", "cyber")
                )
            except Exception:
                self._preview_engine = None

        # Build UI Structure
        self._build_layout()
        self._select_category(self.current_category)

        # Center on screen
        self._center_window()

        # Keyboard shortcuts: Escape to close, Ctrl+S to save
        self.window.bind("<Escape>", lambda e: self._on_close())
        self.window.bind("<Control-s>", lambda e: self._save_changes())
        self.window.bind("<Control-S>", lambda e: self._save_changes())

        self.window.protocol("WM_DELETE_WINDOW", self._on_close)

    def _setup_ttk_styles(self):
        try:
            style = ttk.Style()
            style.theme_use("clam")
            style.configure(
                "Dark.Vertical.TScrollbar",
                background="#2C2C32",
                troughcolor=THEME["bg_main"],
                bordercolor=THEME["bg_main"],
                arrowcolor=THEME["text_muted"],
                lightcolor="#2C2C32",
                darkcolor="#2C2C32",
                gripcount=0
            )
            style.map("Dark.Vertical.TScrollbar", background=[("active", "#3A3A42")])
            style.configure(
                "TCombobox",
                fieldbackground=THEME["entry_bg"],
                background=THEME["btn_secondary"],
                foreground=THEME["text_primary"],
                arrowcolor=THEME["text_secondary"],
                bordercolor=THEME["entry_border"]
            )
        except Exception:
            pass

    def _apply_dark_titlebar(self):
        """Enables Windows 10/11 immersive dark mode on the window frame."""
        if sys.platform == "win32":
            try:
                self.window.update_idletasks()
                import ctypes
                hwnd = ctypes.windll.user32.GetParent(self.window.winfo_id())
                if hwnd == 0:
                    hwnd = self.window.winfo_id()
                DWMWA_USE_IMMERSIVE_DARK_MODE = 20
                ctypes.windll.dwmapi.DwmSetWindowAttribute(
                    hwnd, DWMWA_USE_IMMERSIVE_DARK_MODE,
                    ctypes.byref(ctypes.c_int(1)), ctypes.sizeof(ctypes.c_int)
                )
            except Exception:
                pass

    def _center_window(self):
        self.window.update_idletasks()
        w = self.window.winfo_width()
        h = self.window.winfo_height()
        sw = self.window.winfo_screenwidth()
        sh = self.window.winfo_screenheight()
        x = max(0, int((sw - w) / 2))
        y = max(0, int((sh - h) / 2) - 30)
        self.window.geometry(f"{w}x{h}+{x}+{y}")

    def _init_variables(self):
        c = self.cfg
        alerts = c.get("alerts", {})

        # Audio
        self.v_sound_enabled = tk.BooleanVar(value=c.get("sound_enabled", False))
        self.v_tts_enabled = tk.BooleanVar(value=c.get("tts_enabled", True))
        self.v_voice_rate = tk.DoubleVar(value=c.get("voice_rate", 1.05))
        self.v_voice_volume = tk.IntVar(value=c.get("voice_volume", 100))
        self.v_active_hearing = tk.BooleanVar(value=c.get("active_hearing", True))
        self.v_mute_during_music = tk.BooleanVar(value=c.get("mute_during_music", True))
        self.v_mic_device = tk.StringVar(value=c.get("mic_device", "Default Microphone"))

        # Permissions & Action Authorizations
        perms = c.get("permissions", {})
        self.v_perm_app_launch = tk.BooleanVar(value=perms.get("allow_app_launch", True))
        self.v_perm_app_close = tk.BooleanVar(value=perms.get("allow_app_close", True))
        self.v_perm_typing = tk.BooleanVar(value=perms.get("allow_typing", True))
        self.v_perm_whatsapp = tk.BooleanVar(value=perms.get("allow_whatsapp", True))
        self.v_perm_system_power = tk.BooleanVar(value=perms.get("allow_system_power", True))
        self.v_perm_volume_control = tk.BooleanVar(value=perms.get("allow_volume_control", True))
        self.v_perm_file_access = tk.BooleanVar(value=perms.get("allow_file_access", True))
        self.v_perm_file_send = tk.BooleanVar(value=perms.get("allow_file_send", True))
        self.v_perm_spotify = tk.BooleanVar(value=perms.get("allow_spotify", True))
        self.v_perm_screen_vision = tk.BooleanVar(value=perms.get("allow_screen_vision", True))
        self.v_perm_camera = tk.BooleanVar(value=perms.get("allow_camera", True))

        # Biometric Face Lock
        self.v_face_lock_enabled = tk.BooleanVar(value=c.get("face_lock_enabled", False))

        # AI
        self.v_groq_enabled = tk.BooleanVar(value=c.get("groq_enabled", True))
        self.v_groq_api_key = tk.StringVar(value=c.get("groq_api_key", ""))
        self.v_groq_model = tk.StringVar(value=c.get("groq_model", "qwen/qwen3.8-27b"))
        self.v_local_ai_enabled = tk.BooleanVar(value=c.get("local_ai_enabled", False))
        self.v_local_ai_model = tk.StringVar(value=c.get("local_ai_model", "llama3.2:3b"))
        self.v_local_ai_host = tk.StringVar(value=c.get("local_ai_host", "http://localhost:11434"))

        # Telegram
        self.v_telegram_enabled = tk.BooleanVar(value=c.get("telegram_enabled", True))
        self.v_telegram_bot_token = tk.StringVar(value=c.get("telegram_bot_token", ""))
        self.v_telegram_user_id = tk.StringVar(value=str(c.get("telegram_allowed_user_id", "")))
        self.v_sentinel_active = tk.BooleanVar(value=True)

        # Email Brief (Gmail only)
        self.v_email_enabled = tk.BooleanVar(value=c.get("email_enabled", False))
        self.v_email_address = tk.StringVar(value=c.get("email_address", ""))
        self.v_email_app_password = tk.StringVar(value=c.get("email_app_password", ""))
        self.v_google_calendar_ics_url = tk.StringVar(value=c.get("google_calendar_ics_url", ""))

        # Island & Appearance
        self.v_ui_style = tk.StringVar(value=c.get("ui_style", "apple"))
        self.v_ui_accent = tk.StringVar(value=c.get("ui_accent", "#64D2FF"))
        self.v_ui_eye_scale = tk.DoubleVar(value=c.get("ui_eye_scale", 1.0))
        self.v_eye_style = tk.StringVar(value=c.get("eye_style", "cyber"))
        self.v_auto_sleep_sec = tk.IntVar(value=c.get("aura_auto_sleep_seconds", 60))
        self.v_reduced_motion = tk.BooleanVar(value=c.get("aura_reduced_motion", False))
        self.v_fixed_size = tk.BooleanVar(value=c.get("fixed_size", True))

        # Hotkeys
        self.v_hotkey_prompt = tk.StringVar(value=c.get("hotkey_prompt", "Ctrl+Shift+Space"))
        self.v_hotkey_toggle = tk.StringVar(value=c.get("hotkey_toggle", "Ctrl+Shift+H"))
        self.v_hotkey_settings = tk.StringVar(value=c.get("hotkey_settings", "Ctrl+Shift+S"))

        # Battery & Alerts
        self.v_battery_low = tk.IntVar(value=alerts.get("battery_low_pct", 20))
        self.v_battery_crit = tk.IntVar(value=alerts.get("battery_critical_pct", 10))
        self.v_charge_protection = tk.BooleanVar(value=c.get("charge_protection_enabled", True))
        self.v_charger_alerts = tk.BooleanVar(value=alerts.get("charger_alerts", True))
        self.v_quiet_hours = tk.StringVar(value=alerts.get("quiet_hours", "23:30-07:00"))

        # Boot & System
        self.v_startup_enabled = tk.BooleanVar(value=False)
        try:
            import startup
            self.v_startup_enabled.set(startup.is_startup_enabled())
        except Exception:
            pass
        self.v_app_awareness = tk.BooleanVar(value=c.get("app_awareness_enabled", True))
        self.v_clipboard_history = tk.BooleanVar(value=c.get("clipboard_history_enabled", True))

    def _build_layout(self):
        # Main split container: Left Sidebar (width 236) & Right Content
        self.paned = tk.Frame(self.window, bg=THEME["bg_main"])
        self.paned.pack(fill="both", expand=True)

        # 1. Left Sidebar
        self.sidebar_frame = tk.Frame(self.paned, bg=THEME["bg_sidebar"], width=236)
        self.sidebar_frame.pack(side="left", fill="y", padx=0, pady=0)
        self.sidebar_frame.pack_propagate(False)

        # Subtle vertical separator border
        tk.Frame(self.paned, bg=THEME["border_card"], width=1).pack(side="left", fill="y")

        # Header Badge in Sidebar
        sb_header = tk.Frame(self.sidebar_frame, bg=THEME["bg_sidebar"])
        sb_header.pack(fill="x", padx=18, pady=(20, 12))
        tk.Label(sb_header, text="FRIDAY AI", font=("Segoe UI Variable", 12, "bold"),
                 fg=THEME["text_primary"], bg=THEME["bg_sidebar"]).pack(anchor="w")
        tk.Label(sb_header, text="BruceB System Preferences", font=("Segoe UI", 8),
                 fg=THEME["text_muted"], bg=THEME["bg_sidebar"]).pack(anchor="w")

        # Live search bar in sidebar
        self.search_frame = tk.Frame(self.sidebar_frame, bg=THEME["entry_bg"], highlightbackground=THEME["entry_border"], highlightthickness=1)
        self.search_frame.pack(fill="x", padx=14, pady=(0, 12))

        tk.Label(self.search_frame, text="🔍", font=("Segoe UI Emoji", 8), bg=THEME["entry_bg"], fg=THEME["text_muted"]).pack(side="left", padx=(8, 2))
        self.v_search = tk.StringVar()
        self.v_search.trace_add("write", self._on_filter_search)
        self.ent_search = tk.Entry(
            self.search_frame, textvariable=self.v_search, font=("Segoe UI", 8),
            bg=THEME["entry_bg"], fg=THEME["text_primary"], insertbackground="#FFFFFF",
            relief="flat", bd=0
        )
        self.ent_search.pack(side="left", fill="x", expand=True, ipady=4, padx=(0, 2))

        # Focus ring border for search box
        self.ent_search.bind("<FocusIn>", lambda e: self.search_frame.configure(highlightbackground=THEME["border_focus"]))
        self.ent_search.bind("<FocusOut>", lambda e: self.search_frame.configure(highlightbackground=THEME["entry_border"]))

        # One-click clear search button
        self.btn_clear_search = tk.Label(
            self.search_frame, text="✕", font=("Segoe UI Semibold", 8),
            bg=THEME["entry_bg"], fg=THEME["text_muted"], cursor="hand2", padx=6
        )
        self.btn_clear_search.bind("<Button-1>", lambda e: self.v_search.set(""))
        self.btn_clear_search.bind("<Enter>", lambda e: self.btn_clear_search.configure(fg="#FFFFFF"))
        self.btn_clear_search.bind("<Leave>", lambda e: self.btn_clear_search.configure(fg=THEME["text_muted"]))

        # Category Buttons List
        self.nav_container = tk.Frame(self.sidebar_frame, bg=THEME["bg_sidebar"])
        self.nav_container.pack(fill="both", expand=True, padx=10)

        for cat in self.categories:
            cat_id = cat[0]
            cat_label = cat[1]
            item_frame = tk.Frame(self.nav_container, bg=THEME["bg_sidebar"], cursor="hand2")
            item_frame.pack(fill="x", pady=2)

            # Left 3px indicator pill for active category
            indicator = tk.Frame(item_frame, bg=THEME["bg_sidebar"], width=3)
            indicator.pack(side="left", fill="y")

            btn = tk.Label(
                item_frame, text=f"  {cat_label}", font=("Segoe UI Semibold", 9),
                anchor="w", fg=THEME["text_secondary"], bg=THEME["bg_sidebar"],
                padx=8, pady=8, cursor="hand2"
            )
            btn.pack(side="left", fill="x", expand=True)

            # Bindings for smooth hover and selection
            for w in (item_frame, btn):
                w.bind("<Button-1>", lambda e, cid=cat_id: self._select_category(cid))
                w.bind("<Enter>", lambda e, cid=cat_id: self._on_nav_hover(cid, True))
                w.bind("<Leave>", lambda e, cid=cat_id: self._on_nav_hover(cid, False))

            self.sidebar_buttons[cat_id] = btn
            self.sidebar_items[cat_id] = item_frame
            self.sidebar_indicators[cat_id] = indicator

        # Sidebar Footer: Friday Status
        sb_footer = tk.Frame(self.sidebar_frame, bg=THEME["bg_sidebar"])
        sb_footer.pack(fill="x", side="bottom", padx=16, pady=16)
        tk.Label(sb_footer, text="● Connected & Active", font=("Segoe UI", 8, "bold"),
                 fg=THEME["accent_green"], bg=THEME["bg_sidebar"]).pack(anchor="w")
        tk.Label(sb_footer, text="v4.2.0 • Dynamic Island", font=("Segoe UI", 7),
                 fg=THEME["text_muted"], bg=THEME["bg_sidebar"]).pack(anchor="w")

        # 2. Right Content Panel
        self.content_container = tk.Frame(self.paned, bg=THEME["bg_main"])
        self.content_container.pack(side="right", fill="both", expand=True)

        # Content Header with subtle bottom divider
        self.header_frame = tk.Frame(self.content_container, bg=THEME["bg_main"])
        self.header_frame.pack(fill="x", padx=30, pady=(22, 10))

        self.lbl_cat_title = tk.Label(self.header_frame, text="", font=("Segoe UI Variable", 16, "bold"),
                                      fg=THEME["text_primary"], bg=THEME["bg_main"])
        self.lbl_cat_title.pack(anchor="w")
        self.lbl_cat_sub = tk.Label(self.header_frame, text="", font=("Segoe UI", 8),
                                    fg=THEME["text_secondary"], bg=THEME["bg_main"])
        self.lbl_cat_sub.pack(anchor="w")

        # Scrollable content frame for cards
        self.canvas_scroll = tk.Canvas(self.content_container, bg=THEME["bg_main"], highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(self.content_container, orient="vertical", command=self.canvas_scroll.yview, style="Dark.Vertical.TScrollbar")
        self.cards_frame = tk.Frame(self.canvas_scroll, bg=THEME["bg_main"])

        self.cards_window = self.canvas_scroll.create_window((0, 0), window=self.cards_frame, anchor="nw")
        self.canvas_scroll.configure(yscrollcommand=self.scrollbar.set)

        self.canvas_scroll.pack(side="top", fill="both", expand=True, padx=(30, 8), pady=(0, 10))
        self.scrollbar.pack(side="right", fill="y", in_=self.canvas_scroll)

        self.cards_frame.bind("<Configure>", lambda e: self.canvas_scroll.configure(scrollregion=self.canvas_scroll.bbox("all")))
        self.canvas_scroll.bind("<Configure>", lambda e: self.canvas_scroll.itemconfig(self.cards_window, width=e.width))

        # Mousewheel scroll support
        self.canvas_scroll.bind_all("<MouseWheel>", self._on_mousewheel)

        # 3. Bottom Action Bar
        self.action_bar = tk.Frame(self.content_container, bg=THEME["bg_main"], height=56)
        self.action_bar.pack(side="bottom", fill="x", padx=30, pady=(0, 16))

        # Reset button
        self.btn_reset = tk.Button(
            self.action_bar, text="↺  Reset Defaults", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_secondary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=7, cursor="hand2",
            command=self._reset_defaults
        )
        self.btn_reset.pack(side="left")

        # Custom Voice Commands Manager button
        self.btn_custom_cmds = tk.Button(
            self.action_bar, text="⚡ Custom Commands", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["accent_blue"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=7, cursor="hand2",
            command=self._open_custom_commands
        )
        self.btn_custom_cmds.pack(side="left", padx=(8, 0))

        # Toast status message (soft pill banner)
        self.toast_frame = tk.Frame(self.action_bar, bg=THEME["bg_main"])
        self.toast_frame.pack(side="left", padx=16)
        self.lbl_toast = tk.Label(self.toast_frame, text="", font=("Segoe UI Semibold", 8),
                                  fg=THEME["accent_green"], bg=THEME["bg_main"])
        self.lbl_toast.pack(side="left")

        # Save and Cancel buttons on right
        self.btn_save = tk.Button(
            self.action_bar, text="Save & Apply Changes", font=("Segoe UI Semibold", 9, "bold"),
            bg=THEME["accent_blue"], fg="#FFFFFF", activebackground="#0071E3",
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=18, pady=7, cursor="hand2",
            command=self._save_changes
        )
        self.btn_save.pack(side="right", padx=(8, 0))

        self.btn_cancel = tk.Button(
            self.action_bar, text="Cancel", font=("Segoe UI Semibold", 9),
            bg=THEME["btn_secondary"], fg=THEME["text_secondary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=7, cursor="hand2",
            command=self._on_close
        )
        self.btn_cancel.pack(side="right")

    def _bind_mousewheel_recursive(self, widget):
        """Recursively binds mousewheel event across cards and nested children."""
        try:
            widget.bind("<MouseWheel>", self._on_mousewheel, add="+")
            for child in widget.winfo_children():
                self._bind_mousewheel_recursive(child)
        except Exception:
            pass

    def _on_mousewheel(self, event):
        """Smooth spring-interpolated inertial scrolling across the content frame."""
        try:
            if not hasattr(self, "canvas_scroll") or not self.canvas_scroll.winfo_exists():
                return
            yview = self.canvas_scroll.yview()
            if not yview or len(yview) < 2:
                return
            top, bottom = yview
            span = bottom - top
            if span >= 0.999:
                return  # Entire content fits, no scrolling needed

            # Smooth fractional delta (negative event.delta = scroll down)
            scroll_delta = -1.0 * (event.delta / 120.0) * 0.08

            if self._scroll_anim_id is None:
                self._scroll_target = top

            max_target = max(0.0, 1.0 - span)
            self._scroll_target = max(0.0, min(max_target, self._scroll_target + scroll_delta))
            self._animate_smooth_scroll()
        except Exception:
            pass

    def _animate_smooth_scroll(self):
        """Animates scrolling with high-refresh spring interpolation."""
        try:
            if not hasattr(self, "canvas_scroll") or not self.canvas_scroll.winfo_exists():
                self._scroll_anim_id = None
                return
            top, bottom = self.canvas_scroll.yview()
            diff = self._scroll_target - top
            if abs(diff) < 0.0015:
                self.canvas_scroll.yview_moveto(self._scroll_target)
                self._scroll_anim_id = None
                return

            new_pos = top + diff * 0.38
            self.canvas_scroll.yview_moveto(new_pos)
            self._scroll_anim_id = self.window.after(14, self._animate_smooth_scroll)
        except Exception:
            self._scroll_anim_id = None

    def _on_nav_hover(self, cat_id: str, is_enter: bool):
        if cat_id == self.current_category:
            return
        btn = self.sidebar_buttons.get(cat_id)
        item = self.sidebar_items.get(cat_id)
        if btn and item:
            if is_enter:
                item.configure(bg="#222228")
                btn.configure(bg="#222228", fg="#FFFFFF")
            else:
                item.configure(bg=THEME["bg_sidebar"])
                btn.configure(bg=THEME["bg_sidebar"], fg=THEME["text_secondary"])

    def _select_category(self, cat_id: str):
        self.current_category = cat_id
        sidebar_items = getattr(self, "sidebar_items", {})
        sidebar_indicators = getattr(self, "sidebar_indicators", {})
        for cid, btn in self.sidebar_buttons.items():
            item = sidebar_items.get(cid)
            ind = sidebar_indicators.get(cid)
            if cid == cat_id:
                if ind:
                    ind.configure(bg=THEME["accent_blue"])
                if item:
                    item.configure(bg=THEME["bg_card"])
                btn.configure(bg=THEME["bg_card"], fg="#FFFFFF", font=("Segoe UI Semibold", 9, "bold"))
            else:
                if ind:
                    ind.configure(bg=THEME["bg_sidebar"])
                if item:
                    item.configure(bg=THEME["bg_sidebar"])
                btn.configure(bg=THEME["bg_sidebar"], fg=THEME["text_secondary"], font=("Segoe UI Semibold", 9))

        # Update Header
        info = next((c for c in self.categories if c[0] == cat_id), None)
        if info:
            self.lbl_cat_title.configure(text=info[1])
            self.lbl_cat_sub.configure(text=info[2])

        # Cancel preview timer if switching away
        if hasattr(self, "_preview_timer") and self._preview_timer:
            try:
                self.window.after_cancel(self._preview_timer)
            except Exception:
                pass
            self._preview_timer = None

        # Reset smooth scroll target
        self._scroll_target = 0.0
        if hasattr(self, "_scroll_anim_id") and self._scroll_anim_id:
            try:
                self.window.after_cancel(self._scroll_anim_id)
            except Exception:
                pass
            self._scroll_anim_id = None

        # Render corresponding card panel
        self._render_category_panel(cat_id)
        if hasattr(self, "canvas_scroll") and hasattr(self.canvas_scroll, "yview_moveto"):
            try:
                self.canvas_scroll.yview_moveto(0)
            except Exception:
                pass

        # Recursively bind mousewheel to all elements in cards frame
        if hasattr(self, "cards_frame") and hasattr(self, "window"):
            try:
                self.window.after_idle(lambda: self._bind_mousewheel_recursive(self.cards_frame))
            except Exception:
                pass

    def _on_filter_search(self, *_):
        query = self.v_search.get().strip().lower()
        if hasattr(self, "btn_clear_search"):
            if query:
                self.btn_clear_search.pack(side="right")
            else:
                self.btn_clear_search.pack_forget()
        sidebar_items = getattr(self, "sidebar_items", {})
        category_keywords = {
            "audio": ["volume", "voice", "sound", "tts", "speech", "mic", "hearing", "music", "loudness", "mute", "rate"],
            "permissions": ["permission", "permissions", "security", "allow", "block", "restrict", "action", "actions", "privacy", "control", "access", "authorize", "grant", "policy"],
            "ai": ["groq", "llm", "model", "ollama", "local", "token", "ai", "cloud", "intelligence"],
            "telegram": ["telegram", "bot", "token", "remote", "chat", "mobile", "phone", "sentinel"],
            "island": ["appearance", "style", "accent", "eyes", "motion", "size", "fixed", "island", "theme"],
            "hotkeys": ["hotkey", "shortcut", "key", "press", "summon", "hide", "prompt"],
            "battery": ["battery", "charger", "power", "protect", "percent", "alert", "quiet"],
            "system": ["startup", "boot", "autostart", "windows", "cache", "service", "system"],
        }
        for cat in self.categories:
            cat_id = cat[0]
            cat_label = cat[1]
            cat_sub = cat[2] if len(cat) > 2 else ""
            item = sidebar_items.get(cat_id)
            if not item:
                continue
            kws = category_keywords.get(cat_id, [])
            match = (
                not query or
                query in cat_label.lower() or
                query in cat_sub.lower() or
                any(query in kw for kw in kws)
            )
            if match:
                item.pack(fill="x", pady=2)
            else:
                item.pack_forget()

    # ---------------- UI Card Helpers (Soft & Rounded) ----------------
    def _create_card(self, title: Optional[str] = None) -> tk.Frame:
        wrapper = tk.Frame(self.cards_frame, bg=THEME["bg_main"])
        wrapper.pack(fill="x", pady=(0, 14))

        if title:
            lbl = tk.Label(wrapper, text=title.upper(), font=("Segoe UI Semibold", 8),
                           fg=THEME["text_muted"], bg=THEME["bg_main"])
            lbl.pack(anchor="w", padx=6, pady=(0, 6))

        card = tk.Frame(wrapper, bg=THEME["bg_card"], highlightbackground=THEME["border_card"], highlightthickness=1)
        card.pack(fill="x")
        return card

    def _add_toggle_row(self, card: tk.Frame, title: str, subtitle: str, var: tk.BooleanVar, on_change=None):
        row = tk.Frame(card, bg=THEME["bg_card"])
        row.pack(fill="x", padx=18, pady=11)

        left = tk.Frame(row, bg=THEME["bg_card"])
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, font=("Segoe UI Semibold", 9),
                 fg=THEME["text_primary"], bg=THEME["bg_card"]).pack(anchor="w")
        if subtitle:
            tk.Label(left, text=subtitle, font=("Segoe UI", 8),
                     fg=THEME["text_secondary"], bg=THEME["bg_card"]).pack(anchor="w")

        toggle = AppleToggle(row, variable=var, command=on_change, bg=THEME["bg_card"])
        toggle.pack(side="right")
        return row

    def _add_slider_row(self, card: tk.Frame, title: str, subtitle: str, var, from_: float, to: float, res: float = 1.0, fmt="{:.0f}"):
        row = tk.Frame(card, bg=THEME["bg_card"])
        row.pack(fill="x", padx=18, pady=11)

        left = tk.Frame(row, bg=THEME["bg_card"])
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, font=("Segoe UI Semibold", 9),
                 fg=THEME["text_primary"], bg=THEME["bg_card"]).pack(anchor="w")
        if subtitle:
            tk.Label(left, text=subtitle, font=("Segoe UI", 8),
                     fg=THEME["text_secondary"], bg=THEME["bg_card"]).pack(anchor="w")

        right = tk.Frame(row, bg=THEME["bg_card"])
        right.pack(side="right")

        val_lbl = tk.Label(right, text=fmt.format(var.get()), font=("Segoe UI Semibold", 9, "bold"),
                           fg=THEME["text_primary"], bg=THEME["bg_card"], width=6, anchor="e")
        val_lbl.pack(side="right", padx=(8, 0))

        def _on_slide(val):
            val_lbl.configure(text=fmt.format(float(val)))

        slider = AppleSlider(right, variable=var, from_=from_, to=to, resolution=res,
                             width=140, height=24, active_color=THEME["accent_blue"],
                             bg=THEME["bg_card"], on_change=_on_slide)
        slider.pack(side="right")
        return row

    def _add_entry_row(self, card: tk.Frame, title: str, subtitle: str, var: tk.StringVar, is_secret: bool = False):
        row = tk.Frame(card, bg=THEME["bg_card"])
        row.pack(fill="x", padx=18, pady=11)

        left = tk.Frame(row, bg=THEME["bg_card"])
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, font=("Segoe UI Semibold", 9),
                 fg=THEME["text_primary"], bg=THEME["bg_card"]).pack(anchor="w")
        if subtitle:
            tk.Label(left, text=subtitle, font=("Segoe UI", 8),
                     fg=THEME["text_secondary"], bg=THEME["bg_card"]).pack(anchor="w")

        right = tk.Frame(row, bg=THEME["bg_card"])
        right.pack(side="right")

        entry_container = tk.Frame(right, bg=THEME["entry_bg"], highlightbackground=THEME["entry_border"], highlightthickness=1)
        entry_container.pack(side="left", padx=(0, 4))

        entry = tk.Entry(
            entry_container, textvariable=var, font=("Segoe UI", 9), show="●" if is_secret else "",
            bg=THEME["entry_bg"], fg=THEME["text_primary"], insertbackground="#FFFFFF",
            relief="flat", bd=0, width=24
        )
        entry.pack(side="left", ipady=4, padx=6)

        # Dynamic focus ring
        entry.bind("<FocusIn>", lambda e: entry_container.configure(highlightbackground=THEME["border_focus"]))
        entry.bind("<FocusOut>", lambda e: entry_container.configure(highlightbackground=THEME["entry_border"]))

        if is_secret:
            show_btn = tk.Button(
                right, text="👁", font=("Segoe UI", 8), bg=THEME["btn_secondary"],
                fg=THEME["text_secondary"], activebackground=THEME["btn_secondary_hover"],
                activeforeground="#FFFFFF", relief="flat", bd=0, padx=6, pady=2, cursor="hand2"
            )
            def _toggle_show():
                if entry.cget("show") == "●":
                    entry.configure(show="")
                    show_btn.configure(fg=THEME["accent_blue"])
                else:
                    entry.configure(show="●")
                    show_btn.configure(fg=THEME["text_secondary"])
            show_btn.configure(command=_toggle_show)
            show_btn.pack(side="left")

        return row

    def _add_dropdown_row(self, card: tk.Frame, title: str, subtitle: str, var: tk.StringVar, options: list):
        row = tk.Frame(card, bg=THEME["bg_card"])
        row.pack(fill="x", padx=18, pady=11)

        left = tk.Frame(row, bg=THEME["bg_card"])
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text=title, font=("Segoe UI Semibold", 9),
                 fg=THEME["text_primary"], bg=THEME["bg_card"]).pack(anchor="w")
        if subtitle:
            tk.Label(left, text=subtitle, font=("Segoe UI", 8),
                     fg=THEME["text_secondary"], bg=THEME["bg_card"]).pack(anchor="w")

        right = tk.Frame(row, bg=THEME["bg_card"])
        right.pack(side="right")

        combo = ttk.Combobox(right, textvariable=var, values=options, state="readonly", width=22)
        combo.pack(side="right")
        return row

    def _add_divider(self, card: tk.Frame):
        tk.Frame(card, bg="#28282E", height=1).pack(fill="x", padx=16)

    def _add_voice_volume_row(self, card: tk.Frame):
        """Dedicated high-fidelity Voice Volume row with AppleSlider and quick preset pills."""
        container = tk.Frame(card, bg=THEME["bg_card"])
        container.pack(fill="x", padx=18, pady=11)

        row = tk.Frame(container, bg=THEME["bg_card"])
        row.pack(fill="x")

        left = tk.Frame(row, bg=THEME["bg_card"])
        left.pack(side="left", fill="x", expand=True)
        tk.Label(left, text="Friday Voice Volume", font=("Segoe UI Semibold", 9),
                 fg=THEME["text_primary"], bg=THEME["bg_card"]).pack(anchor="w")
        tk.Label(left, text="Master speech loudness & neural output gain", font=("Segoe UI", 8),
                 fg=THEME["text_secondary"], bg=THEME["bg_card"]).pack(anchor="w")

        right = tk.Frame(row, bg=THEME["bg_card"])
        right.pack(side="right")

        cur_val = int(self.v_voice_volume.get())
        fmt_text = "0% (Muted)" if cur_val == 0 else f"{cur_val}%"
        val_lbl = tk.Label(right, text=fmt_text, font=("Segoe UI Semibold", 9, "bold"),
                           fg=THEME["accent_blue"] if cur_val > 0 else THEME["accent_orange"],
                           bg=THEME["bg_card"], width=10, anchor="e")
        val_lbl.pack(side="right", padx=(8, 0))

        def _sync_volume(new_val):
            v_int = int(round(float(new_val)))
            self.v_voice_volume.set(v_int)
            val_lbl.configure(
                text="0% (Muted)" if v_int == 0 else f"{v_int}%",
                fg=THEME["accent_blue"] if v_int > 0 else THEME["accent_orange"]
            )
            # Live hot-sync to active voice engines
            try:
                from tts_engine import tts_engine
                from voice_cloner import voice_cloner
                tts_engine.set_volume(v_int)
                if voice_cloner:
                    voice_cloner.set_volume(v_int)
            except Exception:
                pass

        slider = AppleSlider(right, variable=self.v_voice_volume, from_=0, to=100, resolution=5,
                             width=140, height=24, active_color=THEME["accent_blue"],
                             bg=THEME["bg_card"], on_change=_sync_volume)
        slider.pack(side="right")

        # Quick preset pills row below slider
        presets_row = tk.Frame(container, bg=THEME["bg_card"])
        presets_row.pack(fill="x", pady=(8, 0))

        tk.Label(presets_row, text="Presets:", font=("Segoe UI", 8),
                 fg=THEME["text_muted"], bg=THEME["bg_card"]).pack(side="left")

        preset_vals = [(0, "Mute"), (30, "30%"), (60, "60%"), (85, "85%"), (100, "100%")]
        for p_val, p_lbl in preset_vals:
            def _make_preset_cb(val=p_val):
                def _cb():
                    self.v_voice_volume.set(val)
                    slider.draw()
                    _sync_volume(val)
                return _cb

            btn = tk.Button(
                presets_row, text=p_lbl, font=("Segoe UI Semibold", 8),
                bg=THEME["btn_secondary"], fg=THEME["text_secondary"],
                activebackground=THEME["btn_secondary_hover"], activeforeground="#FFFFFF",
                relief="flat", bd=0, padx=8, pady=2, cursor="hand2",
                command=_make_preset_cb(p_val)
            )
            btn.pack(side="left", padx=(6, 0))

        return container

    # ---------------- Category Panels ----------------
    def _clear_cards(self):
        for w in self.cards_frame.winfo_children():
            w.destroy()

    def _render_category_panel(self, cat_id: str):
        self._clear_cards()
        getattr(self, f"_render_{cat_id}")()

    # 1. Audio & Voice
    def _render_audio(self):
        c1 = self._create_card("Voice Synthesis (Kokoro af_heart)")
        self._add_toggle_row(c1, "Spoken Voice Output", "Enable Friday neural voice responses", self.v_tts_enabled)
        self._add_divider(c1)
        self._add_slider_row(c1, "Speech Speed Rate", "Pacing multiplier for speech delivery", self.v_voice_rate, 0.8, 1.4, 0.05, "{:.2f}x")
        self._add_divider(c1)
        self._add_voice_volume_row(c1)
        self._add_divider(c1)
        self._add_toggle_row(c1, "Sound Effects (SFX)", "Play subtle UI chimes and notifications", self.v_sound_enabled)

        # Voice testing action row
        test_row = tk.Frame(c1, bg=THEME["bg_card"])
        test_row.pack(fill="x", padx=18, pady=(6, 14))
        btn_test_v = tk.Button(
            test_row, text="🔊 Test Voice Output", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            command=self._action_test_voice
        )
        btn_test_v.pack(side="left")
        self.lbl_voice_status = tk.Label(test_row, text="", font=("Segoe UI", 8), fg=THEME["text_secondary"], bg=THEME["bg_card"])
        self.lbl_voice_status.pack(side="left", padx=12)

        c2 = self._create_card("Microphone & Hearing")
        self._add_toggle_row(c2, "Continuous Active Hearing", "Listen for voice instructions without tapping mic", self.v_active_hearing)
        self._add_divider(c2)
        self._add_toggle_row(c2, "Music Mode Suppression", "Auto-ignore speech while Spotify or YouTube plays", self.v_mute_during_music)
        self._add_divider(c2)

        # Query microphone input devices
        devices = ["Default Input Device"]
        try:
            import sounddevice as sd
            devs = sd.query_devices()
            for i, d in enumerate(devs):
                if d.get("max_input_channels", 0) > 0:
                    devices.append(f"{i}: {d.get('name', 'Mic')[:28]}")
        except Exception:
            pass

        self._add_dropdown_row(c2, "Microphone Device", "Active audio capture hardware", self.v_mic_device, devices)

        # Mic testing action row
        test_m_row = tk.Frame(c2, bg=THEME["bg_card"])
        test_m_row.pack(fill="x", padx=18, pady=(6, 14))
        btn_test_m = tk.Button(
            test_m_row, text="🎙️ Check Microphone Input", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            command=self._action_test_mic
        )
        btn_test_m.pack(side="left")
        self.lbl_mic_status = tk.Label(test_m_row, text="", font=("Segoe UI", 8), fg=THEME["text_secondary"], bg=THEME["bg_card"])
        self.lbl_mic_status.pack(side="left", padx=12)

    # 2. Permissions & Security
    def _render_permissions(self):
        # Quick Batch Actions Card
        c0 = self._create_card("Permissions Master Policies")
        p_row = tk.Frame(c0, bg=THEME["bg_card"])
        p_row.pack(fill="x", padx=18, pady=12)

        def _grant_all():
            for v in (self.v_perm_app_launch, self.v_perm_app_close, self.v_perm_typing,
                      self.v_perm_whatsapp, self.v_perm_system_power, self.v_perm_volume_control,
                      self.v_perm_file_access, self.v_perm_file_send, self.v_perm_spotify,
                      self.v_perm_screen_vision, self.v_perm_camera):
                v.set(True)
            self._render_permissions()

        def _strict_readonly():
            for v in (self.v_perm_app_launch, self.v_perm_app_close, self.v_perm_typing,
                      self.v_perm_whatsapp, self.v_perm_system_power, self.v_perm_volume_control,
                      self.v_perm_file_access, self.v_perm_file_send, self.v_perm_spotify,
                      self.v_perm_screen_vision, self.v_perm_camera):
                v.set(False)
            self._render_permissions()

        btn_all = tk.Button(
            p_row, text="✓ Grant All Permissions", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"],
            activebackground=THEME["btn_secondary_hover"], activeforeground="#FFFFFF",
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2", command=_grant_all
        )
        btn_all.pack(side="left")

        btn_ro = tk.Button(
            p_row, text="🔒 Strict Read-Only Mode", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_secondary"],
            activebackground=THEME["btn_secondary_hover"], activeforeground="#FFFFFF",
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2", command=_strict_readonly
        )
        btn_ro.pack(side="left", padx=10)

        # 1. Application & Desktop Automation
        c1 = self._create_card("Application & Desktop Automation")
        self._add_toggle_row(c1, "App Launching & Switching", "Allow Friday to open, launch, and focus desktop apps", self.v_perm_app_launch)
        self._add_divider(c1)
        self._add_toggle_row(c1, "App Termination & Force Close", "Allow Friday to close apps and terminate active processes", self.v_perm_app_close)
        self._add_divider(c1)
        self._add_toggle_row(c1, "Desktop Keyboard Typing", "Allow Friday to type text directly into active windows and chats", self.v_perm_typing)
        self._add_divider(c1)
        self._add_toggle_row(c1, "WhatsApp Message Sending", "Allow Friday to open chats, type, and send WhatsApp messages", self.v_perm_whatsapp)

        # 2. System Control & Power Management
        c2 = self._create_card("System Control & Power Management")
        self._add_toggle_row(c2, "System Power Management", "Allow Friday to shut down, restart, sleep, or lock your PC", self.v_perm_system_power)
        self._add_divider(c2)
        self._add_toggle_row(c2, "Master Volume Control", "Allow Friday to adjust or mute system audio volume", self.v_perm_volume_control)

        # 3. Files & Remote Transfers
        c3 = self._create_card("Files & Remote Transfers")
        self._add_toggle_row(c3, "Local File Opening & Search", "Allow Friday to search indexed files and open local documents", self.v_perm_file_access)
        self._add_divider(c3)
        self._add_toggle_row(c3, "Remote File Transfers (Telegram)", "Allow Friday to send documents and files to your mobile phone", self.v_perm_file_send)
        self._add_divider(c3)
        self._add_toggle_row(c3, "Spotify & Media Controls", "Allow Friday to control media playback and track selection", self.v_perm_spotify)

        # 4. Screen Vision & Sensors
        c4 = self._create_card("Screen Vision & Sensors")
        self._add_toggle_row(c4, "Screen Vision & OCR Snip", "Allow Friday to read screen text, inspect elements, and scroll", self.v_perm_screen_vision)
        self._add_divider(c4)
        self._add_toggle_row(c4, "Camera & Appearance Mirror", "Allow Friday to briefly activate camera for look checks", self.v_perm_camera)

        # 5. Biometric Face Lock (Friday FaceID)
        c5 = self._create_card("👤 Biometric Face Lock (Friday FaceID)")
        self._add_toggle_row(c5, "Face Lock Authentication", "Unlock Friday and authorize privileged actions using local face recognition", self.v_face_lock_enabled)
        self._add_divider(c5)

        face_ctrl = tk.Frame(c5, bg=THEME["bg_card"])
        face_ctrl.pack(fill="x", padx=18, pady=(8, 14))

        try:
            from face_security import face_security
            is_enrolled = face_security.is_enrolled()
        except Exception:
            is_enrolled = False

        status_text = "Status: 🟢 Enrolled & Protected" if is_enrolled else "Status: ⚪ Not Enrolled (Camera setup required)"
        status_color = "#34D399" if is_enrolled else THEME["text_muted"]

        self.lbl_face_status = tk.Label(face_ctrl, text=status_text, font=("Segoe UI Semibold", 8), fg=status_color, bg=THEME["bg_card"])
        self.lbl_face_status.pack(anchor="w", pady=(0, 8))

        btn_row = tk.Frame(face_ctrl, bg=THEME["bg_card"])
        btn_row.pack(fill="x")

        btn_enroll = tk.Button(
            btn_row, text="📷 Camera Scan", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"],
            activebackground=THEME["btn_secondary_hover"], activeforeground="#FFFFFF",
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2", command=self._action_enroll_face
        )
        btn_enroll.pack(side="left")

        btn_enroll_photo = tk.Button(
            btn_row, text="🖼️ Upload Photo", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"],
            activebackground=THEME["btn_secondary_hover"], activeforeground="#FFFFFF",
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2", command=self._action_enroll_from_photo
        )
        btn_enroll_photo.pack(side="left", padx=6)

        btn_test_face = tk.Button(
            btn_row, text="🧪 Test Unlock", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"],
            activebackground=THEME["btn_secondary_hover"], activeforeground="#FFFFFF",
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2", command=self._action_test_face_unlock
        )
        btn_test_face.pack(side="left", padx=6)

        btn_del_face = tk.Button(
            btn_row, text="🗑️ Remove Data", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["accent_orange"],
            activebackground=THEME["btn_secondary_hover"], activeforeground="#FFFFFF",
            relief="flat", bd=0, padx=12, pady=6, cursor="hand2", command=self._action_delete_face_data
        )
        btn_del_face.pack(side="left")

        tk.Label(
            face_ctrl,
            text="🔒 100% Offline & Private: Scans are processed locally via OpenCV. No photos are ever saved or uploaded.",
            font=("Segoe UI", 7), fg=THEME["text_muted"], bg=THEME["bg_card"], justify="left"
        ).pack(anchor="w", pady=(10, 0))

    # 3. AI Intelligence
    def _render_ai(self):
        c1 = self._create_card("Cloud Intelligence (Groq)")
        self._add_toggle_row(c1, "Groq Cloud LLM", "Ultra-fast low-latency cloud inference", self.v_groq_enabled)
        self._add_divider(c1)
        self._add_entry_row(c1, "Groq API Key", "Required for cloud intelligence (gsk_...)", self.v_groq_api_key, is_secret=True)
        self._add_divider(c1)
        models = [
            "qwen/qwen3.8-27b",
            "llama-3.3-70b-versatile",
            "llama3-70b-8192",
            "mixtral-8x7b-32768",
            "gemma2-9b-it"
        ]
        self._add_dropdown_row(c1, "Primary Cloud Model", "Fast, high-reasoning conversational model", self.v_groq_model, models)

        ai_test_row = tk.Frame(c1, bg=THEME["bg_card"])
        ai_test_row.pack(fill="x", padx=18, pady=(6, 14))
        btn_test_ai = tk.Button(
            ai_test_row, text="⚡ Test Groq Connection", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            command=self._action_test_ai
        )
        btn_test_ai.pack(side="left")
        self.lbl_ai_status = tk.Label(ai_test_row, text="", font=("Segoe UI", 8), fg=THEME["text_secondary"], bg=THEME["bg_card"])
        self.lbl_ai_status.pack(side="left", padx=12)

        c2 = self._create_card("Local Fallback AI (Ollama)")
        self._add_toggle_row(c2, "Local Offline AI", "Fallback to local Ollama when offline", self.v_local_ai_enabled)
        self._add_divider(c2)
        self._add_entry_row(c2, "Local Model Name", "Installed Ollama model tag", self.v_local_ai_model)
        self._add_divider(c2)
        self._add_entry_row(c2, "Ollama Host Address", "Local daemon API endpoint", self.v_local_ai_host)

    # 3. Telegram Remote
    def _render_telegram(self):
        c1 = self._create_card("Telegram Bot Remote Access")
        self._add_toggle_row(c1, "Enable Telegram Bridge", "Command Friday from your phone via Telegram", self.v_telegram_enabled)
        self._add_divider(c1)
        self._add_entry_row(c1, "Bot Token", "Telegram BotFather API token", self.v_telegram_bot_token, is_secret=True)
        self._add_divider(c1)
        self._add_entry_row(c1, "Authorized User ID", "Your personal Telegram numerical chat ID", self.v_telegram_user_id)

        tg_test_row = tk.Frame(c1, bg=THEME["bg_card"])
        tg_test_row.pack(fill="x", padx=18, pady=(6, 14))
        btn_test_tg = tk.Button(
            tg_test_row, text="📱 Send Ping Notification", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            command=self._action_test_telegram
        )
        btn_test_tg.pack(side="left")
        self.lbl_tg_status = tk.Label(tg_test_row, text="", font=("Segoe UI", 8), fg=THEME["text_secondary"], bg=THEME["bg_card"])
        self.lbl_tg_status.pack(side="left", padx=12)

        c_mail = self._create_card("Gmail Updates on Startup")
        self._add_toggle_row(c_mail, "Enable Startup Gmail Brief", "Scan unread Gmail (48h) on restart & brief via Telegram + voice", self.v_email_enabled)
        self._add_divider(c_mail)
        self._add_entry_row(c_mail, "Gmail Address", "Your Gmail address (e.g. you@gmail.com)", self.v_email_address)
        self._add_divider(c_mail)
        self._add_entry_row(c_mail, "Gmail App Password", "Google Account -> Security -> 2-Step Verification -> App passwords", self.v_email_app_password, is_secret=True)
        self._add_divider(c_mail)
        self._add_entry_row(c_mail, "Google Calendar ICS URL", "Private iCal (.ics) feed URL from Google Calendar settings", self.v_google_calendar_ics_url)
        mail_test_row = tk.Frame(c_mail, bg=THEME["bg_card"])
        mail_test_row.pack(fill="x", padx=18, pady=(6, 14))
        btn_test_mail = tk.Button(
            mail_test_row, text="📧 Test Gmail Connection", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            command=self._action_test_email
        )
        btn_test_mail.pack(side="left")
        self.lbl_email_status = tk.Label(mail_test_row, text="", font=("Segoe UI", 8), fg=THEME["text_secondary"], bg=THEME["bg_card"])
        self.lbl_email_status.pack(side="left", padx=12)

        c2 = self._create_card("Friday Sentinel Background Daemon")
        self._add_toggle_row(c2, "Sentinel Standby Daemon", "Allows starting Friday from Telegram even if closed", self.v_sentinel_active)

        c3 = self._create_card("Mobile Glass Touchpad (0ms Latency)")
        tp_row = tk.Frame(c3, bg=THEME["bg_card"])
        tp_row.pack(fill="x", padx=18, pady=12)

        tk.Label(
            tp_row, text="Control your PC cursor with thumb gliding and MacBook gestures on your phone.",
            font=("Segoe UI", 8), fg=THEME["text_secondary"], bg=THEME["bg_card"]
        ).pack(anchor="w", pady=(0, 8))

        def _action_open_trackpad():
            try:
                from live_screen_server import live_screen_server
                if not live_screen_server.is_running:
                    live_screen_server.start()
                import os
                os.startfile(live_screen_server.get_url())
            except Exception:
                pass

        btn_tp = tk.Button(
            tp_row, text="🖐️ Launch Glass Touchpad WebApp", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["accent_blue"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            command=_action_open_trackpad
        )
        btn_tp.pack(side="left")

        try:
            from live_screen_server import get_local_ip
            ip_str = f"http://{get_local_ip()}:8765/trackpad"
        except Exception:
            ip_str = "http://localhost:8765/trackpad"

        tk.Label(tp_row, text=ip_str, font=("Segoe UI", 8), fg=THEME["text_muted"], bg=THEME["bg_card"]).pack(side="left", padx=12)

    # 4. Island & Themes
    def _render_island(self):
        # 1. Real-Time Dynamic Island Live Preview Card
        c_prev = self._create_card("Dynamic Island Real-Time Preview")
        prev_container = tk.Frame(c_prev, bg=THEME["bg_card"])
        prev_container.pack(fill="x", padx=18, pady=12)

        # Center stage pill canvas
        self._preview_canvas = tk.Canvas(
            prev_container, width=280, height=52, bg="#08080A",
            highlightthickness=1, highlightbackground="#222228"
        )
        self._preview_canvas.pack(anchor="center", pady=(2, 8))

        # Mood preview pills row
        mood_row = tk.Frame(prev_container, bg=THEME["bg_card"])
        mood_row.pack(anchor="center")

        tk.Label(mood_row, text="Expression:", font=("Segoe UI", 7), fg=THEME["text_muted"], bg=THEME["bg_card"]).pack(side="left", padx=(0, 6))

        def _set_preview_mood(m):
            if hasattr(self, "_preview_engine") and self._preview_engine:
                self._preview_engine.set_mood(m)

        for m_name, m_label in [("idle", "Idle"), ("listen", "Listening"), ("think", "Thinking"), ("done", "Happy"), ("wink", "Wink")]:
            m_btn = tk.Button(
                mood_row, text=m_label, font=("Segoe UI Semibold", 7),
                bg=THEME["btn_secondary"], fg=THEME["text_primary"],
                activebackground=THEME["btn_secondary_hover"], activeforeground="#FFFFFF",
                relief="flat", bd=0, padx=8, pady=2, cursor="hand2",
                command=lambda m=m_name: _set_preview_mood(m)
            )
            m_btn.pack(side="left", padx=2)

        def _update_island_preview():
            if not hasattr(self, "_preview_canvas") or not self._preview_canvas.winfo_exists():
                return
            try:
                accent = self.v_ui_accent.get()
                style = self.v_eye_style.get()
                scale = float(self.v_ui_eye_scale.get())

                self._preview_canvas.delete("all")
                # Draw rounded notch silhouette
                w, h = 220, 36
                cx, cy = 140, 26
                x1, y1 = cx - w/2, cy - h/2
                x2, y2 = cx + w/2, cy + h/2
                r = h / 2

                # Soft drop shadow
                self._preview_canvas.create_arc(x1, y1+1, x1+2*r, y1+2*r+1, start=90, extent=180, fill="#040406", outline="")
                self._preview_canvas.create_arc(x2-2*r, y1+1, x2, y2+1, start=270, extent=180, fill="#040406", outline="")
                self._preview_canvas.create_rectangle(x1+r, y1+1, x2-r, y2+1, fill="#040406", outline="")

                # Capsule notch body
                self._preview_canvas.create_arc(x1, y1, x1+2*r, y2, start=90, extent=180, fill="#0D0D10", outline="#25252B")
                self._preview_canvas.create_arc(x2-2*r, y1, x2, y2, start=270, extent=180, fill="#0D0D10", outline="#25252B")
                self._preview_canvas.create_rectangle(x1+r, y1, x2-r, y2, fill="#0D0D10", outline="#0D0D10")
                self._preview_canvas.create_line(x1+r, y1, x2-r, y1, fill="#25252B")
                self._preview_canvas.create_line(x1+r, y2-1, x2-r, y2-1, fill="#25252B")

                # Draw living eyes
                if hasattr(self, "_preview_engine") and self._preview_engine:
                    self._preview_engine.accent = accent
                    self._preview_engine.style = style
                    self._preview_engine.draw_eyes(self._preview_canvas, cx, cy, size_mode="sm", eye_scale=scale)

                if self.current_category == "island":
                    self._preview_timer = self.window.after(33, _update_island_preview)
            except Exception:
                pass

        _update_island_preview()

        c1 = self._create_card("Dynamic Island Aesthetic")
        styles = ["apple", "classic"]
        self._add_dropdown_row(c1, "Interface Theme Style", "Apple Dynamic Island vs Classic Floating Notch", self.v_ui_style, styles)
        self._add_divider(c1)
        accents = ["#64D2FF", "#30D158", "#BF5AF2", "#FF9F0A", "#FF453A"]
        self._add_dropdown_row(c1, "Theme Accent Color", "Cyan (#64D2FF), Emerald (#30D158), Purple, Amber", self.v_ui_accent, accents)
        self._add_divider(c1)
        eye_styles = ["cyber", "anime", "glow", "classic"]
        self._add_dropdown_row(c1, "Eye Mascot Style", "Cyber Neon (Jarvis/Holo), Anime (Blush Cheeks), Glow, Classic", self.v_eye_style, eye_styles)
        self._add_divider(c1)
        self._add_slider_row(c1, "Eye Expression Scale", "Scaling size multiplier for Friday expressive eyes", self.v_ui_eye_scale, 0.7, 1.4, 0.05, "{:.2f}x")
        self._add_divider(c1)
        self._add_toggle_row(c1, "Fixed Island Dimensions", "Keeps Friday's width and height permanent across all states (music, thinking, etc.)", self.v_fixed_size)
        self._add_divider(c1)
        self._add_toggle_row(c1, "Reduced Motion", "Simplify animations for ultra-low GPU overhead", self.v_reduced_motion)

        c2 = self._create_card("Inactivity & Power")
        sleep_opts = [30, 60, 120, 300]
        v_sleep_str = tk.StringVar(value=str(self.v_auto_sleep_sec.get()))
        def _on_sleep_change(*_):
            try:
                self.v_auto_sleep_sec.set(int(v_sleep_str.get()))
            except Exception:
                pass
        v_sleep_str.trace_add("write", _on_sleep_change)
        self._add_dropdown_row(c2, "Auto-Sleep Inactivity Timeout", "Seconds before entering quiet sleep capsule", v_sleep_str, [str(x) for x in sleep_opts])

    # 5. Hotkeys
    def _render_hotkeys(self):
        c1 = self._create_card("Global Keyboard Shortcuts")
        self._add_entry_row(c1, "Summon Prompt Bar", "Opens the Ask Friday prompt capsule", self.v_hotkey_prompt)
        self._add_divider(c1)
        self._add_entry_row(c1, "Hide / Show Island", "Quick toggle to conceal Friday instantly", self.v_hotkey_toggle)
        self._add_divider(c1)
        self._add_entry_row(c1, "Open Settings Window", "Summons this standalone settings window", self.v_hotkey_settings)

    # 6. Battery & Alerts
    def _render_battery(self):
        c1 = self._create_card("Battery Guard & Health")
        self._add_toggle_row(c1, "Charge Protection Warnings", "Alerts at 95% (or 80%) to unplug and preserve lifespan", self.v_charge_protection)
        self._add_divider(c1)
        self._add_toggle_row(c1, "Charger Connect/Disconnect", "Voice notification when AC power changes", self.v_charger_alerts)
        self._add_divider(c1)
        self._add_slider_row(c1, "Low Battery Alert", "Warns when battery falls below threshold", self.v_battery_low, 15, 35, 5, "{:.0f}%")
        self._add_divider(c1)
        self._add_slider_row(c1, "Critical Battery Alert", "High-priority warning threshold", self.v_battery_crit, 5, 15, 1, "{:.0f}%")

        c2 = self._create_card("Do Not Disturb")
        self._add_entry_row(c2, "Quiet Hours Window", "Mutes proactive spoken notifications during range", self.v_quiet_hours)

    # 7. System & Boot
    def _render_system(self):
        c1 = self._create_card("Windows Integration")
        self._add_toggle_row(c1, "Launch on Windows Startup", "Automatically start Friday when logging into PC", self.v_startup_enabled, self._toggle_startup)
        self._add_divider(c1)
        self._add_toggle_row(c1, "Application Awareness", "Detect active foreground app for smart context", self.v_app_awareness)
        self._add_divider(c1)
        self._add_toggle_row(c1, "Smart Clipboard History", "Track clipboard history securely", self.v_clipboard_history)

        c2 = self._create_card("Maintenance & Storage")
        m_row = tk.Frame(c2, bg=THEME["bg_card"])
        m_row.pack(fill="x", padx=18, pady=14)

        btn_cache = tk.Button(
            m_row, text="🧹 Clear Temporary Cache", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=14, pady=6, cursor="hand2",
            command=self._action_clear_cache
        )
        btn_cache.pack(side="left")
        btn_backup = tk.Button(
            m_row, text="💾 Backup Config", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=10, pady=6, cursor="hand2",
            command=self._action_backup_config
        )
        btn_backup.pack(side="left", padx=(8, 0))
        btn_restore = tk.Button(
            m_row, text="📥 Restore", font=("Segoe UI Semibold", 8),
            bg=THEME["btn_secondary"], fg=THEME["text_primary"], activebackground=THEME["btn_secondary_hover"],
            activeforeground="#FFFFFF", relief="flat", bd=0, padx=10, pady=6, cursor="hand2",
            command=self._action_restore_config
        )
        btn_restore.pack(side="left", padx=(6, 0))
        self.lbl_cache_status = tk.Label(m_row, text="Cleans telemetry and stale audio cache files", font=("Segoe UI", 8),
                                         fg=THEME["text_secondary"], bg=THEME["bg_card"])
        self.lbl_cache_status.pack(side="left", padx=12)

    # ---------------- Actions & Live Tests ----------------
    def _action_test_voice(self):
        vol = int(self.v_voice_volume.get())
        if vol <= 0:
            self.lbl_voice_status.configure(text="🔇 Voice is muted (0%). Increase volume to hear speech.", fg=THEME["accent_orange"])
            return

        self.lbl_voice_status.configure(text=f"🔊 Testing voice at {vol}%...", fg=THEME["accent_blue"])
        def _speak():
            try:
                from tts_engine import tts_engine
                from voice_cloner import voice_cloner
                tts_engine.set_volume(vol)
                if voice_cloner:
                    voice_cloner.set_volume(vol)
                tts_engine.speak_async(f"Voice volume test at {vol} percent. All systems nominal, Sir.")
                self.window.after(100, lambda: self.lbl_voice_status.configure(text=f"✓ Playing at {vol}% (af_heart)", fg=THEME["accent_green"]))
            except Exception as e:
                self.window.after(100, lambda: self.lbl_voice_status.configure(text=f"Error: {e}", fg=THEME["accent_red"]))
        threading.Thread(target=_speak, daemon=True).start()

    def _action_test_mic(self):
        self.lbl_mic_status.configure(text="Testing microphone (2s)...", fg=THEME["accent_blue"])
        def _test():
            try:
                import sounddevice as sd
                import numpy as np
                duration = 1.5
                sample_rate = 16000
                recording = sd.rec(int(duration * sample_rate), samplerate=sample_rate, channels=1, dtype='int16')
                sd.wait()
                peak = int(np.abs(recording).max())
                msg = f"✓ Peak Volume: {peak} (Mic Active)" if peak > 100 else "⚠️ Mic quiet (Peak < 100)"
                col = THEME["accent_green"] if peak > 100 else THEME["accent_orange"]
                self.window.after(100, lambda: self.lbl_mic_status.configure(text=msg, fg=col))
            except Exception as e:
                self.window.after(100, lambda: self.lbl_mic_status.configure(text=f"Mic Error: {e}", fg=THEME["accent_red"]))
        threading.Thread(target=_test, daemon=True).start()

    def _action_test_ai(self):
        self.lbl_ai_status.configure(text="Connecting to Groq API...", fg=THEME["accent_blue"])
        key = self.v_groq_api_key.get().strip()
        model = self.v_groq_model.get().strip()
        def _test():
            try:
                import requests
                headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
                payload = {
                    "model": model,
                    "messages": [{"role": "user", "content": "Respond with the single word: READY."}],
                    "max_tokens": 10
                }
                t0 = time.perf_counter()
                r = requests.post("https://api.groq.com/openai/v1/chat/completions", headers=headers, json=payload, timeout=8)
                latency = int((time.perf_counter() - t0) * 1000)
                if r.status_code == 200:
                    self.window.after(100, lambda: self.lbl_ai_status.configure(text=f"✓ Groq Connected ({latency} ms)", fg=THEME["accent_green"]))
                else:
                    err = r.json().get("error", {}).get("message", "API Error")
                    self.window.after(100, lambda: self.lbl_ai_status.configure(text=f"Error {r.status_code}: {err[:28]}", fg=THEME["accent_red"]))
            except Exception as e:
                self.window.after(100, lambda: self.lbl_ai_status.configure(text=f"Network Error: {str(e)[:28]}", fg=THEME["accent_red"]))
        threading.Thread(target=_test, daemon=True).start()

    def _action_test_telegram(self):
        self.lbl_tg_status.configure(text="Testing Telegram bot...", fg=THEME["accent_blue"])
        token = self.v_telegram_bot_token.get().strip()
        chat_id = self.v_telegram_user_id.get().strip()
        def _test():
            try:
                import requests
                r = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=6)
                if r.status_code == 200:
                    bot_name = r.json().get("result", {}).get("username", "Bot")
                    if chat_id:
                        requests.post(
                            f"https://api.telegram.org/bot{token}/sendMessage",
                            json={"chat_id": chat_id, "text": "🔔 Friday Settings Test Ping: Bot connection nominal!"},
                            timeout=6
                        )
                    self.window.after(100, lambda: self.lbl_tg_status.configure(text=f"✓ Bot @{bot_name} Active", fg=THEME["accent_green"]))
                else:
                    self.window.after(100, lambda: self.lbl_tg_status.configure(text="Invalid Bot Token", fg=THEME["accent_red"]))
            except Exception as e:
                self.window.after(100, lambda: self.lbl_tg_status.configure(text=f"Telegram Error: {str(e)[:24]}", fg=THEME["accent_red"]))
        threading.Thread(target=_test, daemon=True).start()

    def _action_test_email(self):
        self.lbl_email_status.configure(text="Testing Gmail login...", fg=THEME["accent_blue"])
        addr = self.v_email_address.get().strip()
        pwd = self.v_email_app_password.get().strip()
        def _test():
            from email_brief import test_imap_connection
            ok, msg = test_imap_connection(addr, pwd)
            color = THEME["accent_green"] if ok else THEME["accent_red"]
            self.window.after(100, lambda: self.lbl_email_status.configure(text=msg[:48], fg=color))
        threading.Thread(target=_test, daemon=True).start()

    def _action_backup_config(self):
        try:
            from tkinter import filedialog
            from config import export_config_backup
            dest = filedialog.asksaveasfilename(
                parent=self.window, title="Export Friday Config Backup",
                defaultextension=".json", filetypes=[("JSON files", "*.json")],
                initialfile="friday_config_backup.json",
            )
            if dest:
                ok = export_config_backup(dest, include_secrets=False)
                self.lbl_cache_status.configure(
                    text="✓ Config backed up (secrets redacted)" if ok else "Backup failed",
                    fg=THEME["accent_green"] if ok else THEME["accent_red"],
                )
        except Exception as e:
            self.lbl_cache_status.configure(text=f"Backup error: {str(e)[:30]}", fg=THEME["accent_red"])

    def _action_restore_config(self):
        try:
            from tkinter import filedialog
            from config import import_config_backup
            src = filedialog.askopenfilename(
                parent=self.window, title="Restore Friday Config Backup",
                filetypes=[("JSON files", "*.json")],
            )
            if src:
                ok = import_config_backup(src)
                self.lbl_cache_status.configure(
                    text="✓ Config restored! Reopen Settings to view." if ok else "Restore failed",
                    fg=THEME["accent_green"] if ok else THEME["accent_red"],
                )
        except Exception as e:
            self.lbl_cache_status.configure(text=f"Restore error: {str(e)[:30]}", fg=THEME["accent_red"])

    def _action_clear_cache(self):
        try:
            from cache_manager import cache_manager
            res = cache_manager.clear_cache()
            mb = res.get("freed_mb", 0.0)
            self.lbl_cache_status.configure(text=f"✓ Cleared {mb:.1f} MB temporary cache files", fg=THEME["accent_green"])
        except Exception as e:
            self.lbl_cache_status.configure(text=f"Cache error: {e}", fg=THEME["accent_red"])

    # ---------------- Face Lock Actions ----------------
    def _action_enroll_face(self):
        try:
            from face_security import face_security
        except ImportError:
            if hasattr(self, "lbl_face_status"):
                self.lbl_face_status.configure(text="Error: OpenCV face module not installed", fg=THEME["accent_red"])
            return

        if hasattr(self, "lbl_face_status"):
            self.lbl_face_status.configure(text="📷 Initializing webcam... Please look directly at camera", fg="#60A5FA")

        def _worker():
            def _prog(curr, total, msg):
                if hasattr(self, "lbl_face_status"):
                    self.window.after(0, lambda: self.lbl_face_status.configure(text=f"📷 {msg}", fg="#60A5FA"))

            ok, msg = face_security.enroll_from_camera(num_samples=10, timeout_sec=6.0, progress_cb=_prog)
            if ok:
                self.v_face_lock_enabled.set(True)
                def _on_success():
                    if hasattr(self, "lbl_face_status"):
                        self.lbl_face_status.configure(text="Status: 🟢 Enrolled & Protected", fg=THEME["accent_green"])
                    messagebox.showinfo("Face Lock Enrolled", "Face enrollment successful, Sir! Face Lock is now active.")
                self.window.after(0, _on_success)
            else:
                def _on_fail():
                    if hasattr(self, "lbl_face_status"):
                        self.lbl_face_status.configure(text=f"Enrollment incomplete: {msg}", fg=THEME["accent_red"])
                    messagebox.showwarning("Enrollment Issue", f"{msg}\n\nPlease check camera permissions and lighting, Sir.")
                self.window.after(0, _on_fail)

        threading.Thread(target=_worker, daemon=True).start()

    def _action_enroll_from_photo(self):
        try:
            from tkinter import filedialog
            from face_security import face_security
        except ImportError:
            return

        path = filedialog.askopenfilename(
            parent=self.window,
            title="Select Face Photo or Selfie for Biometric Enrollment",
            filetypes=[("Image files", "*.jpg;*.jpeg;*.png;*.webp;*.bmp"), ("All files", "*.*")]
        )
        if not path:
            return

        if hasattr(self, "lbl_face_status"):
            self.lbl_face_status.configure(text="Processing photo and learning facial patterns...", fg="#60A5FA")

        def _worker():
            ok, msg = face_security.enroll_from_photo(path)
            if ok:
                self.v_face_lock_enabled.set(True)
                def _on_success():
                    if hasattr(self, "lbl_face_status"):
                        self.lbl_face_status.configure(text="Status: 🟢 Enrolled & Protected", fg=THEME["accent_green"])
                    messagebox.showinfo("Face Lock Enrolled", f"{msg}\n\nFace Lock is now active and protected, Sir!")
                self.window.after(0, _on_success)
            else:
                def _on_fail():
                    if hasattr(self, "lbl_face_status"):
                        self.lbl_face_status.configure(text=f"Enrollment incomplete: {msg}", fg=THEME["accent_red"])
                    messagebox.showwarning("Photo Enrollment Failed", f"{msg}\n\nPlease choose a clear front-facing photo with good lighting.")
                self.window.after(0, _on_fail)

        threading.Thread(target=_worker, daemon=True).start()

    def _action_test_face_unlock(self):
        try:
            from face_security import face_security
        except ImportError:
            if hasattr(self, "lbl_face_status"):
                self.lbl_face_status.configure(text="Error: OpenCV not available", fg=THEME["accent_red"])
            return

        if not face_security.is_enrolled():
            messagebox.showinfo("Not Enrolled", "No face profile enrolled yet, Sir. Please click 'Enroll Face' first.")
            return

        if hasattr(self, "lbl_face_status"):
            self.lbl_face_status.configure(text="🧪 Testing face match... Look at webcam", fg="#60A5FA")

        def _worker():
            ok, conf, msg = face_security.verify_from_camera(timeout_sec=4.0)
            if ok:
                def _on_ok():
                    if hasattr(self, "lbl_face_status"):
                        self.lbl_face_status.configure(text=f"✓ Face Verified! Match score: {conf:.1f}", fg=THEME["accent_green"])
                    messagebox.showinfo("Face Verified", f"Identity confirmed, Sir!\nMatch distance: {conf:.1f} (Welcome back!)")
                self.window.after(0, _on_ok)
            else:
                def _on_fail():
                    if hasattr(self, "lbl_face_status"):
                        self.lbl_face_status.configure(text=f"✗ Not matched: {conf:.1f}", fg=THEME["accent_red"])
                    messagebox.showwarning("Verification Failed", f"Could not verify face (Score: {conf:.1f}).\n{msg}")
                self.window.after(0, _on_fail)

        threading.Thread(target=_worker, daemon=True).start()

    def _action_delete_face_data(self):
        try:
            from face_security import face_security
        except ImportError:
            return

        if not face_security.is_enrolled():
            messagebox.showinfo("Face Lock", "No enrolled face data to delete, Sir.")
            return

        if messagebox.askyesno("Delete Face Data", "Are you sure you want to delete your enrolled face profile, Sir?"):
            ok, msg = face_security.delete_face_data()
            self.v_face_lock_enabled.set(False)
            if hasattr(self, "lbl_face_status"):
                self.lbl_face_status.configure(text="Status: ⚪ Not Enrolled (Camera setup required)", fg=THEME["text_muted"])
            messagebox.showinfo("Face Data Cleared", "Biometric face profile deleted, Sir.")

    def _toggle_startup(self, is_enabled: bool):
        try:
            import startup
            if is_enabled:
                startup.enable_startup()
            else:
                startup.disable_startup()
        except Exception as e:
            print(f"[Settings] Startup toggle error: {e}")

    def _open_custom_commands(self):
        try:
            from custom_shortcuts import open_shortcuts_manager
            open_shortcuts_manager(self.window)
        except Exception as e:
            print(f"[Settings] Custom commands error: {e}")

    # ---------------- Save & Apply ----------------
    def _save_changes(self):
        c = self.cfg
        alerts = c.get("alerts", {})

        # Audio
        c["sound_enabled"] = self.v_sound_enabled.get()
        c["tts_enabled"] = self.v_tts_enabled.get()
        c["voice_rate"] = round(self.v_voice_rate.get(), 2)
        c["voice_volume"] = self.v_voice_volume.get()
        c["active_hearing"] = self.v_active_hearing.get()
        c["mute_during_music"] = self.v_mute_during_music.get()
        c["mic_device"] = self.v_mic_device.get()

        # Permissions
        c["permissions"] = {
            "allow_app_launch": self.v_perm_app_launch.get(),
            "allow_app_close": self.v_perm_app_close.get(),
            "allow_typing": self.v_perm_typing.get(),
            "allow_whatsapp": self.v_perm_whatsapp.get(),
            "allow_system_power": self.v_perm_system_power.get(),
            "allow_volume_control": self.v_perm_volume_control.get(),
            "allow_file_access": self.v_perm_file_access.get(),
            "allow_file_send": self.v_perm_file_send.get(),
            "allow_spotify": self.v_perm_spotify.get(),
            "allow_screen_vision": self.v_perm_screen_vision.get(),
            "allow_camera": self.v_perm_camera.get(),
        }

        # Face Lock Biometrics
        c["face_lock_enabled"] = self.v_face_lock_enabled.get() if hasattr(self, "v_face_lock_enabled") else c.get("face_lock_enabled", False)
        try:
            from face_security import face_security
            if hasattr(self, "v_face_lock_enabled"):
                face_security.set_enabled(self.v_face_lock_enabled.get())
        except Exception:
            pass

        # AI
        c["groq_enabled"] = self.v_groq_enabled.get()
        c["groq_api_key"] = self.v_groq_api_key.get().strip()
        c["groq_model"] = self.v_groq_model.get().strip()
        c["local_ai_enabled"] = self.v_local_ai_enabled.get()
        c["local_ai_model"] = self.v_local_ai_model.get().strip()
        c["local_ai_host"] = self.v_local_ai_host.get().strip()

        # Telegram
        c["telegram_enabled"] = self.v_telegram_enabled.get()
        c["telegram_bot_token"] = self.v_telegram_bot_token.get().strip()
        c["telegram_allowed_user_id"] = self.v_telegram_user_id.get().strip()

        # Email Brief (Gmail only)
        if hasattr(self, "v_email_enabled"):
            c["email_enabled"] = self.v_email_enabled.get()
        if hasattr(self, "v_email_address"):
            c["email_address"] = self.v_email_address.get().strip()
        if hasattr(self, "v_email_app_password"):
            c["email_app_password"] = self.v_email_app_password.get().strip()
        if hasattr(self, "v_google_calendar_ics_url"):
            c["google_calendar_ics_url"] = self.v_google_calendar_ics_url.get().strip()

        # Island & Appearance
        c["ui_style"] = self.v_ui_style.get().strip()
        c["ui_accent"] = self.v_ui_accent.get().strip()
        c["ui_eye_scale"] = round(self.v_ui_eye_scale.get(), 2)
        c["eye_style"] = self.v_eye_style.get().strip()
        c["aura_auto_sleep_seconds"] = self.v_auto_sleep_sec.get()
        c["aura_reduced_motion"] = self.v_reduced_motion.get()
        c["fixed_size"] = self.v_fixed_size.get() if hasattr(self, "v_fixed_size") else c.get("fixed_size", True)

        # Hotkeys
        c["hotkey_prompt"] = self.v_hotkey_prompt.get().strip()
        c["hotkey_toggle"] = self.v_hotkey_toggle.get().strip()
        c["hotkey_settings"] = self.v_hotkey_settings.get().strip()

        # Battery & Alerts
        alerts["battery_low_pct"] = self.v_battery_low.get()
        alerts["battery_critical_pct"] = self.v_battery_crit.get()
        c["charge_protection_enabled"] = self.v_charge_protection.get()
        alerts["charger_alerts"] = self.v_charger_alerts.get()
        alerts["quiet_hours"] = self.v_quiet_hours.get().strip()
        c["alerts"] = alerts

        # System
        c["app_awareness_enabled"] = self.v_app_awareness.get()
        c["clipboard_history_enabled"] = self.v_clipboard_history.get()

        # Save to disk
        save_config(c)
        self.cfg = c

        # Notify running app
        if self.on_save_callback:
            try:
                self.on_save_callback(c)
            except Exception as e:
                print(f"[Settings] Error in on_save_callback: {e}")

        # Show toast
        self.lbl_toast.configure(text="✓ Settings applied & live-synced to Friday, Sir!", fg=THEME["accent_green"])
        self.window.after(3000, lambda: self.lbl_toast.configure(text=""))

    def _reset_defaults(self):
        if messagebox.askyesno("Reset Settings", "Reset all Friday settings to defaults? Your Telegram token and API keys will be preserved."):
            token = self.v_telegram_bot_token.get()
            user_id = self.v_telegram_user_id.get()
            key = self.v_groq_api_key.get()

            self.cfg = DEFAULT_CONFIG.copy()
            self.cfg["telegram_bot_token"] = token
            self.cfg["telegram_allowed_user_id"] = user_id
            self.cfg["groq_api_key"] = key

            save_config(self.cfg)
            self._init_variables()
            for v in (self.v_perm_app_launch, self.v_perm_app_close, self.v_perm_typing,
                      self.v_perm_whatsapp, self.v_perm_system_power, self.v_perm_volume_control,
                      self.v_perm_file_access, self.v_perm_file_send, self.v_perm_spotify,
                      self.v_perm_screen_vision, self.v_perm_camera):
                v.set(True)
            try:
                from tts_engine import tts_engine
                from voice_cloner import voice_cloner
                tts_engine.set_volume(100)
                if voice_cloner:
                    voice_cloner.set_volume(100)
            except Exception:
                pass
            self._select_category(self.current_category)
            self.lbl_toast.configure(text="↺ Reset to defaults", fg=THEME["accent_orange"])

    def _on_close(self):
        if hasattr(self, "_preview_timer") and self._preview_timer:
            try:
                self.window.after_cancel(self._preview_timer)
            except Exception:
                pass
            self._preview_timer = None
        if hasattr(self, "_scroll_anim_id") and self._scroll_anim_id:
            try:
                self.window.after_cancel(self._scroll_anim_id)
            except Exception:
                pass
            self._scroll_anim_id = None
        try:
            self.window.destroy()
        except Exception:
            pass
        SettingsWindow._instance = None


def open_settings_window(parent: Optional[tk.Misc] = None, on_save_callback: Optional[Callable[[Dict[str, Any]], None]] = None, initial_category: Optional[str] = None) -> SettingsWindow:
    """Convenience helper to open Friday Settings."""
    return SettingsWindow.open_or_focus(parent=parent, on_save_callback=on_save_callback, initial_category=initial_category)


if __name__ == "__main__":
    app = SettingsWindow()
    app.window.mainloop()
