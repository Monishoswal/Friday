"""
Persistent Alarms & Reminders Engine for Friday.
Supports relative ("in 20 minutes") and clock-time ("at 7:30 pm", "6 am") reminders/alarms,
persisted locally in Cache/reminders.json and checked in a lightweight daemon thread.
"""
import datetime
import json
import os
import re
import threading
import time
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple


def _default_store_path() -> str:
    try:
        from cache_manager import cache_manager
        return os.path.join(cache_manager.cache_dir, "reminders.json")
    except Exception:
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "reminders.json")


def parse_reminder_time(text: str, now: Optional[datetime.datetime] = None) -> Optional[datetime.datetime]:
    """Parses relative ('in 15 minutes') or clock ('at 7:30 pm') time expressions."""
    now = now or datetime.datetime.now()
    s = (text or "").lower()

    # Relative: "in 20 minutes", "in 2 hours", "in 30 secs"
    rel = re.search(r"\bin\s+(\d+)\s*(s|sec|secs|second|seconds|m|min|mins|minute|minutes|h|hr|hrs|hour|hours)\b", s)
    if rel:
        val = int(rel.group(1))
        unit = rel.group(2)
        if unit.startswith("s"):
            return now + datetime.timedelta(seconds=val)
        if unit.startswith("h"):
            return now + datetime.timedelta(hours=val)
        return now + datetime.timedelta(minutes=val)

    # Clock time: "at 7:30 pm", "for 6 am", "at 19:00"
    clk = re.search(r"\b(?:at|for)\s+(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", s)
    if clk:
        hr = int(clk.group(1))
        mn = int(clk.group(2) or 0)
        ampm = clk.group(3)
        if ampm == "pm" and hr < 12:
            hr += 12
        elif ampm == "am" and hr == 12:
            hr = 0
        if 0 <= hr <= 23 and 0 <= mn <= 59:
            target = now.replace(hour=hr, minute=mn, second=0, microsecond=0)
            if target <= now:
                target += datetime.timedelta(days=1)
            return target
    return None


class ReminderManager:
    def __init__(self, store_path: Optional[str] = None):
        self.store_path = store_path or _default_store_path()
        self._lock = threading.Lock()
        self._reminders: List[Dict[str, Any]] = []
        self._running = False
        self._on_trigger: Optional[Callable[[Dict[str, Any]], None]] = None
        self._load()

    def _load(self):
        try:
            if os.path.exists(self.store_path):
                with open(self.store_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        self._reminders = data
        except Exception:
            self._reminders = []

    def _save(self):
        try:
            os.makedirs(os.path.dirname(self.store_path), exist_ok=True)
            with open(self.store_path, "w", encoding="utf-8") as f:
                json.dump(self._reminders, f, indent=2)
        except Exception:
            pass

    def add_reminder(self, text: str, due_dt: Optional[datetime.datetime] = None, kind: str = "reminder") -> Tuple[bool, Dict[str, Any]]:
        due = due_dt or parse_reminder_time(text)
        if due is None:
            return False, {"error": "Could not understand reminder time."}
        clean_msg = re.sub(
            r"^(?:remind\s+me\s+|set\s+(?:an?\s+)?(?:alarm|reminder)\s+)",
            "", text.strip(), flags=re.I
        )
        clean_msg = re.sub(r"\b(?:in\s+\d+\s*(?:s|sec|secs|seconds?|m|min|mins|minutes?|h|hr|hrs|hours?)|(?:at|for)\s+\d{1,2}(?::\d{2})?\s*(?:am|pm)?)\b", "", clean_msg, flags=re.I)
        clean_msg = re.sub(r"^\s*to\s+", "", clean_msg, flags=re.I).strip() or ("Alarm" if kind == "alarm" else "Reminder")
        item = {
            "id": uuid.uuid4().hex[:8],
            "kind": kind,
            "message": clean_msg,
            "due_ts": due.timestamp(),
            "due_str": due.strftime("%b %d, %I:%M %p"),
            "fired": False,
        }
        with self._lock:
            self._reminders.append(item)
            self._save()
        return True, item

    def list_pending(self) -> List[Dict[str, Any]]:
        with self._lock:
            return [r for r in self._reminders if not r.get("fired")]

    def clear_all(self) -> int:
        with self._lock:
            n = len(self._reminders)
            self._reminders = []
            self._save()
            return n

    def start(self, on_trigger: Callable[[Dict[str, Any]], None]):
        self._on_trigger = on_trigger
        if self._running:
            return
        self._running = True

        def _loop():
            while self._running:
                now_ts = time.time()
                due_now = []
                with self._lock:
                    changed = False
                    for r in self._reminders:
                        if not r.get("fired") and r.get("due_ts", 0) <= now_ts:
                            r["fired"] = True
                            due_now.append(dict(r))
                            changed = True
                    if changed:
                        self._save()
                for item in due_now:
                    try:
                        if self._on_trigger:
                            self._on_trigger(item)
                    except Exception:
                        pass
                time.sleep(5.0)

        threading.Thread(target=_loop, daemon=True).start()


reminder_manager = ReminderManager()
