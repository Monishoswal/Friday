"""
Foreground Application Awareness for Friday Desktop AI Agent (Milestone M7)
1. Process name and window metadata only.
2. Slow adaptive check (1.0-1.5s interval, not a fast loop).
3. Suggestions are quiet (non-intrusive notification callbacks).
4. Zero screenshots or OCR on app change.
5. Respects disable switch (app_awareness_enabled) and exclusion list (app_awareness_exclude).
6. Redacts window titles unless explicitly approved (app_awareness_store_titles).
"""
import os
import sys
import time
import threading
from typing import Dict, Any, Optional, List, Callable

import psutil
from config import load_config

# Win32 APIs for lightweight, zero-overhead window query
if sys.platform == "win32":
    import win32gui
    import win32process
else:
    win32gui = None
    win32process = None


class AppAwareness:
    """
    Monitors the foreground window and active application process quietly and efficiently.
    """

    def __init__(self):
        self._lock = threading.RLock()
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._listeners: List[Callable[[Dict[str, Any]], None]] = []

        self._last_hwnd: Optional[int] = None
        self._last_process_name: Optional[str] = None
        self._current_info: Dict[str, Any] = {
            "process_name": "unknown",
            "pid": 0,
            "class_name": "",
            "title": "[No Window]",
            "hwnd": 0,
            "timestamp": 0.0
        }

    def is_enabled(self) -> bool:
        """Checks if app awareness is enabled in configuration."""
        cfg = load_config()
        return bool(cfg.get("app_awareness_enabled", True))

    def get_exclude_list(self) -> List[str]:
        """Returns lowercase list of process names excluded from awareness."""
        cfg = load_config()
        ex = cfg.get("app_awareness_exclude", ["lockapp.exe", "logonui.exe"])
        if isinstance(ex, list):
            return [str(x).strip().lower() for x in ex]
        return ["lockapp.exe", "logonui.exe"]

    def can_store_titles(self) -> bool:
        """Checks if recording explicit window titles is authorized by the user."""
        cfg = load_config()
        return bool(cfg.get("app_awareness_store_titles", False))

    def register_listener(self, callback: Callable[[Dict[str, Any]], None]):
        """Registers a listener for quiet app change notifications."""
        with self._lock:
            if callback not in self._listeners:
                self._listeners.append(callback)

    def unregister_listener(self, callback: Callable[[Dict[str, Any]], None]):
        """Unregisters an app change listener."""
        with self._lock:
            if callback in self._listeners:
                self._listeners.remove(callback)

    def get_foreground_app(self) -> Dict[str, Any]:
        """Returns the current foreground app metadata synchronously."""
        with self._lock:
            return dict(self._current_info)

    def sample_foreground(self) -> Optional[Dict[str, Any]]:
        """
        Samples the current foreground window metadata using native Win32.
        Never captures screenshots or invokes OCR.
        """
        if not self.is_enabled():
            return None

        if sys.platform != "win32" or not win32gui:
            return None

        try:
            hwnd = win32gui.GetForegroundWindow()
            if not hwnd or hwnd == 0:
                return None

            # Get process ID
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            if not pid or pid <= 0:
                return None

            # Get process name
            proc_name = "unknown"
            try:
                proc = psutil.Process(pid)
                proc_name = proc.name()
            except Exception:
                pass

            proc_name_lower = proc_name.lower()
            if proc_name_lower in self.get_exclude_list():
                return None

            # Window Class Name
            class_name = win32gui.GetClassName(hwnd) or ""

            # Window Title (Sanitized / Redacted unless approved)
            raw_title = win32gui.GetWindowText(hwnd) or ""
            store_titles = self.can_store_titles()
            title = raw_title if store_titles else "[Redacted Title]"

            info = {
                "process_name": proc_name,
                "pid": pid,
                "class_name": class_name,
                "title": title,
                "hwnd": hwnd,
                "timestamp": time.time()
            }
            return info
        except Exception:
            return None

    def poll_once(self) -> Optional[Dict[str, Any]]:
        """Checks foreground window and notifies listeners if changed."""
        info = self.sample_foreground()
        if not info:
            return None

        hwnd = info["hwnd"]
        pname = info["process_name"]

        changed = False
        with self._lock:
            if hwnd != self._last_hwnd or pname != self._last_process_name:
                self._last_hwnd = hwnd
                self._last_process_name = pname
                self._current_info = dict(info)
                changed = True
                listeners = list(self._listeners)

        if changed:
            for cb in listeners:
                try:
                    cb(info)
                except Exception:
                    pass

        return info

    def start(self, interval_seconds: float = 1.2):
        """Starts slow adaptive foreground monitoring thread."""
        with self._lock:
            if self._running:
                return
            self._running = True
            self._stop_event.clear()

            def _loop():
                while not self._stop_event.is_set():
                    try:
                        self.poll_once()
                    except Exception:
                        pass
                    # Sleep in small slices to respond cleanly to stop
                    slices = int(interval_seconds * 10)
                    for _ in range(max(1, slices)):
                        if self._stop_event.is_set():
                            break
                        time.sleep(0.1)

            self._thread = threading.Thread(target=_loop, daemon=True, name="AppAwarenessThread")
            self._thread.start()

    def stop(self):
        """Stops foreground monitoring thread."""
        with self._lock:
            self._running = False
            self._stop_event.set()
            if self._thread and self._thread.is_alive():
                self._thread.join(timeout=1.5)
                self._thread = None

    def is_running(self) -> bool:
        """Returns True if the background monitor is running."""
        with self._lock:
            return self._running


# Global singleton
app_awareness = AppAwareness()
