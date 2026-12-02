"""
Window Context Inspector (Inspired by TwoCode)
Allows clicking a crosshair or selecting any window on desktop to capture it and query Antigravity.
"""
import os
import time
import ctypes
import tkinter as tk
from PIL import ImageGrab

user32 = ctypes.windll.user32
from ctypes import wintypes
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetAncestor.argtypes = [wintypes.HWND, ctypes.c_uint]
user32.GetAncestor.restype = wintypes.HWND
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, ctypes.c_wchar_p, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetWindowRect.restype = wintypes.BOOL

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

def get_window_at_point(x, y):
    """Returns (hwnd, title, bbox) for the window under point (x, y)."""
    pt = ctypes.wintypes.POINT(x, y)
    hwnd = user32.WindowFromPoint(pt)
    if not hwnd:
        return None, None, None

    # Get root ancestor window
    GA_ROOT = 2
    root_hwnd = user32.GetAncestor(hwnd, GA_ROOT)
    if root_hwnd:
        hwnd = root_hwnd

    # Window title
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    title = buf.value or "Active Desktop Window"

    # Window bounding box
    rect = ctypes.wintypes.RECT()
    user32.GetWindowRect(hwnd, ctypes.byref(rect))
    bbox = (rect.left, rect.top, rect.right, rect.bottom)
    
    return hwnd, title, bbox

def capture_target_window(bbox, title):
    """Captures the screenshot of target window bbox and saves it."""
    try:
        # Validate bbox
        if bbox[2] <= bbox[0] or bbox[3] <= bbox[1]:
            img = ImageGrab.grab()
        else:
            img = ImageGrab.grab(bbox=bbox)

        import tempfile
        filename = f"friday_target_{os.getpid()}_{int(time.time() * 1000)}.png"
        filepath = os.path.join(tempfile.gettempdir(), filename)
        img.save(filepath, "PNG")
        return filepath
    except Exception as e:
        print(f"Capture window failed: {e}")
        return None

class CrosshairPicker(tk.Toplevel):
    """Full-screen transparent crosshair overlay to pick any target desktop window."""
    def __init__(self, on_selected_callback):
        super().__init__()
        self.on_selected_callback = on_selected_callback
        
        self.overrideredirect(True)
        self.wm_attributes("-topmost", True)
        self.wm_attributes("-alpha", 0.25)
        self.config(bg="#38bdf8", cursor="crosshair")

        sw = self.winfo_screenwidth()
        sh = self.winfo_screenheight()
        self.geometry(f"{sw}x{sh}+0+0")

        self.bind("<Button-1>", self._on_click)
        self.bind("<Escape>", lambda e: self.destroy())

    def _on_click(self, event):
        x = event.x_root
        y = event.y_root
        self.destroy()
        hwnd, title, bbox = get_window_at_point(x, y)
        if title:
            path = capture_target_window(bbox, title)
            if self.on_selected_callback:
                self.on_selected_callback(title, path)
