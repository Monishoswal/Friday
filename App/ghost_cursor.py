"""
Friday Visual Ghost Cursor & Remote Virtual Mouse Engine (BruceB)
Features:
1. Glowing neon cyan AI Ghost Cursor overlay with smooth easing interpolation.
2. Animated pulse-click ripple rings for visual execution feedback.
3. Windows transparent, layered, non-activating, click-through overlay window.
4. Precision hardware mouse control integration (SetCursorPos, mouse_event).
5. Thread-safe command queue for smooth 60fps animations.
"""

import os
import sys
import time
import math
import queue
import ctypes
import threading
from typing import Tuple, Optional, Dict, Any, Callable

try:
    import tkinter as tk
except ImportError:
    tk = None

from config import load_config, save_config

# Win32 user32 imports for hardware mouse coordinates and input
user32 = None
if sys.platform == "win32":
    try:
        user32 = ctypes.windll.user32
    except Exception:
        user32 = None

# Mouse event constants
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040
MOUSEEVENTF_WHEEL = 0x0800

# Windows extended window styles for transparent click-through window
WS_EX_TRANSPARENT = 0x00000020
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
WS_EX_TOOLWINDOW = 0x00000080
GWL_EXSTYLE = -20


class POINT(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", ctypes.c_long),
        ("dy", ctypes.c_long),
        ("mouseData", ctypes.c_ulong),
        ("dwFlags", ctypes.c_ulong),
        ("time", ctypes.c_ulong),
        ("dwExtraInfo", ctypes.POINTER(ctypes.c_ulong)),
    ]


class _INPUT_UNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_ulong),
        ("union", _INPUT_UNION),
    ]


def _win32_mouse_input(flags: int, data: int = 0) -> None:
    """Dispatches hardware mouse input via Win32 SendInput, falling back to mouse_event."""
    if not user32:
        return
    try:
        inp = INPUT()
        inp.type = 0  # INPUT_MOUSE
        inp.union.mi = MOUSEINPUT(0, 0, ctypes.c_ulong(data & 0xFFFFFFFF), ctypes.c_ulong(flags), 0, None)
        sent = user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
        if sent == 1:
            return
    except Exception:
        pass
    user32.mouse_event(flags, 0, 0, data, 0)


class GhostCursorOverlay:
    """
    Lightweight, click-through, topmost floating window displaying
    Friday's signature neon cyan AI pointer and click ripples.
    """
    def __init__(self, size: int = 90):
        self.size = size
        self.root = None
        self.canvas = None
        self.is_running = False
        self.cur_x = 400
        self.cur_y = 300
        self.visible = False
        self.q = queue.Queue()
        self.ripple_anim_id = None
        self.ripple_radius = 0
        self.ripple_alpha = 1.0
        self._thread = None

    def start(self):
        """Initializes overlay in a dedicated background UI thread."""
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            return
        if self._thread and self._thread.is_alive():
            return
        self._thread = threading.Thread(target=self._run_ui, daemon=True, name="GhostCursorThread")
        self._thread.start()

    def _run_ui(self):
        if tk is None:
            return
        try:
            self.root = tk.Tk()
            self.root.overrideredirect(True)
            self.root.attributes("-topmost", True)
            try:
                self.root.attributes("-transparentcolor", "#000001")
            except Exception:
                pass

            # Make fully click-through on Windows
            if sys.platform == "win32" and user32:
                try:
                    hwnd = ctypes.windll.user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
                    curr_style = ctypes.windll.user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                    ctypes.windll.user32.SetWindowLongW(
                        hwnd,
                        GWL_EXSTYLE,
                        curr_style | WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
                    )
                except Exception:
                    pass

            self.root.geometry(f"{self.size}x{self.size}+{int(self.cur_x - 12)}+{int(self.cur_y - 12)}")
            self.root.withdraw()

            self.canvas = tk.Canvas(
                self.root,
                width=self.size,
                height=self.size,
                bg="#000001",
                highlightthickness=0
            )
            self.canvas.pack(fill="both", expand=True)

            self.is_running = True
            self._draw_cursor()
            self._poll_queue()
            self.root.mainloop()
        except Exception:
            self.is_running = False

    def _draw_cursor(self):
        if not self.canvas:
            return
        self.canvas.delete("all")

        ox, oy = 14, 14  # Hotspot tip offset

        # 1. Subtle glowing aura pulse behind pointer
        self.canvas.create_oval(
            ox - 8, oy - 8, ox + 22, oy + 22,
            fill="#0369a1", outline="", tags="aura"
        )
        self.canvas.create_oval(
            ox - 4, oy - 4, ox + 16, oy + 16,
            fill="#0284c7", outline="", tags="aura"
        )

        # 2. Sleek futuristic AI arrow cursor
        arrow_pts = [
            ox, oy,               # Tip
            ox, oy + 24,          # Left stem bottom
            ox + 7, oy + 17,      # Inner elbow
            ox + 16, oy + 28,     # Tail right
            ox + 20, oy + 25,     # Tail tip
            ox + 11, oy + 14,     # Inner elbow right
            ox + 21, oy + 14      # Right barb
        ]
        self.canvas.create_polygon(
            arrow_pts,
            fill="#38bdf8",
            outline="#ffffff",
            width=1.5,
            tags="pointer"
        )

        # 3. Glowing Friday core indicator dot
        self.canvas.create_oval(
            ox + 4, oy + 7, ox + 8, oy + 11,
            fill="#ffffff", outline="#64d2ff", width=1.0, tags="pointer"
        )

        # 4. Ripple ring if animating
        if self.ripple_radius > 0:
            r = self.ripple_radius
            color = "#38bdf8" if r < 24 else "#64d2ff"
            self.canvas.create_oval(
                ox - r, oy - r, ox + r, oy + r,
                outline=color, width=2.0 if r < 20 else 1.2, tags="ripple"
            )

    def _poll_queue(self):
        try:
            while not self.q.empty():
                cmd, args = self.q.get_nowait()
                if cmd == "set_pos":
                    x, y = args
                    self.cur_x = x
                    self.cur_y = y
                    if self.root:
                        self.root.geometry(f"+{int(x - 14)}+{int(y - 14)}")
                elif cmd == "show":
                    self.visible = True
                    if self.root:
                        self.root.deiconify()
                        if sys.platform == "win32" and user32:
                            try:
                                hwnd = user32.GetParent(self.root.winfo_id()) or self.root.winfo_id()
                                curr_style = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
                                user32.SetWindowLongW(
                                    hwnd,
                                    GWL_EXSTYLE,
                                    curr_style | WS_EX_TRANSPARENT | WS_EX_LAYERED | WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW
                                )
                                # SWP_NOMOVE|SWP_NOSIZE|SWP_NOZORDER|SWP_NOACTIVATE|SWP_FRAMECHANGED
                                user32.SetWindowPos(hwnd, 0, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0004 | 0x0010 | 0x0020)
                            except Exception:
                                pass
                elif cmd == "hide":
                    self.visible = False
                    if self.root:
                        self.root.withdraw()
                elif cmd == "ripple":
                    self._start_ripple_anim()
        except Exception:
            pass

        if self.root and self.is_running:
            self.root.after(16, self._poll_queue)

    def _start_ripple_anim(self):
        self.ripple_radius = 4
        self._animate_ripple_step()

    def _animate_ripple_step(self):
        if self.ripple_radius <= 0 or not self.root:
            return
        self.ripple_radius += 3
        self._draw_cursor()
        if self.ripple_radius < 38:
            self.root.after(16, self._animate_ripple_step)
        else:
            self.ripple_radius = 0
            self._draw_cursor()

    def set_pos(self, x: int, y: int):
        self.cur_x = x
        self.cur_y = y
        self.q.put(("set_pos", (x, y)))

    def show(self):
        self.visible = True
        self.q.put(("show", None))

    def hide(self):
        self.visible = False
        self.q.put(("hide", None))

    def trigger_ripple(self):
        self.q.put(("ripple", None))


class GhostCursorController:
    """
    Unified virtual mouse and ghost cursor controller.
    Allows smooth cursor animation, remote phone control, and click ripple effects.
    """
    def __init__(self):
        self.overlay = GhostCursorOverlay()
        self._is_overlay_started = False
        self._lock = threading.Lock()
        self._simulated_x = 960
        self._simulated_y = 540

    def _ensure_overlay(self):
        if not self._is_overlay_started and self.is_enabled():
            try:
                self.overlay.start()
                self._is_overlay_started = True
            except Exception:
                pass

    def is_enabled(self) -> bool:
        """Checks if Visual Ghost Cursor is enabled in configuration."""
        cfg = load_config()
        return bool(cfg.get("ghost_cursor_enabled", True))

    def set_enabled(self, enabled: bool) -> bool:
        """Toggles ghost cursor visualization on/off."""
        cfg = load_config()
        cfg["ghost_cursor_enabled"] = bool(enabled)
        save_config(cfg)
        if not enabled:
            self.hide()
        return True

    def get_screen_size(self) -> Tuple[int, int]:
        """Returns total desktop width and height in pixels."""
        if user32:
            try:
                w = user32.GetSystemMetrics(0)
                h = user32.GetSystemMetrics(1)
                if w > 0 and h > 0:
                    return w, h
            except Exception:
                pass
        return 1920, 1080

    def get_position(self, use_simulated: bool = False) -> Tuple[int, int]:
        """Returns current screen coordinates (x, y)."""
        if use_simulated or os.environ.get("FRIDAY_TEST_MODE") == "1":
            return self._simulated_x, self._simulated_y
        if user32:
            try:
                pt = POINT()
                if user32.GetCursorPos(ctypes.byref(pt)):
                    self._simulated_x = pt.x
                    self._simulated_y = pt.y
                    return pt.x, pt.y
            except Exception:
                pass
        return self._simulated_x, self._simulated_y

    def show(self, x: Optional[int] = None, y: Optional[int] = None):
        """Displays Friday's glowing virtual cursor on screen."""
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            return
        self._ensure_overlay()
        if x is None or y is None:
            x, y = self.get_position()
        self.overlay.set_pos(x, y)
        self.overlay.show()

    def hide(self):
        """Hides the visual cursor overlay."""
        self.overlay.hide()

    def move_to(
        self,
        target_x: int,
        target_y: int,
        duration_sec: float = 0.22,
        smooth: bool = True,
        move_hardware: bool = True,
        auto_hide_sec: float = 2.0
    ) -> Tuple[bool, str]:
        """
        Smoothly glides Friday's glowing cursor from current location to (target_x, target_y).
        Uses cubic easing for natural, fluid motion.
        """
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            move_hardware = False
            duration_sec = 0.0
            smooth = False
            auto_hide_sec = 0.0

        sw, sh = self.get_screen_size()
        tx = max(0, min(sw - 1, int(target_x)))
        ty = max(0, min(sh - 1, int(target_y)))

        start_x, start_y = self.get_position()

        if self.is_enabled():
            self._ensure_overlay()
            self.show(start_x, start_y)

        steps = max(1, int(duration_sec * 60)) if smooth else 1
        step_delay = duration_sec / steps if smooth else 0.0

        for i in range(1, steps + 1):
            t = i / steps
            # Smooth cubic ease-out curve
            ease = 1.0 - math.pow(1.0 - t, 3)
            cx = int(start_x + (tx - start_x) * ease)
            cy = int(start_y + (ty - start_y) * ease)

            self._simulated_x = cx
            self._simulated_y = cy

            if self.is_enabled():
                self.overlay.set_pos(cx, cy)

            if move_hardware and user32:
                try:
                    user32.SetCursorPos(cx, cy)
                except Exception:
                    pass

            if smooth and step_delay > 0:
                time.sleep(step_delay)

        self._simulated_x = tx
        self._simulated_y = ty

        if auto_hide_sec > 0:
            def _delayed_hide():
                time.sleep(auto_hide_sec)
                # Only hide if cursor hasn't moved again
                cur_x, cur_y = self.get_position()
                if abs(cur_x - tx) < 5 and abs(cur_y - ty) < 5:
                    self.hide()
            threading.Thread(target=_delayed_hide, daemon=True).start()

        return True, f"Moved cursor to ({tx}, {ty}), Sir."

    def move_relative(
        self,
        dx: int,
        dy: int,
        duration_sec: float = 0.15,
        move_hardware: bool = True
    ) -> Tuple[bool, int, int]:
        """Moves cursor relative to current position by (dx, dy)."""
        cur_x, cur_y = self.get_position(use_simulated=not move_hardware)
        target_x = cur_x + dx
        target_y = cur_y + dy
        ok, _ = self.move_to(target_x, target_y, duration_sec=duration_sec, smooth=True, move_hardware=move_hardware)
        fx, fy = (self._simulated_x, self._simulated_y) if not move_hardware else self.get_position()
        return ok, fx, fy

    def move_relative_instant(
        self,
        dx: int,
        dy: int,
        move_hardware: bool = True
    ) -> Tuple[int, int]:
        """
        Moves cursor immediately by relative displacement (dx, dy) with 0ms latency.
        Designed for high-frequency finger trackpad streams (60-120Hz).
        """
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            move_hardware = False
        cur_x, cur_y = self.get_position(use_simulated=not move_hardware)
        sw, sh = self.get_screen_size()
        tx = max(0, min(sw - 1, cur_x + int(dx)))
        ty = max(0, min(sh - 1, cur_y + int(dy)))
        self._simulated_x = tx
        self._simulated_y = ty

        if move_hardware and user32:
            try:
                user32.SetCursorPos(tx, ty)
            except Exception:
                pass

        if self.is_enabled() and self._is_overlay_started:
            self.overlay.set_pos(tx, ty)

        return tx, ty

    def mouse_down(self, button: str = "left") -> bool:
        """Holds mouse button down for drag-and-drop operations."""
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            return True
        if user32:
            try:
                flag = MOUSEEVENTF_LEFTDOWN if button == "left" else MOUSEEVENTF_RIGHTDOWN
                _win32_mouse_input(flag)
                return True
            except Exception:
                return False
        return True

    def mouse_up(self, button: str = "left") -> bool:
        """Releases held mouse button to complete drag-and-drop."""
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            return True
        if user32:
            try:
                flag = MOUSEEVENTF_LEFTUP if button == "left" else MOUSEEVENTF_RIGHTUP
                _win32_mouse_input(flag)
                return True
            except Exception:
                return False
        return True

    def click(
        self,
        x: Optional[int] = None,
        y: Optional[int] = None,
        click_type: str = "left",
        move_hardware: bool = True,
        smooth: bool = True
    ) -> Tuple[bool, str]:
        """
        Executes a mouse click with visual pulse ripple effect.
        Supported click_type: 'left', 'right', 'double'.
        """
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            move_hardware = False

        if x is not None and y is not None:
            self.move_to(x, y, duration_sec=0.18 if smooth else 0.0, smooth=smooth, move_hardware=move_hardware)
            if move_hardware and user32:
                try:
                    sw, sh = self.get_screen_size()
                    tx = max(0, min(sw - 1, int(x)))
                    ty = max(0, min(sh - 1, int(y)))
                    user32.SetCursorPos(tx, ty)
                    time.sleep(0.015)
                except Exception:
                    pass
        else:
            x, y = self.get_position()

        # Hardware mouse click simulation BEFORE showing/animating overlay so overlay never intercepts click
        if move_hardware and user32:
            try:
                ct = click_type.lower()
                if ct == "right":
                    _win32_mouse_input(MOUSEEVENTF_RIGHTDOWN)
                    time.sleep(0.04)
                    _win32_mouse_input(MOUSEEVENTF_RIGHTUP)
                elif ct == "double":
                    _win32_mouse_input(MOUSEEVENTF_LEFTDOWN)
                    time.sleep(0.035)
                    _win32_mouse_input(MOUSEEVENTF_LEFTUP)
                    time.sleep(0.08)
                    _win32_mouse_input(MOUSEEVENTF_LEFTDOWN)
                    time.sleep(0.035)
                    _win32_mouse_input(MOUSEEVENTF_LEFTUP)
                else:  # Left click
                    _win32_mouse_input(MOUSEEVENTF_LEFTDOWN)
                    time.sleep(0.04)
                    _win32_mouse_input(MOUSEEVENTF_LEFTUP)
            except Exception as e:
                return False, f"Click error: {e}"

        if self.is_enabled() and os.environ.get("FRIDAY_TEST_MODE") != "1":
            self._ensure_overlay()
            self.show(x, y)
            self.overlay.trigger_ripple()

        return True, f"{click_type.title()} click at ({x}, {y}), Sir."

    def double_click(self, x: Optional[int] = None, y: Optional[int] = None) -> Tuple[bool, str]:
        """Executes a double click."""
        return self.click(x, y, click_type="double")

    def right_click(self, x: Optional[int] = None, y: Optional[int] = None) -> Tuple[bool, str]:
        """Executes a right click."""
        return self.click(x, y, click_type="right")

    def scroll(self, delta: int = 1, raw_units: bool = False) -> Tuple[bool, str]:
        """
        Scrolls mouse wheel.
        Positive delta = scroll up, negative = scroll down.
        If raw_units=True, delta is passed directly as Windows wheel units (120 = 1 notch).
        """
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            action = "up" if delta > 0 else "down"
            return True, f"Scrolled mouse {action} by {abs(delta)} clicks, Sir."

        if user32:
            try:
                wheel_delta = int(delta) if raw_units else int(delta * 120)
                user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, wheel_delta, 0)
                action = "up" if delta > 0 else "down"
                return True, f"Scrolled mouse {action} by {abs(delta)} clicks, Sir."
            except Exception as e:
                return False, f"Scroll error: {e}"
        return True, "Scrolled, Sir."

    def get_status(self) -> Dict[str, Any]:
        """Returns comprehensive virtual cursor telemetry for UI & Telegram."""
        x, y = self.get_position()
        sw, sh = self.get_screen_size()
        return {
            "x": x,
            "y": y,
            "screen_width": sw,
            "screen_height": sh,
            "overlay_enabled": self.is_enabled(),
            "overlay_visible": self.overlay.visible,
            "user32_available": user32 is not None
        }


# Singleton instance
ghost_cursor = GhostCursorController()
