"""
Global pytest configuration and fixtures for Friday test suite.
Completely isolates test execution from BruceB's host environment:
1. Universal FRIDAY_TEST_MODE=1 flag set across the entire test session.
2. Hardware cursor & mouse event isolation (zero cursor jump, zero click interception).
3. Synthetic keyboard event neutralization (zero typing into user's focused editor/browser).
4. In-memory virtual clipboard sandbox (zero host clipboard wipe/override).
5. Audio and speech hardware suppression (zero speaker chimes/beeps, zero mic stream creation).
6. Headless Tkinter window suppression (zero focus stealing, zero screen popups).
7. Production audit log and database isolation.
"""
import os
import sys
import ctypes
import tempfile
import pytest

# Enforce test mode immediately before any Friday module imports
os.environ["FRIDAY_TEST_MODE"] = "1"

# Ensure Friday App directory is in sys.path and is current working directory
root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
app_dir = os.path.join(root_dir, "App")
if app_dir not in sys.path:
    sys.path.insert(0, app_dir)

if os.path.exists(app_dir):
    os.chdir(app_dir)


@pytest.fixture(autouse=True)
def zero_interference_test_sandbox(monkeypatch, tmp_path):
    """
    Autouse fixture applied to every test to guarantee 100% zero interference
    with the user's ongoing desktop activities.
    """
    # 1. Enforce universal test mode
    monkeypatch.setenv("FRIDAY_TEST_MODE", "1")

    # 2. Isolate audit log to transient directory
    temp_audit_file = str(tmp_path / "temp_test_audit.log")
    monkeypatch.setenv("FRIDAY_AUDIT_PATH", temp_audit_file)
    try:
        import audit
        audit.AUDIT_LOG_PATH = temp_audit_file
        audit.audit_logger.log_path = temp_audit_file
        audit.audit_logger._last_hash = audit.GENESIS_PREV_HASH
    except ImportError:
        pass

    # 3. Virtualize clipboard in memory
    try:
        import clipboard_manager
        clipboard_manager._VIRTUAL_TEST_CLIPBOARD = ""
    except ImportError:
        pass

    # 4. Neutralize physical Win32 mouse, keyboard, and window-focus injections
    if sys.platform == "win32":
        try:
            u32 = ctypes.windll.user32
            monkeypatch.setattr(u32, "keybd_event", lambda *a, **kw: 0)
            monkeypatch.setattr(u32, "SetCursorPos", lambda x, y: 1)
            monkeypatch.setattr(u32, "mouse_event", lambda *a, **kw: 0)
            monkeypatch.setattr(u32, "SetForegroundWindow", lambda *a, **kw: 1)
            monkeypatch.setattr(u32, "ShowWindow", lambda *a, **kw: 1)
            monkeypatch.setattr(u32, "SetWindowPos", lambda *a, **kw: 1)
            monkeypatch.setattr(u32, "SendInput", lambda *a, **kw: 0)
        except Exception:
            pass

    # 5. Neutralize pyautogui hardware actions
    try:
        import pyautogui
        monkeypatch.setattr(pyautogui, "moveTo", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "moveRel", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "click", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "doubleClick", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "rightClick", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "mouseDown", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "mouseUp", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "scroll", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "typewrite", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "press", lambda *a, **kw: None)
        monkeypatch.setattr(pyautogui, "hotkey", lambda *a, **kw: None)
    except ImportError:
        pass

    # 6. Neutralize winsound speaker alerts
    try:
        import winsound
        monkeypatch.setattr(winsound, "Beep", lambda *a, **kw: None)
        monkeypatch.setattr(winsound, "PlaySound", lambda *a, **kw: None)
        monkeypatch.setattr(winsound, "MessageBeep", lambda *a, **kw: None)
    except ImportError:
        pass

    # 7. Suppress Tkinter visible window popups, topmost, and focus stealing
    try:
        import tkinter as tk
        orig_tk_init = tk.Tk.__init__
        orig_top_init = tk.Toplevel.__init__

        def _headless_tk_init(self, *a, **kw):
            orig_tk_init(self, *a, **kw)
            try:
                self.withdraw()
            except Exception:
                pass

        def _headless_top_init(self, *a, **kw):
            orig_top_init(self, *a, **kw)
            try:
                self.withdraw()
            except Exception:
                pass

        monkeypatch.setattr(tk.Tk, "__init__", _headless_tk_init)
        monkeypatch.setattr(tk.Toplevel, "__init__", _headless_top_init)
        monkeypatch.setattr(tk.Tk, "deiconify", lambda self: None)
        monkeypatch.setattr(tk.Toplevel, "deiconify", lambda self: None)
        monkeypatch.setattr(tk.Tk, "focus_force", lambda self: None)
        monkeypatch.setattr(tk.Tk, "focus_set", lambda self: None)
        monkeypatch.setattr(tk.Tk, "lift", lambda self, *a: None)
        monkeypatch.setattr(tk.Toplevel, "focus_force", lambda self: None)
        monkeypatch.setattr(tk.Toplevel, "focus_set", lambda self: None)
        monkeypatch.setattr(tk.Toplevel, "lift", lambda self, *a: None)
    except Exception:
        pass

    # 8. Block external browser/app launches and speaker TTS during tests
    try:
        import webbrowser
        monkeypatch.setattr(webbrowser, "open", lambda *a, **kw: True)
        monkeypatch.setattr(webbrowser, "open_new", lambda *a, **kw: True)
        monkeypatch.setattr(webbrowser, "open_new_tab", lambda *a, **kw: True)
    except Exception:
        pass
    if hasattr(os, "startfile"):
        monkeypatch.setattr(os, "startfile", lambda *a, **kw: None)

    # 9. Block hardware volume & focus-profile OS toggles during tests
    try:
        import routines
        monkeypatch.setattr(routines, "set_master_volume_scalar", lambda *a, **kw: True)
    except Exception:
        pass

    yield
