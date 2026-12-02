"""
Global Hotkey Manager for Windows
Handles system-wide hotkeys with dynamic live re-registration:
1. Prompt / Voice Mode hotkey (Default: Ctrl+Shift+Space)
2. Toggle Visibility hotkey (Default: Ctrl+Shift+H)
"""
import ctypes
from ctypes import wintypes
import threading
import re
from typing import Tuple, Optional

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.TranslateMessage.restype = wintypes.BOOL
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.restype = ctypes.c_longlong
kernel32.GetCurrentThreadId.restype = wintypes.DWORD

# Win32 Modifier Flags
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008
MOD_NOREPEAT = 0x4000

# Virtual Key Codes
VK_MAP = {
    "space": 0x20,
    "tab": 0x09,
    "enter": 0x0D,
    "return": 0x0D,
    "esc": 0x1B,
    "escape": 0x1B,
    "backtick": 0xC0,
    "`": 0xC0,
    "~": 0xC0,
    "tilde": 0xC0,
    "-": 0xBD,
    "minus": 0xBD,
    "=": 0xBB,
    "+": 0xBB,
    "plus": 0xBB,
    "[": 0xDB,
    "]": 0xDD,
    ";": 0xBA,
    "'": 0xDE,
    ",": 0xBC,
    ".": 0xBE,
    "/": 0xBF,
    "\\": 0xDC,
}
# Add A-Z
for c in range(ord('A'), ord('Z') + 1):
    VK_MAP[chr(c).lower()] = c
# Add 0-9
for n in range(ord('0'), ord('9') + 1):
    VK_MAP[chr(n)] = n
# Add F1-F12
for f in range(1, 13):
    VK_MAP[f"f{f}"] = 0x70 + (f - 1)

HOTKEY_ID_PROMPT = 1
HOTKEY_ID_TOGGLE = 2
HOTKEY_ID_STOP = 3
HOTKEY_ID_AURA = 4
HOTKEY_ID_PALETTE = 5
WM_USER_UPDATE_HOTKEYS = 0x0400 + 1

def parse_hotkey_string(hk_str: str) -> Optional[Tuple[int, int]]:
    """
    Parses a string like 'Ctrl+Shift+Space' or 'Alt+`' into (modifiers, vk_code).
    """
    parts = [p.strip().lower() for p in re.split(r"[+_-]", hk_str) if p.strip()]
    if not parts:
        return None

    mods = 0
    key = None
    for p in parts:
        if p in ("ctrl", "control"):
            mods |= MOD_CONTROL
        elif p == "shift":
            mods |= MOD_SHIFT
        elif p == "alt":
            mods |= MOD_ALT
        elif p in ("win", "windows", "super"):
            mods |= MOD_WIN
        else:
            key = p

    if not key or key not in VK_MAP:
        return None

    return (mods, VK_MAP[key])

class GlobalHotkeyManager(threading.Thread):
    def __init__(self, on_prompt_hotkey, on_toggle_visibility=None, on_stop_hotkey=None, on_aura_hotkey=None, on_palette_hotkey=None,
                 initial_prompt="Ctrl+Shift+Space", initial_toggle="Ctrl+Shift+H", initial_stop="Ctrl+Shift+S", initial_aura="Ctrl+Shift+A", initial_palette="Ctrl+Shift+P"):
        super().__init__(daemon=True)
        self.on_prompt_hotkey = on_prompt_hotkey
        self.on_toggle_visibility = on_toggle_visibility
        self.on_stop_hotkey = on_stop_hotkey
        self.on_aura_hotkey = on_aura_hotkey
        self.on_palette_hotkey = on_palette_hotkey
        self.prompt_hotkey_str = initial_prompt
        self.toggle_hotkey_str = initial_toggle
        self.stop_hotkey_str = initial_stop
        self.aura_hotkey_str = initial_aura
        self.palette_hotkey_str = initial_palette
        self.thread_id = None
        self.ready_event = threading.Event()
        self.running = True

    def run(self):
        self.thread_id = kernel32.GetCurrentThreadId()
        self._register_current_hotkeys()
        self.ready_event.set()

        msg = wintypes.MSG()
        while self.running:
            res = user32.GetMessageW(ctypes.byref(msg), 0, 0, 0)
            if res <= 0:
                break

            if msg.message == WM_USER_UPDATE_HOTKEYS:
                self._register_current_hotkeys()

            elif msg.message == 0x0312:  # WM_HOTKEY
                hk_id = msg.wParam
                try:
                    if hk_id == HOTKEY_ID_PROMPT and self.on_prompt_hotkey:
                        self.on_prompt_hotkey()
                    elif hk_id == HOTKEY_ID_TOGGLE and self.on_toggle_visibility:
                        self.on_toggle_visibility()
                    elif hk_id == HOTKEY_ID_STOP and self.on_stop_hotkey:
                        self.on_stop_hotkey()
                    elif hk_id == HOTKEY_ID_AURA and self.on_aura_hotkey:
                        self.on_aura_hotkey()
                    elif hk_id == HOTKEY_ID_PALETTE and self.on_palette_hotkey:
                        self.on_palette_hotkey()
                except Exception as e:
                    print(f"Hotkey callback error: {e}")

            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))

        self._unregister_all()

    def _register_current_hotkeys(self):
        self._unregister_all()

        p_parsed = parse_hotkey_string(self.prompt_hotkey_str)
        if p_parsed:
            mods, vk = p_parsed
            user32.RegisterHotKey(0, HOTKEY_ID_PROMPT, mods, vk)

        t_parsed = parse_hotkey_string(self.toggle_hotkey_str)
        if t_parsed:
            mods, vk = t_parsed
            user32.RegisterHotKey(0, HOTKEY_ID_TOGGLE, mods, vk)

        s_parsed = parse_hotkey_string(self.stop_hotkey_str)
        if s_parsed:
            mods, vk = s_parsed
            user32.RegisterHotKey(0, HOTKEY_ID_STOP, mods, vk)

        a_parsed = parse_hotkey_string(self.aura_hotkey_str)
        if a_parsed:
            mods, vk = a_parsed
            user32.RegisterHotKey(0, HOTKEY_ID_AURA, mods, vk)

        pal_parsed = parse_hotkey_string(self.palette_hotkey_str)
        if pal_parsed:
            mods, vk = pal_parsed
            user32.RegisterHotKey(0, HOTKEY_ID_PALETTE, mods, vk)

    def _unregister_all(self):
        user32.UnregisterHotKey(0, HOTKEY_ID_PROMPT)
        user32.UnregisterHotKey(0, HOTKEY_ID_TOGGLE)
        user32.UnregisterHotKey(0, HOTKEY_ID_STOP)
        user32.UnregisterHotKey(0, HOTKEY_ID_AURA)
        user32.UnregisterHotKey(0, HOTKEY_ID_PALETTE)

    def update_hotkeys(self, prompt_str: Optional[str] = None, toggle_str: Optional[str] = None, stop_str: Optional[str] = None, aura_str: Optional[str] = None, palette_str: Optional[str] = None) -> bool:
        """
        Dynamically updates the active hotkeys on the fly across Windows.
        """
        changed = False
        if prompt_str and parse_hotkey_string(prompt_str):
            self.prompt_hotkey_str = prompt_str
            changed = True
        if toggle_str and parse_hotkey_string(toggle_str):
            self.toggle_hotkey_str = toggle_str
            changed = True
        if stop_str and parse_hotkey_string(stop_str):
            self.stop_hotkey_str = stop_str
            changed = True
        if aura_str and parse_hotkey_string(aura_str):
            self.aura_hotkey_str = aura_str
            changed = True
        if palette_str and parse_hotkey_string(palette_str):
            self.palette_hotkey_str = palette_str
            changed = True

        if changed and self.thread_id:
            user32.PostThreadMessageW(self.thread_id, WM_USER_UPDATE_HOTKEYS, 0, 0)
            return True
        return False

# Global instance pointer
hotkey_manager: Optional[GlobalHotkeyManager] = None

def start_hotkey_listener(on_prompt_hotkey, on_toggle_visibility=None, on_stop_hotkey=None, on_aura_hotkey=None, on_palette_hotkey=None,
                          initial_prompt="Ctrl+Shift+Space", initial_toggle="Ctrl+Shift+H", initial_stop="Ctrl+Shift+S", initial_aura="Ctrl+Shift+A", initial_palette="Ctrl+Shift+P"):
    global hotkey_manager
    hotkey_manager = GlobalHotkeyManager(on_prompt_hotkey, on_toggle_visibility, on_stop_hotkey, on_aura_hotkey, on_palette_hotkey,
                                         initial_prompt, initial_toggle, initial_stop, initial_aura, initial_palette)
    hotkey_manager.start()
    hotkey_manager.ready_event.wait(timeout=2.0)
    return hotkey_manager
