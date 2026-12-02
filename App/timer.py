"""
Dynamic Island Pomodoro & Focus Timer
Manages countdown sessions with ambient progress bar, custom durations, and zero sound.
"""
import time
import threading
import re
from typing import Optional


def parse_duration(text: str) -> Optional[int]:
    """
    Parses a human-readable duration string into total seconds.
    Supports formats like:
      - '25m', '25 min', '25 minutes'
      - '30s', '45 seconds', '90 sec'
      - '1h', '2 hours', '1.5h', '1h 30m', '1 hour 15 mins'
      - '10:30' (mm:ss), '1:15:00' (hh:mm:ss)
      - '20' (bare integer defaults to minutes)
    Returns total seconds as an int, or None if unparseable or <= 0.
    """
    if not text:
        return None
    raw = text.strip().lower()

    # Strip prefixes like "timer", "set timer for", "custom timer for", etc.
    raw = re.sub(
        r"^(?:set\s+(?:a\s+)?timer\s+(?:for\s+)?|start\s+(?:a\s+)?timer\s+(?:for\s+)?|custom\s+timer\s+(?:for\s+)?|timer\s+(?:for\s+)?)",
        "",
        raw
    ).strip()

    # Format: HH:MM:SS or MM:SS
    if ":" in raw:
        parts = raw.split(":")
        try:
            if len(parts) == 2:
                m, s = int(parts[0]), int(parts[1])
                return m * 60 + s
            elif len(parts) == 3:
                h, m, s = int(parts[0]), int(parts[1]), int(parts[2])
                return h * 3600 + m * 60 + s
        except ValueError:
            pass

    # Decimal hours like "1.5h" or "1.5 hours"
    dec_h_match = re.match(r"^(\d+(?:\.\d+)?)\s*(?:h|hr|hrs|hours?)$", raw)
    if dec_h_match:
        try:
            hours = float(dec_h_match.group(1))
            return int(hours * 3600)
        except ValueError:
            pass

    # Decimal minutes like "2.5m" or "2.5 mins"
    dec_m_match = re.match(r"^(\d+(?:\.\d+)?)\s*(?:m|min|mins|minutes?)$", raw)
    if dec_m_match:
        try:
            mins = float(dec_m_match.group(1))
            return int(mins * 60)
        except ValueError:
            pass

    # Mixed formats: e.g. "1h 30m", "1 hour 20 minutes 30 seconds"
    total_sec = 0
    matched_any = False

    h_match = re.search(r"(\d+)\s*(?:h|hr|hrs|hours?)", raw)
    if h_match:
        total_sec += int(h_match.group(1)) * 3600
        matched_any = True

    m_match = re.search(r"(\d+)\s*(?:m|min|mins|minutes?)", raw)
    if m_match:
        total_sec += int(m_match.group(1)) * 60
        matched_any = True

    s_match = re.search(r"(\d+)\s*(?:s|sec|secs|seconds?)", raw)
    if s_match:
        total_sec += int(s_match.group(1))
        matched_any = True

    if matched_any:
        return total_sec if total_sec > 0 else None

    # Bare number e.g. "25" -> default to minutes
    if raw.isdigit():
        val = int(raw)
        return val * 60 if val > 0 else None

    return None


def format_duration(seconds: int) -> str:
    """Formats seconds into human readable string like '25m', '1h 30m', '45s'."""
    if seconds <= 0:
        return "0s"
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60

    parts = []
    if h > 0:
        parts.append(f"{h}h")
    if m > 0:
        parts.append(f"{m}m")
    if s > 0 or not parts:
        parts.append(f"{s}s")
    return " ".join(parts)


class FocusTimer:
    def __init__(self, on_tick=None, on_complete=None):
        self.on_tick = on_tick
        self.on_complete = on_complete
        self.total_seconds = 0
        self.remaining_seconds = 0
        self.is_running = False
        self.is_paused = False
        self._thread = None
        self._lock = threading.Lock()

    def start(self, minutes: float = 0, seconds: int = 0, total_seconds: Optional[int] = None,
              on_tick=None, on_complete=None):
        """Starts countdown timer for given duration."""
        with self._lock:
            if on_tick:
                self.on_tick = on_tick
            if on_complete:
                self.on_complete = on_complete

            if total_seconds is not None:
                self.total_seconds = int(total_seconds)
            else:
                self.total_seconds = int(minutes * 60 + seconds)

            self.remaining_seconds = self.total_seconds
            self.is_running = True
            self.is_paused = False

        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def add_seconds(self, extra_sec: int):
        """Adds extra seconds to an active timer (e.g. Quick +5m)."""
        with self._lock:
            if not self.is_running:
                return
            self.total_seconds += extra_sec
            self.remaining_seconds += extra_sec
            rem = self.remaining_seconds
            tot = self.total_seconds
            cb = self.on_tick

        if cb:
            try:
                cb(rem, tot)
            except Exception:
                pass

    def toggle_pause(self):
        with self._lock:
            if not self.is_running:
                return
            self.is_paused = not self.is_paused

    def cancel(self):
        with self._lock:
            self.is_running = False
            self.is_paused = False
            self.remaining_seconds = 0

    def get_display_text(self) -> str:
        with self._lock:
            rem = self.remaining_seconds
        h = rem // 3600
        m = (rem % 3600) // 60
        s = rem % 60
        if h > 0:
            return f"{h:02d}:{m:02d}:{s:02d}"
        return f"{m:02d}:{s:02d}"

    def get_progress(self) -> float:
        with self._lock:
            if self.total_seconds <= 0:
                return 0.0
            return max(0.0, min(1.0, float(self.remaining_seconds) / float(self.total_seconds)))

    def _run_loop(self):
        while True:
            time.sleep(1.0)
            with self._lock:
                if not self.is_running:
                    break
                if not self.is_paused:
                    self.remaining_seconds -= 1
                    rem = self.remaining_seconds
                    tot = self.total_seconds
                    cb = self.on_tick
                    is_zero = (self.remaining_seconds <= 0)
                else:
                    cb = None
                    is_zero = False

            if cb:
                try:
                    cb(rem, tot)
                except Exception:
                    try:
                        cb(self.get_display_text(), self.get_progress())
                    except Exception:
                        pass

            if is_zero:
                break

        with self._lock:
            was_running = self.is_running
            is_done = (self.remaining_seconds <= 0)
            if is_done:
                self.is_running = False
            comp_cb = self.on_complete if (was_running and is_done) else None

        if comp_cb:
            try:
                comp_cb()
            except Exception:
                pass


focus_timer = FocusTimer()
