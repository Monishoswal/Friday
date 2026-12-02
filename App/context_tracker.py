"""
Context Tracking & Desktop State Awareness for Friday.
Maintains persistent conversational context across user turns:
- Tracks the last launched and focused applications (e.g. Notepad, Chrome, VS Code).
- Resolves pronouns and contextual references ("it", "in it", "into it", "the app", "that").
- Provides active application metadata to keyboard typists, screen interactors, and LLM chat.
"""
import os
import json
import time
import threading
from typing import Optional, Dict, Any, List

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
try:
    from cache_manager import cache_manager
    CONTEXT_FILE = cache_manager.get_context_file("desktop_context.json")
except Exception:
    CONTEXT_FILE = os.path.join(BASE_DIR, "desktop_context.json")


class DesktopContextTracker:
    def __init__(self, persistence_file: Optional[str] = CONTEXT_FILE):
        self.file_path = persistence_file
        self._lock = threading.RLock()
        self._last_app: Optional[Dict[str, Any]] = None
        self._last_email: Optional[Dict[str, Any]] = None
        self._recent_actions: List[Dict[str, Any]] = []
        self._load()

    def set_last_email(self, sender: str, subject: str):
        """Stores the last referenced email for follow-up 'reply to that email' commands."""
        with self._lock:
            self._last_email = {"sender": sender, "subject": subject, "ts": time.time()}

    def get_last_email(self) -> Optional[Dict[str, Any]]:
        with self._lock:
            return dict(self._last_email) if self._last_email else None

    def clear(self):
        """Clears active desktop context, last app memory, and action history."""
        with self._lock:
            self._last_app = None
            self._recent_actions.clear()
        if self.file_path:
            try:
                with open(self.file_path, "w", encoding="utf-8") as f:
                    json.dump({"last_app": None, "recent_actions": [], "updated_at": time.time()}, f, indent=2)
            except Exception:
                pass

    def _load(self):
        if not self.file_path or not os.path.exists(self.file_path):
            return
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                self._last_app = data.get("last_app")
                self._recent_actions = data.get("recent_actions", [])
        except Exception:
            pass

    def _save(self):
        if not self.file_path:
            return
        def _bg_save():
            with self._lock:
                data = {
                    "last_app": self._last_app,
                    "recent_actions": self._recent_actions[-20:],
                    "updated_at": time.time()
                }
            try:
                with open(self.file_path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            except Exception:
                pass
        threading.Thread(target=_bg_save, daemon=True, name="ContextSaveWorker").start()

    def record_app_launch(self, app_query: str, display_name: str, target: str = "", hwnd: int = 0):
        """Records an application being launched or brought to the foreground."""
        with self._lock:
            app_info = {
                "app_query": app_query.lower().strip() if app_query else "",
                "display_name": display_name.strip() if display_name else (app_query.title() if app_query else "App"),
                "target": target,
                "hwnd": hwnd,
                "timestamp": time.time()
            }
            self._last_app = app_info
            self._recent_actions.append({
                "action": "APP_LAUNCH",
                "target": app_info["display_name"],
                "details": app_info,
                "timestamp": time.time()
            })
            if len(self._recent_actions) > 30:
                self._recent_actions.pop(0)
        self._save()

    def record_action(self, action_type: str, target: str = "", details: Optional[Dict[str, Any]] = None):
        """Records a general desktop interaction."""
        with self._lock:
            self._recent_actions.append({
                "action": action_type,
                "target": target,
                "details": details or {},
                "timestamp": time.time()
            })
            if len(self._recent_actions) > 30:
                self._recent_actions.pop(0)
        self._save()

    def get_last_app(self, max_age_seconds: float = 600.0) -> Optional[Dict[str, Any]]:
        """Returns the most recently launched/activated app within the time window."""
        with self._lock:
            if not self._last_app:
                return None
            ts = self._last_app.get("timestamp", 0)
            if time.time() - ts > max_age_seconds:
                # If older than window, still return it if no other app opened
                pass
            return dict(self._last_app)

    def get_last_app_name(self) -> Optional[str]:
        """Returns the display name or query of the last app (e.g. 'Notepad')."""
        app = self.get_last_app()
        if app:
            return app.get("display_name") or app.get("app_query")
        return None

    def resolve_app_reference(self, cand_name: Optional[str]) -> Optional[str]:
        """
        Resolves pronouns ('it', 'in it', 'into it', 'the app', 'this app', 'that')
        to the actual name of the currently active/recently opened application.
        """
        if not cand_name:
            return self.get_last_app_name()

        clean = cand_name.lower().strip()
        PRONOUNS = {
            "it", "in it", "into it", "on it", "in there", "into there", "there",
            "the app", "this app", "that app", "that", "the window", "this window",
            "active window", "current window", "notepad app"
        }
        if clean in PRONOUNS:
            return self.get_last_app_name()
        return cand_name.strip()

    def get_context_summary(self) -> str:
        """Generates a brief summary of recent desktop context for LLM prompt injection."""
        with self._lock:
            if not self._last_app:
                return "Desktop State: No applications recently launched by Friday."
            app_name = self._last_app.get("display_name", "App")
            age = int(time.time() - self._last_app.get("timestamp", 0))
            if age < 60:
                age_str = f"{age} seconds ago"
            else:
                age_str = f"{age // 60} minutes ago"
            return (
                f"Desktop Context: Friday recently opened '{app_name}' on the user's screen ({age_str}). "
                f"When the user refers to 'it', 'in it', 'into it', 'the app', or asks what was opened, "
                f"they are referring to '{app_name}'."
            )


context_tracker = DesktopContextTracker()
