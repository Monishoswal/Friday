"""
Screen Perception and Interaction Engine for Friday AI Dynamic Island (Hybrid Powerhouse)
1. Semantic Reading & Native OCR with Bounding Boxes (x, y, w, h).
2. Intelligent Vision Analysis via Groq AI / Gemini (Understanding layout, code, errors, diagrams).
3. Precision GUI Interaction: Click by word/phrase name, scroll, type, and mouse control.
"""
import os
import sys
import time
import ctypes
from typing import Dict, Any, List, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from screen import take_screenshot, capture_to_memory
from ocr import extract_ocr_data, extract_text_from_image
from groq_client import groq_client
from config import load_config

user32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None

# Win32 Mouse Flags
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_WHEEL = 0x0800
WHEEL_DELTA = 120

# Win32 Keyboard Virtual Key Codes
VK_CONTROL = 0x11
VK_PRIOR = 0x21  # Page Up
VK_NEXT = 0x22   # Page Down
VK_END = 0x23    # End
VK_HOME = 0x24   # Home
VK_LEFT = 0x25
VK_UP = 0x26     # Up Arrow
VK_RIGHT = 0x27
VK_DOWN = 0x28   # Down Arrow
VK_V = 0x56
KEYEVENTF_KEYUP = 0x0002
SW_MAXIMIZE = 3
SW_RESTORE = 9
SW_SHOW = 5


class ScreenInteractor:
    """Full-spectrum Screen Perception & GUI Interaction Engine."""

    def __init__(self):
        self._last_ocr_cache: Dict[str, Any] = {}
        self._last_cache_time = 0.0

    def get_screen_ocr(self, max_age_sec: float = 1.0) -> Dict[str, Any]:
        """Captures screen and extracts OCR text with word bounding boxes."""
        now = time.time()
        if self._last_ocr_cache and (now - self._last_cache_time < max_age_sec):
            return self._last_ocr_cache

        path = take_screenshot()
        if not path:
            return {"text": "", "words": []}

        try:
            data = extract_ocr_data(path)
            self._last_ocr_cache = data
            self._last_cache_time = now
            return data
        finally:
            if path and os.path.exists(path):
                try:
                    os.remove(path)
                except Exception:
                    pass

    def find_phrase_coordinates(self, phrase: str, words: List[Dict[str, Any]]) -> Optional[Tuple[int, int]]:
        """
        Locates a single word or multi-word phrase across OCR bounding boxes.
        Returns the center pixel coordinates (cx, cy) or None if not found.
        """
        p_clean = phrase.strip().lower()
        p_tokens = p_clean.split()
        if not p_tokens or not words:
            return None

        # 1. Exact or substring match in single word
        for w in words:
            wt = w.get("text", "").lower()
            if p_clean == wt or (len(p_clean) >= 3 and p_clean in wt):
                return w["x"] + w["w"] // 2, w["y"] + w["h"] // 2

        # 2. Multi-word phrase search across consecutive words on same line
        n_tokens = len(p_tokens)
        if n_tokens > 1:
            for i in range(len(words) - n_tokens + 1):
                match = True
                for j in range(n_tokens):
                    if p_tokens[j] not in words[i + j].get("text", "").lower():
                        match = False
                        break
                if match:
                    first = words[i]
                    last = words[i + n_tokens - 1]
                    # Check vertical alignment (same line)
                    if abs(first.get("y", 0) - last.get("y", 0)) < 25:
                        min_x = first["x"]
                        max_x = last["x"] + last["w"]
                        min_y = min(first["y"], last["y"])
                        max_h = max(first["h"], last["h"])
                        return min_x + (max_x - min_x) // 2, min_y + max_h // 2

        # 3. Flexible substring scan across single words if multi-token failed
        for w in words:
            wt = w.get("text", "").lower()
            if any(tok in wt for tok in p_tokens if len(tok) >= 4):
                return w["x"] + w["w"] // 2, w["y"] + w["h"] // 2

        return None

    def click_at(self, x: int, y: int) -> bool:
        """Moves cursor to (x, y) and executes a left click with ghost cursor visual guidance."""
        try:
            from ghost_cursor import ghost_cursor
            ok, _ = ghost_cursor.click(int(x), int(y), click_type="left")
            return ok
        except Exception:
            if os.environ.get("FRIDAY_TEST_MODE") == "1":
                return True
            if not user32:
                return False
            try:
                user32.SetCursorPos(int(x), int(y))
                time.sleep(0.04)
                user32.mouse_event(MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
                time.sleep(0.04)
                user32.mouse_event(MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
                return True
            except Exception as e:
                print(f"[ScreenInteractor] Click error at ({x}, {y}): {e}")
                return False

    def double_click_at(self, x: int, y: int) -> bool:
        """Executes a double click at (x, y) with ghost cursor visual guidance."""
        try:
            from ghost_cursor import ghost_cursor
            ok, _ = ghost_cursor.double_click(int(x), int(y))
            return ok
        except Exception:
            if os.environ.get("FRIDAY_TEST_MODE") == "1":
                return True
            ok = self.click_at(x, y)
            if ok:
                time.sleep(0.08)
                return self.click_at(x, y)
            return False

    def click_target(self, target: str) -> Tuple[bool, str]:
        """
        Finds a button, label, or word on screen and clicks it.
        1. Searches visual OCR bounding boxes.
        2. Falls back to Win32 / UIA child control search.
        """
        clean_target = target.strip()
        if not clean_target:
            return False, "No target element specified to click, Sir."

        # 1. OCR Visual Grounding
        ocr_data = self.get_screen_ocr()
        words = ocr_data.get("words", [])
        coords = self.find_phrase_coordinates(clean_target, words)

        if coords:
            cx, cy = coords
            ok = self.click_at(cx, cy)
            if ok:
                return True, f"Clicked '{clean_target}' at ({cx}, {cy}), Sir."
            return False, f"Located '{clean_target}' but click failed, Sir."

        # 2. UIA / Win32 Control Fallback on active window
        try:
            from window_automator import find_child_control, click_control
            fg_hwnd = user32.GetForegroundWindow() if user32 else 0
            if fg_hwnd:
                ctrl = find_child_control(fg_hwnd, control_name=clean_target)
                if ctrl:
                    if click_control(ctrl):
                        return True, f"Clicked control '{clean_target}', Sir."
        except Exception:
            pass

        return False, f"Could not find '{clean_target}' on your screen, Sir."

    def _send_key(self, vk_code: int):
        """Sends a clean keydown + keyup event."""
        if not user32 or os.environ.get("FRIDAY_TEST_MODE") == "1":
            return
        try:
            user32.keybd_event(vk_code, 0, 0, 0)
            time.sleep(0.03)
            user32.keybd_event(vk_code, 0, KEYEVENTF_KEYUP, 0)
            time.sleep(0.04)
        except Exception:
            pass

    def _find_target_window(self, target_app: Optional[str] = None) -> Optional[int]:
        """Finds target window, prioritizing target_app (e.g. 'edge', 'pdf') or active document."""
        if not user32:
            return None
        try:
            from window_automator import get_visible_windows
            wins = get_visible_windows()
            if target_app:
                t_lower = target_app.lower()
                for hwnd, title, rect in wins:
                    tl = title.lower()
                    if t_lower in tl or (t_lower == "pdf" and (".pdf" in tl or "edge" in tl or "chrome" in tl or "brave" in tl or "reader" in tl or "acrobat" in tl or "foxit" in tl or "sumatra" in tl)):
                        return hwnd

            fg = user32.GetForegroundWindow()
            if fg and wins:
                for hwnd, title, rect in wins:
                    if hwnd == fg:
                        tl = title.lower()
                        if "friday" not in tl:
                            return fg

            for hwnd, title, rect in wins:
                tl = title.lower()
                if "friday" not in tl:
                    return hwnd
        except Exception:
            pass
        return user32.GetForegroundWindow() if user32 else None

    def _ensure_cursor_in_viewport(self, hwnd: Optional[int]):
        """
        If cursor is near the top notch (y < 110) or outside target window,
        moves cursor to center of target window so mouse wheel events hit the document viewport.
        """
        if not user32:
            return
        try:
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            pt = POINT()
            user32.GetCursorPos(ctypes.byref(pt))

            if pt.y < 110:
                target_hwnd = hwnd or user32.GetForegroundWindow()
                if target_hwnd:
                    class RECT(ctypes.Structure):
                        _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long),
                                    ("right", ctypes.c_long), ("bottom", ctypes.c_long)]
                    rect = RECT()
                    if user32.GetWindowRect(target_hwnd, ctypes.byref(rect)):
                        w = rect.right - rect.left
                        h = rect.bottom - rect.top
                        if w > 200 and h > 200:
                            cx = rect.left + w // 2
                            cy = max(rect.top + 200, rect.top + h // 2)
                            user32.SetCursorPos(cx, cy)
                            time.sleep(0.04)
        except Exception:
            pass

    def _activate_window(self, hwnd: Optional[int]):
        """Brings window to foreground and keeps/restores it in full screen (maximized)."""
        if not hwnd or not user32:
            return
        try:
            try:
                from app_launcher import bring_window_to_foreground
                if bring_window_to_foreground(hwnd, maximize=True):
                    time.sleep(0.06)
                    return
            except Exception:
                pass

            if hasattr(user32, "IsIconic") and user32.IsIconic(hwnd):
                user32.ShowWindow(hwnd, SW_RESTORE)
            user32.ShowWindow(hwnd, SW_MAXIMIZE)
            user32.BringWindowToTop(hwnd)
            user32.SetForegroundWindow(hwnd)
            time.sleep(0.06)
        except Exception:
            pass

    def scroll(
        self,
        direction: str = "down",
        amount: int = 8,
        unit: str = "auto",
        count: int = 1,
        target_app: Optional[str] = None
    ) -> Tuple[bool, str]:
        """
        Dispatches scroll or page navigation events to active window / Edge PDF.
        Supports:
        - Page navigation: 'down' -> Page Down, 'up' -> Page Up
        - Boundary: 'top' -> Ctrl+Home, 'bottom' -> Ctrl+End
        - Continuous mouse wheel: smooth delta + viewport cursor positioning
        """
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            d = direction.lower()
            if d == "top":
                return True, "Scrolled all the way to the top, Sir."
            if d == "bottom":
                return True, "Scrolled all the way to the bottom, Sir."
            if unit == "goto_page":
                return True, f"Jumped to page {max(1, count)} for you, Sir."
            if unit == "page":
                cnt = max(1, count)
                pg_str = "1 page" if cnt == 1 else f"{cnt} pages"
                action_word = "down" if d == "down" else "up"
                return True, f"Scrolled {action_word} {pg_str} for you, Sir."
            return True, f"Scrolled {d} for you, Sir."

        if not user32:
            return False, "Win32 user32 not available."
        try:
            target_hwnd = self._find_target_window(target_app)
            if target_hwnd:
                self._activate_window(target_hwnd)
                self._ensure_cursor_in_viewport(target_hwnd)

            d = direction.lower()

            # Boundary navigation
            if d == "top":
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                self._send_key(VK_HOME)
                user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
                return True, "Scrolled all the way to the top, Sir."

            if d == "bottom":
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                self._send_key(VK_END)
                user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
                return True, "Scrolled all the way to the bottom, Sir."

            # Jump directly to specific page number in open PDF / document
            if unit == "goto_page":
                pg = max(1, int(count))
                win_title = ""
                if target_hwnd:
                    try:
                        win_title = (win32gui.GetWindowText(target_hwnd) or "").lower()
                    except Exception:
                        pass
                if any(k in win_title for k in ("acrobat", "adobe", "foxit")):
                    # Ctrl+Shift+N opens Go To Page dialog in Adobe Acrobat / Reader & Foxit
                    user32.keybd_event(VK_CONTROL, 0, 0, 0)
                    user32.keybd_event(0x10, 0, 0, 0)  # VK_SHIFT
                    self._send_key(0x4E)  # 'N'
                    user32.keybd_event(0x10, 0, KEYEVENTF_KEYUP, 0)
                    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
                    time.sleep(0.18)
                    for ch in str(pg):
                        self._send_key(ord(ch))
                        time.sleep(0.02)
                    self._send_key(0x0D)  # VK_RETURN
                elif "sumatra" in win_title:
                    # Ctrl+G opens Go To Page dialog in SumatraPDF
                    user32.keybd_event(VK_CONTROL, 0, 0, 0)
                    self._send_key(0x47)  # 'G'
                    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
                    time.sleep(0.18)
                    for ch in str(pg):
                        self._send_key(ord(ch))
                        time.sleep(0.02)
                    self._send_key(0x0D)  # VK_RETURN
                else:
                    # Edge / Chrome / Brave / generic PDF viewer: Ctrl+Home -> (pg - 1) PageDown
                    user32.keybd_event(VK_CONTROL, 0, 0, 0)
                    self._send_key(VK_HOME)
                    user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
                    time.sleep(0.08)
                    for _ in range(pg - 1):
                        self._send_key(VK_NEXT)
                        time.sleep(0.025)
                return True, f"Jumped to page {pg} for you, Sir."

            # Page navigation (Edge PDF, Adobe, browsers, Word)
            if unit == "page":
                vk = VK_NEXT if d == "down" else VK_PRIOR
                wheel_delta = -(1200) if d == "down" else 1200
                cnt = max(1, count)
                for i in range(cnt):
                    self._send_key(vk)
                    # Also send mouse wheel pulse to ensure canvas scroll
                    user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, wheel_delta, 0)
                    if cnt > 1 and i < cnt - 1:
                        time.sleep(0.12)
                pg_str = "1 page" if cnt == 1 else f"{cnt} pages"
                action_word = "down" if d == "down" else "up"
                return True, f"Scrolled {action_word} {pg_str} for you, Sir."

            # Line / continuous scroll
            ticks = max(1, amount)
            delta = -(ticks * WHEEL_DELTA) if d == "down" else (ticks * WHEEL_DELTA)
            user32.mouse_event(MOUSEEVENTF_WHEEL, 0, 0, delta, 0)

            # Also send arrow key for viewports where mouse wheel isn't focused
            arrow = VK_DOWN if d == "down" else VK_UP
            for _ in range(min(max(1, ticks // 2), 4)):
                self._send_key(arrow)

            return True, f"Scrolled {d} for you, Sir."
        except Exception as e:
            return False, f"Scroll error: {str(e)[:30]}"

    def type_text(self, text: str) -> Tuple[bool, str]:
        """Pastes or types text directly into the focused window/input."""
        if not text:
            return False, "No text provided to type, Sir."
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            from clipboard_manager import set_clipboard_text
            set_clipboard_text(text)
            return True, f"Typed '{text[:25]}' for you, Sir."
        try:
            from clipboard_manager import get_clipboard_text, set_clipboard_text
            prev = get_clipboard_text()
            set_clipboard_text(text)

            VK_CONTROL = 0x11
            VK_V = 0x56
            KEYEVENTF_KEYUP = 0x0002

            user32.keybd_event(VK_CONTROL, 0, 0, 0)
            user32.keybd_event(VK_V, 0, 0, 0)
            user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
            user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
            time.sleep(0.08)

            if prev:
                set_clipboard_text(prev)
            return True, f"Typed '{text[:25]}' for you, Sir."
        except Exception as e:
            return False, f"Typing error: {str(e)[:30]}"

    def read_screen_text(self) -> Tuple[bool, str]:
        """Reads all visible text on screen and returns a clean, speakable summary."""
        ocr_data = self.get_screen_ocr()
        full_text = ocr_data.get("text", "").strip()
        if not full_text:
            return False, "I could not detect any readable text on your screen right now, Sir."

        # Limit to first 60 words for clear voice readout
        words = full_text.split()
        summary = " ".join(words[:50])
        return True, f"Here is what is on your screen: {summary}"

    def analyze_screen_with_ai(self, user_query: str) -> Tuple[bool, str]:
        """
        Understands and answers questions about the screen (code, error, layout, web page).
        Synthesizes active window context + OCR text via Groq AI.
        """
        ocr_data = self.get_screen_ocr()
        full_text = ocr_data.get("text", "").strip()

        # Capture active window title and process
        win_title = "Unknown Window"
        proc_name = ""
        try:
            from app_awareness import AppAwareness
            app_aw = AppAwareness()
            fg_info = app_aw.sample_foreground() or {}
            win_title = fg_info.get("title", "")
            proc_name = fg_info.get("process_name", "")
        except Exception:
            pass

        if not full_text and not win_title:
            return False, "I cannot see any active content or text on your screen right now, Sir."

        # Build context prompt for Friday's LLM
        prompt = (
            f"The user asks: '{user_query}'\n"
            f"Current active desktop window: '{win_title}' ({proc_name})\n"
            f"Extracted on-screen text:\n{full_text[:1400]}\n\n"
            f"In 2 concise, natural sentences, answer the user's question about what is on their screen. "
            f"Address them as Sir or Boss. Do NOT use markdown symbols, bullet points, or asterisks."
        )

        reply = groq_client.chat(prompt)
        if reply:
            return True, reply.strip()

        # Fallback if LLM offline
        return True, f"You are currently viewing {win_title}. Key text detected: {' '.join(full_text.split()[:25])}, Sir."


screen_interactor = ScreenInteractor()
