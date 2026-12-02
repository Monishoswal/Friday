"""
Game & Fullscreen Application Sentinel for Antigravity Island
Detects when a 3D DirectX game, borderless fullscreen game, or exclusive media session
is running, and automatically suppresses / hides the Dynamic Island so it never interferes with gameplay.
"""
import time
import threading
import ctypes
from ctypes import wintypes

user32 = ctypes.windll.user32
shell32 = ctypes.windll.shell32

EXCLUDED_CLASSES = {
    "Progman",
    "WorkerW",
    "Shell_TrayWnd",
    "Shell_SecondaryTrayWnd",
    "Windows.UI.Core.CoreWindow"
}

def is_game_or_fullscreen_active(island_hwnd=None) -> bool:
    """
    Returns True if an exclusive 3D DirectX game is currently running.
    Never mistakes maximized windows (Chrome, VS Code, Antigravity) for games.
    """
    try:
        state = ctypes.c_int()
        # QUNS_RUNNING_D3D_FULL_SCREEN = 3
        if shell32.SHQueryUserNotificationState(ctypes.byref(state)) == 0:
            if state.value == 3:
                return True
    except Exception:
        pass
    return False

class GameDetector(threading.Thread):
    def __init__(self, on_game_state_changed, get_island_hwnd=None):
        super().__init__(daemon=True)
        self.on_game_state_changed = on_game_state_changed
        self.get_island_hwnd = get_island_hwnd
        self.is_gaming = False
        self.running = True

    def run(self):
        while self.running:
            try:
                island_hwnd = self.get_island_hwnd() if self.get_island_hwnd else None
                current_gaming = is_game_or_fullscreen_active(island_hwnd)
                if current_gaming != self.is_gaming:
                    self.is_gaming = current_gaming
                    if self.on_game_state_changed:
                        self.on_game_state_changed(self.is_gaming)
            except Exception as e:
                pass
            time.sleep(1.0)

def start_game_detector(callback, get_island_hwnd=None):
    detector = GameDetector(callback, get_island_hwnd)
    detector.start()
    return detector
