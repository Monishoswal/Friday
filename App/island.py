"""
Antigravity Dynamic Island (Universal Desktop Copilot Edition)
- Fluid spring physics (Apple-grade critically damped spring)
- Zero-lag transparent window architecture (No DWM geometry resize thrashing)
- Pure native Cosmo Mascot with expressive vector eyes
- Smart Clipboard Transformer: auto-detects JSON, Stack Traces, Code & offers 1-click actions
- Native Windows 10/11 OCR: extracts uncopyable text, equations, and diagrams in <250ms
- Cross-App Window Automator: Coding Split (55/45), Focus Mode, 50/50 Tiling
- Dynamic Island Pomodoro & Focus Timer with ambient countdown & progress bar
- 100% silent operation & zero focus stealing
"""
import sys
import os
import subprocess

# Ensure working directory is always the script directory (vital for Windows boot/startup)
os.chdir(os.path.dirname(os.path.abspath(__file__)))
import time
import math
import queue
import random
import re
import threading
from typing import Optional, Dict, Any, List
# 1. Attach to the interactive user window station & desktop (WinSta0\Default)
# Guarantees the Notch window renders visibly on the user's monitor even when launched
# by an agent runner, background PowerShell session, scheduled task, or Windows service.
if sys.platform == "win32":
    try:
        import ctypes
        user32 = ctypes.windll.user32
        hwinsta = user32.OpenWindowStationW("WinSta0", False, 0x037F)
        if hwinsta:
            user32.SetProcessWindowStation(hwinsta)
        hdesk = user32.OpenDesktopW("Default", 0, False, 0x01FF)
        if hdesk:
            user32.SetThreadDesktop(hdesk)
    except Exception:
        pass

# 2. Enable Per-Monitor DPI Awareness before Tkinter initializes (prevents screenshot coordinate shifts)
if sys.platform == "win32":
    try:
        import ctypes
        try:
            ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))
        except Exception:
            try:
                ctypes.windll.shcore.SetProcessDpiAwareness(2)
            except Exception:
                ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass

# Persistent execution log for background diagnostics
try:
    from cache_manager import cache_manager
    LOG_FILE = cache_manager.get_logs_file("friday.log")
except Exception:
    LOG_FILE = os.path.join(os.path.dirname(__file__), "friday.log")
class _DualWriter:
    def __init__(self, orig, filepath):
        self.orig = orig
        self.filepath = filepath
        self._is_dual_writer = True
    def write(self, s):
        if self.orig:
            try: self.orig.write(s)
            except Exception: pass
        if s and self.filepath:
            try:
                with open(self.filepath, "a", encoding="utf-8") as f:
                    f.write(s)
            except Exception: pass
    def flush(self):
        if self.orig:
            try: self.orig.flush()
            except Exception: pass

try:
    if not getattr(sys.stdout, "_is_dual_writer", False) and not isinstance(sys.stdout, _DualWriter):
        sys.stdout = _DualWriter(sys.stdout, LOG_FILE)
    if not getattr(sys.stderr, "_is_dual_writer", False) and not isinstance(sys.stderr, _DualWriter):
        sys.stderr = _DualWriter(sys.stderr, LOG_FILE)
except Exception:
    pass

import tkinter as tk
from tkinter import font

# Local modules
from sound import sound
from mascot import CosmoMascot
from watcher import TranscriptWatcher, AgentEvent, find_latest_transcript
from screen import take_screenshot, cleanup_stale_screenshots
from hotkey import start_hotkey_listener
from config import load_config, save_config
from speech import speech_recognizer
from bridge import inject_prompt_to_antigravity
import startup
from inspector import CrosshairPicker
from ocr import extract_text_from_image
from clipboard_manager import clipboard_manager, set_clipboard_text
from window_automator import arrange_coding_layout, focus_active_window, tile_split_50_50
from timer import focus_timer
from game_detector import start_game_detector
from app_launcher import app_launcher
from web_assistant import web_assistant
from tts_engine import tts_engine
from assistant_router import assistant_router
from telegram_bridge import telegram_bridge
from spotify_controller import spotify_controller
from system_power import shutdown_pc, restart_pc, abort_shutdown, sleep_pc, lock_pc
from mascot import AuraState, PROFILE, APPLE_PROFILE, CLASSIC_PROFILE, get_profile, Spring, squircle_path, capsule, rgb, hexc, mix
from island_style import (
    draw_apple_body,
    draw_listening_aura_rings,
    get_state_geometry,
    TOKENS as APPLE_TOKENS,
    compute_accent_ring,
    AppleEyesEngine,
    draw_apple_state_content,
    draw_apple_prompt_card,
    draw_apple_music_card,
    draw_apple_timer_card,
    draw_apple_battery_card,
    draw_apple_approval_card,
    get_font,
)
from aura import aura, lerp_color
from approvals import approval_manager
from dispatcher import dispatcher
from audit import audit_logger
from permissions import classify_action, ActionCategory
from palette import CommandPalette
from task_coordinator import task_coordinator
from file_finder import file_finder
import socket

# Apple-style renderer (lazy: only instantiated when ui_style == "apple")
_apple_renderer_cls = None
def _get_apple_renderer_cls():
    global _apple_renderer_cls
    if _apple_renderer_cls is None:
        from island_apple import AppleIslandRenderer
        _apple_renderer_cls = AppleIslandRenderer
    return _apple_renderer_cls

_single_instance_mutex = None
_single_instance_socket = None

def ensure_single_instance(name="Local\\FridayDynamicIslandMutex", port=49152):
    global _single_instance_mutex, _single_instance_socket
    # 1. Native Windows Named Mutex (100% reliable across processes & accounts)
    if sys.platform == "win32":
        try:
            import ctypes
            kernel32 = ctypes.windll.kernel32
            mutex = kernel32.CreateMutexW(None, False, name)
            if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
                return False
            _single_instance_mutex = mutex
            return True
        except Exception:
            pass

    # 2. Socket-based fallback with exclusive address bind
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        s.bind(("127.0.0.1", port))
        s.listen(1)
        _single_instance_socket = s
        return True
    except Exception:
        return False

def enforce_native_topmost(tk_app):
    try:
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32
        user32.GetParent.argtypes = [wintypes.HWND]
        user32.GetParent.restype = wintypes.HWND
        user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.UINT]
        user32.SetWindowPos.restype = wintypes.BOOL

        inner_hwnd = tk_app.winfo_id()
        parent_hwnd = user32.GetParent(inner_hwnd)
        root_hwnd = parent_hwnd if parent_hwnd else inner_hwnd

        GWL_EXSTYLE = -20
        WS_EX_TOPMOST = 0x00000008
        WS_EX_TOOLWINDOW = 0x00000080
        WS_EX_NOACTIVATE = 0x08000000
        SWP_NOSIZE = 0x0001
        SWP_NOMOVE = 0x0002
        SWP_NOACTIVATE = 0x0010
        SWP_SHOWWINDOW = 0x0040
        GetWindowLong = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
        SetWindowLong = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
        GetWindowLong.argtypes = [wintypes.HWND, ctypes.c_int]
        GetWindowLong.restype = ctypes.c_longlong
        SetWindowLong.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_longlong]
        SetWindowLong.restype = ctypes.c_longlong

        cur_style = GetWindowLong(root_hwnd, GWL_EXSTYLE)
        SetWindowLong(root_hwnd, GWL_EXSTYLE, cur_style | WS_EX_TOPMOST | WS_EX_TOOLWINDOW | WS_EX_NOACTIVATE)
        HWND_TOPMOST = wintypes.HWND(-1)
        user32.SetWindowPos(root_hwnd, HWND_TOPMOST, 0, 0, 0, 0, SWP_NOSIZE | SWP_NOMOVE | SWP_NOACTIVATE | SWP_SHOWWINDOW)
    except Exception:
        pass

# Colors & Aesthetic Glassmorphic Palette (Apple Dynamic Island / macOS Sequoia)
KEY = "#010101"
BODY = "#000000"
RIM = "#1e2d45"
TEXT = "#e2e8f0"
TRANS_KEY = KEY
NOTCH_BG = BODY
NOTCH_INNER = "#0c1527"
CARD_BG = "#131f37"
CARD_HOVER = "#1d3254"
CARD_BORDER = "#253b5c"
CARD_BORDER_HOVER = "#38bdf8"
BORDER_ACCENT = "#38bdf8"
BORDER_SUBTLE = "#1e2d45"
TEXT_HERO = "#f8fafc"
TEXT_MUTED = "#94a3b8"
TEXT_DIM = "#64748b"

COLOR_IDLE = "#38bdf8"
COLOR_THINKING = "#f59e0b"
COLOR_TOOL = "#818cf8"
COLOR_COMPLETE = "#10b981"

DEMO = [
    (AuraState.SLEEP, "", 2.2),
    (AuraState.ALERT, "New task from phone, Sir", 2.2),
    (AuraState.WORKING, "Working: Organizing Downloads", 3.8),
    (AuraState.DONE, "Done, Sir", 3.0),
    (AuraState.IDLE, "", 2.8),
    (AuraState.LISTENING, "", 2.6),
]

_active_island_app = None

def set_state(state, text=""):
    """Module-level thread-safe setter routing to active instance."""
    global _active_island_app
    if _active_island_app is not None:
        _active_island_app.set_state(state, text)

# High-performance cached font singleton store to eliminate Windows GDI heap thrashing
_FONT_CACHE = {}
def _get_font(family, size, weight="normal"):
    key = (family, size, weight)
    if key not in _FONT_CACHE:
        try:
            import tkinter.font as tkfont
            _FONT_CACHE[key] = tkfont.Font(family=family, size=size, weight=weight)
        except Exception:
            return (family, size, weight)
    return _FONT_CACHE[key]

class Spring:
    """Critically damped spring physics ported from aura_island (k=210, d=20.5, m=1) with crisp snapping and permanent lock support."""
    def __init__(self, x, k=210.0, d=20.5, m=1.0, stiffness=None, damping=None):
        if stiffness is not None:
            k = stiffness
        if damping is not None:
            d = damping
        self.x = float(x)
        self.v = 0.0
        self._target = float(x)
        self.k = float(k)
        self.d = float(d)
        self.m = float(m)
        self.locked = False

    def lock(self, val: float):
        """Locks the spring target and current value to a strictly permanent, immutable constant."""
        self.locked = True
        self._target = float(val)
        self.x = float(val)
        self.v = 0.0

    def unlock(self):
        self.locked = False

    @property
    def target(self):
        return self._target

    @target.setter
    def target(self, val):
        if getattr(self, "locked", False):
            return
        self._target = float(val)

    def step(self, dt):
        if getattr(self, "locked", False):
            self.x = self._target
            self.v = 0.0
            return
        # Crisp snapping threshold: stops micro-oscillations and enables instant idle settling
        if abs(self.x - self._target) < 0.15 and abs(self.v) < 0.15:
            self.x = self._target
            self.v = 0.0
            return
        n = max(1, int(dt / 0.004))
        h = dt / n
        for _ in range(n):
            a = (-self.k * (self.x - self._target) - self.d * self.v) / self.m
            self.v += a * h
            self.x += self.v * h
        if abs(self.x - self._target) < 0.15 and abs(self.v) < 0.15:
            self.x = self._target
            self.v = 0.0

    @property
    def val(self):
        return self.x

    @val.setter
    def val(self, value):
        if getattr(self, "locked", False):
            return
        self.x = float(value)

    def update(self, dt=0.016):
        self.step(dt)
        return self.x

def get_liquid_capsule_points(x1, y1, x2, y2, r=None):
    """Generates continuous mathematically exact smooth squircle/capsule points for all 4 corners."""
    h = y2 - y1
    w = x2 - x1
    if r is None:
        r = min(h / 2.0, w / 2.0, 22.0)
    else:
        r = min(r, h / 2.0, w / 2.0)
    points = []
    for deg in range(0, 91, 5):
        rad = math.radians(deg)
        points.append(x2 - r + r * math.sin(rad))
        points.append(y1 + r - r * math.cos(rad))
    for deg in range(90, 181, 5):
        rad = math.radians(deg)
        points.append(x2 - r + r * math.sin(rad))
        points.append(y2 - r - r * math.cos(rad))
    for deg in range(180, 271, 5):
        rad = math.radians(deg)
        points.append(x1 + r + r * math.sin(rad))
        points.append(y2 - r - r * math.cos(rad))
    for deg in range(270, 361, 5):
        rad = math.radians(deg)
        points.append(x1 + r + r * math.sin(rad))
        points.append(y1 + r - r * math.cos(rad))
    return points

def get_rounded_pill_points(x1, y1, x2, y2, r_bottom=18, r_top=4):
    """Generates smooth curved vertices for camera notch or cards."""
    return get_liquid_capsule_points(x1, y1, x2, y2, r=r_bottom)

def get_bezel_aura_points(x1, y1, x2, y2, offset, r):
    """
    Generates U-shaped squircle outline hugging sides and bottom of island notch.
    Top is flush against monitor bezel (y=0) so no glow points are placed above y=0.
    """
    ox1 = x1 - offset
    ox2 = x2 + offset
    oy2 = y2 + offset
    ro = min(oy2 / 2.0, (ox2 - ox1) / 2.0, r + offset)
    
    pts = [ox2, 0.0]
    for deg in range(90, 181, 8):
        rad = math.radians(deg)
        pts.extend([ox2 - ro + ro * math.sin(rad), oy2 - ro - ro * math.cos(rad)])
    for deg in range(180, 271, 8):
        rad = math.radians(deg)
        pts.extend([ox1 + ro + ro * math.sin(rad), oy2 - ro - ro * math.cos(rad)])
    pts.extend([ox1, 0.0])
    return pts

def get_card_rect_points(x1, y1, x2, y2, r=8):
    """Generates continuous mathematically exact smooth squircle points for all 4 corners."""
    h = y2 - y1
    w = x2 - x1
    r = min(r, h / 2.0, w / 2.0)
    points = []
    for deg in range(0, 91, 10):
        rad = math.radians(deg)
        points.append(x2 - r + r * math.sin(rad))
        points.append(y1 + r - r * math.cos(rad))
    for deg in range(90, 181, 10):
        rad = math.radians(deg)
        points.append(x2 - r + r * math.sin(rad))
        points.append(y2 - r - r * math.cos(rad))
    for deg in range(180, 271, 10):
        rad = math.radians(deg)
        points.append(x1 + r + r * math.sin(rad))
        points.append(y2 - r - r * math.cos(rad))
    for deg in range(270, 361, 10):
        rad = math.radians(deg)
        points.append(x1 + r + r * math.sin(rad))
        points.append(y1 + r - r * math.cos(rad))
    return points

class AntigravityIsland(tk.Tk):
    def __init__(self):
        super().__init__()

        # Sound disabled permanently per user instruction
        sound.enabled = False
        self.config_data = load_config()

        # Apple UI style gate: "apple" (new renderer) or "classic" (legacy Tkinter renderer)
        self.ui_style = self.config_data.get("ui_style", "apple")
        self.ui_accent = self.config_data.get("ui_accent", "#64D2FF")
        self.apple_renderer = None
        if self.ui_style == "apple":
            try:
                cls = _get_apple_renderer_cls()
                self.apple_renderer = cls(self)
                self.apple_renderer.activate()
                print(f"[Island] Apple UI renderer loaded (accent={self.ui_accent})")
            except Exception as e:
                print(f"[Island] Apple renderer failed, falling back to classic: {e}")
                self.ui_style = "classic"

        # Frameless & Always on top
        self.overrideredirect(True)
        self.wm_attributes("-topmost", True)
        self.wm_attributes("-transparentcolor", TRANS_KEY)
        self.config(bg=TRANS_KEY)

        # Screen Geometry & Permanent Camera Notch Anchor
        self.screen_w = self.winfo_screenwidth()
        self.screen_h = self.winfo_screenheight()
        if sys.platform == "win32":
            try:
                import ctypes
                cx = ctypes.windll.user32.GetSystemMetrics(0)
                cy = ctypes.windll.user32.GetSystemMetrics(1)
                if cx > 0:
                    self.screen_w = cx
                if cy > 0:
                    self.screen_h = cy
            except Exception:
                pass

        # Canvas bounds (Large enough to contain fully expanded dropdown without OS window resizes!)
        self.max_w = 480
        self.max_h = 280
        self.pos_x = int((self.screen_w - self.max_w) / 2)
        self.pos_y = 0  # Flush with absolute top edge of screen (True Dynamic Island)
        self.geometry(f"{self.max_w}x{self.max_h}+{self.pos_x}+{self.pos_y}")
        self.title("Friday Dynamic Island")
        self.protocol("WM_DELETE_WINDOW", self._on_wm_delete_window)

        # Fixed size enforcement (keeps notch length and breadth strictly permanent)
        self.fixed_size = bool(self.config_data.get("fixed_size", True))

        # Permanent Notch Dimension specifications
        cfg_w = self.config_data.get("compact_width")
        cfg_h = self.config_data.get("compact_height")
        if self.ui_style == "apple":
            self.compact_w = int(cfg_w) if (cfg_w and cfg_w != 290) else 180
            self.compact_h = int(cfg_h) if cfg_h else 34
            self.expanded_w = 420
        else:
            self.compact_w = int(cfg_w) if cfg_w else 280
            self.compact_h = int(cfg_h) if cfg_h else 44
            self.expanded_w = int(self.config_data.get("expanded_width", 460))
        self.music_mode_w = float(self.compact_w)
        self.music_mode_h = float(self.compact_h)
        self.hover_menu_h = 208
        self.settings_menu_h = 240
        self.features_menu_h = 300
        self.help_menu_h = 210
        self.customize_menu_h = 240
        self.hotkey_menu_h = 240
        self.media_menu_h = 68
        self.sub_menu_h = 155
        self.timer_menu_h = 190
        self.prompt_h = 88
        self.approval_h = 82
        self.reply_h = 145

        global _active_island_app
        _active_island_app = self
        self.aura_queue = queue.Queue()
        self.ui_queue = queue.Queue()

        p_idle = get_profile(self.ui_style)[AuraState.IDLE]
        self.state = AuraState.IDLE
        self.text = ""
        self.accent = rgb(p_idle["accent"])
        self.listening_eye_progress = 0.0
        self.v = dict(ew=p_idle["ew"], eh=p_idle["eh"], happy=0.0, glint=0.0 if self.ui_style == "apple" else 1.0, layout=0.0, text=0.0, lid=0.0)
        self.gx = self.gy = 0.0
        self.tx = self.ty = 0.0
        self.wander_t = 0.0
        self.t0 = time.perf_counter()
        self.blink_next = self.t0 + 3.0
        self.blink_t0 = None
        self.state_t0 = self.t0
        self.activity = self.t0
        self.auto_sleep = None  # Sleep only triggered when user explicitly says "Sleep"
        self.demo = False
        self.demo_idx = 0
        self._last_scene_sig = None
        self.battery_card_until = 0.0
        self.ui_eye_scale = float(self.config_data.get("ui_eye_scale", 1.0))
        self.eye_style = str(self.config_data.get("eye_style", "cyber"))
        self.apple_eyes = AppleEyesEngine(accent=self.ui_accent, style=self.eye_style)
        self._mode_change_time = time.perf_counter()
        self._prev_render_state = None

        # Fluid Spring Physics Engines (Critically Damped Fluid Dynamics)
        self.spring_w = Spring(self.compact_w, k=165.0, d=14.8, m=1.0)
        self.spring_h = Spring(self.compact_h if self.ui_style == "apple" else p_idle["h"], k=165.0, d=14.8, m=1.0)
        if self.fixed_size:
            self.spring_w.lock(self.compact_w)
            self.spring_h.lock(self.compact_h)

        # Fluid Motion Graphics & Water Physics State
        self.last_frame_time = time.perf_counter()
        self.wave_phase = 0.0
        self.frame_count = 0
        self.ripple_rad = 0.0
        self.ripple_active = False

        # States & Modes
        self.is_hovered = False
        self.is_manually_hidden = False
        self.is_game_hidden = False
        self.is_visible = True
        self.last_mouse_x = None
        self.last_mouse_y = None
        self.hover_leave_frames = 0
        self.is_prompt_bar_open = False
        self.is_sleeping = False
        self.pending_approval = None
        self.target_window_hwnd = None
        self.active_subagents = []
        self.startup_enabled = startup.is_startup_enabled()
        self.active_sub_view = None  # None, "CLIPBOARD", "WINDOWS", "TIMER"

        # Universal Copilot Features State
        self.active_clipboard_item = None
        self.timer_active = False
        self.timer_text = ""
        self.timer_progress = 0.0

        # Active Hearing, Direct Response & Downloads State
        self.active_hearing_enabled = self.config_data.get("active_hearing", True)
        self.tts_enabled = tts_engine.enabled
        self.voice_volume = int(self.config_data.get("voice_volume", 100))
        try:
            tts_engine.set_volume(self.voice_volume)
        except Exception:
            pass
        self.is_reply_view_open = False
        self.reply_data = None
        self.is_music_mode = False
        self._auto_opened_media = False
        self._user_dismissed_track = None
        self._media_stopped_t0 = None
        self._last_music_check_t = 0.0
        self.download_active = False
        self.download_progress = 0.0
        self.download_dest_path = None
        self._telemetry_cache = None
        self._telemetry_cache_t = 0.0

        self.current_state = "IDLE"  # IDLE, THINKING, TOOL, COMPLETE, PROMPTING, LISTENING
        self.status_title = ""
        self.status_detail = ""
        self.state_color = COLOR_IDLE
        self.pulse_phase = 0.0

        # Notch Aura Settings & Persistence
        self.aura_enabled = self.config_data.get("aura_enabled", True)
        aura.enabled = self.aura_enabled
        aura.auto_sleep_seconds = float(self.config_data.get("aura_auto_sleep_seconds", 60))
        self.aura_reduced_motion = self.config_data.get("aura_reduced_motion", False)
        aura.reduced_motion = self.aura_reduced_motion
        self.aura_true_glow = self.config_data.get("aura_true_glow", False)

        # Hardware-accelerated double-buffered Canvas
        self.canvas = tk.Canvas(self, bg=TRANS_KEY, highlightthickness=0)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # Reusable canvas tags list (No glow, ripple or outline effects)
        self.canvas_aura_underglow = []
        self.canvas_aura_rim_arc = None
        self.canvas_aura_ripples = []

        # Mascot (Friday)
        self.mascot = CosmoMascot(self.canvas, x=24, y=22, size=30)
        self.state_color = COLOR_IDLE

        # Prompt input widget (docked inside canvas with macOS Sequoia Glassmorphism)
        self.prompt_frame = tk.Frame(self, bg=NOTCH_BG)
        self.prompt_var = tk.StringVar()
        
        # Frosted glass inner capsule frame
        self.prompt_inner = tk.Frame(
            self.prompt_frame,
            bg="#080c16",
            highlightthickness=1,
            highlightbackground="#1b253b",
            highlightcolor="#38bdf8"
        )
        self.prompt_inner.pack(fill=tk.BOTH, expand=True, padx=2, pady=2)

        self.prompt_entry = tk.Entry(
            self.prompt_inner,
            textvariable=self.prompt_var,
            bg="#080c16",
            fg=TEXT_HERO,
            insertbackground="#38bdf8",
            relief=tk.FLAT,
            bd=0,
            font=("Segoe UI", 9)
        )
        self.prompt_entry.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(10, 4), ipady=3)
        def _on_enter(event):
            self._submit_prompt()
            return "break"
        def _on_escape(event):
            self._close_prompt_bar()
            return "break"
        self.prompt_entry.bind("<Return>", _on_enter)
        self.prompt_entry.bind("<Escape>", _on_escape)

        self.btn_mic_in_bar = tk.Button(
            self.prompt_inner,
            text="🎙️",
            bg="#111c2e",
            fg="#38bdf8",
            activebackground="#1e2c47",
            activeforeground="#38bdf8",
            relief=tk.FLAT,
            bd=0,
            font=("Segoe UI Emoji", 10),
            command=self._start_speech_dictation,
            cursor="hand2"
        )
        self.btn_mic_in_bar.pack(side=tk.RIGHT, padx=(2, 4), pady=2)

        self.btn_send_in_bar = tk.Button(
            self.prompt_inner,
            text="Send ➔",
            bg="#0284c7",
            fg="#ffffff",
            activebackground="#0369a1",
            activeforeground="#ffffff",
            relief=tk.FLAT,
            bd=0,
            font=("Segoe UI", 8, "bold"),
            command=self._submit_prompt,
            cursor="hand2"
        )
        self.btn_send_in_bar.pack(side=tk.RIGHT, padx=(0, 6), pady=2)

        # Focus & text tracking for Apple-style prompt capsule
        self.prompt_has_focus = False
        def _on_entry_focus_in(event):
            self.prompt_has_focus = True
            if self.prompt_var.get() == "Ask Friday anything":
                self.prompt_var.set("")
                self.prompt_entry.configure(fg="#FFFFFF")
            self._last_scene_sig = None

        def _on_entry_focus_out(event):
            self.prompt_has_focus = False
            if not self.prompt_var.get().strip():
                self.prompt_var.set("Ask Friday anything")
                self.prompt_entry.configure(fg="#8C8C8C")
            self._last_scene_sig = None

        self.prompt_entry.bind("<FocusIn>", _on_entry_focus_in)
        self.prompt_entry.bind("<FocusOut>", _on_entry_focus_out)
        try:
            self.prompt_var.trace_add("write", lambda *a: setattr(self, "_last_scene_sig", None))
        except Exception:
            pass

        if getattr(self, "ui_style", "classic") == "apple":
            self.btn_mic_in_bar.pack_forget()
            self.btn_send_in_bar.pack_forget()
            self.prompt_frame.configure(bg="#1C1C1E")
            self.prompt_inner.configure(bg="#1C1C1E", bd=0, highlightthickness=0)
            self.prompt_entry.configure(bg="#1C1C1E", fg="#9A9A9E", insertbackground=self.ui_accent, font=("Segoe UI Semibold", 10), bd=0, highlightthickness=0)
            self.prompt_var.set("Ask Friday anything")

        # Background Watchers & Hotkeys
        self.event_queue = queue.Queue()
        self.watcher = TranscriptWatcher(self.event_queue)
        self.watcher.start()

        # Game Auto-Hide Sentinel (Auto-hides during full-screen games & exclusive sessions)
        self.is_game_hidden = False
        self.is_manually_hidden = False
        start_game_detector(self._on_game_state_changed, get_island_hwnd=lambda: self.winfo_id())

        # Global Hotkeys (Customizable & Dynamically Reconfigurable)
        self.hotkey_prompt = self.config_data.get("hotkey_prompt", "Ctrl+Shift+Space")
        self.hotkey_toggle = self.config_data.get("hotkey_toggle", "Ctrl+Shift+H")
        self.hotkey_stop = self.config_data.get("hotkey_stop", "Ctrl+Shift+S")
        # Command Palette Overlay (Milestone M5)
        self.palette = CommandPalette(master=self, on_dispatch=self._process_user_request)

        self.hotkey_mgr = start_hotkey_listener(
            self._on_hotkey_triggered,
            self._on_toggle_visibility_hotkey,
            lambda: self.run_on_ui(self.interrupt_and_stop),
            on_aura_hotkey=lambda: self.run_on_ui(self._cycle_aura_state),
            on_palette_hotkey=lambda: self.run_on_ui(self.palette.show),
            initial_prompt=self.hotkey_prompt,
            initial_toggle=self.hotkey_toggle,
            initial_stop=self.hotkey_stop,
            initial_aura="Ctrl+Shift+A",
            initial_palette="Ctrl+Shift+P"
        )

        # Start Smart Clipboard Sentinel in background
        def _on_clip(item):
            self.run_on_ui(lambda: self._on_clipboard_updated(item))
        clipboard_manager.on_new_clip = _on_clip
        clipboard_manager.start()

        # Start Private Telegram Bot Gateway in background
        telegram_bridge.island_app = self
        telegram_bridge.on_remote_command = lambda text: self.run_on_ui(lambda: self._on_remote_telegram_command(text))
        telegram_bridge.start()
        dispatcher.register_island(self)

        # Attach Real-Time GPS Location Engine to Telegram Bridge
        try:
            from location_service import location_service
            location_service.attach_to_telegram_bridge(telegram_bridge)
        except Exception as e:
            print(f"[Island] Location service attach error: {e}")

        # Attach Computer Battery Watching & Background Sentinel
        try:
            from battery_service import battery_service
            battery_service.attach_to_telegram_bridge(telegram_bridge)

            def _on_battery_alert(alert_type, title, message):
                def _trigger_battery_card():
                    self.battery_card_until = time.time() + 4.0
                    self._update_mode_targets()
                    self.after(4100, self._update_mode_targets)
                self.run_on_ui(_trigger_battery_card)

                if alert_type == "BATTERY_PROTECTION_95":
                    def _ui_alert():
                        self.set_state(AuraState.ALERT, "")
                        self._show_reply(title, message, speak=True)
                    self.run_on_ui(_ui_alert)
                else:
                    self.run_on_ui(lambda: self._show_reply(title, message, speak=True))

                try:
                    if telegram_bridge and getattr(telegram_bridge, "is_configured", False):
                        badge = "🛑" if alert_type == "BATTERY_PROTECTION_95" else "🔋"
                        telegram_bridge.send_notification(f"{badge} <b>{title}</b>\n\n{message}")
                except Exception:
                    pass

            battery_service.set_active_checker(
                lambda: (not getattr(self, "is_sleeping", False)) and (getattr(self, "state", None) is not AuraState.SLEEP)
            )
            battery_service.start_battery_sentinel(on_alert=_on_battery_alert)
        except Exception as e:
            print(f"[Island] Battery service attach error: {e}")

        # Attach Master Sound Controller
        try:
            from sound_controller import sound_controller
            sound_controller.attach_to_telegram_bridge(telegram_bridge)
        except Exception as e:
            print(f"[Island] Sound controller attach error: {e}")

        # Attach Extended Telegram Commands
        try:
            from telegram_extensions import attach_recent_commands_to_telegram
            attach_recent_commands_to_telegram(telegram_bridge)
        except Exception as e:
            print(f"[Island] Telegram extensions attach error: {e}")

        # Start Local Live Screen & Touchpad Web Server (HTTP 8765, WebSocket 8766)
        try:
            from live_screen_server import live_screen_server
            if not live_screen_server.is_running:
                live_screen_server.start()
        except Exception as e:
            print(f"[Island] Live screen server start error: {e}")

        # Interactive Canvas Event Routing & Global Stop Keys
        self.canvas.bind("<Button-1>", self._on_canvas_click)
        self.canvas.bind("<Motion>", self._on_canvas_motion)
        self.canvas.bind("<Leave>", self._on_canvas_leave)
        self.bind_all("<Escape>", lambda e: self.interrupt_and_stop())

        # Start 60 FPS Fluid Motion Loop
        self.after(16, self._tick)
        self.after(50, lambda: enforce_native_topmost(self))

        # Startup Greeting: "Hi BruceB"
        self.after(900, self._startup_greeting)

        # Startup Smart Email Brief (runs in background if configured & enabled)
        try:
            from email_brief import trigger_startup_email_brief_async
            self.after(1200, lambda: trigger_startup_email_brief_async(
                telegram_bridge=telegram_bridge,
                tts_engine=tts_engine,
                delay_seconds=6.0,
            ))
        except Exception:
            pass

        # Start Persistent Alarms & Reminders Daemon
        try:
            from reminders import reminder_manager
            def _on_reminder_due(item):
                msg = f"{item.get('kind', 'Reminder').title()}: {item.get('message', '')}"
                self.set_state(AuraState.ALERT, msg[:28])
                if tts_engine:
                    tts_engine.speak_async(f"Sir, {msg}")
                if telegram_bridge and telegram_bridge.allowed_user_id:
                    telegram_bridge.send_message(telegram_bridge.allowed_user_id, f"⏰ <b>{msg}</b>")
                self.run_on_ui(lambda: self._show_reply("⏰ Reminder", msg, speak=False))
            reminder_manager.start(_on_reminder_due)
        except Exception:
            pass

    # ---------------- Startup Greeting ----------------
    def _startup_greeting(self):
        # Smoothly expand the Island on startup so the user immediately sees Friday!
        self.status_title = "Friday Online ✨"
        self.status_detail = "At your service, Sir"
        self.state_color = COLOR_COMPLETE
        if not getattr(self, "fixed_size", False):
            self.spring_w.target = float(self.expanded_w)
        self.mascot.set_state("SPEAKING")
        self.lift()
        self.wm_attributes("-topmost", True)

        def _on_greeting_done():
            def _ui_done():
                self._set_idle()
                # Start continuous active hearing only AFTER startup greeting has fully spoken and echo cleared
                if self.active_hearing_enabled and not speech_recognizer.is_active_hearing:
                    self.after(400, lambda: speech_recognizer.start_active_hearing(
                        self._on_speech_heard,
                        lambda s, m: self.run_on_ui(lambda: self._on_speech_status(s, m)),
                        callback_on_interrupt=lambda: self.run_on_ui(self.interrupt_and_stop)
                    ))
            self.run_on_ui(_ui_done)

        # Fail-safe startup hearing timer: ensures mic is listening within 4.5s even if TTS is disabled/blocked
        self.after(4500, lambda: _on_greeting_done() if (self.active_hearing_enabled and not speech_recognizer.is_active_hearing) else None)

        if self.tts_enabled:
            tts_engine.speak_async("Hi BruceB! Friday is online and ready for you.", on_done=_on_greeting_done)
        else:
            self.after(2500, _on_greeting_done)

    def _recenter_notch(self):
        """Ensures the Notch remains anchored at the exact horizontal center of the primary display."""
        cur_sw = self.winfo_screenwidth()
        if sys.platform == "win32":
            try:
                import ctypes
                cx = ctypes.windll.user32.GetSystemMetrics(0)
                if cx > 0:
                    cur_sw = cx
            except Exception:
                pass

        desired_x = int((cur_sw - self.max_w) / 2)
        if desired_x != self.pos_x:
            self.screen_w = cur_sw
            self.pos_x = desired_x
            self.geometry(f"{self.max_w}x{self.max_h}+{self.pos_x}+{self.pos_y}")

    # ---------------- 60 FPS Fluid Motion Loop ----------------
    def _tick(self):
        self._process_events()

        # Update Notch Aura state machine and color transitions
        prev_aura_state = aura.get_state()
        now = time.perf_counter()
        aura.update(now)
        if aura.get_state() != prev_aura_state:
            self._update_mode_targets()

        # Re-assert always-on-top periodically (every 900 frames) using pure Win32 TOPMOST without resetting DWM hooks
        if not self.is_manually_hidden and not self.is_game_hidden and self.state is not AuraState.SLEEP:
            if self.frame_count % 900 == 0:
                enforce_native_topmost(self)
                self._recenter_notch()

        # Ultra-smooth sub-stepped fluid spring physics with real delta time
        dt = min(0.035, max(0.005, now - self.last_frame_time))
        self.last_frame_time = now
        self.frame_count += 1
        self.wave_phase += dt * 3.2

        # Drain thread-safe state queue
        while not self.aura_queue.empty():
            st, txt = self.aura_queue.get_nowait()
            self._apply_aura(st, txt)

        # Drain thread-safe UI callback queue
        q = self.__dict__.get("ui_queue")
        if q is not None:
            while not q.empty():
                try:
                    cb = q.get_nowait()
                    cb()
                except Exception as e:
                    print(f"[UI Queue Error] {e}")

        self._rules_aura(now)
        self._update_aura(now, dt)

        # Enforce permanent fixed notch dimensions when fixed_size is active
        if getattr(self, "fixed_size", False) is True:
            if not getattr(self.spring_w, "locked", False) or self.spring_w.target != float(self.compact_w):
                self.spring_w.lock(self.compact_w)
            if not getattr(self.spring_h, "locked", False) or self.spring_h.target != float(self.compact_h):
                self.spring_h.lock(self.compact_h)

        sub_dt = dt / 2.0
        for _ in range(2):
            cur_w = self.spring_w.update(sub_dt)
            cur_h = self.spring_h.update(sub_dt)

        # High-performance, stable hover hit-testing
        pill_x1 = (self.max_w - cur_w) / 2
        pill_x2 = pill_x1 + cur_w
        pill_y1 = 0
        pill_y2 = cur_h

        # Use canvas-tracked coordinates for 100% precision regardless of DPI scaling
        if self.last_mouse_x is not None:
            mx = float(self.last_mouse_x)
            my = float(self.last_mouse_y)
        else:
            mx = float(self.winfo_pointerx() - self.pos_x)
            my = float(self.winfo_pointery() - self.pos_y)

        # Generous, stable hit area:
        # In compact mode: covers the top notch
        # In expanded mode: covers the full flyout menu so moving down NEVER prematurely collapses!
        if getattr(self, "fixed_size", False) is True:
            is_over = (pill_x1 - 8 <= mx <= pill_x2 + 8) and (0 <= my <= cur_h + 8)
        elif not self.is_hovered:
            is_over = (pill_x1 - 8 <= mx <= pill_x2 + 8) and (0 <= my <= max(44.0, cur_h) + 6)
        else:
            menu_target_h = max(cur_h, self.spring_h.target)
            exp_x1 = (self.max_w - self.expanded_w) / 2 - 14
            exp_x2 = exp_x1 + self.expanded_w + 28
            is_over = (exp_x1 <= mx <= exp_x2) and (0 <= my <= menu_target_h + 18)

        # In SLEEP or MUSIC mode, do NOT expand on hover or open menus
        if (getattr(self, "state", None) is AuraState.SLEEP) or (getattr(self, "is_sleeping", False) is True) or getattr(self, "is_music_mode", False):
            is_over = False
            self.is_hovered = False

        if is_over:
            aura.on_activity()
            self.hover_leave_frames = 0
            if not self.is_hovered and not self.is_prompt_bar_open:
                self._on_mouse_enter()
        else:
            if self.is_hovered and not self.is_prompt_bar_open and not self.active_sub_view and not self.pending_approval:
                self.hover_leave_frames += 1
                if self.hover_leave_frames >= 7:
                    self._on_mouse_leave()
                    self.hover_leave_frames = 0

        # Adaptive Frame Rate & Animation Check
        is_apple = getattr(self, "ui_style", "classic") == "apple"
        is_moving = (
            abs(self.spring_w.val - self.spring_w.target) > 0.25
            or abs(self.spring_h.val - self.spring_h.target) > 0.25
        )
        is_speaking = bool(getattr(tts_engine, "is_speaking", False) is True) or getattr(self, "state", None) is AuraState.SPEAKING
        is_active_st = getattr(self, "state", None) in (AuraState.LISTENING, AuraState.WORKING)
        is_animating = (
            is_moving
            or is_speaking
            or is_active_st
            or (getattr(self, "timer_active", False) is True)
            or (getattr(self, "download_active", False) is True)
            or (getattr(self, "ripple_active", False) is True)
        )

        # Scene signature caching to skip redundant redraws when idle/settled (Section 9)
        settled = not is_moving
        if is_apple:
            cur_sig = (
                str(getattr(self, "state", None)),
                round(cur_w, 1),
                round(cur_h, 1),
                getattr(self, "text", ""),
                bool(getattr(self, "timer_active", False) is True),
                bool(getattr(self, "download_active", False) is True),
                bool(getattr(self, "is_prompt_bar_open", False) is True),
                bool(getattr(self, "is_hovered", False) is True),
                getattr(self, "active_sub_view", None),
                bool(getattr(self, "pending_approval", None)),
                bool(getattr(self, "is_reply_view_open", False) is True),
                bool(getattr(self, "is_music_mode", False) is True),
                round(self.v.get("lid", 0.0), 2) if hasattr(self, "v") and isinstance(self.v, dict) else 0.0,
                round(self.v.get("happy", 0.0), 2) if hasattr(self, "v") and isinstance(self.v, dict) else 0.0,
                round(self.v.get("glint", 0.0), 2) if hasattr(self, "v") and isinstance(self.v, dict) else 0.0,
                round(self.gx, 2) if hasattr(self, "gx") and not hasattr(self.gx, "_mock_name") else 0.0,
                round(self.gy, 2) if hasattr(self, "gy") and not hasattr(self.gy, "_mock_name") else 0.0,
                round(self.tx, 2) if hasattr(self, "tx") and not hasattr(self.tx, "_mock_name") else 0.0,
                round(self.ty, 2) if hasattr(self, "ty") and not hasattr(self.ty, "_mock_name") else 0.0,
            )
            if settled and cur_sig == getattr(self, "_last_scene_sig", None) and not is_animating:
                # Skip _render entirely when scene has not changed
                pass
            else:
                try:
                    self._render(cur_w, cur_h, pill_x1, pill_x2, mx, my)
                    self._last_scene_sig = cur_sig
                except Exception as e:
                    print(f"[Render Error] {e}")
        else:
            cur_sig = (
                str(getattr(self, "state", None)),
                round(cur_w, 1),
                round(cur_h, 1),
                bool(getattr(self, "is_hovered", False)),
                getattr(self, "active_sub_view", None),
                int(mx // 6) if self.is_hovered else 0,
                int(my // 6) if self.is_hovered else 0,
            )
            if settled and cur_sig == getattr(self, "_last_scene_sig", None) and not is_animating:
                pass
            else:
                try:
                    self._render(cur_w, cur_h, pill_x1, pill_x2, mx, my)
                    self._last_scene_sig = cur_sig
                except Exception as e:
                    print(f"[Render Error] {e}")

        # Adaptive Frame Rate:
        # - Fluid 60 FPS (~16ms) during motion, hover expansion, speech, or active transitions
        # - Low-power 4 Hz (250ms) when resting / idle (mouse motion wakes immediately at 0ms)
        # - 2 Hz (500ms) when hidden
        if self.is_game_hidden or self.is_manually_hidden:
            frame_delay = 500
            self._is_resting = True
        elif is_animating or self.is_hovered:
            frame_delay = 25 if is_active_st else 16  # 40 FPS silky water / 60 FPS morphs without Tk lag
            self._is_resting = False
        else:
            frame_delay = 250  # 4 Hz low-power resting heartbeat
            self._is_resting = True

        self._tick_job = self.after(frame_delay, self._tick)

    def _on_canvas_motion(self, event):
        self.last_mouse_x = event.x
        self.last_mouse_y = event.y
        if getattr(self, "state", None) is not AuraState.SLEEP and (getattr(self, "is_sleeping", False) is not True):
            aura.on_activity()
        # Instantly wake up the tick loop on mouse movement if resting, giving 0ms latency
        if getattr(self, "_is_resting", False):
            self._is_resting = False
            if hasattr(self, "_tick_job") and self._tick_job:
                try:
                    self.after_cancel(self._tick_job)
                except Exception:
                    pass
                self._tick_job = self.after_idle(self._tick)

        # Update cursor to hand2 when hovering over interactive buttons like the Settings button
        btn_pos = getattr(self, "_settings_btn_pos", None)
        if isinstance(btn_pos, (tuple, list)) and len(btn_pos) >= 3:
            bx, by, br = btn_pos[0], btn_pos[1], btn_pos[2]
            if (bx - br - 4 <= event.x <= bx + br + 4) and (by - br - 4 <= event.y <= by + br + 4):
                try:
                    self.canvas.configure(cursor="hand2")
                except Exception:
                    pass
                return

        try:
            current_tags = self.canvas.gettags("current")
            if any(t.startswith("act_") or t.startswith("btn_") for t in current_tags):
                self.canvas.configure(cursor="hand2")
            else:
                self.canvas.configure(cursor="")
        except Exception:
            pass

    def _on_canvas_leave(self, event):
        self.last_mouse_x = None
        self.last_mouse_y = None
        try:
            self.canvas.configure(cursor="")
        except Exception:
            pass

    # ---------------- Game & Visibility Sentinel ----------------
    def _on_game_state_changed(self, is_gaming: bool):
        self.is_game_hidden = is_gaming
        self.after(0, self._update_visibility)

    def _on_toggle_visibility_hotkey(self):
        self.after(0, self._toggle_manual_visibility)

    def _toggle_manual_visibility(self):
        self.is_manually_hidden = not self.is_manually_hidden
        self._update_visibility()
        if not self.is_manually_hidden and not self.is_game_hidden:
            self.status_title = "Friday Active 🚀"
            self.status_detail = "Press Ctrl+Shift+H to Hide"
            self.state_color = COLOR_COMPLETE
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)
            self.after(3500, self._set_idle)

    def _update_visibility(self):
        should_hide = self.is_manually_hidden or self.is_game_hidden
        self.is_visible = not should_hide
        if should_hide:
            self.withdraw()
            if sys.platform == "win32":
                try:
                    import ctypes
                    user32 = ctypes.windll.user32
                    inner_hwnd = self.winfo_id()
                    parent_hwnd = user32.GetParent(inner_hwnd)
                    root_hwnd = parent_hwnd if parent_hwnd else inner_hwnd
                    user32.ShowWindow(root_hwnd, 0)
                except Exception:
                    pass
        else:
            self.deiconify()
            self.lift()
            self.wm_attributes("-topmost", True)
            if sys.platform == "win32":
                try:
                    import ctypes
                    user32 = ctypes.windll.user32
                    inner_hwnd = self.winfo_id()
                    parent_hwnd = user32.GetParent(inner_hwnd)
                    root_hwnd = parent_hwnd if parent_hwnd else inner_hwnd
                    user32.ShowWindow(root_hwnd, 5)
                except Exception:
                    pass
            enforce_native_topmost(self)
            self._recenter_notch()
            self.update_idletasks()

    # ---------------- Hover & Mode Controls ----------------
    # ---------------- Thread-Safe Aura State Queue & Rules ----------------
    def run_on_ui(self, fn):
        """Thread-safe mechanism for worker threads to dispatch UI callbacks to the main loop."""
        q = self.__dict__.get("ui_queue")
        if q is not None:
            q.put(fn)
        else:
            self.after(0, fn)

    def set_state(self, state, text=""):
        """Expose island.set_state(AuraState, text) as thread-safe (queue only)."""
        if isinstance(state, str):
            state = AuraState.from_any(state)
        self.aura_queue.put((state, text))

    def _apply_aura(self, state, text=""):
        state = AuraState.from_any(state)
        if (getattr(self, "is_sleeping", False) is True) and state is not AuraState.SLEEP:
            return
        if state is AuraState.SLEEP:
            self.is_sleeping = True
        else:
            self.is_sleeping = False
        p = PROFILE.get(state, PROFILE[AuraState.IDLE])
        self.state = state
        self.current_state = state.name
        if p["text"]:
            self.text = text or p["label"]
        else:
            self.text = text
        self.state_t0 = time.perf_counter()
        self.activity = self.state_t0
        self.mascot.set_state(state)
        self.mascot.set_mood(state.value)
        if hasattr(self, "apple_eyes") and self.apple_eyes is not None:
            self.apple_eyes.set_mood(state.name)
        self._update_mode_targets()

    def _rules_aura(self, now):
        if self.state is AuraState.DONE and now - self.state_t0 > 3.5 and not getattr(self, "demo", False):
            self._apply_aura(AuraState.IDLE, "")

        is_menu_active = (self.is_hovered or self.is_prompt_bar_open or self.pending_approval or
                          self.is_reply_view_open or self.active_sub_view or
                          self.timer_active)

        # Safety watchdog: If Friday is in THINKING or WORKING for > 6.0s without an active menu/task, auto-recover to IDLE
        if self.state in (AuraState.THINKING, AuraState.WORKING) and (now - self.state_t0 > 6.0) and not is_menu_active:
            self._apply_aura(AuraState.IDLE, "")
            self.status_title = "Friday Active 🚀"
            self.status_detail = "Ready for your next command, Sir."

        if self.auto_sleep and self.state is AuraState.IDLE and not is_menu_active and (now - self.activity > self.auto_sleep):
            self._apply_aura(AuraState.SLEEP, "")

        # Automatic Music Mode Sentinel:
        # When user is listening to music, Friday automatically opens music player mode!
        if (getattr(self, "is_sleeping", False) is not True) and (getattr(self, "state", None) is not AuraState.SLEEP):
            if not getattr(self, "is_manually_hidden", False) and not getattr(self, "is_game_hidden", False):
                if not getattr(self, "is_prompt_bar_open", False) and not getattr(self, "pending_approval", None):
                    if now - getattr(self, "_last_music_check_t", 0.0) > 3.0:
                        self._last_music_check_t = now
                        self._check_auto_music_mode()

        # Proactive 10-minute meeting alerts, PC health alerts, and 1x update check
        if now - getattr(self, "_last_proactive_check_t", 0.0) > 30.0:
            self._last_proactive_check_t = now
            self._run_proactive_sentinels_bg()

    def _update_aura(self, now, dt):
        p = PROFILE.get(self.state, PROFILE[AuraState.IDLE])
        ks = 1 - math.exp(-dt * 10)

        # Voice Listening Eye Shading & Transition (Blue <-> Pink over 3.5s to 4.0s)
        # Progressively shifts from Friday Blue to Blossom Pink while listening,
        # and fades smoothly back to Blue when quiet or not speaking.
        is_listening = (
            not ((getattr(self, "is_sleeping", False) is True) or getattr(self, "state", None) is AuraState.SLEEP) and
            (
                self.state is AuraState.LISTENING or
                getattr(speech_recognizer, "is_listening", False) or
                getattr(speech_recognizer, "_in_speech", False)
            )
        )

        target_progress = 1.0 if is_listening else 0.0
        TRANSITION_DURATION = 3.8  # ~3.8 seconds slow fade and shade

        if not hasattr(self, "listening_eye_progress"):
            self.listening_eye_progress = 0.0

        if target_progress > self.listening_eye_progress:
            self.listening_eye_progress = min(1.0, self.listening_eye_progress + dt / TRANSITION_DURATION)
        elif target_progress < self.listening_eye_progress:
            self.listening_eye_progress = max(0.0, self.listening_eye_progress - dt / TRANSITION_DURATION)

        t = self.listening_eye_progress
        smooth_t = t * t * (3.0 - 2.0 * t)  # Hermite cubic smoothstep

        COLOR_BLUE = rgb("#38bdf8")
        COLOR_PINK = rgb("#f472b6")

        if self.state in (AuraState.IDLE, AuraState.LISTENING):
            # Smoothly shade from Friday Blue -> Royal Purple -> Magenta -> Pink
            self.accent = mix(COLOR_BLUE, COLOR_PINK, smooth_t)
        else:
            kc = 1 - math.exp(-dt * 7)
            self.accent = mix(self.accent, rgb(p["accent"]), kc)
        for key in ("ew", "eh", "happy", "glint", "layout"):
            self.v[key] += (p[key] - self.v[key]) * ks
        self.v["text"] += (p["text"] - self.v["text"]) * (1 - math.exp(-dt * (9 if p["text"] else 14)))
        base_lid = 1.0 if self.state is AuraState.SLEEP else 0.0
        self.v["lid"] += (base_lid - self.v["lid"]) * ks

        if now > self.wander_t:
            self.tx = random.uniform(-1, 1) * 3.0
            self.ty = random.uniform(-1, 1) * 1.5
            self.wander_t = now + random.uniform(2.0, 3.8)
        if self.state is AuraState.SLEEP:
            self.tx = self.ty = 0.0
        g = 1 - math.exp(-dt * 9)
        self.gx += (self.tx - self.gx) * g
        self.gy += (self.ty - self.gy) * g
        if self.blink_t0 is None and now >= self.blink_next and self.state is not AuraState.SLEEP:
            self.blink_t0 = now

    def _blink(self, now):
        if self.blink_t0 is None:
            return 0.0
        p = (now - self.blink_t0) / 0.18
        if p >= 1:
            self.blink_t0 = None
            self.blink_next = now + random.uniform(3.2, 5.2)
            return 0.0
        return 0.5 - 0.5 * math.cos(2 * math.pi * p)

    def run_auto_demo(self):
        """Runs the aura_island demonstration cycle."""
        self.demo = True
        self.demo_idx = 0
        self._demo_step()

    def _demo_step(self):
        if not getattr(self, "demo", False):
            return
        s, txt, d = DEMO[self.demo_idx % len(DEMO)]
        self.demo_idx += 1
        self.set_state(s, txt)
        self.after(int(d * 1000), self._demo_step)

    def _on_mouse_enter(self):
        self.is_hovered = True
        self.hover_leave_frames = 0
        self.ripple_active = True
        self.ripple_rad = 4.0
        self._update_mode_targets()

    def _on_mouse_leave(self):
        self.is_hovered = False
        self.hover_leave_frames = 0
        self._update_mode_targets()

    def _update_mode_targets_apple(self):
        if getattr(self, "fixed_size", False) is True:
            if hasattr(self, "spring_w"):
                self.spring_w.target = float(self.compact_w)
                if hasattr(self.spring_w, "lock"):
                    self.spring_w.lock(self.compact_w)
            if hasattr(self, "spring_h"):
                self.spring_h.target = float(self.compact_h)
                if hasattr(self.spring_h, "lock"):
                    self.spring_h.lock(self.compact_h)
            if hasattr(self, "prompt_frame") and not getattr(self, "is_prompt_bar_open", False):
                self.prompt_frame.place_forget()
            return

        now = time.time()
        is_fixed = (getattr(self, "fixed_size", False) is True)

        if getattr(self, "is_music_mode", False):
            self.spring_w.target = float(self.compact_w if is_fixed else self.music_mode_w)
            self.spring_h.target = float(self.compact_h if is_fixed else self.music_mode_h)
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "is_prompt_bar_open", False):
            self.spring_w.target = 420.0
            self.spring_h.target = 140.0
            if hasattr(self, "prompt_frame") and hasattr(self, "prompt_entry"):
                w = 420
                x1 = int((self.max_w - w) / 2)
                self.prompt_frame.place(x=x1 + 36, y=78, width=304, height=30)
                self.prompt_entry.focus_set()
        elif getattr(self, "pending_approval", None):
            self.spring_w.target = 420.0
            self.spring_h.target = float(getattr(self, "approval_h", 82))
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "is_reply_view_open", False):
            self.spring_w.target = 420.0
            self.spring_h.target = float(getattr(self, "reply_h", 145))
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "active_sub_view", None) == "SETTINGS":
            self.spring_w.target = 420.0
            self.spring_h.target = float(getattr(self, "settings_menu_h", 210))
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "active_sub_view", None) == "FEATURES":
            self.spring_w.target = 420.0
            self.spring_h.target = float(getattr(self, "features_menu_h", 300))
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "active_sub_view", None) == "HELP":
            self.spring_w.target = 420.0
            self.spring_h.target = float(getattr(self, "help_menu_h", 210))
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "active_sub_view", None) == "CUSTOMIZE":
            self.spring_w.target = 420.0
            self.spring_h.target = float(getattr(self, "customize_menu_h", 240))
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "active_sub_view", None) == "HOTKEYS":
            self.spring_w.target = 420.0
            self.spring_h.target = float(getattr(self, "hotkey_menu_h", 240))
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "active_sub_view", None) == "TIMER":
            self.spring_w.target = float(self.compact_w if is_fixed else 240.0)
            self.spring_h.target = float(self.compact_h if is_fixed else 60.0)
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "active_sub_view", None) == "MEDIA":
            self.spring_w.target = float(self.compact_w if is_fixed else 380.0)
            self.spring_h.target = float(self.compact_h if is_fixed else 68.0)
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "active_sub_view", None):
            self.spring_w.target = 420.0
            self.spring_h.target = float(getattr(self, "sub_menu_h", 155))
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "is_hovered", False):
            # Section 7: Hover on COMPACT: width +6 px over 150 ms (suppressed in fixed size)
            if self.state == AuraState.IDLE:
                self.spring_w.target = float(self.compact_w if is_fixed else 186.0)
                self.spring_h.target = float(self.compact_h if is_fixed else 34.0)
            else:
                self.spring_w.target = float(self.compact_w if is_fixed else 420.0)
                self.spring_h.target = float(self.compact_h if is_fixed else getattr(self, "hover_menu_h", 208))
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "timer_active", False) or getattr(self, "download_active", False):
            self.spring_w.target = float(self.compact_w if is_fixed else 240.0)
            self.spring_h.target = float(self.compact_h if is_fixed else 60.0)
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(self, "battery_card_until", 0.0) > now:
            self.spring_w.target = float(self.compact_w if is_fixed else 260.0)
            self.spring_h.target = float(self.compact_h if is_fixed else 65.0)
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
            self.spring_w.target = float(self.compact_w if is_fixed else 150.0)
            self.spring_h.target = float(self.compact_h if is_fixed else 36.0)
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        elif getattr(tts_engine, "is_speaking", False) or (getattr(self, "state", None) is AuraState.SPEAKING):
            self.spring_w.target = float(self.compact_w if is_fixed else 300.0)
            self.spring_h.target = float(self.compact_h if is_fixed else 48.0)
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()
        else:
            p = APPLE_PROFILE.get(self.state, APPLE_PROFILE[AuraState.IDLE])
            self.spring_w.target = float(self.compact_w if (is_fixed or self.state == AuraState.IDLE) else p["w"])
            self.spring_h.target = float(self.compact_h if (is_fixed or self.state == AuraState.IDLE) else p["h"])
            if hasattr(self, "prompt_frame"):
                self.prompt_frame.place_forget()

    def _update_mode_targets(self):
        if getattr(self, "ui_style", "classic") == "apple":
            self._update_mode_targets_apple()
            return
        if getattr(self, "fixed_size", False) is True:
            if hasattr(self, "spring_w"):
                self.spring_w.target = float(self.compact_w)
                if hasattr(self.spring_w, "lock"):
                    self.spring_w.lock(self.compact_w)
            if hasattr(self, "spring_h"):
                self.spring_h.target = float(self.compact_h)
                if hasattr(self, "spring_h"):
                    self.spring_h.target = float(self.compact_h)
                if hasattr(self.spring_h, "lock"):
                    self.spring_h.lock(self.compact_h)
            if hasattr(self, "prompt_frame") and not getattr(self, "is_prompt_bar_open", False):
                self.prompt_frame.place_forget()
            return
        is_fixed = (getattr(self, "fixed_size", False) is True)
        if getattr(self, "is_music_mode", False):
            self.spring_w.target = float(self.compact_w if is_fixed else self.music_mode_w)
            self.spring_h.target = float(self.compact_h if is_fixed else self.music_mode_h)
            self.prompt_frame.place_forget()
        elif self.is_prompt_bar_open:
            self.spring_h.target = float(self.prompt_h)
            self.spring_w.target = float(self.expanded_w)
            w = self.expanded_w
            x = int((self.max_w - w) / 2 + 10)
            self.prompt_frame.place(x=x, y=42, width=w - 20, height=36)
            self.prompt_entry.focus_set()
        elif self.pending_approval:
            self.spring_h.target = float(self.approval_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.is_reply_view_open:
            self.spring_h.target = float(self.reply_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.active_sub_view == "SETTINGS":
            self.spring_h.target = float(self.settings_menu_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.active_sub_view == "FEATURES":
            self.spring_h.target = float(self.features_menu_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.active_sub_view == "HELP":
            self.spring_h.target = float(self.help_menu_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.active_sub_view == "CUSTOMIZE":
            self.spring_h.target = float(self.customize_menu_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.active_sub_view == "HOTKEYS":
            self.spring_h.target = float(self.hotkey_menu_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.active_sub_view == "TIMER":
            self.spring_h.target = float(self.timer_menu_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.active_sub_view == "MEDIA":
            self.spring_h.target = float(self.media_menu_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.active_sub_view:
            self.spring_h.target = float(self.sub_menu_h)
            self.spring_w.target = float(self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.is_hovered:
            self.spring_h.target = float(self.compact_h if is_fixed else self.hover_menu_h)
            self.spring_w.target = float(self.compact_w if is_fixed else self.expanded_w)
            self.prompt_frame.place_forget()
        elif self.timer_active or self.download_active:
            self.spring_h.target = float(self.compact_h if is_fixed else 46.0)
            self.spring_w.target = float(self.compact_w if is_fixed else 330.0)
            self.prompt_frame.place_forget()
        elif approval_manager.has_pending_approval():
            self.spring_h.target = float(self.compact_h if is_fixed else 46.0)
            self.spring_w.target = float(self.compact_w if is_fixed else 330.0)
            self.prompt_frame.place_forget()
        elif (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
            self.spring_h.target = float(self.compact_h if is_fixed else 36.0)
            self.spring_w.target = float(self.compact_w if is_fixed else 145.0)
            self.prompt_frame.place_forget()
        else:
            p = PROFILE.get(self.state, PROFILE[AuraState.IDLE])
            self.spring_h.target = float(self.compact_h if (is_fixed or self.state == AuraState.IDLE) else p["h"])
            self.spring_w.target = float(self.compact_w if (is_fixed or self.state == AuraState.IDLE) else p["w"])
            self.prompt_frame.place_forget()

    def _get_cached_telemetry(self):
        """Telemetry cache with 1.5s TTL to eliminate UI thread overhead while guaranteeing immediate data."""
        now = time.perf_counter()
        if getattr(self, "_telemetry_cache", None) is None or (now - getattr(self, "_telemetry_cache_t", 0.0) > 1.5):
            try:
                from battery_service import battery_service
                b_stat = battery_service.get_battery_status()
            except Exception:
                b_stat = {"percent": 100, "plugged": True, "is_low": False, "summary": "AC Power connected"}
            try:
                from sound_controller import sound_controller
                s_vol, s_muted = sound_controller.get_volume()
            except Exception:
                s_vol, s_muted = 100, False
            self._telemetry_cache = {
                "b_stat": b_stat,
                "s_vol": s_vol,
                "s_muted": s_muted
            }
            self._telemetry_cache_t = now
        return self._telemetry_cache

    def _render_true_glow_stub(self):
        """Architecture stub for optional PIL + UpdateLayeredWindow soft glow."""
        pass

    # ---------------- 60 FPS Fluid Vector Canvas Rendering ----------------
    def _render(self, w, h, x1, x2, mx, my):
        # 1. Clear dynamic canvas items for fluid 60 FPS vector redraw
        self.canvas.delete("all")

        if not self.is_visible:
            return

        is_apple = getattr(self, "ui_style", "classic") == "apple"
        if is_apple:
            # Apple Dynamic Island styling:
            # 1. Dual 1px outline rings for LISTENING (Section 2 & 4)
            st_name = getattr(self.state, "name", str(self.state)).upper()
            is_listening = "LISTENING" in st_name
            if is_listening:
                accent = getattr(self, "ui_accent", "#64D2FF")
                draw_listening_aura_rings(self.canvas, x1, 0, x2, h, min(22.0, h / 2.0), accent)

            # 2. Pure black body (#000000) with 1px hairline (#0F0F0F) outline
            is_fixed = (getattr(self, "fixed_size", False) is True)
            is_card = False if is_fixed else (
                getattr(self, "is_prompt_bar_open", False) or \
                getattr(self, "is_reply_view_open", False) or \
                bool(getattr(self, "pending_approval", None)) or \
                (getattr(self, "active_sub_view", None) in ("MEDIA", "SETTINGS", "FEATURES", "HELP", "CUSTOMIZE", "HOTKEYS"))
            )
            is_capsule = not is_card
            r = min(24.0, h / 2.0) if is_capsule else 32.0
            draw_apple_body(self.canvas, x1, 0, x2, h, r, is_capsule=is_capsule)
        else:
            # 1.5 Ambient cyan halo glow behind the island body
            if getattr(self, "aura_enabled", True):
                glow_h = h + 2.0
                halo_pts1 = squircle_path(x1 - 4.0, 0, x2 + 4.0, glow_h + 2.0, min(24, (glow_h + 2.0) / 2.0))
                self.canvas.create_polygon(halo_pts1, fill="#041220", outline="", tags="aura_halo")
                halo_pts2 = squircle_path(x1 - 2.0, 0, x2 + 2.0, glow_h + 1.0, min(22, (glow_h + 1.0) / 2.0))
                self.canvas.create_polygon(halo_pts2, fill="#082236", outline="", tags="aura_halo")
                halo_pts3 = squircle_path(x1 - 1.0, 0, x2 + 1.0, glow_h, min(21, glow_h / 2.0))
                self.canvas.create_polygon(halo_pts3, fill="#0d3b60", outline="", tags="aura_halo")

            # 2. Main squircle pill: rich dark titanium body with dark border
            self.canvas.create_polygon(squircle_path(x1, 0, x2, h, min(21, h / 2)), fill=BODY, outline=RIM, width=1.2, tags="pill")

            # 2.05 Inner frosted glass plate squircle (for rich layered glassmorphic depth)
            if h > 30 and (x2 - x1) > 60:
                self.canvas.create_polygon(squircle_path(x1 + 1.5, 1.5, x2 - 1.5, h - 1.5, min(20, (h - 3) / 2)), fill=NOTCH_INNER, outline="", tags="pill")

            # 2.1 Top 1px glass specular reflection sheen
            self.canvas.create_line(x1 + 20, 1.2, x2 - 20, 1.2, fill="#38bdf8", width=1.0, tags="pill")

            # 2.2 Top-center camera notch bezel anchor (subtle physical lens notch)
            cx = self.max_w / 2.0
            self.canvas.create_oval(cx - 3.5, 1.5, cx + 3.5, 8.5, fill="#040711", outline="#1e293b", width=0.8, tags="bezel_lens")
            self.canvas.create_oval(cx - 1.5, 3.2, cx + 1.5, 6.2, fill="#0c1a2e", outline="", tags="bezel_lens")
            self.canvas.create_oval(cx - 0.6, 4.2, cx + 0.6, 5.4, fill="#38bdf8", outline="", tags="bezel_lens")

        # 2b. Music Mode: Sleek Song Title + Micro Playback Controls (Backward, Play/Pause, Forward) in Fixed Notch Size
        if getattr(self, "is_music_mode", False):
            cy = h / 2.0
            now_t = time.perf_counter()

            # Retrieve active track information
            track_title = "Playing Music"
            is_playing = True
            try:
                from spotify_controller import spotify_controller
                raw_track = spotify_controller.get_current_track()
                if raw_track and raw_track not in ("Spotify Active", "Spotify Desktop", "Spotify", "Spotify Free", "Spotify Premium", "default ime", "spotifylauncher"):
                    is_playing = True
                    t_clean = raw_track
                    for suffix in (" - YouTube", " - YouTube Music", " - VLC media player"):
                        if t_clean.endswith(suffix):
                            t_clean = t_clean[:-len(suffix)].strip()
                    if " - " in t_clean:
                        parts = t_clean.split(" - ", 1)
                        track_title = parts[1].strip() if len(parts) > 1 else t_clean
                    else:
                        track_title = t_clean
                elif raw_track:
                    track_title = raw_track
                    is_playing = (raw_track != "Spotify Active")
                else:
                    track_title = "Music"
                    is_playing = False
            except Exception:
                pass

            # Right side: Playback controls [ ⏮ Prev ] [ ⏯ Play/Pause ] [ ⏭ Next ]
            next_bx = x2 - 16.0
            play_bx = x2 - 37.0
            prev_bx = x2 - 58.0

            # Hover detection
            has_mouse = (mx is not None and my is not None)
            is_prev_h = has_mouse and (abs(mx - prev_bx) <= 9 and abs(my - cy) <= 12)
            is_play_h = has_mouse and (abs(mx - play_bx) <= 10 and abs(my - cy) <= 12)
            is_next_h = has_mouse and (abs(mx - next_bx) <= 9 and abs(my - cy) <= 12)

            # 1. Previous (Backward) Button
            if is_prev_h:
                self.canvas.create_oval(prev_bx - 9, cy - 9, prev_bx + 9, cy + 9, fill="#262D40", outline="#64D2FF", width=1.0, tags=("ui", "act_media_prev"))
            self.canvas.create_text(
                prev_bx, cy, text="⏮", font=("Segoe UI Symbol", 8, "bold"),
                fill="#64D2FF" if is_prev_h else "#A8B2C4", tags=("ui", "act_media_prev")
            )

            # 2. Play / Pause Button (Elevated frosted glass badge)
            play_r = 9.5
            play_bg = "#262D40" if is_play_h else "#1D2230"
            play_border = "#64D2FF" if is_play_h else "#3B4254"
            self.canvas.create_oval(
                play_bx - play_r, cy - play_r, play_bx + play_r, cy + play_r,
                fill=play_bg, outline=play_border, width=1.0, tags=("ui", "act_media_play_pause")
            )
            if is_playing:
                # Vertical pause bars (||)
                bw, bh, bgap = 2.0, 7.5, 3.0
                bar_col = "#64D2FF" if is_play_h else "#FFFFFF"
                self.canvas.create_rectangle(play_bx - bgap/2 - bw, cy - bh/2, play_bx - bgap/2, cy + bh/2, fill=bar_col, outline="", tags=("ui", "act_media_play_pause"))
                self.canvas.create_rectangle(play_bx + bgap/2, cy - bh/2, play_bx + bgap/2 + bw, cy + bh/2, fill=bar_col, outline="", tags=("ui", "act_media_play_pause"))
            else:
                # Play triangle (▶)
                tri_pts = [play_bx - 2.8, cy - 4.5, play_bx - 2.8, cy + 4.5, play_bx + 4.5, cy]
                self.canvas.create_polygon(tri_pts, fill="#30D158" if is_play_h else "#FFFFFF", outline="", tags=("ui", "act_media_play_pause"))

            # 3. Next (Forward) Button
            if is_next_h:
                self.canvas.create_oval(next_bx - 9, cy - 9, next_bx + 9, cy + 9, fill="#23232C", outline="#64D2FF", width=1.0, tags=("ui", "act_media_next"))
            self.canvas.create_text(
                next_bx, cy, text="⏭", font=("Segoe UI Symbol", 8, "bold"),
                fill="#64D2FF" if is_next_h else "#9E9EA8", tags=("ui", "act_media_next")
            )

            # Left side: Mini Audio Equalizer Bars + Song Name
            eq_x = x1 + 14.0
            eq_col = getattr(self, "ui_accent", "#64D2FF")
            t_anim = now_t * 7.5
            b1_h = 3.5 + 4.5 * abs(math.sin(t_anim)) if is_playing else 3.0
            b2_h = 4.5 + 6.5 * abs(math.sin(t_anim + 1.2)) if is_playing else 5.0
            b3_h = 3.0 + 5.0 * abs(math.sin(t_anim + 2.4)) if is_playing else 3.0

            self.canvas.create_line(eq_x, cy - b1_h/2, eq_x, cy + b1_h/2, fill=eq_col, width=1.8, tags=("ui", "act_open_spotify"))
            self.canvas.create_line(eq_x + 3.8, cy - b2_h/2, eq_x + 3.8, cy + b2_h/2, fill=eq_col, width=1.8, tags=("ui", "act_open_spotify"))
            self.canvas.create_line(eq_x + 7.6, cy - b3_h/2, eq_x + 7.6, cy + b3_h/2, fill=eq_col, width=1.8, tags=("ui", "act_open_spotify"))

            # Song Title (with smooth marquee scroll if long)
            title_start_x = eq_x + 13.0
            avail_w = max(40.0, prev_bx - 10.0 - title_start_x)
            max_chars = max(7, int(avail_w / 6.2))
            clean_str = track_title.strip()
            if len(clean_str) > max_chars:
                extended = clean_str + "    " + clean_str
                marquee_idx = int((now_t * 2.8) % (len(clean_str) + 4))
                disp_str = extended[marquee_idx:marquee_idx + max_chars]
            else:
                disp_str = clean_str

            is_title_h = has_mouse and (title_start_x <= mx <= prev_bx - 10.0 and abs(my - cy) <= 12)
            self.canvas.create_text(
                title_start_x, cy, text=disp_str, font=("Segoe UI Semibold", 8),
                fill="#64D2FF" if is_title_h else "#FFFFFF", anchor="w", tags=("ui", "act_open_spotify")
            )
            return

        is_fixed = (getattr(self, "fixed_size", False) is True)
        is_menu_active = not is_fixed and (self.is_hovered or self.is_prompt_bar_open or self.pending_approval or
                          self.is_reply_view_open or self.active_sub_view or
                          (self.timer_active and self.timer_text) or
                          (is_apple and getattr(self, "battery_card_until", 0.0) > time.time()))

        now_t = time.perf_counter()

        # In Apple mode, render the rich cards (EXPANDED, BATTERY, MEDIA, TIMER, APPROVAL)
        if is_apple:
            if getattr(self, "is_prompt_bar_open", False) and h > 50:
                prompt_val = self.prompt_var.get().strip() if hasattr(self, "prompt_var") else ""
                has_txt = bool(prompt_val and prompt_val != "Ask Friday anything")
                has_foc = getattr(self, "prompt_has_focus", False)
                if hasattr(self, "apple_eyes") and self.apple_eyes is not None:
                    self.apple_eyes.set_mood("idle")
                draw_apple_prompt_card(
                    self.canvas, x1, 0, x2, h, now_t, self.apple_eyes,
                    greeting="", has_text=has_txt, has_focus=has_foc,
                    accent=getattr(self, "ui_accent", "#64D2FF"), fade_t=1.0,
                    eye_scale=getattr(self, "ui_eye_scale", 1.0)
                )
                return

            if getattr(self, "battery_card_until", 0.0) > time.time() and h > 40:
                telem = self._get_cached_telemetry()
                b_stat = telem.get("b_stat", {})
                pct = b_stat.get("percent", 100)
                plugged = b_stat.get("plugged", False)
                low = b_stat.get("is_low", False)
                draw_apple_battery_card(self.canvas, x1, 0, x2, h, pct=pct, is_plugged=plugged, is_low=low, fade_t=1.0)
                return

            if getattr(self, "active_sub_view", None) == "MEDIA" and h > 40:
                try:
                    from spotify_controller import spotify_controller
                    raw_track = spotify_controller.get_current_track()
                    if raw_track and " - " in raw_track:
                        artist, track_title = raw_track.split(" - ", 1)
                        is_playing = True
                    elif raw_track:
                        track_title = raw_track
                        artist = "Spotify Desktop"
                        is_playing = (raw_track != "Spotify Active")
                    else:
                        track_title = "Spotify Desktop"
                        artist = "Ready to play"
                        is_playing = False
                except Exception:
                    track_title = "Spotify Desktop"
                    artist = "Ready to play"
                    is_playing = False
                draw_apple_music_card(self.canvas, x1, 0, x2, h, now_t, track_title=track_title, artist=artist, is_playing=is_playing, fade_t=1.0)
                return

            if getattr(self, "timer_active", False) and not getattr(self, "is_hovered", False) and not getattr(self, "active_sub_view", None) and h > 40:
                draw_apple_timer_card(self.canvas, x1, 0, x2, h, time_text=getattr(self, "timer_text", "") or "25:00", timer_progress=getattr(self, "timer_progress", 0.0), fade_t=1.0)
                return

            if getattr(self, "pending_approval", None) and h > 50:
                draw_apple_approval_card(
                    self.canvas, x1, 0, x2, h,
                    tool_title="Action Approval Required",
                    detail=getattr(self, "pending_approval_msg", "Allow Friday to execute command?"),
                    fade_t=1.0
                )
                return

        if not is_menu_active:
            if is_apple:
                cur_mode = str(self.state)
                if getattr(self, "state", None) is AuraState.SPEAKING or getattr(tts_engine, "is_speaking", False):
                    cur_mode = "SPEAKING"
                elif (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
                    cur_mode = "SLEEP"

                if cur_mode != getattr(self, "_prev_render_state", None):
                    self._prev_render_state = cur_mode
                    self._mode_change_time = now_t
                    if hasattr(self, "apple_eyes") and self.apple_eyes is not None:
                        self.apple_eyes.set_mood(cur_mode)

                el = now_t - getattr(self, "_mode_change_time", 0.0)
                if el < 0.100:
                    fade_t = 0.0
                elif el < 0.550:
                    fade_t = (el - 0.100) / 0.450
                else:
                    fade_t = 1.0

                if fade_t > 0.0 and hasattr(self, "apple_eyes") and self.apple_eyes is not None:
                    draw_apple_state_content(
                        self.canvas,
                        cur_mode,
                        x1, 0, x2, h,
                        now_t,
                        self.apple_eyes,
                        text=self.text,
                        eye_scale=getattr(self, "ui_eye_scale", 1.0),
                        fade_t=fade_t,
                        speaking_text=self.text
                    )
                    try:
                        from island_style import draw_contextual_pill_badge
                        from routines import get_active_focus_profile
                        draw_contextual_pill_badge(
                            self.canvas,
                            x2,
                            h / 2.0,
                            now_t,
                            spotify_playing=bool(getattr(self, "_bg_music_active", False)),
                            timer_progress=(getattr(self, "timer_progress", None) if getattr(self, "timer_active", False) else None),
                            focus_profile=get_active_focus_profile(),
                        )
                    except Exception:
                        pass
            else:
                # EYES DRAWN INSIDE THE PILL ITSELF, NOT IN A SEPARATE LOBE
                cy = min(22.0, h / 2.0)
                v = self.v
                centre = self.max_w / 2.0
                ecx = centre + (x1 + 46 - centre) * v["layout"]
                st = self.state

                if st is AuraState.SLEEP or (getattr(self, "is_sleeping", False) is True):
                    # Peaceful closed sleeping eyes: curved sleeping eyelids (⌒  ⌒)
                    for s in (-1, 1):
                        ex = ecx + s * 13.0
                        ey = cy
                        arc_pts = [
                            ex - 7.0, ey + 2.0,
                            ex - 3.5, ey - 2.5,
                            ex, ey - 3.5,
                            ex + 3.5, ey - 2.5,
                            ex + 7.0, ey + 2.0
                        ]
                        self.canvas.create_line(arc_pts, smooth=True, fill="#64748b", width=2.0, capstyle="round", tags="eyes")
                    z_offset = (now_t * 1.4) % 3.0
                    z_alpha = max(0.0, 1.0 - z_offset / 3.0)
                    if z_alpha > 0.15:
                        self.canvas.create_text(ecx + 28, cy - 1.0 - z_offset * 3.0, text="z",
                                                fill="#64748b", font=("Segoe UI", 7, "bold"), tags="eyes")
                else:
                    pulse = 1 + 0.08 * math.sin((now_t - self.t0) * 6) if st is AuraState.LISTENING else 1.0
                    ew, eh = v["ew"] * pulse, v["eh"] * pulse
                    gx = self.gx + (5 * math.sin((now_t - self.t0) * 4.2) if st is AuraState.WORKING else 0)
                    gy = self.gy
                    lid = max(v["lid"], self._blink(now_t))
                    acc = self.accent
                    core, halo = hexc(acc), hexc(mix(acc, rgb(BODY), 0.8))

                    for s in (-1, 1):
                        ex = ecx + s * (ew / 2 + 5) + gx
                        ey = cy + gy
                        self.canvas.create_polygon(capsule(ex, ey, ew, eh, 2.6), fill=halo, outline="", tags="eyes")
                        self.canvas.create_polygon(capsule(ex, ey, ew, eh), fill=core, outline="", tags="eyes")
                        if v["glint"] > 0.05:
                            r1 = max(1.1, min(2.0, ew * 0.18))
                            gxp1, gyp1 = ex - ew * 0.16, ey - eh * 0.24
                            self.canvas.create_oval(gxp1 - r1, gyp1 - r1, gxp1 + r1, gyp1 + r1,
                                                    fill=hexc(mix(acc, [255, 255, 255], v["glint"] * 0.95)), outline="", tags="eyes")
                            r2 = max(0.6, min(1.1, ew * 0.10))
                            gxp2, gyp2 = ex + ew * 0.16, ey + eh * 0.18
                            self.canvas.create_oval(gxp2 - r2, gyp2 - r2, gxp2 + r2, gyp2 + r2,
                                                    fill=hexc(mix(acc, [255, 255, 255], v["glint"] * 0.85)), outline="", tags="eyes")
                        if lid > 0.01:
                            self.canvas.create_rectangle(ex - ew / 2 - 4, ey - eh / 2 - 4, ex + ew / 2 + 4,
                                                         ey - eh / 2 - 4 + lid * (eh + 8), fill=BODY, outline=BODY, tags="eyes")
                        if v["happy"] > 0.02:
                            top = ey + eh / 2 - v["happy"] * eh * 0.62
                            bottom = ey + eh / 2 + 6
                            self.canvas.create_oval(ex - ew * 0.9, top, ex + ew * 0.9, bottom, fill=BODY, outline=BODY, tags="eyes")
                        # Soft Kawaii Blushing Cheek
                        by = ey + eh / 2 + 2.2
                        bw = ew * 0.55
                        self.canvas.create_oval(ex - bw/2, by - 0.8, ex + bw/2, by + 0.8, fill="#FB7185", outline="", tags="eyes")

                if v["text"] > 0.03 and self.text and not getattr(tts_engine, "is_speaking", False):
                    self.canvas.create_text(x1 + 84, cy, text=self.text, anchor="w", font=("Segoe UI Semibold", 10),
                                            fill=hexc(mix(rgb(BODY), rgb(TEXT), v["text"])), tags="aura_text")

            # When resting in compact mode and wide enough (w >= 240), render left battery & right volume capsules (classic only)
            if not is_apple and w >= 240 and v["layout"] < 0.1:
                telem = self._get_cached_telemetry()
                b_stat = telem.get("b_stat", {})
                b_pct = b_stat.get("percent", 100)
                b_plugged = b_stat.get("plugged", False)
                b_low = b_stat.get("is_low", False)
                is_prot = (b_pct >= 95 and b_plugged)
                b_icon = "🛑" if is_prot else ("⚡" if b_plugged else ("🪫" if b_low else "🔋"))
                b_col = "#fbbf24" if is_prot else ("#34d399" if b_plugged else ("#f87171" if b_low else "#38bdf8"))
                b_bg = "#381a04" if is_prot else ("#092e1e" if b_plugged else ("#2a0d10" if b_low else "#091c2f"))
                b_border = "#f59e0b" if is_prot else ("#10b981" if b_plugged else ("#ef4444" if b_low else "#1e3a5f"))

                bx1 = x1 + 12
                bx2 = x1 + 76
                b_pts = get_card_rect_points(bx1, cy - 11, bx2, cy + 11, r=9)
                is_b_h = (bx1 <= mx <= bx2 and cy - 11 <= my <= cy + 11)
                self.canvas.create_polygon(b_pts, fill="#123d29" if (is_b_h and b_plugged) else b_bg,
                                           outline=b_col if is_b_h else b_border, width=1.2 if is_b_h else 1.0,
                                           tags=("ui", "act_quick_battery"))
                self.canvas.create_text(bx1 + 14, cy, text=b_icon, font=("Segoe UI Emoji", 9), tags=("ui", "act_quick_battery"))
                self.canvas.create_text(bx1 + 29, cy, anchor="w", text=f"{b_pct}%", fill=b_col, font=("Segoe UI", 8, "bold"), tags=("ui", "act_quick_battery"))

                s_vol = telem.get("s_vol", 100)
                s_muted = telem.get("s_muted", False)
                s_icon = "🔇" if s_muted else "🔊"
                s_txt = "Mute" if s_muted else f"{s_vol}%"
                s_col = "#fca5a5" if s_muted else "#38bdf8"
                s_bg = "#2a0d10" if s_muted else "#091c2f"
                s_border = "#ef4444" if s_muted else "#1e3a5f"

                sx1 = x2 - 76
                sx2 = x2 - 12
                s_pts = get_card_rect_points(sx1, cy - 11, sx2, cy + 11, r=9)
                is_s_h = (sx1 <= mx <= sx2 and cy - 11 <= my <= cy + 11)
                self.canvas.create_polygon(s_pts, fill="#122b44" if (is_s_h and not s_muted) else s_bg,
                                           outline="#38bdf8" if is_s_h else s_border, width=1.2 if is_s_h else 1.0,
                                           tags=("ui", "act_vol_mute"))
                self.canvas.create_text(sx1 + 14, cy, text=s_icon, font=("Segoe UI Emoji", 9), tags=("ui", "act_vol_mute"))
                self.canvas.create_text(sx1 + 29, cy, anchor="w", text=s_txt, fill=s_col, font=("Segoe UI", 8, "bold"), tags=("ui", "act_vol_mute"))
        else:
            # Menu / timer / HUD is active - hide eyes and render HUD layout
            if self.timer_active and self.timer_text and not self.is_hovered and not self.active_sub_view:
                cy = min(22.0, h / 2.0)
                self.canvas.create_text(x1 + 25, cy, text="⏱", fill="#38bdf8", font=("Segoe UI Emoji", 10))
                self.canvas.create_text(x1 + 46, cy, text=self.timer_text, anchor="w", fill=TEXT, font=("Segoe UI", 11, "bold"))
                
                # Inline Stop button
                stop_x1 = x2 - 58
                stop_x2 = x2 - 14
                stop_pts = squircle_path(stop_x1, 11, stop_x2, 33, 6)
                self.canvas.create_polygon(stop_pts, fill="#200a0a", outline="#ef4444", width=1.0, tags=("ui", "act_cancel_timer"))
                self.canvas.create_text((stop_x1 + stop_x2) / 2, 22, text="⏹ Stop", fill="#f87171", font=("Segoe UI", 8, "bold"), tags=("ui", "act_cancel_timer"))

                # Bottom progress bar
                if self.timer_progress > 0.0:
                    prog_w = (w - 24) * self.timer_progress
                    self.canvas.create_line(x1 + 12, h - 2, x1 + 12 + prog_w, h - 2, fill="#38bdf8", width=2.0, capstyle="round")

        # Helper for macOS Sequoia Glassmorphic Card Rendering
        card_w = 208
        card_h = 36
        col1_x = x1 + 16
        col2_x = x1 + 236

        ICON_THEMES = {
            "⚡": {"bg": "#082f49", "border": "#0284c7"},
            "🎵": {"bg": "#1e1b4b", "border": "#6366f1"},
            "🎛️": {"bg": "#0c4a6e", "border": "#0284c7"},
            "⚙️": {"bg": "#0c4a6e", "border": "#0284c7"},
            "✨": {"bg": "#3b0764", "border": "#9333ea"},
            "🎙️": {"bg": "#14532d", "border": "#22c55e"},
            "🟢": {"bg": "#14532d", "border": "#22c55e"},
            "⏱️": {"bg": "#451a03", "border": "#f59e0b"},
            "⏱": {"bg": "#451a03", "border": "#f59e0b"},
            "📐": {"bg": "#1e1b4b", "border": "#818cf8"},
            "🔍": {"bg": "#082f49", "border": "#38bdf8"},
            "🎯": {"bg": "#3b0764", "border": "#a855f7"},
            "📱": {"bg": "#0c4a6e", "border": "#38bdf8"},
            "📸": {"bg": "#1e1b4b", "border": "#818cf8"},
            "❓": {"bg": "#1e293b", "border": "#475569"},
            "🚀": {"bg": "#082f49", "border": "#0284c7"},
            "👁️": {"bg": "#1e293b", "border": "#475569"},
            "🔊": {"bg": "#0c4a6e", "border": "#0284c7"},
            "🔇": {"bg": "#3b0f15", "border": "#ef4444"},
            "⌨️": {"bg": "#1e293b", "border": "#475569"},
            "💻": {"bg": "#082f49", "border": "#0284c7"},
            "🪟": {"bg": "#1e1b4b", "border": "#6366f1"},
            "⏳": {"bg": "#451a03", "border": "#f59e0b"},
            "☕": {"bg": "#3e2723", "border": "#8d6e63"},
        }

        def draw_card(cx1, cy1, text, icon, tag_name, active=False, subtitle=None):
            cx2 = cx1 + card_w
            cy2 = cy1 + card_h
            is_card_hover = (cx1 <= mx <= cx2 and cy1 <= my <= cy2)
            if is_apple:
                bg = "#262626" if active else ("#282828" if is_card_hover else APPLE_TOKENS["btn_fill"])
                border = self.ui_accent if active else ("#383838" if is_card_hover else "#282828")
                pts = get_card_rect_points(cx1, cy1, cx2, cy2, r=9)
                self.canvas.create_polygon(pts, fill=bg, outline=border, width=1.2 if (is_card_hover or active) else 1.0, tags=("ui", tag_name))
                icon_box = get_card_rect_points(cx1 + 6, cy1 + 5, cx1 + 32, cy2 - 5, r=6)
                self.canvas.create_polygon(icon_box, fill="#181818", outline="", width=0, tags=("ui", tag_name))
                self.canvas.create_text(cx1 + 19, (cy1 + cy2) / 2, text=icon, font=_get_font("Segoe UI Emoji", 10), tags=("ui", tag_name))
                text_col = APPLE_TOKENS["text_primary"]
                if subtitle:
                    self.canvas.create_text(cx1 + 38, cy1 + 12, anchor="w", text=text,
                                            fill=text_col, font=_get_font("Segoe UI Semibold", 8), tags=("ui", tag_name))
                    self.canvas.create_text(cx1 + 38, cy1 + 24, anchor="w", text=subtitle,
                                            fill=APPLE_TOKENS["text_secondary"], font=_get_font("Segoe UI", 6), tags=("ui", tag_name))
                else:
                    self.canvas.create_text(cx1 + 38, (cy1 + cy2) / 2, anchor="w", text=text,
                                            fill=text_col, font=_get_font("Segoe UI Semibold", 8), tags=("ui", tag_name))
                self.canvas.create_text(cx2 - 12, (cy1 + cy2) / 2, text="›",
                                        fill=self.ui_accent if is_card_hover else APPLE_TOKENS["placeholder"],
                                        font=_get_font("Segoe UI", 11, "bold"), tags=("ui", tag_name))
                if active:
                    pip_x = cx2 - 22
                    pip_y = (cy1 + cy2) / 2
                    self.canvas.create_oval(pip_x - 3.0, pip_y - 3.0, pip_x + 3.0, pip_y + 3.0,
                                            fill=self.ui_accent, outline="", tags=("ui", tag_name))
                return

            bg = "#1e3a63" if active else (CARD_HOVER if is_card_hover else CARD_BG)
            border = COLOR_IDLE if (is_card_hover or active) else CARD_BORDER
            pts = get_card_rect_points(cx1, cy1, cx2, cy2, r=9)

            # Outer subtle drop shadow
            shadow_pts = get_card_rect_points(cx1, cy1 + 1.5, cx2, cy2 + 1.5, r=9)
            self.canvas.create_polygon(shadow_pts, fill="#020610", outline="", tags=("ui", tag_name))

            # Main frosted card body
            self.canvas.create_polygon(pts, fill=bg, outline=border, width=1.4 if (is_card_hover or active) else 1.0, tags=("ui", tag_name))

            # Top 1px glass specular reflection sheen
            self.canvas.create_line(cx1 + 8, cy1 + 1.2, cx2 - 8, cy1 + 1.2, fill="#38bdf8" if is_card_hover else "#2b466e", width=1.0, tags=("ui", tag_name))

            # iOS rounded glyph pill container
            theme = ICON_THEMES.get(icon, {"bg": "#18263e", "border": "#2b4266"})
            icon_box = get_card_rect_points(cx1 + 6, cy1 + 5, cx1 + 32, cy2 - 5, r=6)
            self.canvas.create_polygon(icon_box, fill=theme["bg"], outline=theme["border"], width=1.0, tags=("ui", tag_name))
            self.canvas.create_text(cx1 + 19, (cy1 + cy2) / 2, text=icon, font=("Segoe UI Emoji", 10), tags=("ui", tag_name))

            # Typography (Dual-line if subtitle present, single-line otherwise)
            text_col = TEXT_HERO if (is_card_hover or active) else "#f1f5f9"
            if subtitle:
                self.canvas.create_text(cx1 + 38, cy1 + 12, anchor="w", text=text,
                                        fill=text_col, font=("Segoe UI", 7, "bold"), tags=("ui", tag_name))
                self.canvas.create_text(cx1 + 38, cy1 + 24, anchor="w", text=subtitle,
                                        fill="#38bdf8" if is_card_hover else TEXT_MUTED, font=("Segoe UI", 6), tags=("ui", tag_name))
            else:
                self.canvas.create_text(cx1 + 38, (cy1 + cy2) / 2, anchor="w", text=text,
                                        fill=text_col, font=("Segoe UI", 8, "bold"), tags=("ui", tag_name))

            # Subtle navigation chevron › on the right
            self.canvas.create_text(cx2 - 12, (cy1 + cy2) / 2, text="›",
                                    fill="#38bdf8" if is_card_hover else "#475569",
                                    font=("Segoe UI", 11, "bold"), tags=("ui", tag_name))

            # Glowing status pip if active
            if active:
                pip_x = cx2 - 22
                pip_y = (cy1 + cy2) / 2
                self.canvas.create_oval(pip_x - 3.0, pip_y - 3.0, pip_x + 3.0, pip_y + 3.0,
                                        fill="#38bdf8", outline="", tags=("ui", tag_name))

        # 5. Direct Heads-Up Response & Reply Bubble (Replies Right Here!)
        if self.is_reply_view_open and h > 65:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill="#1c273e", tags="ui")
            rep_title = self.reply_data.get("title", "FRIDAY RESPONSE") if self.reply_data else "FRIDAY RESPONSE"

            # Glowing cyan header with live speaking badge
            is_speaking = getattr(tts_engine, "is_speaking", False)
            self.canvas.create_text(x1 + 18, 50, anchor="w", text=f"✦ {rep_title.upper()}",
                                    fill="#38bdf8", font=("Segoe UI", 7, "bold"), tags="ui")

            # Animated Voice Equalizer Waveform (dancing 5 bars)
            eq_x = x1 + 24 + min(150, len(rep_title) * 6)
            for bi in range(5):
                bx = eq_x + bi * 4.5
                bh = (3.5 + 7.5 * abs(math.sin(now_t * 9.0 + bi * 1.3))) if is_speaking else 3.0
                self.canvas.create_line(bx, 50 - bh / 2, bx, 50 + bh / 2,
                                        fill="#38bdf8" if bi % 2 == 0 else "#67e8f9",
                                        width=2.2, capstyle="round", tags="ui")

            # Glowing red macOS STOP pill
            stop_pts = get_card_rect_points(x2 - 132, 40, x2 - 64, 58, r=9)
            is_stop_h = (x2 - 132 <= mx <= x2 - 64 and 40 <= my <= 58)
            self.canvas.create_polygon(stop_pts, fill="#3b0f15" if is_stop_h else "#22090e",
                                       outline="#ef4444", width=1.2, tags=("ui", "act_stop"))
            self.canvas.create_text(x2 - 98, 49, text="⏹ STOP (Esc)",
                                    fill="#fca5a5", font=("Segoe UI", 7, "bold"), tags=("ui", "act_stop"))

            # Frosted Close Pill
            close_pts = get_card_rect_points(x2 - 58, 40, x2 - 16, 58, r=9)
            is_close_h = (x2 - 58 <= mx <= x2 - 16 and 40 <= my <= 58)
            self.canvas.create_polygon(close_pts, fill="#1e273a" if is_close_h else "#0e1524",
                                       outline="#2d3b55" if is_close_h else "#1c263c", width=1.0, tags=("ui", "act_close_reply"))
            self.canvas.create_text(x2 - 37, 49, text="✕ Close",
                                    fill=TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags=("ui", "act_close_reply"))

            # Smoked glass message card
            card_top = 64
            card_bot = 108
            pts = get_card_rect_points(x1 + 16, card_top, x2 - 16, card_bot, r=8)
            self.canvas.create_polygon(pts, fill="#060913", outline="#1c2842", width=1.2, tags="ui")
            # Top specular line on message card
            self.canvas.create_line(x1 + 24, card_top + 1.2, x2 - 24, card_top + 1.2, fill="#0c4a6e", width=1.0, tags="ui")

            msg = self.reply_data.get("message", "") if self.reply_data else ""
            raw_lines = msg.split("\n")
            lines = []
            for rline in raw_lines:
                rline = rline.strip()
                if not rline:
                    continue
                words = rline.split()
                curr_line = ""
                for word in words:
                    if len(curr_line) + len(word) + 1 <= 54:
                        curr_line += (" " if curr_line else "") + word
                    else:
                        lines.append(curr_line)
                        curr_line = word
                        if len(lines) >= 4:
                            break
                if curr_line and len(lines) < 4:
                    lines.append(curr_line)
                if len(lines) >= 4:
                    break

            for li, line_txt in enumerate(lines[:4]):
                self.canvas.create_text(x1 + 26, card_top + 13 + (li * 13), anchor="w",
                                        text=line_txt, fill="#f8fafc", font=("Segoe UI", 8), tags="ui")

            prog = self.reply_data.get("progress") if self.reply_data else None
            if prog is not None and 0.0 <= prog <= 1.0:
                bar_y = card_bot - 4
                self.canvas.create_rectangle(x1 + 26, bar_y - 2, x2 - 26, bar_y + 2,
                                             fill="#0f172a", outline="#1e293b", width=0.8, tags="ui")
                fill_w = (x2 - x1 - 52) * prog
                self.canvas.create_rectangle(x1 + 26, bar_y - 2, x1 + 26 + fill_w, bar_y + 2,
                                             fill="#10b981", outline="", tags="ui")

            if h > 120:
                act = self.reply_data.get("action") if self.reply_data else None
                chip_y = 114
                if act:
                    chip_w = w - 32
                    pts = get_card_rect_points(x1 + 16, chip_y, x2 - 16, chip_y + 26, r=8)
                    is_h = (x1 + 16 <= mx <= x2 - 16 and chip_y <= my <= chip_y + 26)
                    self.canvas.create_polygon(pts, fill=CARD_HOVER if is_h else "#152033",
                                               outline=COLOR_IDLE if is_h else "#2a3d5e", width=1.2,
                                               tags=("ui", "act_reply_action"))
                    self.canvas.create_text(x1 + 16 + chip_w / 2, chip_y + 13, text=act.get("label", "Open"),
                                            fill="#ffffff", font=("Segoe UI", 7, "bold"), tags=("ui", "act_reply_action"))
                else:
                    chip_w = int((w - 40) / 2)
                    pts1 = get_card_rect_points(x1 + 16, chip_y, x1 + 16 + chip_w, chip_y + 26, r=8)
                    is_c_h = (x1 + 16 <= mx <= x1 + 16 + chip_w and chip_y <= my <= chip_y + 26)
                    self.canvas.create_polygon(pts1, fill="#152033" if is_c_h else "#0c121e",
                                               outline=COLOR_IDLE if is_c_h else "#1e293e", width=1.0, tags=("ui", "act_copy_reply"))
                    self.canvas.create_text(x1 + 16 + chip_w / 2, chip_y + 13, text="📋 Copy Response",
                                            fill=TEXT_HERO if is_c_h else TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags=("ui", "act_copy_reply"))

                    pts2 = get_card_rect_points(x1 + 24 + chip_w, chip_y, x2 - 16, chip_y + 26, r=8)
                    is_cl_h = (x1 + 24 + chip_w <= mx <= x2 - 16 and chip_y <= my <= chip_y + 26)
                    self.canvas.create_polygon(pts2, fill="#152033" if is_cl_h else "#0c121e",
                                               outline=COLOR_IDLE if is_cl_h else "#1e293e", width=1.0, tags=("ui", "act_close_reply"))
                    self.canvas.create_text(x1 + 24 + chip_w + (x2 - 16 - (x1 + 24 + chip_w)) / 2, chip_y + 13, text="✕ Dismiss",
                                            fill=TEXT_HERO if is_cl_h else TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags=("ui", "act_close_reply"))

        # 6. Motion Graphics Flyout: Sleek Dynamic Island Dashboard with Live Utility Strip
        elif self.is_hovered and not self.is_prompt_bar_open and not self.pending_approval and not self.active_sub_view and h > 52:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill="#1c2842", tags="ui")

            # ---- Top Quick Utility Strip (Battery, Master Sound & Active Hearing) ----
            u_y1 = 44
            u_y2 = 76

            # 1. Live Battery Pill (Left: 114px wide: x1+16 to x1+130)
            b_x1 = x1 + 16
            b_x2 = b_x1 + 114
            is_b_h = (b_x1 <= mx <= b_x2 and u_y1 <= my <= u_y2)
            telem = self._get_cached_telemetry()
            b_stat = telem.get("b_stat", {})
            b_pct = b_stat.get("percent", 100)
            b_plugged = b_stat.get("plugged", False)
            b_low = b_stat.get("is_low", False)

            is_prot = (b_pct >= 95 and b_plugged)
            if is_prot:
                b_icon = "🛑"
                b_state = "Limit 95%"
                b_bg = "#381a04"
                b_border = "#f59e0b"
            else:
                b_icon = "⚡" if b_plugged else ("🪫" if b_low else "🔋")
                b_state = "Charging" if b_plugged else ("Low Batt" if b_low else "Battery")
                b_bg = "#0f2b1d" if b_plugged else ("#2d1114" if b_low else (CARD_HOVER if is_b_h else CARD_BG))
                b_border = "#10b981" if b_plugged else ("#ef4444" if b_low else (CARD_BORDER_HOVER if is_b_h else CARD_BORDER))

            b_pts = get_card_rect_points(b_x1, u_y1, b_x2, u_y2, r=8)
            self.canvas.create_polygon(b_pts, fill=b_bg, outline=b_border, width=1.2 if is_b_h else 1.0, tags=("ui", "act_quick_battery"))
            # Left icon container
            b_ibox = get_card_rect_points(b_x1 + 4, u_y1 + 4, b_x1 + 28, u_y2 - 4, r=6)
            b_ibg = "#103b29" if b_plugged else ("#3b1517" if b_low else "#0c2438")
            b_iborder = "#10b981" if b_plugged else ("#ef4444" if b_low else "#0284c7")
            self.canvas.create_polygon(b_ibox, fill=b_ibg, outline=b_iborder, width=1.0, tags=("ui", "act_quick_battery"))
            self.canvas.create_text(b_x1 + 16, (u_y1 + u_y2) / 2, text=b_icon, font=("Segoe UI Emoji", 10), tags=("ui", "act_quick_battery"))
            self.canvas.create_text(b_x1 + 36, (u_y1 + u_y2) / 2 - 5, anchor="w", text=f"{b_pct}%", fill="#f8fafc", font=("Segoe UI", 8, "bold"), tags=("ui", "act_quick_battery"))
            self.canvas.create_text(b_x1 + 36, (u_y1 + u_y2) / 2 + 7, anchor="w", text=b_state,
                                    fill="#34d399" if b_plugged else ("#f87171" if b_low else TEXT_MUTED),
                                    font=("Segoe UI", 6, "bold"), tags=("ui", "act_quick_battery"))

            # 2. Master Sound Controller Strip (Center: 180px wide: x1+140 to x1+320)
            s_x1 = b_x2 + 10
            s_x2 = s_x1 + 180
            is_s_h = (s_x1 <= mx <= s_x2 and u_y1 <= my <= u_y2)
            s_vol = telem.get("s_vol", 100)
            s_muted = telem.get("s_muted", False)

            s_pts = get_card_rect_points(s_x1, u_y1, s_x2, u_y2, r=8)
            self.canvas.create_polygon(s_pts, fill=CARD_HOVER if is_s_h else CARD_BG, outline=CARD_BORDER_HOVER if is_s_h else CARD_BORDER, width=1.0, tags="ui")

            s_icon = "🔇" if s_muted else "🔊"
            s_txt = "Muted" if s_muted else f"{s_vol}%"
            # Sound icon container
            s_ibox = get_card_rect_points(s_x1 + 4, u_y1 + 4, s_x1 + 28, u_y2 - 4, r=6)
            s_ibg = "#3b1517" if s_muted else "#0c2438"
            s_iborder = "#ef4444" if s_muted else "#0284c7"
            self.canvas.create_polygon(s_ibox, fill=s_ibg, outline=s_iborder, width=1.0, tags="ui")
            self.canvas.create_text(s_x1 + 16, (u_y1 + u_y2) / 2, text=s_icon, font=("Segoe UI Emoji", 10), tags="ui")
            self.canvas.create_text(s_x1 + 34, (u_y1 + u_y2) / 2, anchor="w", text=s_txt, fill="#f8fafc" if not s_muted else "#f87171", font=("Segoe UI", 8, "bold"), tags="ui")

            # Minus Button [-] (width 26)
            btn_m_x1 = s_x1 + 84
            btn_m_x2 = btn_m_x1 + 26
            is_m_h = (btn_m_x1 <= mx <= btn_m_x2 and u_y1 + 5 <= my <= u_y2 - 5)
            m_pts = get_card_rect_points(btn_m_x1, u_y1 + 5, btn_m_x2, u_y2 - 5, r=5)
            self.canvas.create_polygon(m_pts, fill="#223a5e" if is_m_h else "#182740", outline=CARD_BORDER_HOVER if is_m_h else CARD_BORDER, width=1.0, tags=("ui", "act_vol_down"))
            self.canvas.create_text((btn_m_x1 + btn_m_x2) / 2, (u_y1 + u_y2) / 2, text="–", fill="#f8fafc" if is_m_h else TEXT_MUTED, font=("Segoe UI", 10, "bold"), tags=("ui", "act_vol_down"))

            # Plus Button [+] (width 26)
            btn_p_x1 = btn_m_x2 + 5
            btn_p_x2 = btn_p_x1 + 26
            is_p_h = (btn_p_x1 <= mx <= btn_p_x2 and u_y1 + 5 <= my <= u_y2 - 5)
            p_pts = get_card_rect_points(btn_p_x1, u_y1 + 5, btn_p_x2, u_y2 - 5, r=5)
            self.canvas.create_polygon(p_pts, fill="#223a5e" if is_p_h else "#182740", outline=CARD_BORDER_HOVER if is_p_h else CARD_BORDER, width=1.0, tags=("ui", "act_vol_up"))
            self.canvas.create_text((btn_p_x1 + btn_p_x2) / 2, (u_y1 + u_y2) / 2, text="+", fill="#f8fafc" if is_p_h else TEXT_MUTED, font=("Segoe UI", 9, "bold"), tags=("ui", "act_vol_up"))

            # Mute/Unmute Toggle Button [Mute] (width 28: to s_x2 - 5)
            btn_t_x1 = btn_p_x2 + 5
            btn_t_x2 = s_x2 - 5
            is_t_h = (btn_t_x1 <= mx <= btn_t_x2 and u_y1 + 5 <= my <= u_y2 - 5)
            t_pts = get_card_rect_points(btn_t_x1, u_y1 + 5, btn_t_x2, u_y2 - 5, r=5)
            t_bg = "#450a0a" if s_muted else ("#223a5e" if is_t_h else "#182740")
            t_border = "#ef4444" if s_muted else (CARD_BORDER_HOVER if is_t_h else CARD_BORDER)
            self.canvas.create_polygon(t_pts, fill=t_bg, outline=t_border, width=1.0, tags=("ui", "act_vol_mute"))
            self.canvas.create_text((btn_t_x1 + btn_t_x2) / 2, (u_y1 + u_y2) / 2, text="🔇" if s_muted else "Mute", fill="#fca5a5" if s_muted else (TEXT_HERO if is_t_h else TEXT_MUTED), font=("Segoe UI", 6, "bold"), tags=("ui", "act_vol_mute"))

            # 3. Active Hearing Toggle Pill (Right: 114px wide: x1+330 to x2-16)
            h_x1 = s_x2 + 10
            h_x2 = x2 - 16
            is_h_h = (h_x1 <= mx <= h_x2 and u_y1 <= my <= u_y2)
            hear_active = getattr(self, "active_hearing_enabled", False)
            h_pts = get_card_rect_points(h_x1, u_y1, h_x2, u_y2, r=8)
            h_bg = "#0f2b1d" if hear_active else (CARD_HOVER if is_h_h else CARD_BG)
            h_border = "#10b981" if hear_active else (CARD_BORDER_HOVER if is_h_h else CARD_BORDER)
            self.canvas.create_polygon(h_pts, fill=h_bg, outline=h_border, width=1.2 if is_h_h else 1.0, tags=("ui", "act_toggle_active_hearing"))
            # Hearing icon container
            h_ibox = get_card_rect_points(h_x1 + 4, u_y1 + 4, h_x1 + 28, u_y2 - 4, r=6)
            h_ibg = "#103b29" if hear_active else "#18263e"
            h_iborder = "#10b981" if hear_active else "#2b4266"
            self.canvas.create_polygon(h_ibox, fill=h_ibg, outline=h_iborder, width=1.0, tags=("ui", "act_toggle_active_hearing"))
            self.canvas.create_polygon(h_ibox, fill=h_ibg, outline=h_iborder, width=1.0, tags=("ui", "act_toggle_active_hearing"))
            self.canvas.create_text(h_x1 + 16, (u_y1 + u_y2) / 2, text="🟢" if hear_active else "🎙️", font=("Segoe UI Emoji", 9), tags=("ui", "act_toggle_active_hearing"))
            self.canvas.create_text(h_x1 + 36, (u_y1 + u_y2) / 2 - 5, anchor="w", text="Hearing", fill="#f8fafc", font=("Segoe UI", 7, "bold"), tags=("ui", "act_toggle_active_hearing"))
            self.canvas.create_text(h_x1 + 36, (u_y1 + u_y2) / 2 + 7, anchor="w", text="ACTIVE" if hear_active else "MUTED", fill="#34d399" if hear_active else "#f87171", font=("Segoe UI", 6, "bold"), tags=("ui", "act_toggle_active_hearing"))

            # ---- Category Cards Below Utility Strip (Row 1: 88-124, Row 2: 130-166) ----
            if h > 115:
                self.canvas.create_line(x1 + 16, 82, x2 - 16, 82, fill="#1c2842", tags="ui")
                # Row 1: Features & Tools, Spotify & Media
                draw_card(col1_x, 88, "Features & Tools", "⚡", "act_nav_features", subtitle="Timers, OCR, Windows")
                draw_card(col2_x, 88, "Spotify & Media", "🎵", "act_nav_media", subtitle="Play, browse & relax")

            if h > 155:
                # Row 2: Settings, System & Voice
                draw_card(col1_x, 130, "Settings", "🎛️", "act_nav_settings", subtitle="Hotkeys, auto-boot, game")
                draw_card(col2_x, 130, "System & Voice", "✨", "act_nav_customize", subtitle="TTS, aura & audio")

            # ---- Footer: Prompt Bar Launcher + Close Button ----
            if h > 175:
                self.canvas.create_line(x1 + 16, 174, x2 - 16, 174, fill="#1c2842", tags="ui")
                p_pts = get_card_rect_points(x1 + 16, 180, x2 - 86, 202, r=6)
                is_p_h = (x1 + 16 <= mx <= x2 - 86 and 180 <= my <= 202)
                self.canvas.create_polygon(p_pts, fill="#131e30" if is_p_h else "#0c1524",
                                           outline="#38bdf8" if is_p_h else "#1e2d44",
                                           width=1.1 if is_p_h else 0.9, tags=("ui", "act_open_prompt_bar"))
                self.canvas.create_text(x1 + 24, 191, anchor="w",
                                        text=f"⌨️ Type prompt: Press {self.hotkey_prompt} or click here",
                                        fill="#e2e8f0" if is_p_h else TEXT_MUTED, font=("Segoe UI", 7), tags=("ui", "act_open_prompt_bar"))

                c_pts = get_card_rect_points(x2 - 78, 180, x2 - 16, 202, r=6)
                is_c_h = (x2 - 78 <= mx <= x2 - 16 and 180 <= my <= 202)
                self.canvas.create_polygon(c_pts, fill="#2b1116" if is_c_h else "#180c10",
                                           outline="#ef4444" if is_c_h else "#3b161f",
                                           width=1.1 if is_c_h else 0.9, tags=("ui", "act_sub_back"))
                self.canvas.create_text(x2 - 47, 191, text="✕ Close",
                                        fill="#fca5a5" if is_c_h else "#f87171",
                                        font=("Segoe UI", 7, "bold"), tags=("ui", "act_sub_back"))

        # 6.5 Category Sub-Menu: 🎵 SPOTIFY & MEDIA PLAYER
        elif self.active_sub_view == "MEDIA" and h > 65:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill=CARD_BORDER, tags="ui")
            self.canvas.create_text(x1 + 18, 50, anchor="w", text="🎵 NOW PLAYING — SPOTIFY",
                                    fill="#10b981", font=("Segoe UI", 7, "bold"), tags="ui")
            self.canvas.create_text(x2 - 18, 50, anchor="e", text="⮌ Back",
                                    fill=COLOR_IDLE, font=("Segoe UI", 8, "bold"), tags=("ui", "act_sub_back"))

            # Retrieve current Spotify playback status
            try:
                from spotify_controller import spotify_controller
                raw_track = spotify_controller.get_current_track()
                if raw_track and " - " in raw_track:
                    artist, track_title = raw_track.split(" - ", 1)
                    is_playing = True
                elif raw_track:
                    track_title = raw_track
                    artist = "Spotify Desktop"
                    is_playing = (raw_track != "Spotify Active")
                else:
                    track_title = "Spotify Desktop"
                    artist = "Ready to play"
                    is_playing = False
            except Exception:
                track_title = "Spotify Desktop"
                artist = "Ready to play"
                is_playing = False

            # Smoked glass track card (Height 60px: 58 to 118)
            tcard_top = 58
            tcard_bot = 118
            t_shadow = get_card_rect_points(x1 + 16, tcard_top + 1.5, x2 - 16, tcard_bot + 1.5, r=10)
            self.canvas.create_polygon(t_shadow, fill="#020610", outline="", tags="ui")
            t_pts = get_card_rect_points(x1 + 16, tcard_top, x2 - 16, tcard_bot, r=10)
            self.canvas.create_polygon(t_pts, fill="#091829", outline="#1d3859", width=1.2, tags="ui")
            self.canvas.create_line(x1 + 24, tcard_top + 1.2, x2 - 24, tcard_top + 1.2, fill="#10b981", width=1.0, tags="ui")

            # Album Art / Vinyl Icon container (Left: 44x44 squircle)
            art_pts = get_card_rect_points(x1 + 24, tcard_top + 8, x1 + 68, tcard_bot - 8, r=8)
            self.canvas.create_polygon(art_pts, fill="#064e3b", outline="#10b981", width=1.2, tags="ui")
            self.canvas.create_text(x1 + 46, (tcard_top + tcard_bot) / 2, text="🎵", font=("Segoe UI Emoji", 14), tags="ui")

            # Track Title & Artist typography
            self.canvas.create_text(x1 + 78, tcard_top + 18, anchor="w",
                                    text=track_title[:32], fill="#f8fafc", font=("Segoe UI", 9, "bold"), tags="ui")
            self.canvas.create_text(x1 + 78, tcard_top + 38, anchor="w",
                                    text=artist[:36], fill="#94a3b8", font=("Segoe UI", 7), tags="ui")

            # Mini dancing equalizer wave next to track
            now_t = time.perf_counter()
            for bi in range(4):
                bx = x2 - 46 + bi * 5.0
                bh = 3.0 + (9.0 * abs(math.sin(now_t * 7.0 + bi * 1.4)) if is_playing else 0.0)
                self.canvas.create_line(bx, (tcard_top + tcard_bot) / 2 - bh / 2, bx, (tcard_top + tcard_bot) / 2 + bh / 2,
                                        fill="#10b981", width=2.2, capstyle="round", tags="ui")

            # Interactive Playback Controller Bar (Below card: 126 to 166, perfectly aligned 4 buttons across 428px)
            if h > 140:
                ctl_y1 = 126
                ctl_y2 = 166

                # 1. Previous Track [⏮️ Prev] (x1+16 to x1+115)
                p_x1 = x1 + 16
                p_x2 = p_x1 + 99
                is_p_h = (p_x1 <= mx <= p_x2 and ctl_y1 <= my <= ctl_y2)
                p_shadow = get_card_rect_points(p_x1, ctl_y1 + 1.5, p_x2, ctl_y2 + 1.5, r=8)
                self.canvas.create_polygon(p_shadow, fill="#020610", outline="", tags=("ui", "act_media_prev"))
                p_pts = get_card_rect_points(p_x1, ctl_y1, p_x2, ctl_y2, r=8)
                self.canvas.create_polygon(p_pts, fill="#19263b" if is_p_h else "#0f1a2e",
                                           outline="#38bdf8" if is_p_h else "#223552", width=1.1 if is_p_h else 1.0, tags=("ui", "act_media_prev"))
                self.canvas.create_line(p_x1 + 6, ctl_y1 + 1.2, p_x2 - 6, ctl_y1 + 1.2, fill="#334155", width=1.0, tags=("ui", "act_media_prev"))
                self.canvas.create_text((p_x1 + p_x2) / 2, (ctl_y1 + ctl_y2) / 2, text="⏮️ Prev",
                                        fill=TEXT_HERO if is_p_h else TEXT_MUTED, font=("Segoe UI", 8, "bold"), tags=("ui", "act_media_prev"))

                # 2. Play / Pause [⏸️ Pause / ▶️ Play] (Emerald highlight: x1+125 to x1+225)
                pp_x1 = p_x2 + 10
                pp_x2 = pp_x1 + 100
                is_pp_h = (pp_x1 <= mx <= pp_x2 and ctl_y1 <= my <= ctl_y2)
                pp_shadow = get_card_rect_points(pp_x1, ctl_y1 + 1.5, pp_x2, ctl_y2 + 1.5, r=8)
                self.canvas.create_polygon(pp_shadow, fill="#020610", outline="", tags=("ui", "act_media_play_pause"))
                pp_pts = get_card_rect_points(pp_x1, ctl_y1, pp_x2, ctl_y2, r=8)
                self.canvas.create_polygon(pp_pts, fill="#166534" if is_pp_h else "#0f3d23",
                                           outline="#22c55e", width=1.4 if is_pp_h else 1.1, tags=("ui", "act_media_play_pause"))
                self.canvas.create_line(pp_x1 + 6, ctl_y1 + 1.2, pp_x2 - 6, ctl_y1 + 1.2, fill="#4ade80", width=1.0, tags=("ui", "act_media_play_pause"))
                self.canvas.create_text((pp_x1 + pp_x2) / 2, (ctl_y1 + ctl_y2) / 2,
                                        text="⏸️ Pause" if is_playing else "▶️ Play",
                                        fill="#ffffff", font=("Segoe UI", 8, "bold"), tags=("ui", "act_media_play_pause"))

                # 3. Next Track [⏭️ Next] (x1+235 to x1+334)
                n_x1 = pp_x2 + 10
                n_x2 = n_x1 + 99
                is_n_h = (n_x1 <= mx <= n_x2 and ctl_y1 <= my <= ctl_y2)
                n_shadow = get_card_rect_points(n_x1, ctl_y1 + 1.5, n_x2, ctl_y2 + 1.5, r=8)
                self.canvas.create_polygon(n_shadow, fill="#020610", outline="", tags=("ui", "act_media_next"))
                n_pts = get_card_rect_points(n_x1, ctl_y1, n_x2, ctl_y2, r=8)
                self.canvas.create_polygon(n_pts, fill="#19263b" if is_n_h else "#0f1a2e",
                                           outline="#38bdf8" if is_n_h else "#223552", width=1.1 if is_n_h else 1.0, tags=("ui", "act_media_next"))
                self.canvas.create_line(n_x1 + 6, ctl_y1 + 1.2, n_x2 - 6, ctl_y1 + 1.2, fill="#334155", width=1.0, tags=("ui", "act_media_next"))
                self.canvas.create_text((n_x1 + n_x2) / 2, (ctl_y1 + ctl_y2) / 2, text="⏭️ Next",
                                        fill=TEXT_HERO if is_n_h else TEXT_MUTED, font=("Segoe UI", 8, "bold"), tags=("ui", "act_media_next"))

                # 4. Music Mode Toggle [🔲 Mini Mode] (x1+344 to x2-16)
                m_x1 = n_x2 + 10
                m_x2 = x2 - 16
                is_m_h = (m_x1 <= mx <= m_x2 and ctl_y1 <= my <= ctl_y2)
                m_shadow = get_card_rect_points(m_x1, ctl_y1 + 1.5, m_x2, ctl_y2 + 1.5, r=8)
                self.canvas.create_polygon(m_shadow, fill="#020610", outline="", tags=("ui", "act_music_mode"))
                m_pts = get_card_rect_points(m_x1, ctl_y1, m_x2, ctl_y2, r=8)
                self.canvas.create_polygon(m_pts, fill="#19263b" if is_m_h else "#0f1a2e",
                                           outline="#38bdf8" if is_m_h else "#223552", width=1.1 if is_m_h else 1.0, tags=("ui", "act_music_mode"))
                self.canvas.create_line(m_x1 + 6, ctl_y1 + 1.2, m_x2 - 6, ctl_y1 + 1.2, fill="#334155", width=1.0, tags=("ui", "act_music_mode"))
                self.canvas.create_text((m_x1 + m_x2) / 2, (ctl_y1 + ctl_y2) / 2, text="🔲 Mini Mode",
                                        fill=TEXT_HERO if is_m_h else TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags=("ui", "act_music_mode"))

        # 7. Category Sub-Menu: 🎛️ SETTINGS
        elif self.active_sub_view == "SETTINGS" and h > 65:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill=CARD_BORDER, tags="ui")
            self.canvas.create_text(x1 + 18, 50, anchor="w", text="🎛️ SETTINGS",
                                    fill=TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags="ui")
            self.canvas.create_text(x2 - 18, 50, anchor="e", text="⮌ Back",
                                    fill=COLOR_IDLE, font=("Segoe UI", 8, "bold"), tags=("ui", "act_sub_back"))

            # Row 1: Boot Auto-Start & Hotkeys Manager
            boot_state = "ON ✓" if self.startup_enabled else "OFF"
            draw_card(col1_x, 64, f"Boot: [{boot_state}]", "🚀", "act_startup", active=self.startup_enabled)
            draw_card(col2_x, 64, f"Hotkeys [{self.hotkey_prompt.split('+')[-1]}]", "⌨️", "act_hotkeys_menu")

            # Row 2: Hide Island & Voice Replies
            if h > 105:
                draw_card(col1_x, 102, f"Hide [{self.hotkey_toggle}]", "👁️", "act_hide")
                voice_label = "Voice: [ON ✓]" if self.tts_enabled else "Voice: [OFF]"
                draw_card(col2_x, 102, voice_label, "🔊" if self.tts_enabled else "🔇", "act_toggle_tts", active=self.tts_enabled)

            # Row 3: Voice Volume Manager & Standalone Preferences
            if h > 140:
                v_vol = getattr(self, "voice_volume", 100)
                vol_str = f"Voice Vol: [{v_vol}%]" if v_vol > 0 else "Voice Vol: [Muted]"
                vol_icon = "🔊" if v_vol >= 60 else ("🔉" if v_vol > 0 else "🔇")
                draw_card(col1_x, 140, vol_str, vol_icon, "act_cycle_voice_volume", active=v_vol > 0, subtitle="Tap to cycle volume")
                draw_card(col2_x, 140, "All Settings ⚙️", "🎛️", "act_open_settings_full", subtitle="Full Preferences")

            # Footer: Game Mode Sentinel
            if h > 185:
                self.canvas.create_text(x1 + 18, 195, anchor="w",
                                        text="🎮 Game Mode Active: Auto-Hides in full-screen games",
                                        fill=TEXT_DIM, font=("Segoe UI", 7), tags="ui")

        # 8. Category Sub-Menu: ⚡ FEATURES
        elif self.active_sub_view == "FEATURES" and h > 65:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill=CARD_BORDER, tags="ui")
            self.canvas.create_text(x1 + 18, 50, anchor="w", text="⚡ FEATURES & TOOLS",
                                    fill=TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags="ui")
            self.canvas.create_text(x2 - 18, 50, anchor="e", text="⮌ Back",
                                    fill=COLOR_IDLE, font=("Segoe UI", 8, "bold"), tags=("ui", "act_sub_back"))

            # Row 1: Speak Voice & Type Prompt
            v_label = "Hearing Active" if self.active_hearing_enabled else "Speak Prompt"
            draw_card(col1_x, 64, v_label, "🎙️", "act_voice", active=self.active_hearing_enabled)
            draw_card(col2_x, 64, "Type Prompt", "⌨️", "act_prompt")

            # Row 2: Active Hearing & Focus Timer
            if h > 105:
                hear_label = "Hearing: [ON ✓]" if self.active_hearing_enabled else "Hearing: [OFF]"
                draw_card(col1_x, 102, hear_label, "🟢" if self.active_hearing_enabled else "🎙️", "act_toggle_active_hearing", active=self.active_hearing_enabled)
                t_label = f"Timer: [{self.timer_text}]" if self.timer_active else "Focus Timer"
                draw_card(col2_x, 102, t_label, "⏱️", "act_timer", active=self.timer_active)

            # Row 3: Arrange Windows & Screen OCR Snip
            if h > 145:
                draw_card(col1_x, 140, "Arrange Windows", "📐", "act_windows")
                draw_card(col2_x, 140, "Snip OCR / Math", "🔍", "act_snip_ocr")

            # Row 4: Window Inspector & Telegram Bot
            if h > 185:
                draw_card(col1_x, 178, "Inspect Window", "🎯", "act_inspect")
                tg_label = "Telegram: [Online ✓]" if telegram_bridge.is_running else "Setup Telegram"
                draw_card(col2_x, 178, tg_label, "📱", "act_setup_telegram", active=telegram_bridge.is_running)

            # Row 5: Camera Mirror & Antigravity Work Status
            if h > 220:
                draw_card(col1_x, 216, "How Do I Look? 🪞", "📸", "act_mirror_look")
                draw_card(col2_x, 216, "Current Task 📊", "⚡", "act_work_status")

            # Row 6: Help Cheatsheet & Navigation
            if h > 255:
                draw_card(col1_x, 254, "Help & Cheatsheet", "❓", "act_nav_help")
                draw_card(col2_x, 254, "Back / Close", "✕", "act_sub_back")

        # 9. Category Sub-Menu: ❓ HELP
        elif self.active_sub_view == "HELP" and h > 65:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill=CARD_BORDER, tags="ui")
            self.canvas.create_text(x1 + 18, 50, anchor="w", text="❓ HELP & SHORTCUTS",
                                    fill=TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags="ui")
            self.canvas.create_text(x2 - 18, 50, anchor="e", text="⮌ Back",
                                    fill=COLOR_IDLE, font=("Segoe UI", 8, "bold"), tags=("ui", "act_sub_back"))

            # Row 1: Voice Commands & Current Hotkeys
            draw_card(col1_x, 64, "Voice Cheatsheet", "🎙️", "act_help_voice")
            draw_card(col2_x, 64, "Current Hotkeys", "⌨️", "act_help_hotkeys")

            # Row 2: Web & Downloads Guide & Windows Layouts
            if h > 105:
                draw_card(col1_x, 102, "Web & Downloads", "🌐", "act_help_web")
                draw_card(col2_x, 102, "Window Automator", "📐", "act_help_windows")

            if h > 155:
                self.canvas.create_text(x1 + 18, 160, anchor="w",
                                        text="💡 Tip: Say 'open chrome', 'search [query]', or 'download [URL]'",
                                        fill=TEXT_DIM, font=("Segoe UI", 7), tags="ui")

        # 10. Category Sub-Menu: ✨ CUSTOMIZE
        elif self.active_sub_view == "CUSTOMIZE" and h > 65:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill=CARD_BORDER, tags="ui")
            self.canvas.create_text(x1 + 18, 50, anchor="w", text="✨ SYSTEM & MASCOT",
                                    fill=TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags="ui")
            self.canvas.create_text(x2 - 18, 50, anchor="e", text="⮌ Back",
                                    fill=COLOR_IDLE, font=("Segoe UI", 8, "bold"), tags=("ui", "act_sub_back"))

            # Row 1: Screen Vision & Voice Replies
            draw_card(col1_x, 64, "Screen Vision", "👁️", "act_vision_analyze")
            voice_label = "Voice TTS: [ON ✓]" if self.tts_enabled else "Voice TTS: [OFF]"
            draw_card(col2_x, 64, voice_label, "🔊" if self.tts_enabled else "🔇", "act_toggle_tts", active=self.tts_enabled)

            # Row 2: Active Hearing Mode & Edit Hotkeys
            if h > 105:
                hear_label = "Hearing: [ON ✓]" if self.active_hearing_enabled else "Hearing: [OFF]"
                draw_card(col1_x, 102, hear_label, "🟢" if self.active_hearing_enabled else "🎙️", "act_toggle_active_hearing", active=self.active_hearing_enabled)
                draw_card(col2_x, 102, f"Hotkeys: [{self.hotkey_prompt}]", "⌨️", "act_hotkeys_menu")

            # Row 3: Notch Aura & Reduced Motion Toggles
            if h > 145:
                aura_label = "Aura Glow: [ON ✓]" if self.aura_enabled else "Aura Glow: [OFF]"
                draw_card(col1_x, 140, aura_label, "✨" if self.aura_enabled else "🌑", "act_toggle_aura", active=self.aura_enabled)
                motion_label = "Motion: [Reduced]" if self.aura_reduced_motion else "Motion: [Smooth]"
                draw_card(col2_x, 140, motion_label, "🛑" if self.aura_reduced_motion else "⚡", "act_toggle_motion", active=(not self.aura_reduced_motion))

            if h > 185:
                draw_card(col1_x, 178, "Music Mode 🎵", "⏸️", "act_music_mode")
                draw_card(col2_x, 178, "Auto Demo ▶", "🎬", "act_auto_demo")

        # 8. Sub-Menu: Hotkey Manager (Edit & Rebind Hotkeys Live)
        elif self.active_sub_view == "HOTKEYS" and h > 65:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill=CARD_BORDER, tags="ui")
            self.canvas.create_text(x1 + 18, 50, anchor="w", text="⌨️ EDIT GLOBAL HOTKEYS",
                                    fill=TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags="ui")
            self.canvas.create_text(x2 - 18, 50, anchor="e", text="⮌ Back",
                                    fill=COLOR_IDLE, font=("Segoe UI", 8, "bold"), tags=("ui", "act_sub_back"))

            # Section 1: Prompt / Voice Hotkey
            self.canvas.create_text(x1 + 18, 62, anchor="w", text=f"1. PROMPT HOTKEY (CURRENT: {self.hotkey_prompt}):",
                                    fill="#38bdf8", font=("Segoe UI", 6, "bold"), tags="ui")
            draw_card(col1_x, 72, "Ctrl+Shift+Space", "⌨️", "act_hk_p_1", active=(self.hotkey_prompt == "Ctrl+Shift+Space"))
            draw_card(col2_x, 72, "Alt+Space", "⌨️", "act_hk_p_2", active=(self.hotkey_prompt == "Alt+Space"))
            if h > 135:
                draw_card(col1_x, 106, "Win+Shift+A", "⌨️", "act_hk_p_3", active=(self.hotkey_prompt == "Win+Shift+A"))
                draw_card(col2_x, 106, "Ctrl+Space", "⌨️", "act_hk_p_4", active=(self.hotkey_prompt == "Ctrl+Space"))

            # Section 2: Show / Hide Island Hotkey
            if h > 175:
                self.canvas.create_text(x1 + 18, 146, anchor="w", text=f"2. SHOW / HIDE HOTKEY (CURRENT: {self.hotkey_toggle}):",
                                        fill="#f59e0b", font=("Segoe UI", 6, "bold"), tags="ui")
                draw_card(col1_x, 156, "Ctrl+Shift+H", "👁️", "act_hk_t_1", active=(self.hotkey_toggle == "Ctrl+Shift+H"))
                draw_card(col2_x, 156, "Ctrl+Alt+I", "👁️", "act_hk_t_2", active=(self.hotkey_toggle == "Ctrl+Alt+I"))
            if h > 215:
                draw_card(col1_x, 190, "Alt+Backtick (~)", "👁️", "act_hk_t_3", active=(self.hotkey_toggle in ("Alt+`", "Alt+Backtick")))
                draw_card(col2_x, 190, "Ctrl+Shift+D", "👁️", "act_hk_t_4", active=(self.hotkey_toggle == "Ctrl+Shift+D"))

        # 7. Sub-Menu: Windows Layout Automator
        elif self.active_sub_view == "WINDOWS" and h > 65:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill=CARD_BORDER, tags="ui")
            self.canvas.create_text(x1 + 18, 50, anchor="w", text="📐 CROSS-APP WINDOW AUTOMATOR",
                                    fill=TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags="ui")
            self.canvas.create_text(x2 - 18, 50, anchor="e", text="⮌ Back",
                                    fill=COLOR_IDLE, font=("Segoe UI", 8, "bold"), tags=("ui", "act_sub_back"))

            draw_card(col1_x, 64, "Coding Split (55/45)", "💻", "act_layout_coding")
            draw_card(col2_x, 64, "Tile 50/50 Side-by-Side", "🪟", "act_layout_tile")
            draw_card(col1_x, 102, "Focus Mode (Minimize Rest)", "🎯", "act_layout_focus")
            draw_card(col2_x, 102, "Cancel / Close", "✕", "act_sub_back")

        # 7. Sub-Menu: Focus / Pomodoro Timer Selector
        elif self.active_sub_view == "TIMER" and h > 65:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill=CARD_BORDER, tags="ui")
            t_status = f"ACTIVE: {self.timer_text}" if self.timer_active else "SELECT DURATION"
            self.canvas.create_text(x1 + 18, 50, anchor="w", text=f"⏱️ FOCUS TIMER — {t_status}",
                                    fill=COLOR_IDLE if self.timer_active else TEXT_MUTED, font=("Segoe UI", 7, "bold"), tags="ui")
            self.canvas.create_text(x2 - 18, 50, anchor="e", text="⮌ Back",
                                    fill=COLOR_IDLE, font=("Segoe UI", 8, "bold"), tags=("ui", "act_sub_back"))

            draw_card(col1_x, 64, "25m Deep Work Focus", "⏳", "act_t25")
            draw_card(col2_x, 64, "15m Short Sprint", "⚡", "act_t15")
            draw_card(col1_x, 102, "5m Coffee Break", "☕", "act_t5")
            draw_card(col2_x, 102, "Custom Timer...", "⚙️", "act_tcustom")
            if h > 135:
                draw_card(col1_x, 140, "Stop / Reset Timer", "⏹️", "act_tcancel")
                draw_card(col2_x, 140, "Quick +5m" if self.timer_active else "45m Power Hour", "➕" if self.timer_active else "🔋", "act_tplus5" if self.timer_active else "act_t45")

        # 7.5 Prompt Input Bar Active Mode Hint
        elif self.is_prompt_bar_open and h > 45:
            self.canvas.create_line(x1 + 16, 38, x2 - 16, 38, fill="#1c273e", tags="ui")
            self.canvas.create_line(x1 + 24, 38, x1 + 130, 38, fill="#38bdf8", width=1.2, tags="ui")
            if h > 80:
                self.canvas.create_text(x1 + 22, 85, anchor="w",
                                        text="⏎ Enter to send  •  Esc to dismiss  •  🎙️ Click mic for voice dictation",
                                        fill=TEXT_DIM, font=("Segoe UI", 7), tags="ui")

        # 9. Tool Approvals Mode (Frosted Glass Capsule Buttons)
        elif self.pending_approval and h > 50:
            btn_w = int((w - 40) / 2)
            y_b = 48
            bx1 = x1 + 16
            bx2 = bx1 + btn_w
            is_allow_hover = (bx1 <= mx <= bx2 and y_b <= my <= y_b + 28)
            s_allow = get_card_rect_points(bx1, y_b + 1.5, bx2, y_b + 29.5, r=8)
            self.canvas.create_polygon(s_allow, fill="#010306", outline="", tags=("ui", "btn_allow"))
            pts_allow = get_card_rect_points(bx1, y_b, bx2, y_b + 28, r=8)
            self.canvas.create_polygon(pts_allow, fill="#166534" if is_allow_hover else "#14532d",
                                       outline="#22c55e", width=1.4 if is_allow_hover else 1.0, tags=("ui", "btn_allow"))
            self.canvas.create_line(bx1 + 8, y_b + 1.2, bx2 - 8, y_b + 1.2, fill="#334155", width=1.0, tags=("ui", "btn_allow"))
            self.canvas.create_text(bx1 + btn_w / 2, y_b + 14, text="✓ Allow Action",
                                    fill="#ffffff", font=("Segoe UI", 8, "bold"), tags=("ui", "btn_allow"))

            dx1 = x1 + 24 + btn_w
            dx2 = dx1 + btn_w
            is_deny_hover = (dx1 <= mx <= dx2 and y_b <= my <= y_b + 28)
            s_deny = get_card_rect_points(dx1, y_b + 1.5, dx2, y_b + 29.5, r=8)
            self.canvas.create_polygon(s_deny, fill="#010306", outline="", tags=("ui", "btn_deny"))
            pts_deny = get_card_rect_points(dx1, y_b, dx2, y_b + 28, r=8)
            self.canvas.create_polygon(pts_deny, fill="#991b1b" if is_deny_hover else "#7f1d1d",
                                       outline="#ef4444", width=1.4 if is_deny_hover else 1.0, tags=("ui", "btn_deny"))
            self.canvas.create_line(dx1 + 8, y_b + 1.2, dx2 - 8, y_b + 1.2, fill="#334155", width=1.0, tags=("ui", "btn_deny"))
            self.canvas.create_text(dx1 + btn_w / 2, y_b + 14, text="✕ Deny Action",
                                    fill="#ffffff", font=("Segoe UI", 8, "bold"), tags=("ui", "btn_deny"))

        # 10. Single Dedicated Settings Button on the Notch
        self._draw_notch_settings_button(w, h, x1, x2, mx, my)

    def _draw_notch_settings_button(self, w: float, h: float, x1: float, x2: float, mx: Optional[float], my: Optional[float]):
        """Renders an elegant, dedicated single Settings button directly on the Dynamic Island notch."""
        # Suppress in music mode, speaking mode with equalizer, prompt bar input, approval, or active thinking/working/listening
        st = getattr(self, "state", None)
        cur_st = str(getattr(self, "current_state", "")).upper()
        if (getattr(self, "is_music_mode", False) or
            getattr(self, "is_prompt_bar_open", False) or
            getattr(self, "pending_approval", None) or
            getattr(tts_engine, "is_speaking", False) or
            st in (AuraState.THINKING, AuraState.WORKING, AuraState.LISTENING) or
            cur_st in ("THINKING", "WORKING", "LISTENING") or
            w < 130):
            self._settings_btn_pos = None
            return

        is_apple = getattr(self, "ui_style", "classic") == "apple"

        # Position button on the right edge of the notch pill
        btn_r = 10.0 if is_apple else 11.5
        btn_cx = x2 - (24.0 if is_apple else 26.0)
        btn_cy = min(17.0 if is_apple else 22.0, h / 2.0)

        # Enforce that the button pill is strictly inside the notch boundary
        if (btn_cx + btn_r > x2 - 2.0) or (btn_cx - btn_r < x1 + 2.0):
            self._settings_btn_pos = None
            return

        self._settings_btn_pos = (btn_cx, btn_cy, btn_r)

        # Hover detection with smooth circular radius
        is_hover = False
        if mx is not None and my is not None:
            dx = mx - btn_cx
            dy = my - btn_cy
            if (dx * dx + dy * dy) <= ((btn_r + 3.0) * (btn_r + 3.0)):
                is_hover = True

        accent = getattr(self, "ui_accent", "#0A84FF")
        bg_col = "#2A2A32" if is_hover else "#18181C"
        border_col = accent if is_hover else "#2E2E36"
        icon_col = "#FFFFFF" if is_hover else "#A0A0A7"

        # Subtle outer accent glow when hovered
        if is_hover:
            self.canvas.create_oval(
                btn_cx - btn_r - 1.5, btn_cy - btn_r - 1.5,
                btn_cx + btn_r + 1.5, btn_cy + btn_r + 1.5,
                fill="", outline=accent, width=0.8,
                tags=("ui", "act_nav_settings", "act_open_settings", "btn_settings")
            )

        # Circular button pill container
        self.canvas.create_oval(
            btn_cx - btn_r, btn_cy - btn_r,
            btn_cx + btn_r, btn_cy + btn_r,
            fill=bg_col, outline=border_col, width=1.2 if is_hover else 1.0,
            tags=("ui", "act_nav_settings", "act_open_settings", "btn_settings")
        )

        # Precision Vector Cyber Gear with 60 FPS Living Rotation on Hover
        gear_tags = ("ui", "act_nav_settings", "act_open_settings", "btn_settings")
        rot = (time.perf_counter() * 2.4) % (2.0 * math.pi) if is_hover else 0.0

        # 3 crossed precision spokes forming 6 symmetric gear teeth
        for i in range(3):
            ang = rot + i * (math.pi / 3.0)
            ux, uy = math.cos(ang), math.sin(ang)
            vx, vy = -math.sin(ang), math.cos(ang)
            bar_len = 5.6
            bar_w = 1.3
            pts = [
                btn_cx + bar_len * ux - bar_w * vx, btn_cy + bar_len * uy - bar_w * vy,
                btn_cx + bar_len * ux + bar_w * vx, btn_cy + bar_len * uy + bar_w * vy,
                btn_cx - bar_len * ux + bar_w * vx, btn_cy - bar_len * uy + bar_w * vy,
                btn_cx - bar_len * ux - bar_w * vx, btn_cy - bar_len * uy - bar_w * vy,
            ]
            self.canvas.create_polygon(pts, fill=icon_col, outline="", tags=gear_tags)

        # Concentric tech gear ring
        self.canvas.create_oval(
            btn_cx - 4.4, btn_cy - 4.4,
            btn_cx + 4.4, btn_cy + 4.4,
            fill=icon_col, outline="", tags=gear_tags
        )

        # Hollow mechanical center iris hole
        self.canvas.create_oval(
            btn_cx - 2.2, btn_cy - 2.2,
            btn_cx + 2.2, btn_cy + 2.2,
            fill=bg_col, outline="", tags=gear_tags
        )

        # Glowing central core pin in accent color
        self.canvas.create_oval(
            btn_cx - 1.0, btn_cy - 1.0,
            btn_cx + 1.0, btn_cy + 1.0,
            fill=accent, outline="", tags=gear_tags
        )

    # ---------------- Interactive Canvas Event Routing & User Actions ----------------
    def _on_canvas_click(self, event):
        # 1. Reliable spatial hit-testing across 60 FPS redraws
        tags = set()
        overlapping = self.canvas.find_overlapping(event.x - 2, event.y - 2, event.x + 2, event.y + 2)
        for item_id in reversed(overlapping):
            for t in self.canvas.gettags(item_id):
                tags.add(t)
        for t in self.canvas.gettags("current"):
            tags.add(t)

        # Settings Button on the Notch: Direct Single-Button Click (Guarded against accidental notch clicks)
        is_prompt_open = getattr(self, "is_prompt_bar_open", False)
        btn_pos = getattr(self, "_settings_btn_pos", None)
        hit_settings_btn = False
        if not is_prompt_open and getattr(self, "state", None) not in (AuraState.THINKING, AuraState.WORKING, AuraState.LISTENING):
            if "act_nav_settings" in tags or "act_open_settings" in tags or "btn_settings" in tags:
                hit_settings_btn = True
            elif isinstance(btn_pos, (tuple, list)) and len(btn_pos) >= 3:
                bx, by, br = btn_pos[0], btn_pos[1], btn_pos[2]
                dx = event.x - bx
                dy = event.y - by
                # Precise circular hit testing (button radius + 1.5px margin)
                if (dx * dx + dy * dy) <= ((br + 1.5) * (br + 1.5)):
                    hit_settings_btn = True

        if hit_settings_btn:
            self.is_hovered = False
            self.active_sub_view = None
            self._update_mode_targets()
            self.open_settings_window()
            return

        # Music Mode playback controls:
        if "act_media_prev" in tags:
            try:
                from spotify_controller import spotify_controller
                spotify_controller.previous_track()
            except Exception as e:
                print(f"[Island] Media prev click error: {e}")
            return

        if "act_media_play_pause" in tags:
            try:
                from spotify_controller import spotify_controller
                raw_track = spotify_controller.get_current_track()
                if raw_track and raw_track not in ("Spotify Active", "Spotify Desktop", "Spotify", "Spotify Free", "Spotify Premium"):
                    spotify_controller.pause_music()
                else:
                    spotify_controller.resume_music()
            except Exception as e:
                print(f"[Island] Media play/pause click error: {e}")
            return

        if "act_media_next" in tags:
            try:
                from spotify_controller import spotify_controller
                spotify_controller.next_track()
            except Exception as e:
                print(f"[Island] Media next click error: {e}")
            return

        if "act_open_spotify" in tags:
            try:
                from spotify_controller import spotify_controller
                spotify_controller.focus_spotify()
            except Exception as e:
                print(f"[Island] Focus Spotify error: {e}")
            return

        if "act_exit_music_mode" in tags:
            self.exit_music_mode()
            return

        if getattr(self, "is_music_mode", False) and not any(t in tags for t in ("act_media_prev", "act_media_play_pause", "act_media_next", "act_open_spotify")):
            self.exit_music_mode()
            return

        # Wake up immediately if clicked while asleep
        if (getattr(self, "state", None) is AuraState.SLEEP) or (getattr(self, "is_sleeping", False) is True):
            self.wake_up("Online and ready, Sir.")
            return

        if approval_manager.has_pending_approval():
            if "btn_allow" in tags:
                self._on_allow()
            elif "btn_deny" in tags:
                self._on_deny()
            else:
                self.ripple_active = True
                self.ripple_rad = 0.0
            return

        # Explicit Stop / Dismiss buttons
        if "act_stop" in tags or "act_close_reply" in tags:
            self.interrupt_and_stop()
            return

        # If speech was playing and user clicks an explicit action/stop button, silence voice
        if tts_engine.is_speaking and ("act_stop" in tags or "act_close_reply" in tags):
            tts_engine.stop()
            self.mascot.set_state("IDLE")

        if "act_reply_action" in tags:
            if self.reply_data and self.reply_data.get("action"):
                act = self.reply_data["action"]
                tag = act.get("tag")
                if tag == "act_abort_power":
                    self.interrupt_and_stop()
                    return
                elif tag == "act_close_camera":
                    from mirror_assistant import close_camera
                    close_camera()
                    self._close_reply()
                    return
                elif tag == "act_open_search" and "url" in act:
                    os.startfile(act["url"])
                elif tag == "act_open_download" and "path" in act:
                    os.startfile(act["path"])
                elif tag == "act_open_maps" and "url" in act:
                    self._launch_url_in_chrome(act["url"], display_name="Google Maps")
                elif "url" in act:
                    os.startfile(act["url"])
                elif "path" in act:
                    os.startfile(act["path"])
            self._close_reply()
        elif "act_copy_reply" in tags:
            if self.reply_data and self.reply_data.get("message"):
                set_clipboard_text(self.reply_data["message"])
                self.status_title = "✓ Copied to Clipboard!"
                self.after(2000, self._set_idle)
        elif "act_toggle_active_hearing" in tags:
            self._toggle_active_hearing()
        elif "act_toggle_tts" in tags:
            self._toggle_tts()
        elif "act_cycle_voice_volume" in tags:
            self._cycle_voice_volume()
        elif "act_open_settings_full" in tags:
            self.open_settings_window(initial_category="audio")
        elif "act_toggle_aura" in tags:
            self._toggle_aura()
        elif "act_toggle_motion" in tags:
            self._toggle_motion()
        elif "act_music_mode" in tags:
            self.enter_music_mode(spoken_reply="Music mode activated, Sir.")
        elif "act_vol_down" in tags:
            try:
                from sound_controller import sound_controller
                sound_controller.change_volume(-10)
                self._telemetry_cache = None
            except Exception as e:
                print(f"[Island] Volume down click error: {e}")
        elif "act_vol_up" in tags:
            try:
                from sound_controller import sound_controller
                sound_controller.change_volume(+10)
                self._telemetry_cache = None
            except Exception as e:
                print(f"[Island] Volume up click error: {e}")
        elif "act_vol_mute" in tags:
            try:
                from sound_controller import sound_controller
                sound_controller.toggle_mute()
                self._telemetry_cache = None
            except Exception as e:
                print(f"[Island] Volume mute click error: {e}")
        elif "act_quick_battery" in tags:
            try:
                from battery_service import battery_service
                stat = battery_service.get_battery_status()
                pct = stat.get("percent", 100)
                plugged = stat.get("plugged", True)
                if plugged and pct >= 95:
                    title = f"🛑 Battery: {pct}% (Limit 95%)"
                elif plugged:
                    title = f"⚡ Battery: {pct}% (Charging)"
                else:
                    title = f"🔋 Battery: {pct}%"
                self._show_reply(title, stat.get("summary", ""), speak=True)
                if self.reply_data:
                    self.reply_data["progress"] = pct / 100.0
            except Exception as e:
                print(f"[Island] Battery quick click error: {e}")
        elif "act_media_prev" in tags:
            try:
                from spotify_controller import spotify_controller
                spotify_controller.previous_track()
            except Exception as e:
                print(f"[Island] Media prev error: {e}")
        elif "act_media_play_pause" in tags:
            try:
                from spotify_controller import spotify_controller
                raw_track = spotify_controller.get_current_track()
                if raw_track and raw_track != "Spotify Active" and raw_track != "Spotify Desktop":
                    spotify_controller.pause_music()
                else:
                    spotify_controller.resume_music()
            except Exception as e:
                print(f"[Island] Media play/pause error: {e}")
        elif "act_media_next" in tags:
            try:
                from spotify_controller import spotify_controller
                spotify_controller.next_track()
            except Exception as e:
                print(f"[Island] Media next error: {e}")
        # Main Navigation Cards (Support both act_nav_* and act_*_menu tags)
        elif "act_nav_media" in tags or "act_media_menu" in tags:
            self.active_sub_view = "MEDIA"
            self._update_mode_targets()
        elif "act_nav_settings" in tags or "act_settings_menu" in tags:
            self.open_settings_window()
        elif "act_nav_features" in tags or "act_features_menu" in tags:
            self.active_sub_view = "FEATURES"
            self._update_mode_targets()
        elif "act_nav_help" in tags or "act_help_menu" in tags:
            self.active_sub_view = "HELP"
            self._update_mode_targets()
        elif "act_nav_customize" in tags or "act_customize_menu" in tags:
            self.active_sub_view = "CUSTOMIZE"
            self._update_mode_targets()
        elif "act_hotkeys_menu" in tags:
            self.active_sub_view = "HOTKEYS"
            self._update_mode_targets()
        elif "act_sub_back" in tags:
            if getattr(self, "active_sub_view", None) == "MEDIA":
                try:
                    from spotify_controller import spotify_controller
                    self._user_dismissed_track = spotify_controller.get_current_track()
                except Exception:
                    pass
                self._auto_opened_media = False
                if getattr(self, "active_hearing_enabled", False):
                    speech_recognizer.resume_listening()
            self.active_sub_view = None
            self._update_mode_targets()
        elif "act_hide" in tags:
            self._toggle_manual_visibility()
        elif "act_setup_telegram" in tags:
            self.status_title = "📱 Telegram Remote"
            self.status_detail = "Bot active: @BruceB_Friday_bot" if telegram_bridge.is_running else "Configure telegram_allowed_user_id in config.json"
            self._update_mode_targets()
        elif "act_help_voice" in tags:
            self.status_title = "🎙️ Voice Cheatsheet"
            self.status_detail = "'play music', 'open <app>', 'timer 25m', 'lock pc'"
            self._update_mode_targets()
        elif "act_help_hotkeys" in tags:
            self.active_sub_view = "HOTKEYS"
            self._update_mode_targets()
        elif "act_help_web" in tags:
            self.status_title = "🌐 Web & Search"
            self.status_detail = "'search google for <query>', or paste URL to download"
            self._update_mode_targets()
        elif "act_help_windows" in tags:
            self.active_sub_view = "WINDOWS"
            self._update_mode_targets()
        elif "act_prompt_send" in tags:
            self._submit_prompt()
        elif "act_prompt_mic" in tags:
            self._start_speech_dictation()
        elif "act_voice" in tags:
            if getattr(self, "is_prompt_bar_open", False):
                self._start_speech_dictation()
            else:
                self._open_prompt_mode(start_mic=True)
        elif "act_open_prompt_bar" in tags or "act_prompt" in tags or "mascot" in tags:
            self._open_prompt_mode(start_mic=False)
        elif "act_mirror_look" in tags:
            from mirror_assistant import run_mirror_routine
            self._show_reply("🪞 Checking Your Look", "Opening your camera to check your look, Sir...", speak=True)
            def _on_comp_ready(compliment_text):
                def _update_ui():
                    self._show_reply(
                        "Looking Sharp! ✨",
                        compliment_text,
                        action={"label": "✕ Close Camera", "tag": "act_close_camera"},
                        speak=True
                    )
                self.run_on_ui(_update_ui)
            run_mirror_routine(on_compliment_ready=_on_comp_ready, auto_close_delay=14.0)
        elif "act_work_status" in tags:
            from work_status import get_exact_work_status
            status = get_exact_work_status()
            self._show_reply(status["title"], status["detail"], speak=True)
        elif "act_inspect" in tags:
            self._start_window_inspect()
        elif "act_snip_ocr" in tags:
            self._start_ocr_snip()
        elif "act_windows" in tags:
            self.active_sub_view = "WINDOWS"
            self._update_mode_targets()
        elif "act_timer" in tags:
            self.active_sub_view = "TIMER"
            self._update_mode_targets()
        elif "act_auto_demo" in tags:
            self.active_sub_view = None
            self.run_auto_demo()
        elif "act_wink_demo" in tags:
            self.active_sub_view = None
            self.mascot.set_state("COMPLETE")
            self.mascot.set_mood("done")
            self.status_title = "✓ All Done, Sir 😉"
            self.status_detail = "100% verified & completed"
            self.after(3500, self._set_idle)
        elif "act_vision_analyze" in tags:
            self.active_sub_view = None
            self._update_mode_targets()
            self._handle_vision_request("What is on my screen?")
        elif "act_startup" in tags:
            self._toggle_startup()
        elif "act_layout_coding" in tags:
            self._apply_window_layout("coding")
        elif "act_layout_focus" in tags:
            self._apply_window_layout("focus")
        elif "act_layout_tile" in tags:
            self._apply_window_layout("tile")
        elif "act_t25" in tags:
            self._start_focus_timer(25)
        elif "act_t15" in tags:
            self._start_focus_timer(15)
        elif "act_t5" in tags:
            self._start_focus_timer(5)
        elif "act_t45" in tags:
            self._start_focus_timer(45)
        elif "act_tplus5" in tags:
            self._add_timer_time(5)
        elif "act_tcustom" in tags:
            self._open_custom_timer_mode()
        elif "act_tcancel" in tags or "act_cancel_timer" in tags:
            self._cancel_timer()
        elif "act_hk_p_1" in tags:
            self._update_hotkey_config(prompt_str="Ctrl+Shift+Space")
        elif "act_hk_p_2" in tags:
            self._update_hotkey_config(prompt_str="Alt+Space")
        elif "act_hk_p_3" in tags:
            self._update_hotkey_config(prompt_str="Win+Shift+A")
        elif "act_hk_p_4" in tags:
            self._update_hotkey_config(prompt_str="Ctrl+Space")
        elif "act_hk_t_1" in tags:
            self._update_hotkey_config(toggle_str="Ctrl+Shift+H")
        elif "act_hk_t_2" in tags:
            self._update_hotkey_config(toggle_str="Ctrl+Alt+I")
        elif "act_hk_t_3" in tags:
            self._update_hotkey_config(toggle_str="Alt+Backtick")
        elif "act_hk_t_4" in tags:
            self._update_hotkey_config(toggle_str="Ctrl+Shift+D")
        elif "btn_allow" in tags:
            self._on_allow()
        elif "btn_deny" in tags:
            self._on_deny()
        elif any(t.startswith("clip_act_") for t in tags):
            act_id = next(t.replace("clip_act_", "") for t in tags if t.startswith("clip_act_"))
            self._execute_clipboard_action(act_id)

    def _execute_clipboard_action(self, action_id):
        if not self.active_clipboard_item:
            return
        item = self.active_clipboard_item
        act = next((a for a in item.get("actions", []) if a["id"] == action_id), None)
        if not act:
            return

        if act.get("is_local", False):
            clipboard_manager.execute_local_action(action_id, item)
            self.status_title = f"✓ {act['label']} Copied!"
            self.status_detail = "Copied to clipboard with zero latency"
            self.state_color = COLOR_COMPLETE
            self.mascot.set_state("COMPLETE")
            self.after(3500, self._set_idle)
        else:
            prompt = f"Transform this clipboard content with action '{act['label']}':\n\n{item['text']}"
            self.status_title = f"⚡ {act['label']}..."
            self.status_detail = "Dispatching to Antigravity..."
            self.state_color = COLOR_TOOL
            self.mascot.set_state("THINKING")
            self.set_state(AuraState.THINKING, "Thinking, Sir")
            threading.Thread(target=inject_prompt_to_antigravity, args=(prompt, None, None), daemon=True).start()

    def _on_clipboard_updated(self, item):
        """Updates internal clipboard reference when system clipboard changes."""
        self.active_clipboard_item = item

    # ---------------- Prompt Actions & Dictation ----------------
    def _on_hotkey_triggered(self):
        self.run_on_ui(lambda: self._open_prompt_mode())

    def _open_prompt_mode(self, start_mic=False):
        if getattr(self, "fixed_size", False) is True:
            self._start_speech_dictation()
            return
        if tts_engine.is_speaking:
            tts_engine.stop()
        self.is_reply_view_open = False
        self.reply_data = None
        self.is_prompt_bar_open = True
        self.active_sub_view = None
        self._update_mode_targets()
        if getattr(self, "ui_style", "classic") == "apple":
            if hasattr(self, "prompt_var") and self.prompt_var.get() == "Ask Friday anything":
                self.prompt_var.set("")
                self.prompt_entry.configure(fg="#FFFFFF")
        self.prompt_entry.focus_set()
        if start_mic:
            self._start_speech_dictation()

    def _close_prompt_bar(self):
        self.is_prompt_bar_open = False
        speech_recognizer.cancel()
        if getattr(self, "ui_style", "classic") == "apple":
            if hasattr(self, "prompt_var") and not self.prompt_var.get().strip():
                self.prompt_var.set("Ask Friday anything")
                self.prompt_entry.configure(fg="#8C8C8C")
        self._update_mode_targets()

    def _start_speech_dictation(self):
        if speech_recognizer.is_listening:
            speech_recognizer.cancel()
            self._on_speech_status("IDLE", "Dictation cancelled")
            return

        self.current_state = "LISTENING"
        self.mascot.set_state("LISTENING")
        self.set_state(AuraState.LISTENING, "Listening")
        self.status_title = "🎙️ Listening... Speak now"
        self.status_detail = "Transcribing voice with Windows Speech..."

        def on_text(recognized_text):
            self.run_on_ui(lambda: self._on_speech_result(recognized_text))

        def on_status(status_type, msg):
            self.run_on_ui(lambda: self._on_speech_status(status_type, msg))

        speech_recognizer.listen_async(on_text, on_status, timeout_sec=8)

    @classmethod
    def _is_wake_command(cls, text: str) -> bool:
        if not text:
            return False
        clean = re.sub(r"[^\w\s]", "", text.lower()).strip()
        wake_patterns = [
            r"^(?:hey|hi|hello|ok|okay)?\s*(?:friday|cosmo)?\s*wake\s*up(?:\s+(?:friday|cosmo|now|please|sir))?$",
            r"^(?:hey|hi|hello|ok|okay)?\s*(?:friday|cosmo)\s+wake\s+up(?:\s+(?:now|please|sir))?$",
            r"^wake\s+(?:up\s+)?(?:friday|cosmo)$",
            r"^(?:are\s+you\s+)?awake(?:\s+(?:friday|cosmo))?$",
            r"^(?:time\s+to\s+)?wake\s+up(?:\s+(?:friday|cosmo|now|please|sir))?$",
            r"^(?:get\s+up|rise\s+and\s+shine)(?:\s+(?:friday|cosmo))?$",
            r"^(?:friday|cosmo)\s+(?:get\s+up|awake)$",
            r"^wake$",
            r"^wake\s+up\s+call$",
            r"^(?:hey|hi|hello|ok|okay)?\s*(?:friday|cosmo)$",
            r"^(?:hey|hi|hello)?\s*(?:friday|cosmo)\s+(?:are\s+you\s+there|listen|start|online|ready)$",
            r"^start\s+(?:friday|cosmo)$",
            r"^(?:friday|cosmo)\s+wake$"
        ]
        return any(re.search(pat, clean) for pat in wake_patterns)

    @classmethod
    def _is_emergency_shutdown(cls, text: str) -> bool:
        clean = re.sub(r"[^\w\s]", "", (text or "").lower()).strip()
        return bool(re.search(r"^(?:(?:friday|cosmo)\s+)?go\s+to\s+hell$|^(?:(?:friday|cosmo)\s+)?hell$", clean))

    def enter_sleep(self, reply_text: Optional[str] = None):
        """Puts Friday into SLEEP mode: compact notch, closed eyes, waiting ONLY for wake word."""
        self.is_sleeping = True
        self.is_reply_view_open = False
        self.reply_data = None
        self.current_state = "SLEEP"
        self.state = AuraState.SLEEP
        aura.set_state(AuraState.SLEEP, "Standing by")
        self.mascot.set_state(AuraState.SLEEP)
        self.mascot.set_mood("sleep")
        self.status_title = "💤 Asleep"
        self.status_detail = "Say 'Wake up Friday' or click to wake me"
        self.state_color = "#475569"
        if not getattr(self, "fixed_size", False):
            self.spring_w.target = 145.0
            self.spring_h.target = 36.0
        self._update_mode_targets()
        if getattr(self, "_is_resting", False):
            self._is_resting = False
            if hasattr(self, "_tick_job") and self._tick_job:
                try:
                    self.after_cancel(self._tick_job)
                except Exception:
                    pass
                self._tick_job = self.after_idle(self._tick)
        if reply_text:
            if getattr(self, "tts_enabled", True) and tts_engine:
                tts_engine.speak_async(reply_text)

    def wake_up(self, reply_text: Optional[str] = None):
        """Brings Friday online from SLEEP mode: restores idle aura, eyes, and activity."""
        print(f"[Island] Waking up from sleep mode.")
        self.is_sleeping = False
        self.current_state = "IDLE"
        self.state = AuraState.IDLE
        aura.set_state(AuraState.IDLE, "")
        self.mascot.set_state("IDLE")
        self.mascot.set_mood("idle")
        self.status_title = "✨ Online & Ready"
        self.status_detail = "At your service, Sir"
        self.state_color = COLOR_IDLE
        self.activity = time.perf_counter()
        aura.on_activity()
        self.spring_w.target = float(self.compact_w)
        self.spring_h.target = float(self.compact_h)
        self._update_mode_targets()
        if reply_text:
            self._show_reply("✨ Online & Ready", reply_text, speak=True)

        # Proactively message BruceB's Telegram when Friday wakes up
        try:
            if telegram_bridge and getattr(telegram_bridge, "is_running", False):
                target_chat = getattr(telegram_bridge, "allowed_user_id", "") or ""
                if target_chat:
                    wake_html = (
                        "✨ <b>Friday is Awake & Online!</b>\n\n"
                        "Sir, I am listening and active at your workstation camera notch.\n"
                        "🎙️ Voice hearing: <b>ACTIVE</b> | Standing by for your commands."
                    )
                    telegram_bridge.send_message(target_chat, wake_html, parse_mode="HTML")
        except Exception as e:
            print(f"[Island] Error sending wake notification to Telegram: {e}")

        # Ensure active hearing is unpaused and listening
        try:
            if getattr(self, "active_hearing_enabled", False):
                speech_recognizer.resume_listening()
                if not getattr(speech_recognizer, "is_active_hearing", False):
                    speech_recognizer.start_active_hearing(
                        self._on_speech_heard,
                        lambda s, m: self.run_on_ui(lambda: self._on_speech_status(s, m)),
                        callback_on_interrupt=lambda: self.run_on_ui(self.interrupt_and_stop)
                    )
        except Exception as e:
            print(f"[Island] Error resuming active hearing on wake: {e}")

    def _on_speech_status(self, status_type, msg):
        if (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
            return
        if getattr(self, "is_music_mode", False):
            return
        self.status_detail = msg
        if status_type == "SPEECH_DETECTED":
            self.status_title = "🎙️ Hearing Voice..."
            self.mascot.set_state("LISTENING")
            self.set_state(AuraState.LISTENING, "Listening")
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)
        elif status_type == "SUCCESS":
            self.status_title = "🎙️ Voice Captured"
            self.mascot.set_state("THINKING")
            self.set_state(AuraState.THINKING, "Thinking, Sir")
        elif status_type == "SPEECH_ENDED":
            # Smoothly flow into THINKING while Whisper transcribes instead of snapping to IDLE mid-turn
            if getattr(self, "state", None) is AuraState.LISTENING:
                self.mascot.set_state("THINKING")
                self.set_state(AuraState.THINKING, "Thinking")
        elif status_type in ("TIMEOUT", "ERROR"):
            self.mascot.set_state("IDLE")
            self.set_state(AuraState.IDLE, "")

    def _on_speech_result(self, text):
        if getattr(self, "is_music_mode", False):
            return
        self.status_title = "🎙️ Voice Captured!"
        self.status_detail = f"'{text[:36]}...'"
        self.prompt_var.set(text)
        self.prompt_entry.focus_set()
        self.prompt_entry.icursor(len(text))
        self._submit_prompt()

    def _submit_prompt(self):
        prompt_text = self.prompt_var.get().strip()
        if not prompt_text or prompt_text == "Ask Friday anything":
            self._close_prompt_bar()
            return

        self.prompt_var.set("")
        self._close_prompt_bar()
        self._process_user_request(prompt_text)

    def _on_speech_heard(self, text):
        if (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
            if AntigravityIsland._is_wake_command(text):
                print(f"[Island] Wake command recognized: '{text}'")
                self.run_on_ui(lambda: self.wake_up("Online and ready, Sir."))
            elif AntigravityIsland._is_emergency_shutdown(text):
                print(f"[Island] Emergency shutdown recognized while asleep: '{text}'")
                self.run_on_ui(lambda: self.shutdown_completely())
            else:
                print(f"[Island] Asleep: Ignored '{text}' (waiting for wake up word)")
            return

        # Ignore speech completely while user is in music mode, viewing media card, or hearing music
        if getattr(self, "is_music_mode", False) or getattr(self, "active_sub_view", None) == "MEDIA":
            print(f"[Island] Ignored speech while user is listening to music: '{text}'")
            return

        try:
            from spotify_controller import spotify_controller
            if spotify_controller.is_music_playing():
                print(f"[Island] Ignored speech while music is playing: '{text}'")
                return
        except Exception:
            pass

        print(f"[Island] Heard speech: '{text}'")
        self.run_on_ui(lambda: self._process_user_request(text))

    def _on_remote_telegram_command(self, text: str):
        self.status_title = "📱 Telegram: Sir"
        self.status_detail = text[:38] + ("..." if len(text) > 38 else "")
        self.state_color = "#38bdf8"
        if not getattr(self, "fixed_size", False):
            self.spring_w.target = float(self.expanded_w)
        self.mascot.set_state("THINKING")
        self.set_state(AuraState.THINKING, "Thinking, Sir")
        if text.lower() == "stop":
            self.interrupt_and_stop()
        else:
            self._process_user_request(text)

    # ---------------- Universal Request Processing ----------------
    def _process_user_request(self, text: str):
        if (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
            if AntigravityIsland._is_wake_command(text):
                self.wake_up("Online and ready, Sir.")
                return
            elif AntigravityIsland._is_emergency_shutdown(text):
                self.shutdown_completely()
                return
            else:
                print(f"[Island] Asleep: Ignored request '{text}'")
                return

        if getattr(self, "is_music_mode", False):
            clean_low = text.strip().lower()
            if any(k in clean_low for k in ["exit music", "stop music mode", "disable music mode", "normal mode"]):
                self.exit_music_mode()
            return

        if not text or not text.strip():
            self.set_state(AuraState.IDLE, "")
            return

        print(f"[Island] Processing request: '{text}'")

        if tts_engine.is_echo(text):
            print(f"[Island] Suppressed echo: '{text}'")
            self.set_state(AuraState.IDLE, "")
            return

        # Post-speech acoustic echo gate:
        # Drop mic pickup only during active speech or immediately within 0.8s cooldown
        clean_low = re.sub(r"[^\w\s]", "", text.lower()).strip()
        if (time.time() - tts_engine.last_spoken_time < 0.8) and clean_low in {
            "for you sir", "at your service sir", "standing by", "ready"
        }:
            print(f"[Island] Suppressed cooldown acoustic echo: '{text}'")
            self.set_state(AuraState.IDLE, "")
            return

        # Short-lived request fingerprint (~2s window) to prevent duplicate triggers (except greetings)
        norm_text = re.sub(r"[^\w\s]", "", text.strip().lower())
        now = time.time()
        GREETING_WORDS = {"hi", "hello", "hey", "yo", "friday", "good morning", "good evening", "good afternoon"}
        if norm_text not in GREETING_WORDS:
            if hasattr(self, "_last_req_fp") and self._last_req_fp == norm_text and (now - getattr(self, "_last_req_t", 0.0) < 2.0):
                self.set_state(AuraState.IDLE, "")
                return
        self._last_req_fp = norm_text
        self._last_req_t = now

        # Interrupt any current speech before executing new request
        tts_engine.stop()

        self.status_title = "🎙️ Voice Captured"
        self.mascot.set_state("THINKING")
        self.set_state(AuraState.THINKING, "Thinking, Sir")

        # Offload routing & network calls to background thread so Tkinter UI never freezes
        def _bg_route():
            try:
                plan = assistant_router.classify_and_route(text)
                self.run_on_ui(lambda: self._execute_plan(plan, text))
            except Exception as e:
                print(f"[Island] Error routing plan: {e}")
                self.run_on_ui(self._set_idle)

        threading.Thread(target=_bg_route, daemon=True, name="RequestRoutingThread").start()

    def _execute_plan(self, plan: dict, text: str):
        if not plan:
            self._set_idle()
            return

        p_type = plan.get("type")

        category, target_desc = classify_action(p_type, plan)
        audit_logger.log_event(
            action=f"local:{p_type}",
            user_id="local_console",
            tier=0 if category == ActionCategory.READ_ONLY else (1 if category == ActionCategory.REVERSIBLE_WRITE else 2),
            detail=f"[{category.value}] {target_desc}"
        )

        # When in SLEEP mode, only wake commands wake Friday up!
        if (getattr(self, "state", None) is AuraState.SLEEP) or (getattr(self, "is_sleeping", False) is True):
            if AntigravityIsland._is_wake_command(text) or p_type == "FRIDAY_WAKE":
                self.is_sleeping = False
                self.set_state(AuraState.IDLE, "")
                aura.set_state(AuraState.IDLE, "")
                self.mascot.set_state("IDLE")
                self.mascot.set_mood("idle")
                reply_text = (plan.get("reply") if isinstance(plan, dict) else None) or "Online and ready, Sir."
                self._show_reply("✨ Online & Ready", reply_text, speak=True)
                self.wake_up()
                return
            elif AntigravityIsland._is_emergency_shutdown(text) or p_type == "FRIDAY_SHUTDOWN":
                self.shutdown_completely()
                return
            else:
                print(f"[Island] Ignored background noise while asleep: '{text}'")
                return

        if p_type == "FRIDAY_SHUTDOWN":
            self.shutdown_completely()
            return

        if p_type == "STOP":
            self.interrupt_and_stop()
            return

        if p_type == "FRIDAY_SLEEP":
            reply_text = plan.get("reply", "Standing by, Sir. Call me whenever you need me.")
            self._show_reply("💤 Friday Asleep", reply_text, speak=True)
            self.enter_sleep()
            return

        if p_type == "FRIDAY_WAKE":
            self.is_sleeping = False
            self.set_state(AuraState.IDLE, "")
            aura.set_state(AuraState.IDLE, "")
            self.mascot.set_state("IDLE")
            self.mascot.set_mood("idle")
            reply_text = plan.get("reply", "Online and ready, Sir.")
            self._show_reply("✨ Online & Ready", reply_text, speak=True)
            self.wake_up()
            return

        if p_type == "FRIDAY_HIDE":
            if getattr(self, "tts_enabled", False):
                tts_engine.speak_async(plan.get("reply", "Hiding myself now, Sir. Just say 'Friday show yourself' whenever you need me."))
            self.is_manually_hidden = True
            self._update_visibility()
            return

        if p_type == "FRIDAY_SHOW":
            self.is_manually_hidden = False
            self._update_visibility()
            self._recenter_notch()
            self.lift()
            self.wm_attributes("-topmost", True)
            enforce_native_topmost(self)
            self.status_title = "Friday Online ✨"
            self.status_detail = "At your service, Sir"
            self.state_color = COLOR_COMPLETE
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)
                self.spring_h.target = float(self.compact_h)
            self.after(3500, self._set_idle)
            if getattr(self, "tts_enabled", False):
                tts_engine.speak_async(plan.get("reply", "I am back at your service, Sir."))
            return

        if p_type == "FRIDAY_MUSIC_MODE":
            self.open_music_player_mode(spoken_reply=plan.get("reply", "Music mode activated, Sir."))
            return

        if p_type == "FRIDAY_EXIT_MUSIC_MODE":
            self.exit_music_mode()
            return

        if p_type == "FRIDAY_OPEN_SETTINGS":
            reply_text = plan.get("reply", "Opening Friday Settings, Sir.")
            self._show_reply("🎛️ Settings", reply_text, speak=True)
            self.open_settings_window(initial_category=plan.get("initial_category", "audio"))
            return

        if p_type == "FRIDAY_SET_VOICE_VOLUME":
            vol = plan.get("volume", 100)
            self.set_voice_volume(vol, speak_confirm=True)
            return

        if p_type == "FRIDAY_FACE_UNLOCK":
            self.run_face_unlock_routine()
            return

        if p_type == "FRIDAY_LOCK_SESSION":
            from security import pin_security
            pin_security.lock_session()
            self._show_reply("🔒 Session Locked", "Friday session is now securely locked, Sir.", speak=True)
            return

        # 0. Strict Action Permission Enforcement
        from permissions import is_action_permitted
        permitted, reason = is_action_permitted(p_type, plan)
        if not permitted:
            self._show_reply("🛡️ Action Blocked", reason, speak=True)
            self.status_title = "🛡️ Permission Denied"
            self.status_detail = reason
            self.state_color = COLOR_THINKING
            self.mascot.set_mood("concerned")
            audit_logger.log_event(
                action=f"blocked:{p_type}",
                user_id="local_console",
                tier=2,
                detail=f"[PERMISSION_DENIED] {reason}"
            )
            return

        short_lbl = assistant_router.get_short_label(plan)
        aura.set_state(AuraState.WORKING, short_lbl)
        self.set_state(AuraState.WORKING, short_lbl)

        if p_type in ("GREETING", "IDENTITY", "CHITCHAT", "APPRECIATION", "TIME", "JOKE", "VOICE_CONTROL",
                        "USER_IDENTITY", "USER_BEHAVIOR", "USER_SPEECH", "AGENT_DIRECTIVES", "AGENT_IDENTITY",
                        "FLIRT", "SAVAGE", "INTELLIGENT", "NERDY", "PERSONA_MODE", "TALK", "ROAST", "PROFILE_QUERY", "MEMORY", "CURRENT_TASK",
                        "MIC_TEST", "DIAGNOSTICS", "PERMISSIONS_MATRIX", "HISTORY_VIEW"):
            self._show_reply(plan["title"], plan["reply"], speak=True)

        elif p_type == "AUTO_DEMO":
            self.run_auto_demo()
        elif p_type == "MIRROR_COMPLIMENT":
            from mirror_assistant import run_mirror_routine
            init_msg = plan.get("initial_reply", "Opening your camera to check your look, Sir...")
            self._show_reply("📷 Checking Your Look", init_msg, speak=True)
            
            def _on_compliment_ready(compliment_text):
                def _update_ui():
                    self._show_reply(
                        "Looking Sharp! ✨",
                        compliment_text,
                        action={"label": "📷 Close Camera", "tag": "act_close_camera"},
                        speak=True
                    )
                self.run_on_ui(_update_ui)

            run_mirror_routine(on_compliment_ready=_on_compliment_ready, auto_close_delay=14.0)

        elif p_type == "SPOTIFY_PLAY":
            spotify_controller.play_music(plan.get("query"))
            self.open_music_player_mode()
            self._show_reply(plan["title"], plan["reply"],
                             action={"label": "🎵 Spotify Running", "tag": "act_noop"}, speak=True)

        elif p_type == "SPOTIFY_CONTROL":
            action = plan.get("action")
            if action == "PAUSE":
                spotify_controller.pause_music()
            elif action == "RESUME":
                spotify_controller.resume_music()
                self.open_music_player_mode()
            elif action == "NEXT":
                spotify_controller.next_track()
                self.open_music_player_mode()
            elif action == "PREVIOUS":
                spotify_controller.previous_track()
                self.open_music_player_mode()
            self._show_reply(plan["title"], plan["reply"], speak=True)

        elif p_type == "SYSTEM_POWER":
            act = plan.get("action")
            if act == "SHUTDOWN":
                ok, msg = shutdown_pc(plan.get("delay", 5))
                self._show_reply(plan["title"], msg,
                                 action={"label": "⏹ Cancel Shutdown (Esc)", "tag": "act_abort_power"}, speak=True)
            elif act == "RESTART":
                ok, msg = restart_pc(plan.get("delay", 5))
                self._show_reply(plan["title"], msg,
                                 action={"label": "⏹ Cancel Restart (Esc)", "tag": "act_abort_power"}, speak=True)
            elif act == "ABORT":
                ok, msg = abort_shutdown()
                self._show_reply(plan["title"], msg, speak=True)
            elif act == "SLEEP":
                self._show_reply(plan["title"], plan["reply"], speak=True)
                self.after(1000, sleep_pc)
            elif act == "LOCK":
                self._show_reply(plan["title"], plan["reply"], speak=True)
                self.after(800, lock_pc)

        elif p_type == "APP_LAUNCH_EXPLICIT":
            try:
                import shlex
                cmd_tokens = shlex.split(plan["cmd"])
                subprocess.Popen(cmd_tokens)
                self._show_reply(plan["title"], plan["reply"], speak=True)
                from app_launcher import watch_and_focus
                watch_and_focus(plan.get("display_name", "Browser"), target="chrome.exe")
            except Exception as e:
                self._show_reply("Launch Error", f"Failed to open in Chrome: {str(e)[:30]}", speak=True)

        elif p_type == "WHATSAPP_SEND":
            contact = plan.get("contact", "Contact")
            message = plan.get("message", "")
            title_disp = "WhatsApp Chat" if contact.lower() in ("my chats", "chats", "chat", "whatsapp") else contact.title()
            self.status_title = f"💬 {title_disp}"
            self.status_detail = f"Typing into {title_disp}..."
            self.state_color = "#22c55e"
            self._update_mode_targets()
            def _bg_whatsapp():
                from app_brain import app_brain
                ok, msg = app_brain.send_whatsapp(contact, message)
                self.run_on_ui(lambda: self._show_reply(f"💬 {title_disp}", msg, speak=True))
            threading.Thread(target=_bg_whatsapp, daemon=True, name="WhatsAppWorker").start()

        elif p_type == "CACHE_CONTROL":
            action = plan.get("action", "clear_all")
            def _bg_cache():
                try:
                    from cache_manager import cache_manager
                    if action == "status":
                        stats = cache_manager.get_cache_stats()
                        total_mb = stats.get("total_mb", 0.0)
                        files = stats.get("total_files", 0)
                        turns = stats.get("conversation_turns_stored", 0)
                        reply = f"Friday cache is using {total_mb} MB across {files} items, with {turns} past orders recorded, Sir."
                        self.run_on_ui(lambda: self._show_reply("💾 Cache Status", reply, speak=True))
                    elif action == "clear_history":
                        res = cache_manager.clear_cache(categories=["history", "context"])
                        self.run_on_ui(lambda: self._show_reply("🧹 History Cleared", "Conversation history and previous orders have been cleared, Sir.", speak=True))
                    else:
                        res = cache_manager.clear_cache()
                        mb = res.get("mb_freed", 0.0)
                        files = res.get("files_deleted", 0)
                        reply = f"Cache cleared successfully. Freed {mb} MB across {files} items, including previous orders and screenshots, Sir."
                        self.run_on_ui(lambda: self._show_reply("🧹 Cache Cleared", reply, speak=True))
                except Exception as e:
                    self.run_on_ui(lambda: self._show_reply("⚠️ Cache Error", str(e)[:40], speak=True))
            threading.Thread(target=_bg_cache, daemon=True, name="CacheWorker").start()

        elif p_type == "TYPE_TEXT":
            text_to_type = plan.get("text", "")
            target_app = plan.get("target_app")
            from app_brain import app_brain
            ok, msg = app_brain.type_into_active(text_to_type, target_app=target_app)
            self._show_reply("⌨️ Typed Text", msg, speak=True)

        elif p_type == "COMPOUND_LAUNCH_AND_TYPE":
            app_query = plan.get("app_query", "")
            text_to_type = plan.get("text", "")
            self._show_reply(plan.get("title", "Opening & Typing"), plan.get("reply", "Working on it, Sir..."), speak=True)
            def _bg_compound():
                from app_launcher import app_launcher
                from app_brain import app_brain
                ok, name, _ = app_launcher.launch(app_query)
                if ok:
                    time.sleep(0.7)
                    app_brain.type_into_active(text_to_type, target_app=name)
                    self.run_on_ui(lambda: self._show_reply(f"⌨️ Typed into {name}", f"Typed text into {name}, Sir.", speak=True))
            threading.Thread(target=_bg_compound, daemon=True, name="CompoundLaunchType").start()

        elif p_type == "SCREEN_VISION":
            self.state_color = "#a855f7"
            self.mascot.set_state("THINKING")
            self._show_reply("Analyzing Screen 👁️", "Taking a look at your screen, Sir...", speak=False)
            def _bg_vision():
                try:
                    from screen_interactor import screen_interactor
                    ok, answer = screen_interactor.analyze_screen_with_ai(plan.get("query", "What is on my screen?"))
                    self.run_on_ui(lambda: self._show_reply("Screen Vision 👁️", answer, speak=True))
                except Exception as e:
                    self.run_on_ui(lambda: self._show_reply("Vision Error ⚠️", str(e)[:40], speak=True))
            threading.Thread(target=_bg_vision, daemon=True, name="ScreenVisionWorker").start()

        elif p_type == "SCREEN_READ":
            self.state_color = "#38bdf8"
            self.mascot.set_state("THINKING")
            self._show_reply("Reading Screen 📖", "Reading text from your screen, Sir...", speak=False)
            def _bg_read():
                try:
                    from screen_interactor import screen_interactor
                    ok, text = screen_interactor.read_screen_text()
                    self.run_on_ui(lambda: self._show_reply("Screen Text 📖", text, speak=True))
                except Exception as e:
                    self.run_on_ui(lambda: self._show_reply("Screen Error ⚠️", str(e)[:40], speak=True))
            threading.Thread(target=_bg_read, daemon=True, name="ScreenReadWorker").start()

        elif p_type == "SCREEN_SCROLL":
            direction = plan.get("direction", "down")
            unit = plan.get("unit", "auto")
            count = plan.get("count", 1)
            amount = plan.get("amount", 8)
            target_app = plan.get("target_app")
            title = plan.get("title", f"Scrolled {direction.title()}")

            def _bg_scroll():
                from screen_interactor import screen_interactor
                ok, msg = screen_interactor.scroll(
                    direction=direction,
                    amount=amount,
                    unit=unit,
                    count=count,
                    target_app=target_app,
                )
                try:
                    self.after(0, lambda: self._show_reply(f"📜 {title}", msg, speak=True))
                except Exception:
                    pass

            if unit == "goto_page" or count > 2:
                threading.Thread(target=_bg_scroll, daemon=True, name="ScrollWorker").start()
            else:
                from screen_interactor import screen_interactor
                ok, msg = screen_interactor.scroll(
                    direction=direction,
                    amount=amount,
                    unit=unit,
                    count=count,
                    target_app=target_app,
                )
                self._show_reply(f"📜 {title}", msg, speak=True)

        elif p_type == "SCREEN_CLICK":
            target = plan.get("target", "")
            self.status_title = f"🎯 Clicking: {target}"
            self.state_color = COLOR_TOOL
            def _bg_click():
                try:
                    from screen_interactor import screen_interactor
                    ok, msg = screen_interactor.click_target(target)
                    self.run_on_ui(lambda: self._show_reply(f"🎯 Click: {target.title()}", msg, speak=True))
                except Exception as e:
                    self.run_on_ui(lambda: self._show_reply("Click Error ⚠️", str(e)[:40], speak=True))
            threading.Thread(target=_bg_click, daemon=True, name="ScreenClickWorker").start()

        elif p_type == "VIRTUAL_MOUSE_CONTROL":
            sub_act = plan.get("action", "trackpad")
            coords = plan.get("coordinates")
            try:
                from ghost_cursor import ghost_cursor
                if sub_act == "move" and coords:
                    ok, msg = ghost_cursor.move_to(coords[0], coords[1], smooth=True)
                    self._show_reply("🖱️ Virtual Mouse", msg, speak=True)
                elif sub_act == "click":
                    ok, msg = ghost_cursor.click()
                    self._show_reply("🖱️ Virtual Mouse", msg, speak=True)
                elif sub_act == "right_click":
                    ok, msg = ghost_cursor.right_click()
                    self._show_reply("🖱️ Virtual Mouse", msg, speak=True)
                elif sub_act == "double_click":
                    ok, msg = ghost_cursor.double_click()
                    self._show_reply("🖱️ Virtual Mouse", msg, speak=True)
                elif sub_act == "show":
                    ghost_cursor.set_enabled(True)
                    ghost_cursor.show()
                    self._show_reply("🖱️ Ghost Cursor", "Ghost cursor overlay enabled, Sir.", speak=True)
                elif sub_act == "hide":
                    ghost_cursor.set_enabled(False)
                    ghost_cursor.hide()
                    self._show_reply("🖱️ Ghost Cursor", "Ghost cursor overlay hidden, Sir.", speak=True)
                else:
                    st = ghost_cursor.get_status()
                    self._show_reply("🖱️ Virtual Mouse", f"Cursor at ({st['x']}, {st['y']}). Overlay: {'ON' if st['overlay_enabled'] else 'OFF'}, Sir.", speak=True)
            except Exception as e:
                self._show_reply("Virtual Mouse Error ⚠️", str(e)[:40], speak=True)

        elif p_type == "CONTACT_SAVE":
            from app_brain import app_brain
            ok, msg = app_brain.save_contact(plan.get("name", ""), plan.get("phone", ""))
            self._show_reply("📇 Contact Saved", msg, speak=True)

        elif p_type == "CONTACT_LIST":
            from app_brain import app_brain
            contacts = app_brain.list_contacts()
            if contacts:
                c_str = ", ".join(f"{k.title()}: {v}" for k, v in list(contacts.items())[:5])
                self._show_reply("📇 Saved Contacts", c_str, speak=True)
            else:
                self._show_reply("📇 Saved Contacts", "No contacts saved yet, Sir.", speak=True)

        elif p_type == "WINDOW_LAYOUT":
            l_type = plan.get("layout_type", "coding")
            self._apply_window_layout(l_type)

        elif p_type == "WINDOW_STATE":
            from window_automator import set_window_state
            act = plan.get("action", "minimize")
            tgt = plan.get("target", "")
            ok, msg = set_window_state(act, tgt)
            icon = "🗖" if act == "maximize" else ("🗕" if act == "minimize" else "🗗")
            self._show_reply(f"{icon if ok else '⚠️'} {act.title()} Window", msg, speak=True)

        elif p_type == "MORNING_BRIEFING":
            def _bg_morning():
                from email_brief import build_morning_briefing
                ok, chunks = build_morning_briefing(telegram_bridge=telegram_bridge, tts_engine=tts_engine, speak_headline=True)
                self.run_on_ui(lambda: self._show_reply("☀️ Morning Briefing", "Sent full morning briefing to Telegram, Sir.", speak=False))
            threading.Thread(target=_bg_morning, daemon=True).start()

        elif p_type == "REMINDER_SET":
            from reminders import reminder_manager
            ok, info = reminder_manager.add_reminder(plan.get("raw", ""), kind=plan.get("kind", "reminder"))
            msg = f"{info['message']} at {info['due_str']}" if ok else info.get("error", "Invalid time")
            self._show_reply("⏰ Reminder Set" if ok else "⚠️ Reminder", msg, speak=True)

        elif p_type == "REMINDER_LIST":
            from reminders import reminder_manager
            items = reminder_manager.list_pending()
            msg = ", ".join(f"{r['message']} ({r['due_str']})" for r in items[:4]) if items else "No pending reminders, Sir."
            self._show_reply(f"⏰ Reminders ({len(items)})", msg, speak=True)

        elif p_type == "REMINDER_CLEAR":
            from reminders import reminder_manager
            n = reminder_manager.clear_all()
            self._show_reply("🧹 Reminders Cleared", f"Cleared {n} reminder(s), Sir.", speak=True)

        elif p_type == "SYSTEM_TOGGLE":
            def _bg_toggle():
                import system_toggles
                tgt, val = plan.get("target"), plan.get("value")
                fn_map = {
                    "brightness": lambda: system_toggles.set_brightness(int(val)),
                    "dark_mode": lambda: system_toggles.set_dark_mode(bool(val)),
                    "wifi": lambda: system_toggles.set_wifi(bool(val)),
                    "bluetooth": lambda: system_toggles.set_bluetooth(bool(val)),
                    "dnd": lambda: system_toggles.set_dnd(bool(val)),
                }
                ok, msg = fn_map[tgt]() if tgt in fn_map else (False, "Unknown toggle")
                self.run_on_ui(lambda: self._show_reply(plan.get("title", "Quick Toggle"), msg, speak=True))
            threading.Thread(target=_bg_toggle, daemon=True).start()

        elif p_type == "WEATHER":
            def _bg_weather():
                from assistant_tools import get_weather_summary
                ok, msg = get_weather_summary(plan.get("city", ""))
                self.run_on_ui(lambda: self._show_reply("🌤️ Weather" if ok else "⚠️ Weather", msg, speak=True))
            threading.Thread(target=_bg_weather, daemon=True).start()

        elif p_type == "CALCULATE_CONVERT":
            self._show_reply(plan.get("title", "Result"), plan.get("reply", ""), speak=True)

        elif p_type == "EMAIL_BRIEF":
            def _bg_email_brief():
                from email_brief import check_and_deliver_email_brief, build_spoken_headline
                ok, res, chunks = check_and_deliver_email_brief(
                    telegram_bridge=telegram_bridge,
                    tts_engine=tts_engine,
                    speak_headline=True,
                    include_recent_if_empty=True,
                )
                msg = build_spoken_headline(res) if ok else (chunks[0] if chunks else "Email brief unavailable.")
                self.run_on_ui(lambda: self._show_reply("📬 Gmail Brief" if ok else "⚠️ Gmail Brief", msg, speak=False))
            threading.Thread(target=_bg_email_brief, daemon=True).start()

        elif p_type == "EMAIL_READ":
            def _bg_email_read():
                from email_brief import fetch_emails_by_query, format_single_email_read, _clean_sender_name
                cfg = load_config()
                addr = cfg.get("email_address", "").strip()
                pwd = cfg.get("email_app_password", "").strip()
                q = plan.get("query", "latest")
                if not addr or not pwd:
                    self.run_on_ui(lambda: self._show_reply("⚠️ Gmail Not Configured", "Add your Gmail & App Password in Settings, Sir.", speak=True))
                    return
                items = fetch_emails_by_query(addr, pwd, query=q, limit=1, include_read=True)
                if not items:
                    self.run_on_ui(lambda: self._show_reply("📭 No Match", f"No email found matching '{q}', Sir.", speak=True))
                    return
                it = items[0]
                if telegram_bridge and telegram_bridge.allowed_user_id:
                    for ch in format_single_email_read(it):
                        telegram_bridge.send_message(telegram_bridge.allowed_user_id, ch, parse_mode="HTML")
                sender_name = _clean_sender_name(it.get("from", ""))
                spoken = f"Email from {sender_name}: {it.get('subject', '')}. {it.get('snippet', '')[:220]}"
                self.run_on_ui(lambda: self._show_reply(f"📧 {it.get('subject', 'Email')[:32]}", it.get("snippet", "")[:240], speak=True))
                if tts_engine:
                    tts_engine.speak_async(spoken)
            threading.Thread(target=_bg_email_read, daemon=True).start()

        elif p_type == "EMAIL_SEND":
            def _bg_email_send():
                from email_brief import draft_email_with_ai, send_gmail_message
                to_addr = plan.get("to", "").strip()
                instr = plan.get("instruction", "").strip()
                if not to_addr:
                    self.run_on_ui(lambda: self._show_reply("✉️ Missing Email", "Please include the recipient's email address, Sir.", speak=True))
                    return
                draft = draft_email_with_ai(to_addr, instr)
                # If Telegram bridge is paired, send draft with inline Approve/Cancel; otherwise show draft on desktop
                if telegram_bridge and telegram_bridge.allowed_user_id:
                    from approvals import approval_manager, TIER_1
                    chat_id = str(telegram_bridge.allowed_user_id)
                    def _do_send():
                        ok, m = send_gmail_message(draft["to"], draft["subject"], draft["body"])
                        telegram_bridge.send_message(chat_id, f"{'✅' if ok else '⚠️'} {m}")
                    ap = approval_manager.create_approval(
                        action=f"Send email to {draft['to']}", tier=TIER_1, user_id=chat_id, chat_id=chat_id,
                        payload=draft, on_approve=_do_send,
                    )
                    import html as _html
                    kb = approval_manager.build_inline_keyboard(ap.token_id)
                    preview = (
                        f"✉️ <b>Email Draft Ready — Confirm to Send:</b>\n"
                        f"• <b>To:</b> <code>{_html.escape(draft['to'])}</code>\n"
                        f"• <b>Subject:</b> {_html.escape(draft['subject'])}\n\n"
                        f"<pre>{_html.escape(draft['body'][:1200])}</pre>"
                    )
                    telegram_bridge.send_message(chat_id, preview, reply_markup=kb, parse_mode="HTML")
                    self.run_on_ui(lambda: self._show_reply("✉️ Draft Sent to Telegram", f"Confirm sending to {draft['to']} on Telegram, Sir.", speak=True))
                else:
                    ok, m = send_gmail_message(draft["to"], draft["subject"], draft["body"])
                    self.run_on_ui(lambda: self._show_reply("✉️ Email Sent" if ok else "⚠️ Send Failed", m, speak=True))
            threading.Thread(target=_bg_email_send, daemon=True).start()

        elif p_type == "APP_LAUNCH":
            ok, name, msg = app_launcher.launch(plan["app_query"])
            if ok:
                try:
                    from context_tracker import context_tracker
                    context_tracker.record_app_launch(plan["app_query"], name)
                except Exception:
                    pass
                self._show_reply(f"🚀 {name} Launched", plan["reply"],
                                 action={"label": f"🟢 Running: {name}", "tag": "act_noop"}, speak=True)
                if plan.get("open_screenbot") or plan.get("app_query", "").lower() in ("antigravity", "screenbot", "screen bot", "antigravity screenbot", "antigravity chat", "screenbot chat"):
                    self.after(350, self._focus_screenbot_chats)
            else:
                self._show_reply("⚠️ App Not Found", msg, speak=True)

        elif p_type == "APP_NOT_FOUND":
            self._show_reply("⚠️ App Not Found", plan["reply"], speak=True)

        elif p_type == "APP_CLOSE":
            ok, name, msg = app_launcher.close_app(plan["app_query"])
            self._show_reply(f"🛑 {name} Closed", msg, speak=True)

        elif p_type == "FILE_OPEN":
            target_path = plan.get("path", "")
            ok, msg = file_finder.open_file(target_path)
            if ok:
                self._show_reply(plan.get("title", "File Opened"), msg, speak=True)
            else:
                self._show_reply("File Access Denied", msg, speak=True)

        elif p_type == "FILE_SEARCH":
            sq = plan.get("query", "")
            if not file_finder.is_enabled():
                self._show_reply("File Finder Disabled", "File indexing is currently disabled in your settings, Sir.", speak=True)
            else:
                results = file_finder.search_files(sq, limit=5)
                if results:
                    top = results[0]
                    pg_str = f" (page {top['page_num']})" if top.get("page_num") else ""
                    detail = f"Found {len(results)} match(es). Top: {top['filename']}{pg_str}"
                    self._show_reply("Files Found", detail,
                                     action={"label": f"Open {top['filename']}", "tag": f"open_file_{top['path']}"},
                                     speak=True)
                else:
                    self._show_reply("No Files Found", f"No matching documents found for '{sq}', Sir.", speak=True)

        elif p_type == "FILE_SEND":
            fname = plan.get("filename", "")
            folder = plan.get("folder")
            self._show_reply(f"📤 Sending {fname}", f"Locating and sending {fname} to your Telegram, Sir...", speak=True)
            def _async_send():
                try:
                    from file_transfer import file_transfer
                    from config import load_config
                    cfg = load_config()
                    chat_id = str(cfg.get("telegram_allowed_user_id") or cfg.get("telegram_chat_id") or "")
                    if not chat_id:
                        self.after(0, lambda: self._show_reply("Telegram Not Configured", "Telegram user ID is not configured in settings, Sir.", speak=True))
                        return
                    ok, msg = file_transfer.send_file_to_telegram(
                        user_id=chat_id,
                        chat_id=chat_id,
                        filename_or_path=fname,
                        folder_hint=folder
                    )
                    status_title = "File Dispatched" if ok else "Send Failed"
                    clean_msg = re.sub(r"<[^>]+>", "", msg)
                    self.after(0, lambda: self._show_reply(status_title, clean_msg, speak=True))
                except Exception as e:
                    self.after(0, lambda: self._show_reply("Send Error", f"Error sending file: {e}", speak=True))
            threading.Thread(target=_async_send, daemon=True).start()

        elif p_type == "DOWNLOAD":
            self._start_file_download(plan["url"])
            self._show_reply("📥 Downloading File", plan["reply"], speak=True)

        elif p_type == "LOCATION_SEARCH":
            cat = plan.get("category", "medicals")
            self.status_title = f"📍 Finding {cat.title()}..."
            self.status_detail = "Opening Google Maps in Chrome..."
            self.state_color = COLOR_TOOL
            self.mascot.set_state("THINKING")
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

            def _bg_location_search():
                import urllib.parse
                from location_service import location_service
                is_granted = location_service.is_location_granted()

                if is_granted:
                    res = location_service.find_nearby_places(cat)
                    places = res.get("places", [])
                    maps_url = res.get("maps_search_url", f"https://www.google.com/maps/search/{urllib.parse.quote(cat)}/")
                    summary = res.get("voice_summary", "")

                    if places:
                        lines = [summary, ""]
                        for i, p in enumerate(places[:3], 1):
                            lines.append(f"{i}. <b>{p['name']}</b> ({p['distance_str']}) - {p['address']}")
                        detail_text = "\n".join(lines)
                    else:
                        detail_text = summary
                else:
                    import urllib.parse
                    maps_url = f"https://www.google.com/maps/search/{urllib.parse.quote_plus(cat)}+near+me"
                    places = []
                    detail_text = (
                        f"Opening Google Maps in Chrome for {cat.title()} near you, Sir. "
                        "To view meter-accurate distances on your notch, share your GPS in Telegram."
                    )
                    location_service.request_location_from_telegram()

                # Automatically launch Google Maps in Google Chrome
                self._launch_url_in_chrome(maps_url, display_name=f"{cat.title()} - Google Maps")

                self.after(0, lambda: self._show_reply(
                    f"📍 {cat.title()} Near You",
                    detail_text,
                    action={"label": "🗺️ Open in Google Maps", "tag": "act_open_maps", "url": maps_url},
                    speak=True
                ))

            threading.Thread(target=_bg_location_search, daemon=True, name="LocationSearchThread").start()

        elif p_type == "LOCATION_CURRENT":
            self.status_title = "📍 Checking Location..."
            self.status_detail = "Reading GPS coordinates..."
            self.state_color = COLOR_TOOL
            self.mascot.set_state("THINKING")
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

            def _bg_current_loc():
                from location_service import location_service
                loc = location_service.get_location()
                if not loc or not location_service.is_location_granted():
                    location_service.request_location_from_telegram()
                    self.after(0, lambda: self._show_reply(
                        "📍 GPS Not Authorized",
                        "Location has not been shared yet, Sir. I have sent an authorization request to your phone Telegram.",
                        action={"label": "📍 Check Telegram for GPS Prompt", "tag": "act_setup_telegram"},
                        speak=True
                    ))
                    return

                lat = loc.get("latitude")
                lon = loc.get("longitude")
                addr = loc.get("address", "Current Area")
                maps_url = f"https://www.google.com/maps/@{lat},{lon},15z"
                summary = f"You are currently at {addr}, coordinates {lat:.4f}, {lon:.4f}."

                if any(k in plan.get("raw_prompt", "").lower() for k in ["open", "map", "chrome"]):
                    self._launch_url_in_chrome(maps_url, display_name="Current Location - Google Maps")

                self.after(0, lambda: self._show_reply(
                    "📍 Current Location",
                    summary,
                    action={"label": "🗺️ View on Google Maps", "tag": "act_open_maps", "url": maps_url},
                    speak=True
                ))

            threading.Thread(target=_bg_current_loc, daemon=True, name="CurrentLocationThread").start()

        elif p_type == "LOCATION_REQUEST":
            from location_service import location_service
            location_service.request_location_from_telegram()
            self._show_reply(
                "📍 GPS Authorization Sent",
                "I sent a location authorization button to your Telegram, Sir. Please tap it on your phone.",
                action={"label": "📍 Open Telegram", "tag": "act_setup_telegram"},
                speak=True
            )

        elif p_type == "LOCATION_LIVE_STATUS":
            from location_service import location_service
            is_active = location_service.is_live_tracking_active()
            loc = location_service.get_location() or {}
            if is_active:
                rem_sec = max(0, int(loc.get("live_expires_at", 0) - time.time()))
                hrs = rem_sec // 3600
                mins = (rem_sec % 3600) // 60
                addr = loc.get("address", "Current area")
                lat = loc.get("latitude", 0.0)
                lon = loc.get("longitude", 0.0)
                msg = f"Continuous tracking is active for the next {hrs}h {mins}m.\nArea: {addr} ({lat:.4f}, {lon:.4f})"
                self._show_reply(
                    f"🟢 Live GPS Active ({hrs}h {mins}m)",
                    msg,
                    action={"label": "🗺️ View on Google Maps", "tag": "act_open_maps", "url": f"https://www.google.com/maps/@{lat},{lon},15z"},
                    speak=True
                )
            else:
                self._show_reply(
                    "📍 Live Tracking Inactive",
                    "Continuous live tracking is currently off, Sir. To start, tap 📎 Paperclip in Telegram, choose Location, and select 'Share My Live Location for 8 Hours'.",
                    action={"label": "📍 Share Location in Telegram", "tag": "act_setup_telegram"},
                    speak=True
                )

        elif p_type == "LOCATION_STOP_LIVE":
            from location_service import location_service
            location_service.stop_live_tracking()
            self._show_reply(
                "⏹️ Live Tracking Stopped",
                "Continuous live tracking has been stopped, Sir.",
                speak=True
            )

        elif p_type == "BATTERY_STATUS":
            from battery_service import battery_service
            status = battery_service.get_battery_status()
            pct = status.get("percent", 100)
            plugged = status.get("plugged", True)
            bar = status.get("progress_bar", "██████████")
            summary = status.get("summary", f"Sir, your battery is at {pct}%.")

            if not status.get("available", True):
                title = "🖥️ Desktop Power"
            elif plugged and pct >= 95:
                title = f"🛑 Battery: {pct}% (Limit 95%)"
            elif plugged:
                title = f"⚡ Battery: {pct}% (Charging)"
            elif status.get("is_low"):
                title = f"🪫 Low Battery: {pct}%"
            else:
                title = f"🔋 Battery: {pct}%"

            self._show_reply(title, summary, speak=True)

        elif p_type == "BATTERY_PROTECT":
            from battery_service import battery_service
            action = plan.get("action", "enable")
            if action == "disable":
                battery_service.set_charge_protection(enabled=False)
                title = "🛡️ Battery Protection Off"
                msg = "Battery charge protection has been disabled, Sir."
            else:
                battery_service.set_charge_protection(enabled=True, threshold_pct=95)
                curr_status = battery_service.get_battery_status()
                pct = curr_status.get("percent", 100)
                plugged = curr_status.get("plugged", False)
                title = "🛡️ 95% Battery Protection Active"
                if plugged and pct >= 95:
                    battery_service._attempt_hardware_charge_stop()
                    msg = f"Battery protection engaged, Sir. Your battery is at {pct}%. Please unplug your charger to protect battery life."
                else:
                    msg = f"95% Battery protection is active, Sir. Friday will stop charging once it reaches 95% while Friday is active."
            self._show_reply(title, msg, speak=True)

        elif p_type == "VOLUME_SET":
            from sound_controller import sound_controller
            target_lvl = plan.get("level", 50)
            ok, msg = sound_controller.set_volume(target_lvl)
            curr_vol, is_muted = sound_controller.get_volume()
            title = f"🔊 Volume: {curr_vol}%"
            voice_text = f"Master volume set to {curr_vol}%, Sir."
            self._show_reply(title, voice_text, speak=True)

        elif p_type == "VOLUME_CHANGE":
            from sound_controller import sound_controller
            delta = plan.get("delta", 10)
            ok, msg, target_lvl = sound_controller.change_volume(delta)
            curr_vol, is_muted = sound_controller.get_volume()
            title = f"🔊 Volume: {curr_vol}%"
            voice_text = f"Volume {'increased' if delta > 0 else 'decreased'} to {curr_vol}%, Sir."
            self._show_reply(title, voice_text, speak=True)

        elif p_type == "VOLUME_MUTE":
            from sound_controller import sound_controller
            ok, msg = sound_controller.mute()
            curr_vol, _ = sound_controller.get_volume()
            title = "🔇 Audio Muted"
            voice_text = "Master audio muted, Sir."
            self._show_reply(title, voice_text, speak=True)

        elif p_type == "VOLUME_UNMUTE":
            from sound_controller import sound_controller
            ok, msg = sound_controller.unmute()
            curr_vol, _ = sound_controller.get_volume()
            title = f"🔊 Audio Unmuted ({curr_vol}%)"
            voice_text = f"Master audio unmuted, volume is at {curr_vol}%, Sir."
            self._show_reply(title, voice_text, speak=True)

        elif p_type == "VOLUME_STATUS":
            from sound_controller import sound_controller
            curr_vol, is_muted = sound_controller.get_volume()
            if is_muted:
                title = "🔇 Volume: Muted"
                voice_text = f"Sir, master audio is currently muted, and volume level is {curr_vol}%."
            else:
                title = f"🔊 Volume: {curr_vol}%"
                voice_text = f"Sir, master volume is currently at {curr_vol}%."
            self._show_reply(title, voice_text, speak=True)

        elif p_type == "WEB_SEARCH":
            self.status_title = "🌐 Searching Internet..."
            self.status_detail = f"Querying '{plan['query'][:30]}...'"
            self.state_color = COLOR_TOOL
            self.mascot.set_state("THINKING")
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

            def _bg_search():
                ok, summary, url = web_assistant.search_internet(plan["query"])
                self.after(0, lambda: self._show_reply(
                    f"🌐 {plan['query'][:26]}",
                    summary,
                    action={"label": "🌐 Open Full Web Results in Browser", "tag": "act_open_search", "url": url},
                    speak=True
                ))

            threading.Thread(target=_bg_search, daemon=True).start()

        elif p_type == "TIMER":
            tot = plan.get("total_seconds")
            mins = plan.get("minutes", 25)
            lbl = plan.get("duration_str", "")
            self._start_focus_timer(minutes=mins, total_seconds=tot, label=lbl)
            self._show_reply(plan["title"], plan["reply"], speak=True)
        elif p_type == "CANCEL_TIMER":
            self._cancel_timer()
        elif p_type == "CUSTOM_TIMER_PROMPT":
            self._open_custom_timer_mode()

        elif p_type == "OPEN_HOTKEYS_MENU":
            self.active_sub_view = "HOTKEYS"
            self._update_mode_targets()

        elif p_type == "CHANGE_HOTKEY":
            if plan.get("is_toggle"):
                ok = self._update_hotkey_config(toggle_str=plan["combo"])
            else:
                ok = self._update_hotkey_config(prompt_str=plan["combo"])
            if ok:
                self._show_reply("⌨️ Hotkey Updated", f"{plan['target_type']} hotkey set to '{plan['combo']}'.", speak=True)
            else:
                self._show_reply("⚠️ Invalid Hotkey", f"Could not bind '{plan['combo']}'. Try Ctrl+Shift+Space or Alt+Space.", speak=True)

        elif p_type == "ROUTINE":
            try:
                from routines import routine_manager
                r_id = plan.get("routine_id")
                r = routine_manager.get_routine(r_id)
                if r:
                    self._show_reply(f"📋 Routine: {r['name']}", f"Starting routine '{r['name']}', Sir.", speak=True)
                    threading.Thread(target=routine_manager.execute_routine, args=(r_id, None), daemon=True).start()
                else:
                    self._show_reply("⚠️ Routine Missing", f"Could not find routine '{r_id}', Sir.", speak=True)
            except Exception as e:
                self._show_reply("Routine Error", str(e), speak=True)

        elif p_type == "CLOSE_ALL_APPS":
            try:
                my_hwnd = self.winfo_id()
            except Exception:
                my_hwnd = None
            ok, count, msg = app_launcher.close_all_apps(exclude_hwnd=my_hwnd)
            self._show_reply("Closed All Apps 🛑", msg, speak=True)

        elif p_type == "ANTIGRAVITY_AGENT":
            def tk_copy(t):
                try:
                    self.clipboard_clear()
                    self.clipboard_append(t)
                    self.update()
                except Exception:
                    pass

            def _bg_dispatch():
                conv = plan.get("conversation")
                open_app = plan.get("open_app", True)
                ok = inject_prompt_to_antigravity(plan["prompt"], conversation_query=conv, open_app=open_app, fallback_hwnd=self.target_window_hwnd, tk_clipboard_fn=tk_copy)
                if ok:
                    self.run_on_ui(lambda: self._on_prompt_delivered(plan["prompt"]))
                else:
                    self.run_on_ui(self._on_prompt_failed)

            self.status_title = "Dispatching to Agent..."
            self.status_detail = f"'{plan['prompt'][:36]}...'"
            self.state_color = COLOR_THINKING
            self.mascot.set_state("THINKING")
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)
            self._show_reply("Task Received 🚀", plan["reply"], speak=True)
            threading.Thread(target=_bg_dispatch, daemon=True).start()

        elif p_type == "CLIPBOARD_COPY":
            try:
                import pyautogui
                pyautogui.hotkey("ctrl", "c")
                self._show_reply("📋 Text Copied", plan.get("reply", "Text copied to clipboard, Sir."), speak=True)
            except Exception as e:
                self._show_reply("Clipboard Error ⚠️", str(e)[:30], speak=True)

        elif p_type == "CLIPBOARD_CLEAR":
            try:
                from clipboard_manager import clipboard_manager, set_clipboard_text
                clipboard_manager.history_store.clear(keep_pinned=False)
                set_clipboard_text("")
            except Exception:
                pass
            try:
                self.clipboard_clear()
            except Exception:
                pass
            self._show_reply("📋 Clipboard Cleared", plan.get("reply", "Clipboard history cleared, Sir."), speak=True)

        elif p_type == "TASKS_STATUS":
            try:
                from task_coordinator import task_coordinator
                summary = task_coordinator.get_status_summary()
                self._show_reply("📋 Tasks Status", summary, speak=True)
            except Exception:
                self._show_reply("📋 Tasks Status", "All background tasks are complete, Sir.", speak=True)

    def _focus_screenbot_chats(self):
        """Brings Antigravity to foreground and presses Ctrl+L to open/focus ScreenBot chat input."""
        try:
            from app_launcher import find_windows_for_app, bring_window_to_foreground
            hwnds = find_windows_for_app("antigravity", "Antigravity")
            if hwnds:
                ag_hwnd = hwnds[0]
                bring_window_to_foreground(ag_hwnd)
                time.sleep(0.12)
                import ctypes
                user32 = ctypes.windll.user32
                VK_CONTROL = 0x11
                VK_L = 0x4C
                KEYEVENTF_KEYUP = 0x0002
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                user32.keybd_event(VK_L, 0, 0, 0)
                user32.keybd_event(VK_L, 0, KEYEVENTF_KEYUP, 0)
                user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
        except Exception as e:
            print(f"[Island] ScreenBot focus error: {e}")

    def _launch_url_in_chrome(self, url: str, display_name: str = "Google Chrome"):
        """Launches a URL directly in Google Chrome browser, bringing it to foreground."""
        chrome_exe = app_launcher._app_paths.get("chrome")
        if not chrome_exe or not os.path.exists(chrome_exe):
            for c in [
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
                os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe")
            ]:
                if os.path.exists(c):
                    chrome_exe = c
                    break
        try:
            if chrome_exe and os.path.exists(chrome_exe):
                subprocess.Popen([chrome_exe, "--start-maximized", url])
                from app_launcher import watch_and_focus
                watch_and_focus(display_name, target="chrome.exe")
            else:
                os.startfile(url)
        except Exception as e:
            print(f"[Island] Error launching Chrome: {e}")
            try:
                os.startfile(url)
            except Exception:
                pass

    def _show_reply(self, title: str, message: str, action=None, speak: bool = False):
        self.reply_data = {
            "title": title,
            "message": message,
            "action": action
        }
        self.status_title = title
        low_t = title.lower()
        if any(k in low_t for k in ["flirt", "💖"]):
            self.state_color = "#f472b6"
        elif any(k in low_t for k in ["genius", "intelligent", "🧠"]):
            self.state_color = "#10b981"
        elif any(k in low_t for k in ["nerd", "geek", "🤓"]):
            self.state_color = "#a855f7"
        elif any(k in low_t for k in ["savage", "roast", "🔥"]):
            self.state_color = "#f97316"
        else:
            self.state_color = "#38bdf8"

        self.is_prompt_bar_open = False
        if getattr(self, "active_sub_view", None) != "MEDIA":
            self.active_sub_view = None

        is_speaking = bool(speak and self.tts_enabled)

        if is_speaking:
            # Voice-Only Mode: Speak out loud, keeping Dynamic Island in compact mascot mode with zero written text popups
            self.is_reply_view_open = False
            self.status_detail = ""
            if getattr(self, "active_sub_view", None) == "MEDIA":
                self.spring_w.target = float(self.compact_w if getattr(self, "fixed_size", False) else self.expanded_w)
                self.spring_h.target = float(self.compact_h if getattr(self, "fixed_size", False) else self.media_menu_h)
            else:
                self.spring_w.target = float(self.compact_w)
                self.spring_h.target = float(self.compact_h)
            self._update_mode_targets()

            self.set_state(AuraState.SPEAKING, "")
            aura.set_state(AuraState.SPEAKING, "")
            self.mascot.set_state("SPEAKING")

            if self.active_hearing_enabled:
                speech_recognizer.pause_listening()

            def _on_done():
                self.run_on_ui(lambda: self.after(150, self._on_speech_reply_finished))

            tts_engine.speak_async(message, on_done=_on_done)
        else:
            # Silent / non-spoken visual feedback card (only when TTS is disabled or speak=False)
            if getattr(self, "fixed_size", False) is True:
                self.is_reply_view_open = False
                self.status_detail = message[:42] + ("..." if len(message) > 42 else "")
                self.set_state(AuraState.WORKING, title[:26])
                aura.set_state(AuraState.WORKING, title[:26])
                self.mascot.set_state("IDLE")
                self.after(4500, self._set_idle)
            else:
                self.is_reply_view_open = True
                self.status_detail = message[:42] + ("..." if len(message) > 42 else "")
                self.spring_w.target = float(self.expanded_w)
                self.spring_h.target = float(self.reply_h)
                self._update_mode_targets()

                self.set_state(AuraState.WORKING, title[:26])
                aura.set_state(AuraState.WORKING, title[:26])
                self.mascot.set_state("IDLE")
                self.after(4500, self._auto_close_reply)

    def _auto_close_reply(self):
        if tts_engine.is_speaking:
            # Reschedule auto-close check so the reply card stays open while Friday is speaking
            self.after(1000, self._auto_close_reply)
            return
        if self.is_reply_view_open and not self.is_hovered:
            self._close_reply()

    def _close_reply(self):
        self.is_reply_view_open = False
        self.reply_data = None
        if (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
            self.current_state = "SLEEP"
            self.state = AuraState.SLEEP
            aura.set_state(AuraState.SLEEP, "Standing by")
            self.mascot.set_state(AuraState.SLEEP)
            self.mascot.set_mood("sleep")
            is_fixed = (getattr(self, "fixed_size", False) is True)
            self.spring_h.target = float(self.compact_h if is_fixed else 36.0)
            self.spring_w.target = float(self.compact_w if is_fixed else 145.0)
            self._update_mode_targets()
            return

        self.current_state = "IDLE"
        self.mascot.set_state("IDLE")
        self.set_state(AuraState.IDLE, "")
        aura.set_state(AuraState.IDLE, "")
        self.spring_h.target = float(self.compact_h)
        self.spring_w.target = float(self.compact_w)
        if self.active_hearing_enabled and not tts_engine.is_speaking:
            speech_recognizer.resume_listening()
            self.status_title = "Friday Active 🚀"
            self.status_detail = "Ready for your next command, Sir."
            self.state_color = COLOR_IDLE
        self._update_mode_targets()

    def _on_speech_reply_finished(self):
        # If Friday is in sleep mode, maintain SLEEP state and do NOT wake up to IDLE!
        if (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
            self.current_state = "SLEEP"
            self.state = AuraState.SLEEP
            aura.set_state(AuraState.SLEEP, "Standing by")
            self.mascot.set_state(AuraState.SLEEP)
            self.mascot.set_mood("sleep")
            self.status_title = "💤 Asleep"
            self.status_detail = "Say 'Wake up Friday' or click to wake me"
            self.state_color = "#475569"
            is_fixed = (getattr(self, "fixed_size", False) is True)
            self.spring_h.target = float(self.compact_h if is_fixed else 36.0)
            self.spring_w.target = float(self.compact_w if is_fixed else 145.0)
            if self.active_hearing_enabled and not tts_engine.is_speaking:
                speech_recognizer.resume_listening()
            self._update_mode_targets()
            return

        # Cleanly collapse to compact IDLE state when speech ends (or preserve active media view)
        self.current_state = "IDLE"
        self.mascot.set_state("IDLE")
        self.set_state(AuraState.IDLE, "")
        aura.set_state(AuraState.IDLE, "")
        is_fixed = (getattr(self, "fixed_size", False) is True)
        if getattr(self, "active_sub_view", None) == "MEDIA":
            self.spring_h.target = float(self.compact_h if is_fixed else self.media_menu_h)
            self.spring_w.target = float(self.compact_w if is_fixed else self.expanded_w)
        else:
            self.spring_h.target = float(self.compact_h)
            self.spring_w.target = float(self.compact_w)
        if self.active_hearing_enabled and not tts_engine.is_speaking:
            speech_recognizer.resume_listening()
        self._update_mode_targets()

    def interrupt_and_stop(self):
        """Immediately silences speech, cancels pending web search, and collapses Island to IDLE."""
        tts_engine.stop()
        try:
            abort_shutdown()
        except Exception:
            pass
        try:
            task_coordinator.cancel_all()
        except Exception:
            pass
        try:
            approval_manager.cancel_all()
        except Exception:
            pass
        self.is_reply_view_open = False
        self.reply_data = None
        self.active_sub_view = None
        self._close_prompt_bar()
        self.current_state = "IDLE"
        self.mascot.set_state("IDLE")
        self.set_state(AuraState.IDLE, "")
        aura.set_state(AuraState.IDLE, "")
        self.status_title = "⏹ Stopped, Sir"
        self.status_detail = "Ready and listening..."
        self.state_color = "#ef4444"
        self.spring_w.target = float(self.compact_w)
        self.spring_h.target = float(self.compact_h)
        if self.active_hearing_enabled:
            speech_recognizer.resume_listening()
        self.after(1400, self._set_idle)

    def open_music_player_mode(self, spoken_reply: Optional[str] = None):
        """
        Opens the full interactive Media & Music Player mode:
        - Displays track title & artist (the name)
        - Previous, Play/Pause, Next controls (play, pause, forward, backward buttons)
        - Dancing equalizer visualization
        - Expands Dynamic Island smoothly to media dimensions (expanded_w, media_menu_h)
        """
        if (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
            return
        if getattr(self, "is_prompt_bar_open", False) or getattr(self, "pending_approval", None):
            return
        self.is_music_mode = False
        self.is_reply_view_open = False
        self.active_sub_view = "MEDIA"
        speech_recognizer.pause_listening(None)  # Mute speech recognition while music player is active
        if getattr(self, "fixed_size", False) is True:
            self.spring_h.target = float(self.compact_h)
            self.spring_w.target = float(self.compact_w)
        else:
            self.spring_h.target = float(self.media_menu_h)
            self.spring_w.target = float(self.expanded_w)
        self._update_mode_targets()
        if spoken_reply and getattr(self, "tts_enabled", False):
            tts_engine.speak_async(spoken_reply)

    def open_settings_window(self, initial_category="audio"):
        """Opens the dedicated standalone macOS-style Settings Window."""
        try:
            from settings_window import open_settings_window
            open_settings_window(parent=self, on_save_callback=self._on_settings_saved, initial_category=initial_category)
        except Exception as e:
            print(f"[Island] Error opening settings window: {e}")

    def _on_settings_saved(self, new_cfg: dict):
        """Hot-reloads live settings immediately upon save."""
        try:
            self.config_data = new_cfg
            self.sound_enabled = new_cfg.get("sound_enabled", False)
            self.tts_enabled = new_cfg.get("tts_enabled", True)
            self.voice_volume = int(new_cfg.get("voice_volume", 100))
            try:
                tts_engine.set_volume(self.voice_volume)
            except Exception:
                pass
            self.ui_style = new_cfg.get("ui_style", "apple")
            self.ui_accent = new_cfg.get("ui_accent", "#64D2FF")
            self.ui_eye_scale = new_cfg.get("ui_eye_scale", 1.0)
            self.eye_style = new_cfg.get("eye_style", "cyber")
            self.fixed_size = new_cfg.get("fixed_size", True)
            if self.fixed_size:
                if hasattr(self, "spring_w"):
                    self.spring_w.lock(self.compact_w)
                if hasattr(self, "spring_h"):
                    self.spring_h.lock(self.compact_h)
            else:
                if hasattr(self, "spring_w"):
                    self.spring_w.unlock()
                if hasattr(self, "spring_h"):
                    self.spring_h.unlock()
            if hasattr(self, "apple_eyes") and self.apple_eyes is not None:
                self.apple_eyes.style = self.eye_style
                self.apple_eyes.accent = self.ui_accent
            self.active_hearing_enabled = new_cfg.get("active_hearing", True)
            if self.active_hearing_enabled:
                speech_recognizer.resume_listening()
            else:
                speech_recognizer.pause_listening("User disabled hearing in settings")
            self._update_mode_targets()
            print("[Island] Live settings hot-reloaded successfully!")
        except Exception as e:
            print(f"[Island] Error hot-reloading settings: {e}")

    def _check_auto_music_mode(self):
        """
        Polls active music playback (Spotify, YouTube Music, VLC) on a background
        daemon thread so Win32 window enumeration never stalls the Tkinter UI thread,
        then applies any media-mode transition on the main thread.
        """
        is_mock_or_test = (
            os.environ.get("FRIDAY_TEST_MODE") == "1"
            or type(self).__name__ == "MagicMock"
            or isinstance(getattr(self, "after", None), type(lambda: None)) is False and "mock" in type(self).__name__.lower()
        )
        if is_mock_or_test:
            raw_track = None
            try:
                from spotify_controller import spotify_controller
                raw_track = spotify_controller.get_current_track()
            except Exception:
                raw_track = None
            AntigravityIsland._apply_auto_music_mode(self, raw_track)
            return

        if getattr(self, "_music_poll_inflight", False) is True:
            return
        self._music_poll_inflight = True

        def _bg_poll():
            raw_track = None
            try:
                from spotify_controller import spotify_controller
                raw_track = spotify_controller.get_current_track()
            except Exception:
                raw_track = None
            finally:
                def _apply():
                    self._music_poll_inflight = False
                    self._apply_auto_music_mode(raw_track)
                try:
                    self.after(0, _apply)
                except Exception:
                    self._music_poll_inflight = False

        threading.Thread(target=_bg_poll, daemon=True, name="MusicModePoll").start()

    def _run_proactive_sentinels_bg(self):
        """Runs 10-min calendar alerts, PC health/battery alerts, and 1x auto-update check off the UI thread."""
        if getattr(self, "_proactive_inflight", False):
            return
        self._proactive_inflight = True

        def _worker():
            try:
                # 1. 10-minute meeting alerts
                try:
                    from google_calendar import calendar_manager
                    for ev in calendar_manager.get_upcoming_alerts(within_minutes=10, include_remote=False):
                        title = ev.get("title", "Meeting")
                        mins = ev.get("minutes_until", 10)
                        msg = f"'{title}' starts in {mins} min, Sir."
                        try:
                            self.after(0, lambda m=msg: self._show_reply("📅 Upcoming Meeting", m, speak=True))
                        except Exception:
                            pass
                except Exception:
                    pass

                # 2. PC Health & Battery alerts -> Telegram
                try:
                    from health_monitor import health_monitor
                    alerts = health_monitor.check_health()
                    if alerts and telegram_bridge and getattr(telegram_bridge, "is_running", False):
                        uid = getattr(telegram_bridge, "allowed_user_id", "")
                        if uid:
                            for a in alerts:
                                telegram_bridge.send_message(uid, f"⚠️ <b>PC Health Alert:</b> {a}", parse_mode="HTML")
                except Exception:
                    pass

                # 3. 1x Auto-updater check per session
                if not getattr(self, "_update_checked_once", False):
                    self._update_checked_once = True
                    try:
                        from auto_updater import check_for_updates
                        u = check_for_updates()
                        if u.get("update_available"):
                            msg = f"Friday v{u['latest']} is available (say 'update Friday' to install)."
                            try:
                                self.after(0, lambda m=msg: self._show_reply("⬆️ Update Ready", m, speak=False))
                            except Exception:
                                pass
                    except Exception:
                        pass

                # 4. Smart Clipboard auto-trigger offer (skip in test mode)
                if os.environ.get("FRIDAY_TEST_MODE") != "1":
                    try:
                        from clipboard_manager import get_clipboard_text
                        from smart_clipboard import classify_clipboard
                        clip_txt = (get_clipboard_text() or "").strip()
                        if clip_txt and clip_txt != getattr(self, "_last_smart_clip_text", ""):
                            self._last_smart_clip_text = clip_txt
                            classified = classify_clipboard(clip_txt)
                            if classified:
                                self._smart_clip_offer = classified
                                lbl = classified["label"]
                                acts = ", ".join(classified["actions"])
                                prev = classified["preview"]
                                try:
                                    self.after(
                                        0,
                                        lambda l=lbl, a=acts, p=prev: self._show_reply(
                                            f"📋 {l}", f"{a}: {p}", speak=False
                                        ),
                                    )
                                except Exception:
                                    pass
                    except Exception:
                        pass
            finally:
                self._proactive_inflight = False

        threading.Thread(target=_worker, daemon=True, name="ProactiveSentinels").start()

    def _apply_auto_music_mode(self, raw_track):
        """Applies detected track state on the Tkinter UI thread."""
        try:
            is_track_playing = bool(raw_track and raw_track not in ("Spotify Active", "Spotify Desktop", "Spotify", "Spotify Free", "Spotify Premium"))
            self._bg_music_active = is_track_playing

            if is_track_playing:
                # If user manually dismissed THIS specific track with ⮌ Back, don't reopen it
                if getattr(self, "_user_dismissed_track", None) == raw_track:
                    return

                # In fixed size mode, music mode NEVER changes Friday's size!
                if getattr(self, "fixed_size", False) is True:
                    if not getattr(self, "is_music_mode", False) and not getattr(self, "is_prompt_bar_open", False) and not getattr(self, "pending_approval", None):
                        self.is_music_mode = True
                        self.spring_w.target = float(self.compact_w)
                        self.spring_h.target = float(self.compact_h)
                        self._update_mode_targets()
                    return

                # If not already in MEDIA mode and not in other submenus / prompt / hover
                if getattr(self, "active_sub_view", None) != "MEDIA" and not getattr(self, "is_hovered", False) and not getattr(self, "timer_active", False) and not getattr(self, "download_active", False) and not getattr(self, "is_music_mode", False):
                    print(f"[Island] Music detected ('{raw_track}'), automatically opening music mode.")
                    self.active_sub_view = "MEDIA"
                    self._auto_opened_media = True
                    is_fixed = (getattr(self, "fixed_size", False) is True)
                    if hasattr(self, "spring_h"):
                        self.spring_h.target = float(self.compact_h if is_fixed else self.media_menu_h)
                    if hasattr(self, "spring_w"):
                        self.spring_w.target = float(self.compact_w if is_fixed else self.expanded_w)
                    self.open_music_player_mode()
            else:
                # Track is no longer playing
                if getattr(self, "fixed_size", False) is True and getattr(self, "is_music_mode", False):
                    self.is_music_mode = False
                    self.spring_w.target = float(self.compact_w)
                    self.spring_h.target = float(self.compact_h)
                    self._update_mode_targets()
                # If we automatically opened MEDIA mode and music has now stopped, return to IDLE
                elif getattr(self, "active_sub_view", None) == "MEDIA" and getattr(self, "_auto_opened_media", False):
                    now = time.perf_counter()
                    if getattr(self, "_media_stopped_t0", None) is None:
                        self._media_stopped_t0 = now
                    elif now - self._media_stopped_t0 >= 3.5:
                        self.active_sub_view = None
                        self._auto_opened_media = False
                        self._media_stopped_t0 = None
                        if hasattr(self, "_set_idle"):
                            self._set_idle()
                        if hasattr(self, "_update_mode_targets"):
                            self._update_mode_targets()
                else:
                    self._media_stopped_t0 = None
        except Exception:
            pass

    def enter_music_mode(self, spoken_reply: Optional[str] = "Music mode activated, Sir."):
        """
        Enters Music Mode:
        - Completely stops listening to speech (speech_recognizer paused indefinitely).
        - Collapses notch into a sleek mini-notch displaying ONLY the pause button.
        - Mascot eyes, text, HUD, and menus are suppressed.
        """
        self.is_music_mode = True
        self.is_reply_view_open = False
        self.is_prompt_bar_open = False
        self.active_sub_view = None
        self.pending_approval = None
        self.text = ""
        self.status_detail = ""

        # Mute speech recognition indefinitely while in music mode
        speech_recognizer.pause_listening(None)

        # Target compact music mode notch dimensions (permanent in fixed size mode)
        self.spring_w.target = float(self.compact_w)
        self.spring_h.target = float(self.compact_h)
        self._update_mode_targets()

        if spoken_reply and getattr(self, "tts_enabled", False):
            tts_engine.speak_async(spoken_reply)

    def exit_music_mode(self):
        """
        Exits Music Mode:
        - Restores normal form with mascot eyes and standard idle pill dimensions.
        - Resumes speech recognition / active hearing.
        """
        self.is_music_mode = False
        self._auto_opened_media = False
        self.state = AuraState.IDLE
        self.current_state = "IDLE"
        self.mascot.set_state("IDLE")
        self.set_state(AuraState.IDLE, "")
        aura.set_state(AuraState.IDLE, "")
        self.text = ""
        self.status_title = "Friday Active 🚀"
        self.status_detail = "Ready for your next command, Sir."
        self.state_color = COLOR_IDLE

        # Resume speech recognition
        if self.active_hearing_enabled:
            speech_recognizer.resume_listening()

        # Restore normal form dimensions
        self.spring_w.target = float(self.compact_w)
        self.spring_h.target = float(self.compact_h)
        self._update_mode_targets()

        if getattr(self, "tts_enabled", False):
            tts_engine.speak_async("Music mode disabled, Sir.")

    def shutdown_completely(self):
        """
        Complete and total shutdown of Friday triggered by 'Hell' or explicit kill command.
        Terminates all listeners, threads, watchers, hotkeys, bridges, sockets, and UI.
        Friday can only be started manually afterwards.
        """
        def _terminate_now():
            try:
                speech_recognizer.stop_active_hearing()
                speech_recognizer.stop_continuous_listening()
            except Exception:
                pass
            try:
                if hasattr(self, "watcher") and self.watcher:
                    self.watcher.stop()
            except Exception:
                pass
            try:
                clipboard_manager.stop()
            except Exception:
                pass
            try:
                telegram_bridge.stop()
            except Exception:
                pass
            try:
                from wake_word import wake_word
                wake_word.stop()
            except Exception:
                pass
            try:
                from battery_service import battery_service
                battery_service.stop_battery_sentinel()
            except Exception:
                pass
            global _single_instance_socket
            try:
                if _single_instance_socket:
                    _single_instance_socket.close()
                    _single_instance_socket = None
            except Exception:
                pass
            try:
                self.destroy()
            except Exception:
                pass
            import os
            os._exit(0)

        self.status_title = "🛑 Shutting Down"
        self.status_detail = "Complete shutdown, Sir. Goodbye."
        self.state_color = "#ef4444"
        self._update_mode_targets()

        if getattr(self, "tts_enabled", False):
            try:
                tts_engine.speak_async("Shutting down Friday completely. Goodbye, Sir.", on_done=_terminate_now)
                self.after(2200, _terminate_now)
            except Exception:
                _terminate_now()
        else:
            self.after(200, _terminate_now)

    def _on_wm_delete_window(self):
        """
        Friday must ONLY shut down via the explicit 'Hell' command (or terminate_friday).
        Accidental WM_CLOSE / WM_DELETE_WINDOW messages from 'close all apps' or OS shortcuts
        are safely ignored to protect Friday's lifecycle.
        """
        pass

    # ---------------- Feature Toggles & System Tools ----------------
    def _toggle_active_hearing(self):
        self.active_hearing_enabled = not self.active_hearing_enabled
        self.config_data["active_hearing"] = self.active_hearing_enabled
        save_config(self.config_data)
        if self.active_hearing_enabled:
            speech_recognizer.start_active_hearing(
                self._on_speech_heard,
                lambda s, m: self.run_on_ui(lambda: self._on_speech_status(s, m)),
                callback_on_interrupt=lambda: self.run_on_ui(self.interrupt_and_stop)
            )
            self._show_reply("🟢 Active Hearing ON", "Listening continuously for your commands, Sir.")
        else:
            speech_recognizer.stop_continuous_listening()
            self._show_reply("🎙️ Active Hearing OFF", "Voice listening disabled.")

    def _toggle_tts(self):
        self.tts_enabled = not self.tts_enabled
        tts_engine.enabled = self.tts_enabled
        self.config_data["tts_enabled"] = self.tts_enabled
        save_config(self.config_data)
        st = "ON" if self.tts_enabled else "MUTED"
        self._show_reply(f"🔊 Voice Feedback: {st}", f"Spoken replies are now {st.lower()}, Sir.")

    def _cycle_voice_volume(self):
        """Cycles Friday's voice volume through preset steps: 100% -> 75% -> 50% -> 25% -> 0% (Muted) -> 100%."""
        steps = [100, 75, 50, 25, 0]
        cur = getattr(self, "voice_volume", 100)
        try:
            curr_idx = steps.index(cur)
            next_idx = (curr_idx + 1) % len(steps)
            new_vol = steps[next_idx]
        except ValueError:
            new_vol = 100 if cur < 50 else 50
        self.set_voice_volume(new_vol, speak_confirm=True)

    def set_voice_volume(self, volume: int, speak_confirm: bool = True):
        """Sets and persists Friday's voice volume level (0 to 100)."""
        vol = max(0, min(100, int(volume)))
        self.voice_volume = vol
        self.config_data["voice_volume"] = vol
        try:
            save_config(self.config_data)
        except Exception:
            pass
        try:
            tts_engine.set_volume(vol)
        except Exception:
            pass
        if vol > 0:
            self._show_reply("🔊 Voice Volume", f"Friday voice volume set to {vol}%, Sir.", speak=speak_confirm)
        else:
            self._show_reply("🔇 Voice Muted", "Friday voice is now muted (0%), Sir.", speak=False)
        self.draw()

    def _toggle_aura(self):
        self.aura_enabled = not self.aura_enabled
        self.config_data["aura_enabled"] = self.aura_enabled
        save_config(self.config_data)
        st = "ENABLED" if self.aura_enabled else "DISABLED"
        self._show_reply(f"✨ Notch Aura: {st}", f"Bioluminescent underglow is now {st.lower()}, Sir.")

    def _toggle_motion(self):
        self.aura_reduced_motion = not self.aura_reduced_motion
        self.config_data["aura_reduced_motion"] = self.aura_reduced_motion
        save_config(self.config_data)
        st = "REDUCED" if self.aura_reduced_motion else "SMOOTH"
        self._show_reply(f"⚡ Animation Motion: {st}", f"Motion physics set to {st.lower()}, Sir.")

    def _update_hotkey_config(self, prompt_str=None, toggle_str=None):
        changed = False
        if prompt_str and prompt_str != self.hotkey_prompt:
            self.hotkey_prompt = prompt_str
            self.config_data["hotkey"] = prompt_str
            changed = True
        if toggle_str and toggle_str != self.hotkey_toggle:
            self.hotkey_toggle = toggle_str
            self.config_data["hotkey_toggle"] = toggle_str
            changed = True
        if changed:
            save_config(self.config_data)
            if hasattr(self, "hotkey_mgr") and self.hotkey_mgr:
                self.hotkey_mgr.update_hotkeys(prompt_str=self.hotkey_prompt, toggle_str=self.hotkey_toggle)
            else:
                self.hotkey_mgr = start_hotkey_listener(
                    on_prompt_hotkey=self._on_hotkey_triggered,
                    on_toggle_visibility=self._on_toggle_visibility_hotkey,
                    on_stop_hotkey=lambda: self.run_on_ui(self.interrupt_and_stop),
                    on_aura_hotkey=lambda: self.run_on_ui(self._cycle_aura_state),
                    initial_prompt=self.hotkey_prompt,
                    initial_toggle=self.hotkey_toggle
                )
            return True
        return False

    def _cycle_aura_state(self):
        """Cycles to the next aura visual state sequentially (Ctrl+Shift+A)."""
        states = [AuraState.IDLE, AuraState.LISTENING, AuraState.WORKING, AuraState.DONE, AuraState.SLEEP]
        try:
            curr_idx = states.index(self.state) if self.state in states else 0
            next_state = states[(curr_idx + 1) % len(states)]
        except Exception:
            next_state = AuraState.IDLE
        self.set_state(next_state, f"State: {next_state.value}")

    def _apply_window_layout(self, layout_type):
        if layout_type == "coding":
            ok, msg = arrange_coding_layout()
        elif layout_type == "tile":
            ok, msg = tile_split_50_50()
        elif layout_type == "focus":
            ok, msg = focus_active_window()
        else:
            ok, msg = False, "Unknown layout"
        self._show_reply(f"📐 {layout_type.title()} Layout", msg, speak=True)

    def _open_custom_timer_mode(self):
        self.active_sub_view = None
        self.is_prompt_bar_open = True
        self.prompt_var.set("timer ")
        self.status_title = "⏱️ Set Custom Timer"
        self.status_detail = "Type duration (e.g. 10m, 45m, 1h 30m, 90s) and press Enter, Sir."
        self._update_mode_targets()
        self.after(50, lambda: self.prompt_entry.focus_set())
        self.after(60, lambda: self.prompt_entry.icursor(tk.END))

    def _start_focus_timer(self, minutes=0, seconds=0, total_seconds=None, label=""):
        if total_seconds is not None:
            tot = int(total_seconds)
        else:
            tot = int(minutes * 60 + seconds)
        if tot <= 0:
            tot = 25 * 60
        focus_timer.start(total_seconds=tot, on_tick=self._on_timer_tick, on_complete=self._on_timer_done)
        self.timer_active = True
        h = tot // 3600
        m = (tot % 3600) // 60
        s = tot % 60
        if h > 0:
            self.timer_text = f"{h:02d}:{m:02d}:{s:02d}"
        else:
            self.timer_text = f"{m:02d}:{s:02d}"
        if not label:
            if h > 0 and m > 0:
                label = f"{h}h {m}m"
            elif h > 0:
                label = f"{h}h"
            elif m > 0 and s > 0:
                label = f"{m}m {s}s"
            elif m > 0:
                label = f"{m}m"
            else:
                label = f"{s}s"
        self.status_title = f"⏱️ {label} Timer Started"
        self.status_detail = "Stay locked in on your work, Sir."
        self.active_sub_view = None
        self._update_mode_targets()

    def _add_timer_time(self, minutes=5):
        if not self.timer_active:
            self._start_focus_timer(minutes=minutes)
            return
        focus_timer.add_seconds(minutes * 60)
        self.status_title = f"⏱️ Added +{minutes}m to Timer"
        self.status_detail = f"Timer extended to [{self.timer_text}], Sir."
        self._update_mode_targets()

    def _on_timer_tick(self, remaining_sec, total_sec):
        if isinstance(remaining_sec, str):
            self.timer_text = remaining_sec
            self.timer_progress = float(total_sec)
        else:
            h = int(remaining_sec // 3600)
            m = int((remaining_sec % 3600) // 60)
            s = int(remaining_sec % 60)
            if h > 0:
                self.timer_text = f"{h:02d}:{m:02d}:{s:02d}"
            else:
                self.timer_text = f"{m:02d}:{s:02d}"
            self.timer_progress = float(remaining_sec) / float(max(1, total_sec))
        self.after(0, self._update_mode_targets)

    def _on_timer_done(self):
        # 1. Ring alarm chime loudly and clearly
        sound.play_timer_ring(force=True)

        # 2. Notify Telegram if connected
        try:
            if hasattr(telegram_bridge, "notify_timer_complete"):
                telegram_bridge.notify_timer_complete()
        except Exception:
            pass

        # 3. Schedule UI updates safely on Tkinter thread
        def _finish_ui():
            self.timer_active = False
            self.timer_text = ""
            self.timer_progress = 0.0
            self.status_title = "🔔 Timer Finished!"
            self.status_detail = "Your timer has elapsed, Sir. Take a break."
            self._show_reply("🔔 Timer Complete!", "Your timer has elapsed, Sir. Great job staying focused!", speak=True)
        self.after(0, _finish_ui)

    def _cancel_timer(self):
        focus_timer.cancel()
        self.timer_active = False
        self.timer_text = ""
        self.timer_progress = 0.0
        self._show_reply("⏹️ Timer Stopped", "Focus timer was cancelled, Sir.")

    def _start_ocr_snip(self):
        self.status_title = "🔍 Drag mouse to snip text"
        self.status_detail = "Extracting OCR text from selected screen rectangle..."

        def on_snip(img_path):
            if not img_path:
                self.after(0, self._set_idle)
                return
            try:
                txt = extract_text_from_image(img_path)
                if txt and txt.strip():
                    set_clipboard_text(txt.strip())
                    self.after(0, lambda: self._show_reply("📋 OCR Text Copied!", txt.strip()))
                else:
                    self.after(0, lambda: self._show_reply("⚠️ OCR Result", "No readable text detected in snip."))
            finally:
                if img_path and os.path.exists(img_path):
                    try:
                        os.remove(img_path)
                    except Exception:
                        pass

        from ocr import ScreenSnipper
        ScreenSnipper(on_snip)

    def _start_file_download(self, url: str):
        self.download_active = True
        self.download_progress = 0.0
        self.status_title = "📥 Downloading File..."
        self.status_detail = f"Connecting to {url[:32]}..."
        self.state_color = "#10b981"
        self._update_mode_targets()

        def _on_prog(prog, downloaded, total):
            mb_down = downloaded / (1024 * 1024)
            mb_tot = total / (1024 * 1024) if total > 0 else 0
            pct = int(prog * 100)
            self.download_progress = prog
            self.status_title = f"📥 Downloading ({pct}%)"
            self.status_detail = f"{mb_down:.1f}MB / {mb_tot:.1f}MB"
            self.after(0, self._update_mode_targets)

        def _on_done(ok, dest_path, msg):
            self.download_active = False
            self.download_progress = 0.0
            if ok:
                self.download_dest_path = dest_path
                fname = os.path.basename(dest_path)
                self.after(0, lambda: self._show_reply(
                    "📥 Download Complete!",
                    f"Saved '{fname}' directly to your Downloads folder.",
                    action={"label": f"📂 Open File ({fname[:20]})", "tag": "act_open_download", "path": dest_path}
                ))
            else:
                self.after(0, lambda: self._show_reply("⚠️ Download Failed", msg))

        web_assistant.download_file_async(url, on_progress=_on_prog, on_complete=_on_done)

    # ---------------- Tool Approvals ----------------
    def request_approval(self, tool_name="run_command", detail="git push --force origin main", action_id=None):
        self.pending_approval = {
            "id": action_id or f"act_{int(time.time()*1000)}",
            "tool": tool_name,
            "detail": detail
        }
        self.is_prompt_bar_open = False
        self.active_sub_view = None
        self.status_title = f"⚠️ APPROVAL: {tool_name}"
        self.status_detail = detail
        self.state_color = "#f97316"
        self.mascot.set_state("APPROVAL")
        self._update_mode_targets()

    def _on_allow(self, event=None):
        if not self.pending_approval:
            return
        self.status_title = "✓ Action Approved"
        self.status_detail = f"Allowed: {self.pending_approval['detail']}"
        self.state_color = COLOR_COMPLETE
        self.mascot.set_state("COMPLETE")
        self.pending_approval = None
        self._update_mode_targets()
        self.after(3500, self._set_idle)

    def _on_deny(self, event=None):
        if not self.pending_approval:
            return
        self.status_title = "✕ Action Denied"
        self.status_detail = f"Blocked: {self.pending_approval['detail']}"
        self.state_color = "#ef4444"
        self.mascot.set_state("IDLE")
        self.pending_approval = None
        self._update_mode_targets()
        self.after(3500, self._set_idle)

    def _toggle_startup(self, event=None):
        self.startup_enabled = startup.toggle_startup()
        self.status_title = "🚀 Boot Auto-Start"
        self.status_detail = "Enabled (Starts with Windows)" if self.startup_enabled else "Disabled"
        self.after(3000, self._set_idle)

    def _start_window_inspect(self, event=None):
        CrosshairPicker(self._on_window_selected)
        self.status_title = "🎯 Click any window on screen"
        self.status_detail = "Targeting window context for Antigravity..."

    def _on_window_selected(self, title, path):
        if not path:
            return
        self.status_title = f"🎯 Inspecting: {title[:24]}"
        self.status_detail = "Sending screenshot to Antigravity..."
        self.state_color = COLOR_TOOL
        self.mascot.set_state("THINKING")
        if not getattr(self, "fixed_size", False):
            self.spring_w.target = float(self.expanded_w)

        prompt = f"Analyze this desktop window '{title}' (screenshot: {path}) and diagnose/fix any issue shown."
        def _bg_inspect_send():
            ok = inject_prompt_to_antigravity(prompt, None, None)
            if ok:
                self.after(0, lambda: self._on_prompt_delivered(prompt))
            else:
                self.run_on_ui(self._on_prompt_failed)

        threading.Thread(target=_bg_inspect_send, daemon=True).start()

    # ---------------- Background Event Handling & Delivery ----------------
    def _process_events(self):
        try:
            while True:
                event: AgentEvent = self.event_queue.get_nowait()
                self._handle_event(event)
        except queue.Empty:
            pass

    def _handle_event(self, event: AgentEvent):
        if self.is_prompt_bar_open or self.pending_approval or getattr(self, "state", None) is AuraState.SLEEP:
            return

        self.current_state = event.event_type
        self.mascot.set_state(event.event_type)

        if event.event_type == "USER_INPUT":
            self.status_title = "Prompt received"
            self.status_detail = event.detail
            self.state_color = COLOR_THINKING
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

        elif event.event_type == "THINKING":
            self.status_title = "Antigravity thinking"
            self.status_detail = event.detail
            self.state_color = COLOR_THINKING
            self.set_state(AuraState.THINKING, "Thinking, Sir")
            if not getattr(self, "fixed_size", False) and getattr(self, "ui_style", "classic") != "apple":
                self.spring_w.target = float(self.expanded_w)

        elif event.event_type == "TOOL":
            self.status_title = event.title
            self.status_detail = event.detail
            self.state_color = COLOR_TOOL
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

        elif event.event_type == "FILE_DIFF":
            self.status_title = event.title
            self.status_detail = event.detail
            self.state_color = "#38bdf8"
            self.mascot.set_state("TOOL")
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

        elif event.event_type == "TERMINAL_RUN":
            self.status_title = event.title
            self.status_detail = event.detail
            self.state_color = "#818cf8"
            self.mascot.set_state("TOOL")
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

        elif event.event_type == "TERMINAL_PASS":
            self.status_title = event.title
            self.status_detail = event.detail
            self.state_color = "#10b981"
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

        elif event.event_type == "TERMINAL_FAIL":
            self.status_title = event.title
            self.status_detail = event.detail
            self.state_color = "#ef4444"
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

        elif event.event_type == "SUBAGENT_SPAWN":
            if event.title not in self.active_subagents:
                self.active_subagents.append(event.title)
            self.mascot.set_subagents(len(self.active_subagents))
            self.status_title = event.title
            self.status_detail = event.detail
            self.state_color = "#c084fc"
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)

        elif event.event_type == "COMPLETE":
            self.active_subagents.clear()
            self.mascot.set_subagents(0)

            # Deduplicate completion notifications so the user is NEVER spammed with repeated messages!
            task_prompt = (getattr(event, "user_prompt", "") or "").strip()
            task_detail = (event.detail or "").strip()
            step_idx = getattr(event, "step_index", 0)

            if not hasattr(self, "_completed_tasks_seen"):
                self._completed_tasks_seen = set()

            comp_key = f"{step_idx}:{task_prompt[:60]}:{task_detail[:60]}"
            if comp_key in self._completed_tasks_seen:
                return
            self._completed_tasks_seen.add(comp_key)
            if len(self._completed_tasks_seen) > 300:
                self._completed_tasks_seen.pop()

            # Check if this exact prompt was already notified recently
            now = time.time()
            if hasattr(self, "_last_notified_task_prompt") and self._last_notified_task_prompt == task_prompt:
                if now - getattr(self, "_last_notified_task_time", 0.0) < 60.0:
                    return

            self._last_notified_task_prompt = task_prompt
            self._last_notified_task_time = now

            self.status_title = "✓ All Done, Sir"
            self.status_detail = event.detail if event.detail else "All tasks finished successfully!"
            self.state_color = COLOR_COMPLETE
            if not getattr(self, "fixed_size", False):
                self.spring_w.target = float(self.expanded_w)
            self.mascot.set_state("COMPLETE")
            self.after(12000, self._set_idle)

            # Proactively update the user on Telegram
            try:
                task_title = task_prompt
                if not task_title or task_title == "All tasks finished successfully!":
                    from work_status import get_exact_work_status
                    st = get_exact_work_status()
                    task_title = st.get("prompt", "Antigravity Task")
                telegram_bridge.notify_task_complete(
                    task_title=task_title,
                    task_summary=event.detail
                )
            except Exception as e:
                pass

        elif event.event_type == "IDLE":
            self.status_title = "Antigravity ready"
            self.status_detail = "Hover for controls"
            self.state_color = COLOR_IDLE
            if not self.is_hovered and not self.timer_active:
                self.spring_w.target = float(self.compact_w)

    def _set_idle(self):
        if (getattr(self, "is_sleeping", False) is True) or (getattr(self, "state", None) is AuraState.SLEEP):
            return
        if not self.pending_approval and not self.is_prompt_bar_open:
            self.current_state = "IDLE"
            self.mascot.set_state("IDLE")
            self.set_state(AuraState.IDLE, "")
            aura.set_state(AuraState.IDLE, "")
            self.status_title = "Friday Active 🚀"
            self.status_detail = "Ready for your next command, Sir."
            self.state_color = COLOR_IDLE
            if not self.is_hovered and not self.timer_active:
                self.spring_w.target = float(self.compact_w)
                self.spring_h.target = float(self.compact_h)

    def run_face_unlock_routine(self):
        """
        Activates camera biometric face scan to unlock the Friday session.
        Runs verification in background thread to keep UI completely responsive.
        """
        try:
            from face_security import face_security
        except ImportError:
            self._show_reply("Biometrics Unavailable", "OpenCV face module is not installed, Sir.", speak=True)
            return

        if not face_security.is_enrolled():
            self._show_reply(
                "Face Not Enrolled",
                "Face lock is not enrolled yet, Sir. You can enroll your face in Friday Settings under Permissions.",
                action={"label": "⚙️ Open Settings", "tag": "act_setup_settings"},
                speak=True
            )
            return

        # Show scanning indicator
        self._show_reply("👤 Scanning Face...", "Verifying your identity through camera, Sir...", speak=False)
        self.mascot.set_state("THINKING")
        self.set_state(AuraState.WORKING, "Scanning Face")

        def _bg_scan():
            ok, msg = face_security.verify_and_unlock(timeout_sec=3.5)
            def _ui_update():
                if ok:
                    self.mascot.set_mood("happy")
                    self._show_reply("🔓 Identity Verified", "Welcome back, Sir! Session is unlocked.", speak=True)
                    self.set_state(AuraState.DONE, "Verified")
                else:
                    self.mascot.set_mood("concerned")
                    self._show_reply(
                        "🔒 Face Not Recognized",
                        "Could not match face, Sir. You may retry or use your secret PIN.",
                        action={"label": "⚙️ Open Settings", "tag": "act_setup_settings"},
                        speak=True
                    )
                    self.set_state(AuraState.ALERT, "Not Recognized")
            self.run_on_ui(_ui_update)

        threading.Thread(target=_bg_scan, daemon=True, name="FaceUnlockScanThread").start()

    def run_auto_demo(self):
        """Runs the live Auto Demo cycling through all 6 states seamlessly."""
        self.status_title = "Listening..."
        self.status_detail = "Speak naturally, Sir"
        self.current_state = "LISTENING"
        self.mascot.set_state("LISTENING")
        self.set_state(AuraState.LISTENING, "Listening")
        self.mascot.set_mood("listening")
        self.state_color = "#f472b6"
        self._update_mode_targets()

        def _step_working():
            self.status_title = "Executing Task"
            self.status_detail = "Writing code changes..."
            self.current_state = "THINKING"
            self.mascot.set_state("THINKING")
            self.set_state(AuraState.THINKING, "Thinking, Sir")
            self.mascot.set_mood("working")
            self.state_color = "#fbbf24"
            self._update_mode_targets()

        def _step_done():
            self.status_title = "✓ All Done, Sir 😉"
            self.status_detail = "100% verified & completed"
            self.current_state = "COMPLETE"
            self.mascot.set_state("COMPLETE")
            self.mascot.set_mood("done")
            self.state_color = "#4ade80"
            self._update_mode_targets()

        def _step_timer():
            self.timer_active = True
            self.timer_text = "09:58"
            self.timer_progress = 0.65
            self._update_mode_targets()

        def _step_sleep():
            self.timer_active = False
            self.timer_text = ""
            self.current_state = "IDLE"
            self.mascot.set_state("IDLE")
            self.mascot.set_mood("sleep")
            self.state_color = "#475569"
            self._update_mode_targets()

        def _step_reset():
            self.mascot.set_mood("idle")
            self._set_idle()

        self.after(2200, _step_working)
        self.after(4400, _step_done)
        self.after(6600, _step_timer)
        self.after(8800, _step_sleep)
        self.after(11000, _step_reset)

    def _on_prompt_delivered(self, text):
        self.status_title = "Prompt Delivered to Chat! 🚀"
        self.status_detail = f"'{text[:38]}...'"
        self.state_color = COLOR_COMPLETE
        self.mascot.set_state("COMPLETE")
        self.after(3500, self._set_idle)

    def _on_prompt_failed(self):
        self.status_title = "⚠️ Prompt Delivery Failed"
        self.status_detail = "Could not reach Antigravity chat"
        self.state_color = "#ef4444"
        self.mascot.set_state("IDLE")
        self.after(4000, self._set_idle)

if __name__ == "__main__":
    if not ensure_single_instance():
        print("Friday Island is already running. Exiting duplicate instance.")
        sys.exit(0)
    try:
        from setup_wizard import is_setup_complete, launch_setup_wizard
        if not is_setup_complete():
            launch_setup_wizard(force=True)
    except Exception as _sw_err:
        print(f"[Island] Setup wizard check skipped: {_sw_err}")
    app = AntigravityIsland()
    app.mainloop()
