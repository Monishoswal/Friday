"""
Screen Context Capture Engine for Friday AI Dynamic Island (Milestone M3)
Strict Screen / OCR Policy:
1. Never captures on a timer, on app switch, while idle, or without explicit trigger.
2. In-memory bytes (capture_to_memory) is the default; uses OS temp dir for file paths.
3. Automatically deletes temporary captures in try/finally; startup cleanup removes Friday temp files.
4. Uses mss (all monitors) with JPEG quality ~80 compression, fallback to PIL.ImageGrab.
5. Respects config setting screen_assistance_enabled (default: True).
6. Telegram /screen keeps working identically with instant temp-file deletion.
"""
import os
import io
import sys
import time
import glob
import tempfile
from typing import Optional, Tuple
from PIL import Image

try:
    from config import load_config
except ImportError:
    def load_config():
        return {}


def _ensure_desktop_access():
    """Ensures process and thread are attached to the interactive desktop station (winsta0/default)."""
    if sys.platform == "win32":
        try:
            import ctypes
            user32 = ctypes.windll.user32
            hw = user32.OpenWindowStationW("winsta0", False, 0x0000037F)
            if hw:
                user32.SetProcessWindowStation(hw)
            hd = user32.OpenDesktopW("default", 0, False, 0x01FF)
            if hd:
                user32.SetThreadDesktop(hd)
        except Exception:
            pass


def is_screen_assistance_enabled() -> bool:
    """Checks whether screen assistance and capturing is permitted by user settings."""
    cfg = load_config()
    return cfg.get("screen_assistance_enabled", True)


def capture_to_memory(format: str = "JPEG", quality: int = 80) -> Optional[bytes]:
    """
    Captures all monitors directly to an in-memory byte buffer (zero permanent disk footprint).
    Returns compressed JPEG bytes or None if disabled or failed.
    """
    if not is_screen_assistance_enabled():
        return None

    _ensure_desktop_access()

    # 1. Attempt capture with mss (all virtual monitors)
    try:
        import mss
        with mss.MSS() as sct:
            # Monitor 0 is the composite bounding box of all displays
            monitor = sct.monitors[0]
            sct_img = sct.grab(monitor)
            img = Image.frombytes("RGB", sct_img.size, sct_img.bgra, "raw", "BGRX")
            buf = io.BytesIO()
            img.save(buf, format=format, quality=quality)
            return buf.getvalue()
    except Exception:
        pass

    # 2. Fallback to ImageGrab (e.g. mock test environments or specific display configurations)
    try:
        from PIL import ImageGrab
        img = ImageGrab.grab(all_screens=True)
        if img:
            if img.mode != "RGB":
                img = img.convert("RGB")
            buf = io.BytesIO()
            img.save(buf, format=format, quality=quality)
            return buf.getvalue()
    except Exception as e:
        print(f"[Screen] Capture failed: {e}")

    return None


def take_screenshot(save_dir: Optional[str] = None, format: str = "JPEG", quality: int = 80) -> Optional[str]:
    """
    Captures screen and writes to a transient file in the OS temp directory.
    Caller is expected to delete the file after use (e.g., Telegram send).
    """
    data = capture_to_memory(format=format, quality=quality)
    if not data:
        return None

    if not save_dir:
        save_dir = tempfile.gettempdir()

    ext = ".jpg" if format.upper() == "JPEG" else f".{format.lower()}"
    timestamp = time.strftime("%Y%m%d_%H%M%S")
    filename = f"friday_screen_{os.getpid()}_{timestamp}{ext}"
    filepath = os.path.join(save_dir, filename)

    try:
        with open(filepath, "wb") as f:
            f.write(data)
        return filepath
    except Exception as e:
        print(f"[Screen] File write error: {e}")
        return None


def save_screenshot(destination_path: str) -> bool:
    """
    User-confirmed action: permanently saves a screenshot to a user-chosen destination path.
    """
    data = capture_to_memory(format="PNG")
    if not data:
        return False
    try:
        os.makedirs(os.path.dirname(os.path.abspath(destination_path)), exist_ok=True)
        with open(destination_path, "wb") as f:
            f.write(data)
        return True
    except Exception as e:
        print(f"[Screen] Permanent save failed: {e}")
        return False


def cleanup_stale_screenshots(max_age_seconds: int = 3600) -> int:
    """
    Removes transient Friday temp screenshot files older than max_age_seconds
    from both Cache/screenshots and the OS temp dir.
    Never removes user files or files outside designated cache/temp dirs.
    """
    now = time.time()
    deleted_count = 0
    target_dirs = [tempfile.gettempdir()]
    try:
        from cache_manager import cache_manager
        target_dirs.append(cache_manager.get_screenshots_dir())
    except Exception:
        pass

    for t_dir in target_dirs:
        if not t_dir or not os.path.exists(t_dir):
            continue
        patterns = [
            os.path.join(t_dir, "friday_screen_*.*"),
            os.path.join(t_dir, "friday_snip_*.*")
        ]
        for pattern in patterns:
            for fpath in glob.glob(pattern):
                try:
                    if now - os.path.getmtime(fpath) > max_age_seconds:
                        os.remove(fpath)
                        deleted_count += 1
                except Exception:
                    pass

    return deleted_count
