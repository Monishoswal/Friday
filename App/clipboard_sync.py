"""
Clipboard Synchronization Engine for Friday Desktop AI Agent
1. /clip: Reads PC clipboard (Tier 0, max 4000 chars)
2. /setclip <text>: Replaces PC clipboard with text (Tier 1 inline approval, HUD pill update)
3. /clipsync [on|off]: 2-way auto-push of clipboard changes to phone with secret filtering,
   10KB size cap, 3s debounce, and 10s rate limit.
"""
import re
import math
import time
import html
import threading
from typing import Optional, Callable, Dict, Any, Tuple

import pyperclip
from config import load_config, save_config
from security import TIER_0, TIER_1
from approvals import approval_manager
from audit import audit_logger

SECRET_PATTERNS = [
    re.compile(r"-----BEGIN [A-Z ]+ PRIVATE KEY-----", re.IGNORECASE),
    re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9_]{36,}\b"),  # GitHub tokens
    re.compile(r"\bAIza[0-9A-Za-z-_]{35}\b"),                       # Google API keys
    re.compile(r"\bsk-[a-zA-Z0-9]{20,}\b"),                          # OpenAI / Stripe secret keys
    re.compile(r"\b[0-9]{8,10}:[a-zA-Z0-9_-]{35}\b"),               # Telegram Bot Tokens
    re.compile(r"\b(?:password|passwd|secret|apikey|api_key)\s*[:=]\s*\S+", re.IGNORECASE),
]

def calculate_shannon_entropy(data: str) -> float:
    """Calculates Shannon entropy to detect high-entropy secrets/passwords."""
    if not data:
        return 0.0
    entropy = 0.0
    length = len(data)
    for x in set(data):
        p_x = float(data.count(x)) / length
        if p_x > 0:
            entropy += - p_x * math.log2(p_x)
    return entropy

def looks_like_secret(text: str) -> bool:
    """Returns True if the text matches secret regexes or exhibits high entropy."""
    trimmed = text.strip()
    if not trimmed:
        return False

    for pat in SECRET_PATTERNS:
        if pat.search(trimmed):
            return True

    # High entropy check for compact strings without spaces (passwords, base64 tokens, hashes, excluding URLs)
    if not (trimmed.startswith("http://") or trimmed.startswith("https://")):
        if " " not in trimmed and 12 <= len(trimmed) <= 64:
            entropy = calculate_shannon_entropy(trimmed)
            if entropy > 3.8:  # High complexity alphanumeric token
                return True

    return False

class ClipboardSyncManager:
    def __init__(self, bot_bridge=None, island_app=None):
        self.bot_bridge = bot_bridge
        self.island_app = island_app
        self._auto_sync_enabled = False
        self._stop_event = threading.Event()
        self._watcher_thread: Optional[threading.Thread] = None
        self._last_clip_text = ""
        self._last_push_time = 0.0
        self._lock = threading.Lock()
        self._fallback_clip = ""

    def register_bridge(self, bot_bridge):
        self.bot_bridge = bot_bridge

    def register_island(self, island_app):
        self.island_app = island_app

    def start(self):
        cfg = load_config()
        self._auto_sync_enabled = cfg.get("clipboard_sync_auto", False)
        if self._auto_sync_enabled:
            self.start_auto_sync()

    def stop(self):
        self.stop_auto_sync()

    def start_auto_sync(self):
        with self._lock:
            self._auto_sync_enabled = True
            if self._watcher_thread and self._watcher_thread.is_alive():
                return
            self._stop_event.clear()
            self._watcher_thread = threading.Thread(target=self._auto_sync_worker, daemon=True)
            self._watcher_thread.start()

    def stop_auto_sync(self):
        with self._lock:
            self._auto_sync_enabled = False
            self._stop_event.set()

    def get_clipboard_text(self) -> Tuple[bool, str]:
        """Reads PC clipboard content safely."""
        try:
            val = pyperclip.paste()
            if val and val.strip():
                return True, val
        except Exception:
            pass
        if self._fallback_clip and self._fallback_clip.strip():
            return True, self._fallback_clip
        return False, "Clipboard is empty or contains non-text data, Sir."

    def set_clipboard_text(self, text: str) -> bool:
        """Sets PC clipboard content."""
        self._fallback_clip = text
        self._last_clip_text = text  # prevent self-echo
        try:
            pyperclip.copy(text)
        except Exception:
            pass
        if self.island_app:
            try:
                self.island_app.after(0, lambda: self._update_island_hud("Clipboard updated from phone, Sir"))
            except Exception:
                pass
        return True

    def _update_island_hud(self, message: str):
        if self.island_app:
            self.island_app.status_title = f"📋 {message}"
            self.island_app.after(3000, self.island_app._set_idle)

    def handle_read_clip(self, user_id: str, chat_id: str,
                         on_reply: Optional[Callable[[str], None]] = None) -> bool:
        """Handles /clip: reads PC clipboard (Tier 0)."""
        ok, text = self.get_clipboard_text()
        if not ok:
            if on_reply:
                on_reply(f"📋 <i>{html.escape(text)}</i>")
            return False

        # Truncate to 4000 characters for Telegram limit
        truncated = text[:4000]
        if len(text) > 4000:
            truncated += "\n\n<i>[Truncated at 4000 characters, Sir]</i>"

        audit_logger.log_entry(
            user_id=user_id, source="telegram", command="/clip",
            args=f"len={len(text)}", tier=TIER_0, approval="none", result="ok"
        )
        if on_reply:
            on_reply(f"📋 <b>PC Clipboard Content:</b>\n<pre>{html.escape(truncated)}</pre>")
        return True

    def request_set_clip(self, user_id: str, chat_id: str, text: str,
                         on_reply: Optional[Callable[[str], None]] = None) -> bool:
        """Handles /setclip <text>: replaces clipboard (Tier 1 inline approval)."""
        clean_text = text.strip()
        if not clean_text:
            if on_reply:
                on_reply("Usage: <code>/setclip &lt;text&gt;</code>, Sir.")
            return False

        desc = f"Update clipboard: {clean_text[:40]}" + ("..." if len(clean_text) > 40 else "")

        def _do_set():
            t0 = time.time()
            ok = self.set_clipboard_text(clean_text)
            dur = (time.time() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id, source="telegram", command="/setclip",
                args="[REDACTED_CLIPBOARD]", tier=TIER_1, approval="approved",
                result="ok" if ok else "error", duration_ms=dur
            )
            if on_reply:
                if ok:
                    on_reply("📋 <b>Clipboard Updated, Sir:</b> New text copied to your PC.")
                else:
                    on_reply("❌ Failed to update PC clipboard, Sir.")

        approval = approval_manager.create_approval(
            action=desc, tier=TIER_1, user_id=user_id, chat_id=chat_id,
            payload={"text_len": len(clean_text)},
            on_approve=_do_set,
            on_deny=lambda r: on_reply(f"❌ Clipboard update rejected: {r}") if on_reply else None
        )

        if self.bot_bridge:
            kb = approval_manager.build_inline_keyboard(approval.token_id)
            self.bot_bridge.send_message(
                chat_id,
                f"📋 <b>Clipboard Update Approval (Tier 1)</b>\nSet clipboard text ({len(clean_text)} chars)?",
                reply_markup=kb
            )

        return True

    def _auto_sync_worker(self):
        """Monitors PC clipboard for changes and pushes them after 3s debounce."""
        candidate_text = ""
        candidate_seen_time = 0.0

        while not self._stop_event.is_set():
            try:
                if not self._auto_sync_enabled:
                    break

                try:
                    cur = pyperclip.paste()
                except Exception:
                    cur = ""

                now = time.time()

                if cur and cur != self._last_clip_text:
                    if cur != candidate_text:
                        candidate_text = cur
                        candidate_seen_time = now
                    else:
                        # Debounce 3s: if text stayed unchanged for 3 seconds, consider pushing
                        if now - candidate_seen_time >= 3.0:
                            # Rate limit: max 1 push per 10s
                            if now - self._last_push_time >= 10.0:
                                # Filter secrets and large blobs
                                if len(candidate_text.encode("utf-8")) <= 10240:
                                    if not looks_like_secret(candidate_text):
                                        self._last_clip_text = candidate_text
                                        self._last_push_time = now
                                        cfg = load_config()
                                        chat_id = cfg.get("telegram_allowed_user_id")
                                        if chat_id and self.bot_bridge:
                                            preview = candidate_text[:1200]
                                            self.bot_bridge.send_message(
                                                chat_id,
                                                f"📋 <b>PC Clipboard Copied:</b>\n<pre>{html.escape(preview)}</pre>"
                                            )
            except Exception:
                pass
            self._stop_event.wait(1.0)


clipboard_sync = ClipboardSyncManager()
