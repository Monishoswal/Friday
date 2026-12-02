"""
Smart Clipboard Sentinel & Clipboard 2.0 Engine for Friday AI Dynamic Island (Milestone M5)
1. Native Win32 API clipboard reader & writer with safe memory locking.
2. Content analyzer: tags content into URL, EMAIL, PHONE, CODE, JSON, STACK_TRACE, TEXT.
3. Instant local transformations (Format JSON, Minify JSON, etc.) without contacting an LLM.
4. SQLite History Store with FTS5 full-text search:
   - Configurable: disabled by default (clipboard_history_enabled: False).
   - Skips secrets, passwords, tokens, and high-entropy API keys.
   - Bounded size (clipboard_history_limit: 200) & expiration (clipboard_history_expiry_days: 30).
   - Deduplication, Pin/Unpin, Copy Back, Delete, and Clear operations.
"""
import ctypes
from ctypes import wintypes
import time
import json
import re
import os
import sqlite3
import threading
from typing import Dict, Any, List, Optional, Tuple

try:
    from config import load_config
except ImportError:
    def load_config():
        return {}

from audit import scrub_sensitive_text

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32

user32.OpenClipboard.argtypes = [wintypes.HWND]
user32.OpenClipboard.restype = wintypes.BOOL
user32.CloseClipboard.restype = wintypes.BOOL
user32.EmptyClipboard.restype = wintypes.BOOL
user32.GetClipboardData.argtypes = [wintypes.UINT]
user32.GetClipboardData.restype = wintypes.HANDLE
user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
user32.SetClipboardData.restype = wintypes.HANDLE

kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalLock.restype = ctypes.c_void_p
kernel32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
kernel32.GlobalUnlock.restype = wintypes.BOOL


_VIRTUAL_TEST_CLIPBOARD = ""


def get_clipboard_text() -> str:
    """Reads text from Windows clipboard via Win32 API safely."""
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return _VIRTUAL_TEST_CLIPBOARD
    try:
        if not user32.OpenClipboard(None):
            return ""
        CF_UNICODETEXT = 13
        handle = user32.GetClipboardData(CF_UNICODETEXT)
        if not handle:
            user32.CloseClipboard()
            return ""
        ptr = kernel32.GlobalLock(handle)
        text = ctypes.c_wchar_p(ptr).value if ptr else ""
        kernel32.GlobalUnlock(handle)
        user32.CloseClipboard()
        return text or ""
    except Exception:
        try:
            user32.CloseClipboard()
        except Exception:
            pass
        return ""


def set_clipboard_text(text: str) -> bool:
    """Sets text on Windows clipboard via Win32 API safely."""
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        global _VIRTUAL_TEST_CLIPBOARD
        _VIRTUAL_TEST_CLIPBOARD = str(text or "")
        return True
    try:
        if not user32.OpenClipboard(None):
            return False
        user32.EmptyClipboard()
        CF_UNICODETEXT = 13
        data = text.encode('utf-16-le') + b'\x00\x00'
        GMEM_MOVEABLE = 0x0002
        h_mem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
        if h_mem:
            ptr = kernel32.GlobalLock(h_mem)
            if ptr:
                ctypes.memmove(ptr, data, len(data))
                kernel32.GlobalUnlock(h_mem)
                user32.SetClipboardData(CF_UNICODETEXT, h_mem)
            else:
                kernel32.GlobalUnlock(h_mem)
        user32.CloseClipboard()
        return True
    except Exception:
        try:
            user32.CloseClipboard()
        except Exception:
            pass
        return False


def is_secret_like(text: str) -> bool:
    """Checks whether clipboard text contains passwords, tokens, keys, or high-entropy secrets."""
    trimmed = text.strip()
    if not trimmed:
        return False

    secret_patterns = [
        re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----", re.IGNORECASE),
        re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}\b"),
        re.compile(r"\bgsk_[A-Za-z0-9]{20,}\b"),
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}"),
        re.compile(r"\bAIza[0-9A-Za-z-_]{35}\b"),
        re.compile(r"\bsk-[a-zA-Z0-9]{20,}\b"),
        re.compile(r"\b[0-9]{8,11}:[a-zA-Z0-9_-]{30,45}\b"),
        re.compile(r"\b(?:password|passwd|pwd|secret|apikey|api_key)\s*[:=]\s*\S+", re.IGNORECASE),
        re.compile(r"^\s*\d{4,8}\s*$"),  # Numeric PIN
    ]
    for pat in secret_patterns:
        if pat.search(trimmed):
            return True

    # Shannon entropy check for compact single tokens without whitespace (excluding URLs)
    if not (trimmed.startswith("http://") or trimmed.startswith("https://")):
        if " " not in trimmed and 12 <= len(trimmed) <= 64:
            import math
            length = len(trimmed)
            entropy = 0.0
            for ch in set(trimmed):
                p = float(trimmed.count(ch)) / length
                if p > 0:
                    entropy -= p * math.log2(p)
            if entropy > 3.8:
                return True

    return False


def detect_tag(text: str) -> str:
    """Classifies clipboard text into a type tag."""
    t = text.strip()
    if re.match(r"^https?://[^\s]+$", t):
        return "URL"
    if re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", t):
        return "EMAIL"
    if re.match(r"^\+?[0-9\s\-\(\)]{7,20}$", t) and any(c.isdigit() for c in t):
        return "PHONE"
    if (t.startswith("{") and t.endswith("}")) or (t.startswith("[") and t.endswith("]")):
        try:
            json.loads(t)
            return "JSON"
        except Exception:
            pass

    err_keywords = ["Traceback (most recent call last)", "Error:", "Exception:", "at line ", "SyntaxError", "TypeError", "FATAL:", "npm ERR!"]
    if any(k in t for k in err_keywords):
        return "STACK_TRACE"

    code_keywords = ["def ", "function ", "const ", "let ", "var ", "class ", "import ", "export ", "public class", "SELECT ", "CREATE TABLE"]
    if any(k in t for k in code_keywords):
        return "CODE"

    return "TEXT"


class ClipboardHistoryStore:
    """Manages persisted clipboard history in SQLite with FTS5 search."""
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "clipboard_history.db")
        self._lock = threading.Lock()
        self._init_db()

    def _init_db(self):
        with self._lock:
            try:
                con = sqlite3.connect(self.db_path)
                cur = con.cursor()
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS clipboard_items (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        text TEXT UNIQUE,
                        tag TEXT,
                        timestamp REAL,
                        is_pinned INTEGER DEFAULT 0
                    )
                """)
                cur.execute("""
                    CREATE VIRTUAL TABLE IF NOT EXISTS clipboard_fts USING fts5(
                        text, content='clipboard_items', content_rowid='id'
                    )
                """)
                con.commit()
                con.close()
            except Exception as e:
                print(f"[Clipboard 2.0] DB init error: {e}")

    def add(self, text: str, tag: Optional[str] = None) -> Optional[int]:
        cfg = load_config()
        if not cfg.get("clipboard_history_enabled", False):
            return None

        if is_secret_like(text):
            return None

        t = text.strip()
        if not t or len(t) < 2:
            return None

        tag = tag or detect_tag(t)
        now = time.time()
        max_limit = int(cfg.get("clipboard_history_limit", 200))
        expiry_days = int(cfg.get("clipboard_history_expiry_days", 30))
        cutoff_time = now - (expiry_days * 86400)

        with self._lock:
            try:
                con = sqlite3.connect(self.db_path)
                cur = con.cursor()

                # Deduplicate: if text exists, update timestamp
                cur.execute("SELECT id FROM clipboard_items WHERE text = ?", (t,))
                row = cur.fetchone()
                if row:
                    item_id = row[0]
                    cur.execute("UPDATE clipboard_items SET timestamp = ?, tag = ? WHERE id = ?", (now, tag, item_id))
                    con.commit()
                    con.close()
                    return item_id

                cur.execute("INSERT INTO clipboard_items (text, tag, timestamp, is_pinned) VALUES (?, ?, ?, 0)", (t, tag, now))
                item_id = cur.lastrowid
                cur.execute("INSERT INTO clipboard_fts (rowid, text) VALUES (?, ?)", (item_id, t))

                # Pruning: clean expired unpinned items
                cur.execute("DELETE FROM clipboard_items WHERE is_pinned = 0 AND timestamp < ?", (cutoff_time,))

                # Pruning: maintain max bound
                cur.execute("SELECT COUNT(*) FROM clipboard_items")
                total = cur.fetchone()[0]
                if total > max_limit:
                    excess = total - max_limit
                    cur.execute("""
                        DELETE FROM clipboard_items WHERE id IN (
                            SELECT id FROM clipboard_items WHERE is_pinned = 0 ORDER BY timestamp ASC LIMIT ?
                        )
                    """, (excess,))

                con.commit()
                con.close()
                return item_id
            except Exception as e:
                print(f"[Clipboard 2.0] Store error: {e}")
                return None

    def search(self, query: str, limit: int = 20) -> List[Dict[str, Any]]:
        q = query.strip()
        if not q:
            return self.get_recent(limit)

        with self._lock:
            try:
                con = sqlite3.connect(self.db_path)
                con.row_factory = sqlite3.Row
                cur = con.cursor()
                try:
                    # Try FTS5 MATCH
                    clean_match = re.sub(r"[^\w\s]", "", q).strip()
                    cur.execute("""
                        SELECT i.id, i.text, i.tag, i.timestamp, i.is_pinned
                        FROM clipboard_items i
                        JOIN clipboard_fts f ON i.id = f.rowid
                        WHERE clipboard_fts MATCH ?
                        ORDER BY i.is_pinned DESC, i.timestamp DESC LIMIT ?
                    """, (f"{clean_match}*", limit))
                    rows = cur.fetchall()
                except Exception:
                    # Fallback to LIKE
                    cur.execute("""
                        SELECT id, text, tag, timestamp, is_pinned
                        FROM clipboard_items
                        WHERE text LIKE ?
                        ORDER BY is_pinned DESC, timestamp DESC LIMIT ?
                    """, (f"%{q}%", limit))
                    rows = cur.fetchall()

                con.close()
                return [dict(r) for r in rows]
            except Exception:
                return []

    def get_recent(self, limit: int = 50) -> List[Dict[str, Any]]:
        with self._lock:
            try:
                con = sqlite3.connect(self.db_path)
                con.row_factory = sqlite3.Row
                cur = con.cursor()
                cur.execute("SELECT id, text, tag, timestamp, is_pinned FROM clipboard_items ORDER BY is_pinned DESC, timestamp DESC LIMIT ?", (limit,))
                rows = cur.fetchall()
                con.close()
                return [dict(r) for r in rows]
            except Exception:
                return []

    def pin_item(self, item_id: int) -> bool:
        with self._lock:
            try:
                con = sqlite3.connect(self.db_path)
                con.execute("UPDATE clipboard_items SET is_pinned = 1 WHERE id = ?", (item_id,))
                con.commit()
                con.close()
                return True
            except Exception:
                return False

    def unpin_item(self, item_id: int) -> bool:
        with self._lock:
            try:
                con = sqlite3.connect(self.db_path)
                con.execute("UPDATE clipboard_items SET is_pinned = 0 WHERE id = ?", (item_id,))
                con.commit()
                con.close()
                return True
            except Exception:
                return False

    def delete_item(self, item_id: int) -> bool:
        with self._lock:
            try:
                con = sqlite3.connect(self.db_path)
                con.execute("DELETE FROM clipboard_items WHERE id = ?", (item_id,))
                try:
                    con.execute("DELETE FROM clipboard_fts WHERE rowid = ?", (item_id,))
                except Exception:
                    pass
                con.commit()
                con.close()
                return True
            except Exception:
                return False

    def clear(self, keep_pinned: bool = True) -> int:
        with self._lock:
            try:
                con = sqlite3.connect(self.db_path)
                if keep_pinned:
                    cur = con.execute("DELETE FROM clipboard_items WHERE is_pinned = 0")
                else:
                    cur = con.execute("DELETE FROM clipboard_items")
                count = cur.rowcount
                con.commit()
                con.close()
                return count
            except Exception:
                return 0


class ClipboardManager:
    def __init__(self, on_new_clip_callback=None):
        self.on_new_clip = on_new_clip_callback
        self.last_text = ""
        self.is_running = False
        self.active_item = None
        self.history_store = ClipboardHistoryStore()

    def start(self):
        if self.is_running:
            return
        self.is_running = True
        self.last_text = get_clipboard_text()
        threading.Thread(target=self._monitor_loop, daemon=True, name="ClipboardSentinelThread").start()

    def stop(self):
        self.is_running = False

    def _monitor_loop(self):
        while self.is_running:
            try:
                curr = get_clipboard_text().strip()
                if curr and curr != self.last_text and len(curr) >= 2:
                    self.last_text = curr
                    item = self._analyze_content(curr)
                    self.active_item = item
                    
                    # Store in Clipboard 2.0 history if enabled
                    self.history_store.add(curr, item.get("type"))

                    if self.on_new_clip:
                        self.on_new_clip(item)
            except Exception:
                pass
            time.sleep(0.75)

    def _analyze_content(self, text: str) -> dict:
        tag = detect_tag(text)
        actions = []

        if tag == "JSON":
            try:
                parsed = json.loads(text)
                actions = [
                    {"id": "format_json", "label": "⚡ Format JSON", "is_local": True},
                    {"id": "minify_json", "label": "📦 Minify JSON", "is_local": True},
                    {"id": "json_to_ts", "label": "📐 JSON ➔ TypeScript", "is_local": False}
                ]
                return {"type": tag, "text": text, "actions": actions, "parsed": parsed}
            except Exception:
                pass

        elif tag == "STACK_TRACE":
            actions = [
                {"id": "explain_bug", "label": "🐞 Explain & Fix Bug", "is_local": False},
                {"id": "search_error", "label": "🔍 Search Error Solutions", "is_local": False}
            ]
            return {"type": tag, "text": text, "actions": actions}

        elif tag == "CODE":
            actions = [
                {"id": "review_code", "label": "✨ Review & Optimize Code", "is_local": False},
                {"id": "add_types", "label": "🏷️ Add Types & Docstrings", "is_local": False}
            ]
            return {"type": tag, "text": text, "actions": actions}

        elif tag == "URL":
            actions = [
                {"id": "open_url", "label": "🌐 Open Link in Browser", "is_local": True}
            ]
            return {"type": tag, "text": text, "actions": actions}

        # Default TEXT
        actions = [
            {"id": "summarize", "label": "📝 Summarize Points", "is_local": False},
            {"id": "fix_grammar", "label": "✍️ Fix Grammar & Polish", "is_local": False}
        ]
        return {"type": tag, "text": text, "actions": actions}

    def execute_local_action(self, action_id: str, item: dict) -> str:
        """Executes instant transformations locally without contacting AI."""
        if action_id == "format_json" and "parsed" in item:
            formatted = json.dumps(item["parsed"], indent=2)
            set_clipboard_text(formatted)
            return formatted
        elif action_id == "minify_json" and "parsed" in item:
            minified = json.dumps(item["parsed"], separators=(',', ':'))
            set_clipboard_text(minified)
            return minified
        elif action_id == "open_url" and item.get("type") == "URL":
            try:
                os.startfile(item["text"])
            except Exception:
                pass
            return item["text"]
        return item.get("text", "")

    def copy_back(self, item_id: int) -> bool:
        """Copies an item from history back into the system clipboard."""
        for item in self.history_store.get_recent(limit=200):
            if item["id"] == item_id:
                return set_clipboard_text(item["text"])
        return False


clipboard_manager = ClipboardManager()
