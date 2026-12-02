"""
Private Telegram Bot Gateway for Friday (Dynamic Island)
Enables 1-on-1 private remote control of Friday from anywhere via Telegram:
1. Outgoing HTTPS long-polling (getUpdates, timeout=25s, no open ports)
2. Single-user whitelist (silent drop for all other users/chats)
3. HTTP 429 backoff handling (retry_after)
4. Inline callback query handling (Approve / Deny)
5. Central dispatcher integration (Tiers 0, 1, 2)
6. Clean shutdown support
"""
import os
import re
import html
import time
import threading
import ctypes
import datetime
import urllib.parse
import requests
from requests.adapters import HTTPAdapter
from concurrent.futures import ThreadPoolExecutor
from typing import Optional, Callable, Dict, Any

from screen import take_screenshot
from config import load_config, save_config
from approvals import approval_manager
from dispatcher import dispatcher
from audit import audit_logger

try:
    from aura import aura, AuraState
except ImportError:
    aura = None
    AuraState = None

class TelegramBridge:
    def __init__(
        self,
        on_remote_command: Optional[Callable[[str], None]] = None,
        on_status_change: Optional[Callable[[str, str], None]] = None
    ):
        self.on_remote_command = on_remote_command
        self.on_status_change = on_status_change
        self.bot_token = ""
        self.allowed_user_id = ""
        self.enabled = True
        self.is_running = False
        self.last_update_id = 0
        self.session = self._build_session()
        self._poll_session = self._build_session()
        self._local_sessions = threading.local()
        self._executor = ThreadPoolExecutor(max_workers=8, thread_name_prefix="tg_worker")
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        self._startup_greeting_sent = False
        self._seen_message_ids = set()

        self.reload_config()
        dispatcher.register_bridge(self)

    @staticmethod
    def _build_session() -> requests.Session:
        """Creates a keep-alive HTTP session with expanded connection pool."""
        s = requests.Session()
        adapter = HTTPAdapter(pool_connections=16, pool_maxsize=16)
        s.mount("https://", adapter)
        s.mount("http://", adapter)
        return s

    def _get_session(self) -> requests.Session:
        """Returns a thread-local keep-alive requests.Session for thread-safe concurrent API calls."""
        s = getattr(self._local_sessions, "session", None)
        if s is None:
            s = self._build_session()
            self._local_sessions.session = s
        return s

    def reload_config(self):
        """Loads bot token and allowed user ID from config.json."""
        cfg = load_config()
        self.bot_token = cfg.get("telegram_bot_token", "").strip()
        self.allowed_user_id = str(cfg.get("telegram_allowed_user_id", "")).strip()
        self.enabled = cfg.get("telegram_enabled", True)

    @property
    def base_url(self) -> str:
        return f"https://api.telegram.org/bot{self.bot_token}"

    def _api_request(self, method: str, endpoint: str, **kwargs) -> Optional[requests.Response]:
        """
        Executes a Telegram Bot API request with HTTP 429 rate limit backoff.
        """
        if not self.bot_token:
            return None
        url = f"{self.base_url}/{endpoint}"
        max_retries = 3
        for attempt in range(max_retries):
            try:
                r = self._get_session().request(method, url, **kwargs)
                if r.status_code == 429:
                    try:
                        retry_after = int(r.json().get("parameters", {}).get("retry_after", 3))
                    except Exception:
                        retry_after = 3
                    time.sleep(retry_after)
                    continue
                return r
            except Exception as e:
                if attempt == max_retries - 1:
                    return None
                time.sleep(0.25)
        return None

    def verify_token(self, token: Optional[str] = None) -> Optional[dict]:
        """Validates bot token against Telegram API."""
        t = token or self.bot_token
        if not t:
            return None
        try:
            r = self.session.get(f"https://api.telegram.org/bot{t}/getMe", timeout=6)
            if r.status_code == 200:
                data = r.json()
                if data.get("ok"):
                    return data.get("result")
        except Exception:
            pass
        return None

    def register_command_menu(self):
        """Calls setMyCommands & setChatMenuButton so user sees the native interactive command menu."""
        commands = [
            {"command": "menu", "description": "Interactive 1-tap quick command dashboard"},
            {"command": "commands", "description": "List all commands & shortcuts"},
            {"command": "help", "description": "Friday command reference & help"},
            {"command": "do", "description": "Run command from palette by name"},
            {"command": "timer", "description": "Start custom focus countdown timer"},
            {"command": "screen", "description": "Capture desktop multi-monitor screenshot"},
            {"command": "clip", "description": "View & manage clipboard history"},
            {"command": "setclip", "description": "Set PC clipboard text"},
            {"command": "inbox", "description": "List files received from phone"},
            {"command": "get", "description": "Retrieve file from PC"},
            {"command": "delete", "description": "Safely recycle file to Recycle Bin"},
            {"command": "routines", "description": "View & manage automated routines"},
            {"command": "tasks", "description": "List queued, running & recent tasks"},
            {"command": "cancel", "description": "Cancel running or queued task"},
            {"command": "history", "description": "Review recent task history"},
            {"command": "diag", "description": "Run system & security diagnostics"},
            {"command": "focus", "description": "Show foreground active application"},
            {"command": "find", "description": "Search indexed files by name"},
            {"command": "findin", "description": "Search content inside text & PDF documents"},
            {"command": "notes", "description": "Search local notes and documents"},
            {"command": "prompt", "description": "Submit prompt/instruction to Antigravity"},
            {"command": "type", "description": "Type text on active PC window"},
            {"command": "note", "description": "Save quick note to local notes"},
            {"command": "alerts", "description": "Toggle phone notifications & alerts"},
            {"command": "quiet", "description": "Configure quiet hours window"},
            {"command": "clipsync", "description": "Toggle two-way clipboard auto-sync"},
            {"command": "wake", "description": "Toggle offline wake word detection"},
            {"command": "memory", "description": "View and manage learned facts"},
            {"command": "forget", "description": "Clear learned habit memory"},
            {"command": "setpin", "description": "Set 6-32 char security PIN"},
            {"command": "changepin", "description": "Change security PIN"},
            {"command": "lockbot", "description": "Lock session PIN authorization"},
            {"command": "audit", "description": "Inspect recent tamper-evident audit records"},
            {"command": "auditverify", "description": "Verify cryptographic audit chain"},
            {"command": "stop", "description": "Cancel pending actions & approvals"}
        ]
        try:
            self._api_request("POST", "setMyCommands", json={"commands": commands})
            self._api_request("POST", "setChatMenuButton", json={"menu_button": {"type": "commands"}})
        except Exception:
            pass

    def start(self):
        """Starts background long-polling thread with automatic network reconnect."""
        self.reload_config()
        if not self.bot_token or not self.enabled:
            return

        if self.is_running:
            return

        self.is_running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_worker, daemon=True)
        self._thread.start()

    def _run_worker(self):
        """Background worker that waits for network connection, verifies bot, and polls."""
        # 1. Connection retry loop (survives boot-time network delays)
        while not self._stop_event.is_set():
            bot_info = self.verify_token()
            if bot_info:
                bot_username = bot_info.get("username", "FridayBot")
                print(f"[Telegram] Bot connected successfully as @{bot_username}")

                # Start menu registration, services, and boot greeting in background so polling begins immediately
                def _post_connect_init():
                    self.register_command_menu()

                    # Start alert notifier and clipboard sync services
                    try:
                        from notifier import notifier
                        notifier.register_bridge(self)
                        notifier.start()
                    except Exception:
                        pass

                    try:
                        from clipboard_sync import clipboard_sync
                        clipboard_sync.register_bridge(self)
                        clipboard_sync.start()
                    except Exception:
                        pass

                    # Send automatic startup greeting to BruceB
                    self._send_startup_boot_greeting()

                threading.Thread(target=_post_connect_init, daemon=True).start()
                break

            # Network not yet available; retry every 4 seconds
            for _ in range(4):
                if self._stop_event.is_set():
                    return
                time.sleep(1)

        if self._stop_event.is_set():
            return

        # 2. Enter long-polling loop
        self._poll_loop()

    def _send_startup_boot_greeting(self):
        """Sends a one-time startup greeting to BruceB's Telegram so they know their computer has turned on."""
        if self._startup_greeting_sent:
            return
        target_user = self.allowed_user_id
        if not target_user:
            return

        try:
            import datetime
            now = datetime.datetime.now()
            period = "morning" if now.hour < 12 else ("afternoon" if now.hour < 18 else "evening")
            time_str = now.strftime("%I:%M %p")
            date_str = now.strftime("%A, %b %d")

            batt_info = ""
            try:
                import psutil
                b = psutil.sensors_battery()
                if b:
                    p_str = "🔌 Plugged In" if b.power_plugged else "🔋 On Battery"
                    batt_info = f"\n⚡ <b>Power:</b> {b.percent:.0f}% ({p_str})"
            except Exception:
                pass

            greeting_html = (
                f"⚡ <b>Good {period}, BruceB!</b>\n\n"
                f"🖥️ <b>Your computer is now turned on.</b>\n"
                f"Friday has initialized successfully and is standing by at your camera notch, Sir.\n\n"
                f"🕒 <b>Boot Time:</b> <code>{time_str}</code> ({date_str}){batt_info}\n\n"
                f"<i>Send me any command, voice note, or /help to begin.</i>"
            )
            res = self.send_message(target_user, greeting_html, parse_mode="HTML")
            if res:
                self._startup_greeting_sent = True
                print(f"[Telegram] Startup boot greeting sent to user {target_user}")
                try:
                    audit_logger.log(
                        user_id=target_user,
                        source="system",
                        command="boot_greeting",
                        args={"boot_time": time_str},
                        tier=0,
                        approval="none",
                        result="ok"
                    )
                except Exception:
                    pass
        except Exception as e:
            print(f"[Telegram] Could not send startup boot greeting: {e}")

    def stop(self):
        """Stops the polling loop cleanly."""
        self.is_running = False
        self._stop_event.set()
        try:
            from notifier import notifier
            notifier.stop()
        except Exception:
            pass
        try:
            from clipboard_sync import clipboard_sync
            clipboard_sync.stop()
        except Exception:
            pass
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=2.0)
        try:
            self._executor.shutdown(wait=False)
        except Exception:
            pass

    # ---------------- Telegram Outgoing Methods ----------------
    def send_message(self, chat_id: Any, text: str, reply_markup: Optional[Dict] = None, parse_mode: str = "HTML") -> Optional[Dict]:
        """Sends a text message back to BruceB's Telegram chat."""
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        r = self._api_request("POST", "sendMessage", json=payload, timeout=8)
        if r and r.status_code == 200:
            try:
                res = r.json()
                return res.get("result")
            except Exception:
                pass
        return None

    def notify_task_complete(self, task_title: str, task_summary: str = "", actions_taken: str = ""):
        if hasattr(self, 'island_app') and self.island_app and hasattr(self.island_app, 'set_state'):
            self.island_app.set_state(AuraState.DONE, "Done, Sir")
        """Proactively sends an Antigravity task completion update to the owner's Telegram."""
        if not self.allowed_user_id or not self.bot_token or not self.enabled:
            return
        
        now = time.time()
        if hasattr(self, "_last_complete_notification_time"):
            if now - self._last_complete_notification_time < 6.0:
                return
        self._last_complete_notification_time = now
        
        title_esc = html.escape(task_title or "Antigravity Task")
        if len(title_esc) > 150:
            title_esc = title_esc[:147] + "..."
        summary_esc = html.escape(task_summary) if task_summary else "All requested actions have finished successfully, Sir."
        actions_esc = f"\n• <b>Details:</b> <code>{html.escape(actions_taken[:120])}</code>" if actions_taken else ""
        
        msg = (
            f"🎉 <b>Antigravity Task Completed!</b>\n\n"
            f"• <b>Task:</b> <i>{title_esc}</i>"
            f"{actions_esc}\n\n"
            f"✅ <i>{summary_esc}</i>"
        )
        threading.Thread(
            target=lambda: self.send_message(self.allowed_user_id, msg),
            daemon=True
        ).start()

    def notify_timer_complete(self, duration_label: str = ""):
        """Sends a proactive notification when a focus timer finishes."""
        if not self.allowed_user_id or not self.bot_token or not self.enabled:
            return
        lbl = f" {html.escape(duration_label)}" if duration_label else ""
        msg = (
            f"🔔 <b>Timer Complete, Sir!</b>\n\n"
            f"Your{lbl} focus timer has elapsed. Take a well-deserved break! 🎉"
        )
        threading.Thread(
            target=lambda: self.send_message(self.allowed_user_id, msg),
            daemon=True
        ).start()

    def edit_message_text(self, chat_id: Any, message_id: int, text: str, reply_markup: Optional[Dict] = None, parse_mode: str = "HTML") -> bool:
        """Edits an existing message (e.g. to update inline approval status)."""
        payload: Dict[str, Any] = {
            "chat_id": chat_id,
            "message_id": message_id,
            "text": text,
            "parse_mode": parse_mode
        }
        if reply_markup is not None:
            payload["reply_markup"] = reply_markup
        r = self._api_request("POST", "editMessageText", json=payload, timeout=6)
        return bool(r and r.status_code == 200)

    def delete_message(self, chat_id: Any, message_id: int) -> bool:
        """Deletes a message immediately (e.g. user-submitted PIN)."""
        payload = {"chat_id": chat_id, "message_id": message_id}
        r = self._api_request("POST", "deleteMessage", json=payload, timeout=5)
        return bool(r and r.status_code == 200)

    def answer_callback_query(self, callback_query_id: str, text: Optional[str] = None, show_alert: bool = False) -> bool:
        """Acknowledges an inline button tap."""
        payload: Dict[str, Any] = {"callback_query_id": callback_query_id}
        if text:
            payload["text"] = text
        payload["show_alert"] = show_alert
        r = self._api_request("POST", "answerCallbackQuery", json=payload, timeout=5)
        return bool(r and r.status_code == 200)

    def send_photo(self, chat_id: Any, photo_path: str, caption: str = "", parse_mode: str = "HTML") -> bool:
        """Sends a desktop screenshot to phone."""
        if not os.path.exists(photo_path):
            return False
        try:
            with open(photo_path, "rb") as f:
                r = self._api_request(
                    "POST", "sendPhoto",
                    data={"chat_id": chat_id, "caption": caption, "parse_mode": parse_mode},
                    files={"photo": f},
                    timeout=20
                )
                return bool(r and r.status_code == 200)
        except Exception:
            return False

    def send_document(self, chat_id: Any, doc_path: str, caption: str = "", parse_mode: str = "HTML") -> bool:
        """Sends a document/file to phone."""
        if not os.path.exists(doc_path):
            return False
        try:
            with open(doc_path, "rb") as f:
                r = self._api_request(
                    "POST", "sendDocument",
                    data={"chat_id": chat_id, "caption": caption, "parse_mode": parse_mode},
                    files={"document": f},
                    timeout=45
                )
                return bool(r and r.status_code == 200)
        except Exception:
            return False

    def send_chat_action(self, chat_id: Any, action: str = "upload_document") -> bool:
        """Shows status such as 'uploading document...' in chat."""
        payload = {"chat_id": chat_id, "action": action}
        r = self._api_request("POST", "sendChatAction", json=payload, timeout=5)
        return bool(r and r.status_code == 200)

    # ---------------- Polling Loop & Incoming Event Routing ----------------
    def _submit_task(self, fn: Callable, *args):
        """Submits an update handler to the worker pool without blocking long-polling."""
        try:
            self._executor.submit(fn, *args)
        except Exception:
            threading.Thread(target=fn, args=args, daemon=True).start()

    def _poll_loop(self):
        """Continuous outgoing HTTPS long polling loop (timeout=25s)."""
        while self.is_running and not self._stop_event.is_set():
            try:
                params = {"timeout": 25, "offset": self.last_update_id + 1}
                r = self._poll_session.get(f"{self.base_url}/getUpdates", params=params, timeout=30)
                if r.status_code == 429:
                    try:
                        retry_after = int(r.json().get("parameters", {}).get("retry_after", 3))
                    except Exception:
                        retry_after = 3
                    time.sleep(retry_after)
                    continue

                if r.status_code == 409:
                    # HTTP 409 Conflict: another getUpdates instance is polling. Back off cleanly.
                    time.sleep(5)
                    continue

                if r.status_code != 200:
                    time.sleep(2)
                    continue

                res = r.json()
                if not res.get("ok"):
                    time.sleep(2)
                    continue

                for update in res.get("result", []):
                    self.last_update_id = update["update_id"]

                    # 1. Handle Inline Keyboard Callbacks (Approvals) concurrently
                    cb = update.get("callback_query")
                    if cb:
                        self._submit_task(self._handle_callback_query, cb)
                        continue

                    # 2. Handle Messages concurrently so polling never stalls
                    msg = update.get("message")
                    if msg:
                        self._submit_task(self._handle_message, msg)
                        continue

            except Exception:
                time.sleep(1)

    def _handle_callback_query(self, cb: dict):
        cb_id = cb.get("id")
        cb_data = cb.get("data", "")
        from_user = cb.get("from", {})
        from_id = str(from_user.get("id", ""))
        msg = cb.get("message", {})
        chat_id = msg.get("chat", {}).get("id")
        message_id = msg.get("message_id")

        # Whitelist enforcement: silent drop for unauthorized users
        if self.allowed_user_id and from_id != self.allowed_user_id:
            return

        def _answer(text, alert=False):
            self.answer_callback_query(cb_id, text=text, show_alert=alert)

        def _answer_async(text, alert=False):
            self._submit_task(self.answer_callback_query, cb_id, text, alert)

        def _edit(new_html):
            self.edit_message_text(chat_id, message_id, text=new_html, reply_markup=None, parse_mode="HTML")

        if cb_data == "noop":
            _answer_async("")
            return

        if cb_data.startswith("act:cmd:"):
            target_cmd = cb_data.split(":", 2)[2].strip()
            if target_cmd == "find_prompt":
                _answer_async("File Search")
                self.send_message(chat_id, "?? <b>File Search:</b>\nSend <code>/find &lt;filename&gt;</code> to find files or <code>/findin &lt;text&gt;</code> to search inside documents, Sir.")
            elif target_cmd == "help_full":
                _answer_async("Opening Manual")
                self._send_help_menu(chat_id)
            else:
                _answer_async(f"Running /{target_cmd}...")
                from dispatcher import dispatcher
                dispatcher.dispatch_remote_command(user_id=from_id, chat_id=str(chat_id), text=f"/{target_cmd}", source="telegram_button")
            return

        if cb_data == "act:open_inbox":
            _answer_async("Opening Friday Inbox, Sir.")
            try:
                from file_transfer import get_inbox_directory
                os.startfile(get_inbox_directory())
            except Exception:
                pass
            return

        if cb_data.startswith("act:run_routine:"):
            r_id = cb_data.split(":", 2)[2]
            _answer_async(f"Running routine {r_id}, Sir.")
            from dispatcher import dispatcher
            dispatcher.dispatch_remote_command(user_id=from_id, chat_id=str(chat_id), text=f"/run {r_id}", source="telegram_button")
            return

        if cb_data.startswith("act:do_cmd:"):
            cmd_id = cb_data.split(":", 2)[2]
            from palette import CommandPalette
            pal = CommandPalette()
            all_cmds = pal.get_all_commands()
            matched = next((c for c in all_cmds if c.cmd_id == cmd_id), None)
            if matched:
                _answer_async(f"Running {matched.title[:20]}...")
                from dispatcher import dispatcher
                dispatcher.dispatch_remote_command(user_id=from_id, chat_id=str(chat_id), text=matched.command_str, source="telegram_palette")
            else:
                _answer_async("Command not found, Sir.", alert=True)
            return

        if cb_data.startswith("act:pick_file:"):
            parts = cb_data.split(":", 3)
            idx = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else -1
            hits = getattr(self, "_last_find_hits", [])
            if 0 <= idx < len(hits):
                target_path = hits[idx].get("path", "")
                _answer("Retrieving file, Sir.")
                # File transfer tier 1
                from file_transfer import file_transfer
                file_transfer.register_bridge(self)
                file_transfer.request_get_file(user_id=from_id, chat_id=str(chat_id), target_query=target_path, tier=1, on_reply=lambda t: self.send_message(chat_id, t))
            else:
                _answer("Search results expired. Please run /find again, Sir.", alert=True)
            return

        if cb_data.startswith("page:find:"):
            parts = cb_data.split(":")
            p = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
            hits = getattr(self, "_last_find_hits", [])
            q = getattr(self, "_last_find_query", "")
            start_i = p * 10
            page_hits = hits[start_i:start_i + 10]
            if page_hits:
                lines = [f"🔍 <b>Found {len(hits)} file(s) for</b> '<code>{html.escape(q)}</code>' (Page {p+1}):"]
                kb_rows = []
                for i, h in enumerate(page_hits, start_i + 1):
                    fn = h.get("filename", "")
                    sz_mb = h.get("size_bytes", 0) / (1024 * 1024)
                    m_time = time.strftime("%b %d %H:%M", time.localtime(h.get("modified", time.time())))
                    lines.append(f"{i}. <code>{html.escape(fn)}</code> ({sz_mb:.2f} MB, {m_time})")
                    kb_rows.append([{"text": f"📥 Get {fn[:24]}", "callback_data": f"act:pick_file:{i-1}:{fn[:24]}"}])
                
                nav_row = []
                if p > 0:
                    nav_row.append({"text": "⬅️ Prev", "callback_data": f"page:find:{p-1}"})
                nav_row.append({"text": f"{p+1}/{(len(hits)+9)//10}", "callback_data": "noop"})
                if start_i + 10 < len(hits):
                    nav_row.append({"text": "Next ➡️", "callback_data": f"page:find:{p+1}"})
                kb_rows.append(nav_row)
                self.edit_message_text(chat_id, message_id, text="\n".join(lines), reply_markup={"inline_keyboard": kb_rows}, parse_mode="HTML")
                _answer(f"Page {p+1}")
            return

        if cb_data.startswith("page:findin:"):
            parts = cb_data.split(":")
            p = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
            hits = getattr(self, "_last_find_hits", [])
            q = getattr(self, "_last_find_query", "")
            start_i = p * 10
            page_hits = hits[start_i:start_i + 10]
            if page_hits:
                lines = [f"📄 <b>Document matches for</b> '<code>{html.escape(q)}</code>' (Page {p+1}):"]
                kb_rows = []
                for i, h in enumerate(page_hits, start_i + 1):
                    fn = h.get("filename", "")
                    pg = h.get("page")
                    pg_str = f" (Page {pg})" if pg else ""
                    ex = h.get("excerpt", "").strip().replace("\n", " ")
                    if len(ex) > 55:
                        ex = ex[:52] + "..."
                    lines.append(f'{i}. <b>{html.escape(fn)}</b>{pg_str}\n   <i>"{html.escape(ex)}"</i>')
                    kb_rows.append([{"text": f"📥 Get {fn[:24]}", "callback_data": f"act:pick_file:{i-1}:{fn[:24]}"}])
                
                nav_row = []
                if p > 0:
                    nav_row.append({"text": "⬅️ Prev", "callback_data": f"page:findin:{p-1}"})
                nav_row.append({"text": f"{p+1}/{(len(hits)+9)//10}", "callback_data": "noop"})
                if start_i + 10 < len(hits):
                    nav_row.append({"text": "Next ➡️", "callback_data": f"page:findin:{p+1}"})
                kb_rows.append(nav_row)
                self.edit_message_text(chat_id, message_id, text="\n".join(lines), reply_markup={"inline_keyboard": kb_rows}, parse_mode="HTML")
                _answer(f"Page {p+1}")
            return

        approval_manager.handle_callback(cb_data, from_id, _answer, _edit)

    def _handle_message(self, msg: dict):
        chat_id = msg.get("chat", {}).get("id")
        user = msg.get("from", {})
        user_id = str(user.get("id", ""))
        message_id = msg.get("message_id")
        text = msg.get("text", "").strip()

        # Deduplicate incoming message IDs
        if message_id is not None:
            if message_id in self._seen_message_ids:
                return
            self._seen_message_ids.add(message_id)
            if len(self._seen_message_ids) > 1000:
                self._seen_message_ids = set(list(self._seen_message_ids)[-500:])

        # 1. Whitelist Verification & Initial Pairing
        if self.allowed_user_id:
            if user_id != self.allowed_user_id:
                # SILENT DROP for non-whitelisted users as per spec
                return
        else:
            # Pair BruceB on first message
            self.allowed_user_id = user_id
            cfg = load_config()
            cfg["telegram_allowed_user_id"] = user_id
            save_config(cfg)
            self.send_message(
                chat_id,
                f"✅ <b>Friday Paired Successfully!</b>\n\n"
                f"Locked exclusively to your account (ID: <code>{user_id}</code>), Sir.\n"
                f"Use <code>/help</code> to see commands and <code>/setpin</code> to secure Tier 2 actions."
            )
            return

        # 2. Check for Voice Notes (Phase 4 will process this through STT)
        if "voice" in msg:
            voice_obj = msg["voice"]
            file_id = voice_obj.get("file_id")
            try:
                from stt_engine import stt_engine
                if stt_engine.is_ready():
                    threading.Thread(target=self._process_voice_note, args=(chat_id, user_id, file_id, message_id), daemon=True).start()
                    return
            except ImportError:
                pass
            self.send_message(chat_id, "🎙️ <i>Voice note received, Sir. Local speech model is loading...</i>")
            return

        # 3. Check for Received Documents/Files (Phase 2)
        if any(k in msg for k in ["document", "photo", "audio", "video"]):
            try:
                from file_transfer import handle_incoming_file
                threading.Thread(target=handle_incoming_file, args=(self, msg), daemon=True).start()
                return
            except ImportError:
                pass

        if not text:
            return

        # Show immediate typing feedback in Telegram while command executes
        self._submit_task(self.send_chat_action, chat_id, "typing")

        # Trigger ALERT state on island
        if hasattr(self, 'island_app') and self.island_app and hasattr(self.island_app, 'set_state'):
            self.island_app.set_state(AuraState.ALERT, 'New task from phone, Sir')

        # 4. Dispatch through Universal Security Gateway
        dispatcher.dispatch_remote_command(
            user_id=user_id,
            chat_id=str(chat_id),
            text=text,
            message_id=message_id,
            source="telegram"
        )

    def _process_voice_note(self, chat_id: Any, user_id: str, file_id: str, message_id: int):
        """Phase 4 STT hook for Telegram voice notes."""
        try:
            from stt_engine import stt_engine
            r = self._api_request("GET", f"getFile?file_id={file_id}")
            if not r or r.status_code != 200:
                self.send_message(chat_id, "⚠️ Failed to fetch voice audio, Sir.")
                return
            file_path = r.json().get("result", {}).get("file_path")
            if not file_path:
                return

            download_url = f"https://api.telegram.org/file/bot{self.bot_token}/{file_path}"
            audio_bytes = self._get_session().get(download_url, timeout=20).content

            transcript = stt_engine.transcribe_audio_bytes(audio_bytes)
            if not transcript or not transcript.strip():
                self.send_message(chat_id, "🎙️ <i>Could not transcribe voice audio, Sir.</i>")
                return

            self.send_message(chat_id, f"🎙️ <b>Heard:</b> \"{html.escape(transcript)}\"")
            dispatcher.dispatch_remote_command(user_id=user_id, chat_id=str(chat_id), text=transcript, source="telegram_voice")
        except Exception as e:
            self.send_message(chat_id, f"⚠️ Voice note error: {html.escape(str(e)[:40])}")

    # ---------------- Direct Plan Execution (Called after Tier Approval) ----------------
    def _execute_plan_direct(self, chat_id: Any, plan: Dict[str, Any], raw: str):
        if hasattr(self, 'island_app') and self.island_app and hasattr(self.island_app, 'set_state'):
            self.island_app.set_state(AuraState.WORKING, f"Working: {raw[:20]}" if raw else "Working, Sir")
        """
        Executes an action directly after security clearance & approvals have passed.
        """
        p_type = plan.get("type", "")
        lower = raw.lower().strip()

        # Built-in Gateway Commands
        if p_type == "FRIDAY_SLEEP":
            if hasattr(self, "island_app") and self.island_app and hasattr(self.island_app, "set_state"):
                self.island_app.set_state(AuraState.SLEEP, "Standing by")
            self.send_message(chat_id, "💤 <i>Friday is now standing by in sleep mode, Sir.</i>")
            return

        if p_type == "FRIDAY_WAKE":
            if hasattr(self, "island_app") and self.island_app and hasattr(self.island_app, "set_state"):
                self.island_app.set_state(AuraState.IDLE, "")
            self.send_message(chat_id, "✨ <i>Friday is awake and ready, Sir.</i>")
            return

        if p_type == "FRIDAY_SHUTDOWN":
            self.send_message(chat_id, "🛑 <i>Shutting down Friday completely. Goodbye, Sir.</i>")
            if hasattr(self, "island_app") and self.island_app and hasattr(self.island_app, "shutdown_completely"):
                self.island_app.after(500, self.island_app.shutdown_completely)
            return

        if p_type == "ROUTINE":
            r_id = plan.get("routine_id", "")
            from routines import routine_manager
            routine_manager.register_bridge(self)
            routine_manager.run_routine(r_id, user_id=str(chat_id), chat_id=str(chat_id), on_reply=lambda t: self.send_message(chat_id, t))
            return

        if lower in ("/help", "help"):
            self._send_help_menu(chat_id)
            return

        if lower in ("/screen", "screenshot", "screen", "take screenshot", "take a screenshot"):
            photo_path = take_screenshot()
            if hasattr(self, "island_app") and self.island_app and hasattr(self.island_app, "_recenter_notch"):
                self.island_app.after(0, self.island_app._recenter_notch)
            if photo_path and os.path.exists(photo_path):
                now_str = datetime.datetime.now().strftime("%I:%M %p")
                self.send_photo(chat_id, photo_path, caption=f"🖥️ PC Desktop at {now_str}, Sir.")
                try:
                    os.remove(photo_path)
                except Exception:
                    pass
            else:
                self.send_message(chat_id, "⚠️ Failed to capture screen, Sir.")
            return

        if lower in ("/lock", "lock", "lock pc", "lock workstation"):
            ctypes.windll.user32.LockWorkStation()
            self.send_message(chat_id, "🔒 Windows workstation has been locked, Sir.")
            return

        if p_type == "MIRROR_COMPLIMENT" or lower in ("/mirror", "how do i look", "how am i looking", "check my look"):
            from mirror_assistant import run_mirror_routine, get_compliment
            compliment = plan.get("compliment") or get_compliment()
            run_mirror_routine(auto_close_delay=12.0)
            msg = (
                f"📷 <b>Checking Your Look...</b>\n\n"
                f"Opening the desktop camera to check your appearance, Sir.\n\n"
                f"✨ <i>{html.escape(compliment)}</i>"
            )
            self.send_message(chat_id, msg)
            return

        if p_type == "CURRENT_TASK" or lower in ("/task", "current task", "what are we doing", "what are we working on"):
            from work_status import get_exact_work_status
            status_data = get_exact_work_status()
            task_prompt = status_data["prompt"]
            action = status_data["action"]
            is_act = status_data["is_active"]
            badge = "🟢 <b>In Progress</b>" if is_act else "⚪ <b>Standing By</b>"
            reply_txt = status_data["reply"]
            
            msg = (
                f"🎯 <b>Current Work Status</b> ({badge})\n\n"
                f"• <b>Task:</b> <i>{html.escape(task_prompt)}</i>\n"
                f"• <b>Current Action:</b> <code>{html.escape(action)}</code>\n"
            )
            if status_data.get("timer_str"):
                msg += f"• <b>Timer:</b> ⏱️ {html.escape(status_data['timer_str'])}\n"
            msg += f"\n🗣️ {html.escape(reply_txt)}"
            self.send_message(chat_id, msg)
            return

        if lower in ("/status", "status", "pc status"):
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            user32.GetForegroundWindow.restype = wintypes.HWND
            user32.GetWindowTextW.argtypes = [wintypes.HWND, ctypes.c_wchar_p, ctypes.c_int]
            user32.GetWindowTextW.restype = ctypes.c_int
            hwnd = user32.GetForegroundWindow()
            buf = ctypes.create_unicode_buffer(256)
            user32.GetWindowTextW(hwnd, buf, 256)
            active_app = buf.value or "Desktop"
            now_time = datetime.datetime.now().strftime("%I:%M %p")
            from work_status import get_exact_work_status
            task_info = get_exact_work_status()
            task_line = f"• <b>Task:</b> <i>{html.escape(task_info['prompt'][:45])}</i>\n"
            status_msg = (
                f"⚡ <b>Friday Desktop Status</b>\n"
                f"• <b>Time:</b> {now_time}\n"
                f"• <b>Active App:</b> <code>{html.escape(active_app)}</code>\n"
                f"{task_line}"
                f"• <b>Island:</b> Online &amp; Listening\n"
                f"• <b>Security:</b> Whitelisted &amp; PIN-Guarded"
            )
            self.send_message(chat_id, status_msg)
            return

        # System power
        from system_power import shutdown_pc, restart_pc, abort_shutdown, sleep_pc, lock_pc
        if p_type == "SYSTEM_POWER":
            act = plan.get("action")
            if act == "SHUTDOWN":
                ok, msg = shutdown_pc(plan.get("delay", 5))
                self.send_message(chat_id, f"⏻ {html.escape(msg)}")
            elif act == "RESTART":
                ok, msg = restart_pc(plan.get("delay", 5))
                self.send_message(chat_id, f"🔄 {html.escape(msg)}")
            elif act == "ABORT":
                ok, msg = abort_shutdown()
                self.send_message(chat_id, f"⏹️ {html.escape(msg)}")
            elif act == "SLEEP":
                self.send_message(chat_id, "🌙 Putting PC to sleep, Sir.")
                threading.Thread(target=sleep_pc, daemon=True).start()
            elif act == "LOCK":
                lock_pc()
                self.send_message(chat_id, "🔒 Workstation locked, Sir.")
            return

        # Spotify
        from spotify_controller import spotify_controller
        if p_type == "SPOTIFY_PLAY":
            spotify_controller.play_music(plan.get("query"))
            self.send_message(chat_id, f"🎵 {html.escape(plan.get('reply', 'Playing music, Sir.'))}")
            return
        elif p_type == "SPOTIFY_CONTROL":
            action = plan.get("action")
            if action == "PAUSE":
                spotify_controller.pause_music()
            elif action == "RESUME":
                spotify_controller.resume_music()
            elif action == "NEXT":
                spotify_controller.next_track()
            elif action == "PREVIOUS":
                spotify_controller.previous_track()
            self.send_message(chat_id, f"⏯️ {html.escape(plan.get('reply', 'Media adjusted, Sir.'))}")
            return

        # App Launch / Close
        from app_launcher import app_launcher
        if p_type == "APP_LAUNCH":
            ok, name, msg = app_launcher.launch(plan["app_query"])
            self.send_message(chat_id, f"🚀 {html.escape(plan.get('reply', msg))}")
            return
        elif p_type == "APP_CLOSE":
            ok, name, msg = app_launcher.close_app(plan["app_query"])
            self.send_message(chat_id, f"🛑 {html.escape(msg)}")
            return
        elif p_type == "APP_LAUNCH_EXPLICIT":
            import subprocess
            subprocess.Popen(plan["cmd"], shell=True)
            self.send_message(chat_id, f"🌐 {html.escape(plan.get('reply', 'Opened in Chrome, Sir.'))}")
            return

        # Web search
        from web_assistant import web_assistant
        if p_type == "WEB_SEARCH":
            ok, summary, url = web_assistant.search_internet(plan["query"])
            self.send_message(chat_id, f"🌐 {html.escape(summary)}\n\n🔗 {html.escape(url)}")
            return

        # Timer
        if p_type == "TIMER":
            dur_str = plan.get("duration_str") or f"{plan.get('minutes', 25)}m"
            tot = plan.get("total_seconds") or (plan.get("minutes", 25) * 60)
            from timer import focus_timer

            def _on_tg_timer_done():
                self.send_message(chat_id, f"⏰ <b>Timer Complete, Sir!</b> Your {html.escape(dur_str)} timer has elapsed.")

            if hasattr(self, "island_app") and self.island_app:
                self.island_app.after(0, lambda: self.island_app._start_focus_timer(total_seconds=tot, label=dur_str))
            else:
                focus_timer.start(total_seconds=tot, on_complete=_on_tg_timer_done)
            self.send_message(chat_id, f"⏱️ {html.escape(plan.get('reply', f'Started your {dur_str} focus timer, Sir.'))}")
            return

        if p_type == "CANCEL_TIMER":
            if hasattr(self, "island_app") and self.island_app:
                self.island_app.after(0, self.island_app._cancel_timer)
            else:
                from timer import focus_timer
                focus_timer.cancel()
            self.send_message(chat_id, "⏹️ Focus timer was stopped, Sir.")
            return

        if p_type == "CUSTOM_TIMER_PROMPT":
            self.send_message(chat_id, f"⏱️ {html.escape(plan.get('reply', 'Please specify duration, Sir (e.g. /timer 25m, /timer 45s).'))}")
            return

        # Close all application windows
        if p_type == "CLOSE_ALL_APPS":
            from app_launcher import app_launcher
            ok, count, msg = app_launcher.close_all_apps()
            self.send_message(chat_id, f"🛑 {html.escape(msg)}")
            return

        # Direct prompt injection to Antigravity
        if p_type == "ANTIGRAVITY_AGENT":
            from bridge import inject_prompt_to_antigravity
            prompt = plan.get("prompt", "")
            conv = plan.get("conversation")
            open_app = plan.get("open_app", True)
            ok = inject_prompt_to_antigravity(prompt, conversation_query=conv, open_app=open_app)
            if ok:
                conv_info = f" (in conversation '{html.escape(conv)}')" if conv else ""
                self.send_message(
                    chat_id,
                    f"🚀 <b>Prompt Sent to Antigravity{conv_info}:</b>\n\n"
                    f"\"{html.escape(prompt)}\"\n\n"
                    f"<i>Delivered directly to Antigravity, Sir.</i>"
                )
            else:
                self.send_message(
                    chat_id,
                    f"⚠️ <i>Could not inject prompt to Antigravity, Sir. Make sure Antigravity is open.</i>"
                )
            return

        # Type / write text onto active desktop window
        if p_type == "TYPE_TEXT":
            text_to_type = plan.get("text", "")
            if not text_to_type:
                self.send_message(chat_id, "Usage: <code>/type &lt;text&gt;</code>, Sir.")
                return

            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            buf = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, buf, 512)
            active_title = buf.value or "Active Desktop Window"

            if "antigravity" in active_title.lower():
                from bridge import inject_prompt_to_antigravity
                ok = inject_prompt_to_antigravity(text_to_type)
                if ok:
                    self.send_message(chat_id, f"🚀 <b>Injected into Antigravity:</b>\n\n\"{html.escape(text_to_type)}\"")
                    return

            try:
                import pyperclip
                pyperclip.copy(text_to_type)
                time.sleep(0.05)
                VK_CONTROL = 0x11
                VK_V = 0x56
                KEYEVENTF_KEYUP = 0x0002
                user32.keybd_event(VK_CONTROL, 0, 0, 0)
                user32.keybd_event(VK_V, 0, 0, 0)
                user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
                user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
                self.send_message(chat_id, f"⌨️ <b>Typed into {html.escape(active_title)}:</b>\n<pre>{html.escape(text_to_type)}</pre>")
            except Exception as e:
                self.send_message(chat_id, f"⚠️ Typing error: {html.escape(str(e))}")
            return

        # Note creation
        if p_type == "NOTE_CREATE":
            note_content = plan.get("content", "")
            cfg = load_config()
            notes_dir = cfg.get("notes_dir")
            if not notes_dir or not os.path.exists(notes_dir):
                self.send_message(chat_id, "Notes is off. Turn it on in Friday settings.")
                return
            if not note_content:
                self.send_message(chat_id, "Usage: <code>/note &lt;text&gt;</code>, Sir.")
                return
            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            note_file = os.path.join(notes_dir, "Quick_Notes.txt")
            try:
                with open(note_file, "a", encoding="utf-8") as f:
                    f.write(f"\n[{timestamp}] {note_content}\n")
                self.send_message(chat_id, f"📝 <b>Note Saved, Sir:</b>\n<i>\"{html.escape(note_content)}\"</i>\nAdded to <code>Quick_Notes.txt</code>.")
            except Exception as e:
                self.send_message(chat_id, f"⚠️ Failed to save note: {html.escape(str(e))}")
            return

        # General reply
        rep = plan.get("reply", "Command executed, Sir.")
        self.send_message(chat_id, f"✨ {html.escape(rep)}")

    def _send_command_dashboard(self, chat_id: Any):
        """Sends an interactive, categorized 1-tap command dashboard."""
        text = (
            "?? <b>Friday Command Dashboard</b>\n"
            "<i>Tap any quick button below or type any command:</i>\n\n"
            "?? <b>PC & Controls:</b> <code>/screen</code>, <code>/lock</code>, <code>/timer</code>, <code>/stop</code>, <code>/do</code>\n"
            "?? <b>Files & Clip:</b> <code>/find</code>, <code>/findin</code>, <code>/get</code>, <code>/clip</code>, <code>/inbox</code>\n"
            "? <b>Routines & Tasks:</b> <code>/routines</code>, <code>/tasks</code>, <code>/cancel</code>, <code>/diag</code>, <code>/focus</code>\n"
            "?? <b>AI & Memory:</b> <code>/prompt</code>, <code>/type</code>, <code>/note</code>, <code>/memory</code>, <code>/forget</code>\n"
            "?? <b>Security:</b> <code>/setpin</code>, <code>/changepin</code>, <code>/lockbot</code>, <code>/audit</code>"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "🖥️ Screenshot", "callback_data": "act:cmd:screen"},
                    {"text": "📋 Clipboard", "callback_data": "act:cmd:clip"},
                    {"text": "⚡ Routines", "callback_data": "act:cmd:routines"}
                ],
                [
                    {"text": "📋 Tasks", "callback_data": "act:cmd:tasks"},
                    {"text": "🩺 Diagnostics", "callback_data": "act:cmd:diag"},
                    {"text": "🎯 Focus App", "callback_data": "act:cmd:focus"}
                ],
                [
                    {"text": "🔍 Search Files", "callback_data": "act:cmd:find_prompt"},
                    {"text": "🧠 Memory Bank", "callback_data": "act:cmd:memory"},
                    {"text": "📥 Inbox", "callback_data": "act:cmd:inbox"}
                ],
                [
                    {"text": "🔒 Lock PC", "callback_data": "act:cmd:lock"},
                    {"text": "⏱️ Timer 25m", "callback_data": "act:cmd:timer 25m"},
                    {"text": "⏹️ Stop All", "callback_data": "act:cmd:stop"}
                ],
                [
                    {"text": "📖 Complete Command Manual & Guide", "callback_data": "act:cmd:help_full"}
                ]
            ]
        }
        self.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")

    def _send_help_menu(self, chat_id: Any):
        """Grouped Telegram command menu written in Friday persona using 'Sir'."""
        help_text = (
            "🤖 <b>Friday Remote Gateway Command Reference</b>\n\n"
            "<b>📱 Core Navigation & Status</b>\n"
            "• <code>/status</code> — Desktop status, foreground app & time, Sir.\n"
            "• <code>/do &lt;name&gt;</code> — Run command from palette by name.\n"
            "• <code>/screen</code> — Live high-res multi-monitor screenshot.\n"
            "• <code>/timer &lt;duration&gt;</code> — Start custom timer (e.g. /timer 25m, 1h 30m, 45s).\n"
            "• <code>/timer cancel</code> — Stop and reset active timer.\n"
            "• <code>/lock</code> — Instantly lock your Windows workstation.\n"
            "• <code>/stop</code> — Cancel all pending approvals & operations.\n\n"
            "<b>🔐 Security & Approvals</b>\n"
            "• <code>/setpin &lt;pin&gt;</code> — Create your 6-32 char secure PIN.\n"
            "• <code>/changepin &lt;old&gt; &lt;new&gt;</code> — Change existing PIN.\n"
            "• <code>/lockbot</code> — Immediately lock session PIN authorization.\n"
            "• <code>/audit [n]</code> — Review recent cryptographic audit records.\n"
            "• <code>/auditverify</code> — Verify tamper-evident audit chain integrity.\n\n"
            "<b>📁 Files & Clipboard (Phases 2-3)</b>\n"
            "• <code>/get &lt;name&gt;</code> — Retrieve a file from authorized folders.\n"
            "• <code>/delete &lt;path&gt;</code> — Safely recycle a file via send2trash.\n"
            "• <code>/inbox</code> — List files received from your phone.\n"
            "• <code>/clip [search|copy|pin|delete|clear]</code> — View & manage clipboard history.\n"
            "• <code>/setclip &lt;text&gt;</code> — Set workstation clipboard text.\n"
            "• <code>/clipsync on|off</code> — Toggle automatic clipboard synchronization.\n\n"
            "<b>📋 Task Coordination & Diagnostics</b>\n"
            "• <code>/tasks</code> — View running, queued & recent tasks.\n"
            "• <code>/cancel [id]</code> — Cancel current or specific task.\n"
            "• <code>/history</code> — View recent execution and task history.\n"
            "• <code>/diag</code> — Run component pass/fail diagnostics.\n"
            "• <code>/focus</code> — View foreground application name.\n\n"
            "<b>🔍 File & Document Search</b>\n"
            "• <code>/find &lt;name&gt;</code> — Fast filename search with download buttons.\n"
            "• <code>/findin &lt;text&gt;</code> — Content search inside TXT/MD/PDF files.\n"
            "• <code>/notes &lt;query&gt;</code> — Search local notes and documents.\n\n"
            "<b>🔔 Alerts & Routines (Phases 3-6)</b>\n"
            "• <code>/alerts on|off</code> — Toggle battery & task completion alerts.\n"
            "• <code>/quiet &lt;start-end&gt;</code> — Configure quiet hours.\n"
            "• <code>/memory [forget &lt;n&gt;]</code> — View and forget saved facts.\n"
            "• <code>/forget</code> — Wipe habit memory database.\n"
            "• <code>/routines</code> — View automated routines with Run buttons.\n"
            "• <code>/run &lt;id&gt;</code> — Run a routine directly.\n"
            "• <code>/wake on|off</code> — Toggle local microphone wake word.\n\n"
            "<i>I remain entirely at your service, Sir.</i>"
        )
        self.send_message(chat_id, help_text)


telegram_bridge = TelegramBridge()
