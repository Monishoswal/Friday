"""
Universal Command Dispatcher for Friday Desktop AI Agent
Central security gateway for all remote (Telegram), voice, and local commands:
1. Whitelist verification (silent drop for unauthorized users)
2. Risk Tier classification (Tier 0, Tier 1, Tier 2)
3. PIN verification and session management
4. Inline approval workflow (Telegram buttons + Island HUD pill)
5. Execution and tamper-evident audit logging
6. Notch Aura state synchronization
"""
import os
import re
import time
import html
import json
import datetime
import threading
from typing import Dict, Any, Optional, Callable, Tuple

from config import load_config, save_config
from security import (
    TIER_0, TIER_1, TIER_2,
    get_action_tier, pin_security
)
from approvals import approval_manager, PendingApproval
from audit import audit_logger
from assistant_router import assistant_router

# Try to import aura, skip silently if not present
try:
    from aura import aura, AuraState
except ImportError:
    aura = None
    AuraState = None

class CommandDispatcher:
    def __init__(self, allowed_user_id: Optional[str] = None):
        self.bot_bridge = None
        self.island_app = None
        self.allowed_user_id = allowed_user_id

    def register_bridge(self, bridge):
        self.bot_bridge = bridge
        try:
            from telegram_extensions import attach_recent_commands_to_telegram
            attach_recent_commands_to_telegram(bridge)
        except Exception as e:
            print(f"[Dispatcher] Failed to attach telegram_extensions: {e}")

    def register_island(self, island):
        self.island_app = island

    def _drive_aura(self, state_name: str, text: str = ""):
        if not aura or not AuraState:
            return
        st = getattr(AuraState, state_name, None)
        if st:
            aura.set_state(st, text)

    def dispatch_remote_command(self, user_id: str, chat_id: str, text: str,
                                message_id: Optional[int] = None,
                                source: str = "telegram",
                                on_reply: Optional[Callable[[str], None]] = None) -> bool:
        """
        Main entry point for incoming messages.
        Returns True if processed, False if dropped due to whitelist.
        """
        cfg = load_config()
        allowed_id = str(self.allowed_user_id or cfg.get("telegram_allowed_user_id", "")).strip()
        user_id_str = str(user_id).strip()

        # 1. Single-user whitelist verification (silent drop)
        if allowed_id and user_id_str != allowed_id:
            return False

        t0 = time.perf_counter()
        raw = text.strip()

        # Signal ALERT on Island aura
        self._drive_aura("ALERT", "Signal from phone, Sir")

        # 2. Check if input is a numeric or text PIN
        # Only check PIN if explicitly sent via /pin or if an active Tier 2 approval is waiting
        is_pin_input = False
        pin_cand = ""
        if pin_security.is_pin_set():
            if raw.startswith("/pin "):
                pin_cand = raw[5:].strip()
                is_pin_input = True
            elif approval_manager.has_pending_tier_2() and not pin_security.is_unlocked():
                cand = raw.strip()
                if not cand.startswith("/") and 6 <= len(cand) <= 32:
                    cand_lower = cand.lower()
                    common_cmds = ["open", "play", "close", "what", "how", "why", "tell", "stop", "help", "shut", "rest", "lock", "sleep", "time", "scre"]
                    if cand.isdigit() or not any(cand_lower.startswith(w) for w in common_cmds):
                        pin_cand = cand
                        is_pin_input = True

        if is_pin_input and pin_cand:
            # Delete incoming message immediately to protect PIN confidentiality
            if self.bot_bridge and message_id:
                self.bot_bridge.delete_message(chat_id, message_id)

            ok, msg = pin_security.verify_pin(pin_cand, unlock_on_success=True)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id_str, source=source, command="/pin",
                args="[REDACTED_PIN]", tier=TIER_2,
                approval="pin_ok" if ok else "pin_failed",
                result="ok" if ok else "denied",
                error=None if ok else msg, duration_ms=dur
            )
            if ok:
                self._reply(chat_id, f"🔓 <b>PIN Verified:</b> {html.escape(msg)}", on_reply)
                self._drive_aura("DONE", "PIN Verified, Sir")
                # Check if there was a pending Tier 2 approval waiting for PIN
                desc = approval_manager.get_first_pending_description()
                if desc:
                    self._reply(chat_id, f"👉 You may now tap <b>Approve</b> on: <i>{html.escape(desc)}</i>", on_reply)
            else:
                self._reply(chat_id, f"🔒 <b>PIN Authentication Failed:</b> {html.escape(msg)}", on_reply)
                self._drive_aura("IDLE")
            return True

        # 3. Special Security Commands
        lower = raw.lower()

        # /menu, /commands, /start, /help (Tier 0 Interactive Dashboard)
        if lower in ("/menu", "menu", "/commands", "commands", "/start", "start", "/help", "help"):
            if self.bot_bridge and hasattr(self.bot_bridge, "_send_command_dashboard"):
                self.bot_bridge._send_command_dashboard(chat_id)
            else:
                self._reply(chat_id, "🤖 <b>Friday Command Dashboard</b>\nUse <code>/menu</code>, <code>/screen</code>, <code>/clip</code>, <code>/routines</code>, <code>/tasks</code>, <code>/diag</code>, <code>/focus</code>, <code>/find &lt;query&gt;</code>, <code>/stop</code>, Sir.", on_reply)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/menu", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            return True

        # /launch, /apps, /launcher (Tier 0 Desktop App Launcher Hub)
        if lower in ("/launch", "launch", "/apps", "apps", "/launcher", "launcher"):
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/launch", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            if self.bot_bridge:
                from telegram_extensions import send_app_launcher_menu
                send_app_launcher_menu(self.bot_bridge, chat_id)
            else:
                self._reply(chat_id, "🚀 <b>Friday App Launcher Hub</b>\nSend <code>/launch &lt;app&gt;</code> to launch any application, Sir.", on_reply)
            return True

        # /apps_info, /appsinfo (Tier 0 Supported Desktop Applications & Info)
        if lower in ("/apps_info", "apps_info", "/appsinfo", "appsinfo", "/appinfo", "appinfo"):
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/apps_info", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            if self.bot_bridge:
                from telegram_extensions import send_apps_info
                send_apps_info(self.bot_bridge, chat_id)
            else:
                self._reply(chat_id, "📋 <b>Supported Desktop Applications</b>\nBrowse all supported apps and commands via <code>/launch</code>, Sir.", on_reply)
            return True

        # /closeall, /close_all (Tier 0 Close All Open Application Windows)
        if lower in ("/closeall", "closeall", "/close_all", "close all", "/closeallapps", "close all apps"):
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/closeall", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            try:
                from app_launcher import app_launcher
                my_hwnd = None
                if self.island_app and hasattr(self.island_app, "winfo_id"):
                    try:
                        my_hwnd = self.island_app.winfo_id()
                    except Exception:
                        pass
                ok, count, msg = app_launcher.close_all_apps(exclude_hwnd=my_hwnd)
                self._reply(chat_id, f"🛑 <b>Apps Closed:</b> {html.escape(msg)}", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Error closing apps: {html.escape(str(e)[:40])}", on_reply)
            return True

        # /launch <app_name> (Tier 0 Direct Desktop Application Launch)
        if lower.startswith(("/launch ", "launch ")):
            app_target = raw.strip().split(maxsplit=1)[1].strip()
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/launch", args=app_target, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            target_clean = app_target.lower().strip()
            if target_clean in ("friday", "island", "notch", "friday dynamic island", "dynamic island", "friday island"):
                if self.island_app:
                    try:
                        app = self.island_app
                        app.is_manually_hidden = False
                        app.is_game_hidden = False
                        def _summon_ui():
                            try:
                                if hasattr(app, "_update_visibility"):
                                    app._update_visibility()
                                if hasattr(app, "deiconify"):
                                    app.deiconify()
                                if hasattr(app, "lift"):
                                    app.lift()
                                topmost_fn = getattr(app, "wm_attributes", getattr(app, "attributes", None))
                                if topmost_fn:
                                    try:
                                        topmost_fn("-topmost", True)
                                    except Exception:
                                        pass
                                if hasattr(app, "_close_prompt_bar"):
                                    app._close_prompt_bar()
                                if hasattr(app, "_set_idle"):
                                    app._set_idle()
                            except Exception as inner_e:
                                print(f"[Dispatcher] Summon UI error: {inner_e}")
                        if hasattr(app, "after"):
                            app.after(0, _summon_ui)
                        elif hasattr(app, "run_on_ui"):
                            app.run_on_ui(_summon_ui)
                        self._reply(
                            chat_id,
                            "✨ <b>Friday Dynamic Island Launched & Summoned!</b>\n\n"
                            "Friday has been brought to the foreground in normal mode on your desktop, Sir.",
                            on_reply
                        )
                    except Exception as e:
                        self._reply(chat_id, f"⚠️ Error launching Friday: {html.escape(str(e)[:40])}", on_reply)
                else:
                    self._reply(chat_id, "✨ <b>Friday Dynamic Island is active and listening, Sir.</b>", on_reply)
                return True

            try:
                from app_launcher import app_launcher
                ok, app_name, msg = app_launcher.launch(app_target)
                if ok:
                    self._reply(
                        chat_id,
                        f"🚀 <b>Application Launched:</b>\n\n"
                        f"Successfully opened <b>{html.escape(app_name)}</b> on your desktop workstation, Sir.",
                        on_reply
                    )
                else:
                    self._reply(
                        chat_id,
                        f"⚠️ <b>Launch Failed:</b>\n\n"
                        f"{html.escape(msg)}\n\n"
                        f"<i>Tip: Tap <code>/launch</code> to view all 1-tap quick launch buttons.</i>",
                        on_reply
                    )
            except Exception as e:
                self._reply(chat_id, f"⚠️ Error launching {html.escape(app_target)}: {html.escape(str(e)[:40])}", on_reply)
            return True

        # /setpin <pin>
        if lower.startswith("/setpin"):
            parts = raw.split(maxsplit=1)
            if self.bot_bridge and message_id:
                self.bot_bridge.delete_message(chat_id, message_id)

            if len(parts) < 2:
                self._reply(chat_id, "Usage: <code>/setpin &lt;6-32 char PIN or passphrase&gt;</code>, Sir.", on_reply)
                return True

            pin_cand = parts[1].strip()
            ok, msg = pin_security.set_pin(pin_cand)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id_str, source=source, command="/setpin",
                args="[REDACTED_PIN]", tier=TIER_2,
                approval="approved" if ok else "denied",
                result="ok" if ok else "error", error=None if ok else msg, duration_ms=dur
            )
            self._reply(chat_id, f"🔑 {html.escape(msg)}", on_reply)
            return True

        # /changepin <old> <new>
        if lower.startswith("/changepin"):
            parts = raw.split()
            if self.bot_bridge and message_id:
                self.bot_bridge.delete_message(chat_id, message_id)

            if len(parts) < 3:
                self._reply(chat_id, "Usage: <code>/changepin &lt;old_pin&gt; &lt;new_pin&gt;</code>, Sir.", on_reply)
                return True

            old_p, new_p = parts[1], parts[2]
            ok, msg = pin_security.change_pin(old_p, new_p)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id_str, source=source, command="/changepin",
                args="[REDACTED_PIN]", tier=TIER_2,
                approval="approved" if ok else "denied",
                result="ok" if ok else "error", error=None if ok else msg, duration_ms=dur
            )
            self._reply(chat_id, f"🔑 {html.escape(msg)}", on_reply)
            return True

        # /lockbot
        if lower == "/lockbot":
            pin_security.lock_session()
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id_str, source=source, command="/lockbot",
                args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur
            )
            self._reply(chat_id, "🔒 <b>Bot Locked, Sir:</b> Tier 2 actions now require PIN re-authentication.", on_reply)
            return True

        # /facestatus
        if lower in ("/facestatus", "/facelock", "/biometrics"):
            try:
                from face_security import face_security
                st = face_security.get_status()
                enrolled = "🟢 Enrolled" if st["enrolled"] else "⚪ Not Enrolled"
                enabled = "Active" if st["enabled"] else "Disabled"
                sess_unlocked = "🔓 Unlocked" if pin_security.is_unlocked() else "🔒 Locked"
                thresh = st["confidence_threshold"]
                msg = (
                    f"👤 <b>Friday Biometric Face Lock Status:</b>\n"
                    f"• Status: {enrolled}\n"
                    f"• Biometrics: <b>{enabled}</b>\n"
                    f"• Match Threshold: <code>{thresh}</code>\n"
                    f"• Current Session: {sess_unlocked}\n\n"
                    f"<i>Note: Face enrollment and live camera scans operate locally on your PC, Sir.</i>"
                )
            except Exception as e:
                msg = f"👤 Biometrics module error: {e}"
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/facestatus", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            self._reply(chat_id, msg, on_reply)
            return True

        # /emails, /mail (Tier 0 Smart Email Brief / Summarize)
        if lower in ("/emails", "/mail", "emails", "check my emails", "email brief", "summarize my mails", "summarize my emails"):
            self._drive_aura("WORKING", "Email Brief")
            def _do_email_brief():
                try:
                    from email_brief import check_and_deliver_email_brief
                    from tts_engine import tts_engine
                    check_and_deliver_email_brief(
                        telegram_bridge=self.bot_bridge,
                        tts_engine=tts_engine,
                        chat_id=chat_id,
                        speak_headline=(source != "telegram"),
                        on_reply=lambda txt: self._reply(chat_id, txt, on_reply),
                        include_recent_if_empty=True,
                    )
                except Exception as e:
                    self._reply(chat_id, f"⚠️ Email brief error: {html.escape(str(e)[:60])}", on_reply)
                finally:
                    self._drive_aura("IDLE")
            threading.Thread(target=_do_email_brief, daemon=True).start()
            return True

        # /readmail [query] (Tier 0 Read Full Email)
        if lower.startswith("/readmail"):
            q = raw[len("/readmail"):].strip() or "latest"
            self._drive_aura("WORKING", "Reading Mail")
            def _do_readmail():
                try:
                    from email_brief import fetch_emails_by_query, format_single_email_read
                    cfg = load_config()
                    addr = cfg.get("email_address", "").strip()
                    pwd = cfg.get("email_app_password", "").strip()
                    if not addr or not pwd:
                        self._reply(chat_id, "⚠️ Gmail credentials are not configured in Settings, Sir.", on_reply)
                        return
                    items = fetch_emails_by_query(addr, pwd, query=q, limit=1, include_read=True)
                    if not items:
                        self._reply(chat_id, f"📭 No matching email found for <code>{html.escape(q)}</code>, Sir.", on_reply)
                        return
                    for ch in format_single_email_read(items[0]):
                        self._reply(chat_id, ch, on_reply)
                except Exception as e:
                    self._reply(chat_id, f"⚠️ Read mail error: {html.escape(str(e)[:60])}", on_reply)
                finally:
                    self._drive_aura("IDLE")
            threading.Thread(target=_do_readmail, daemon=True).start()
            return True

        # /sendmail <to@email.com> <instruction or Subject | Body> (Tier 1 Approval before SMTP send)
        if lower.startswith("/sendmail"):
            rest = raw[len("/sendmail"):].strip()
            if not rest:
                self._reply(chat_id, "Usage: <code>/sendmail someone@gmail.com Say I will be 10 mins late</code>", on_reply)
                return True
            self._drive_aura("WORKING", "Drafting Mail")
            def _do_draft_send():
                try:
                    from email_brief import draft_email_with_ai, send_gmail_message
                    em_m = re.search(r"([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", rest)
                    if not em_m:
                        self._reply(chat_id, "⚠️ Please include a valid recipient email address (e.g. <code>/sendmail hr@acme.com ...</code>), Sir.", on_reply)
                        return
                    to_addr = em_m.group(1)
                    instr = (rest[:em_m.start()] + rest[em_m.end():]).strip()
                    if "|" in instr:
                        s_part, b_part = instr.split("|", 1)
                        draft = {"to": to_addr, "subject": s_part.strip(), "body": b_part.strip()}
                    else:
                        draft = draft_email_with_ai(to_addr, instr)

                    def _approve_send():
                        ok, msg = send_gmail_message(draft["to"], draft["subject"], draft["body"])
                        self._reply(chat_id, f"{'✅' if ok else '⚠️'} {html.escape(msg)}", on_reply)

                    approval = approval_manager.create_approval(
                        action=f"Send email to {draft['to']}",
                        tier=TIER_1,
                        user_id=user_id_str,
                        chat_id=chat_id,
                        payload=draft,
                        on_approve=_approve_send,
                        on_deny=lambda r="": self._reply(chat_id, f"❌ Email cancelled: {html.escape(r)}", on_reply),
                    )
                    preview = (
                        f"✉️ <b>Email Draft Ready — Confirm to Send:</b>\n"
                        f"• <b>To:</b> <code>{html.escape(draft['to'])}</code>\n"
                        f"• <b>Subject:</b> {html.escape(draft['subject'])}\n\n"
                        f"<pre>{html.escape(draft['body'][:1200])}</pre>"
                    )
                    if self.bot_bridge:
                        kb = approval_manager.build_inline_keyboard(approval.token_id)
                        self.bot_bridge.send_message(chat_id, preview, reply_markup=kb, parse_mode="HTML")
                    else:
                        self._reply(chat_id, preview, on_reply)
                except Exception as e:
                    self._reply(chat_id, f"⚠️ Draft error: {html.escape(str(e)[:60])}", on_reply)
                finally:
                    self._drive_aura("IDLE")
            threading.Thread(target=_do_draft_send, daemon=True).start()
            return True

        # /stream, /touchpad, /livestream (Tier 0 Real-Time 30 FPS Stream & Mobile Touch Trackpad)
        if lower in ("/stream", "stream", "/touchpad", "touchpad", "/livestream", "livestream", "/webtouch", "webtouch"):
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/stream", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            try:
                from live_screen_server import live_screen_server
                if not live_screen_server.is_running:
                    live_screen_server.start()
                live_screen_server.start_public_tunnel(timeout_sec=10.0)
                url = live_screen_server.get_public_url() or live_screen_server.get_url()
                screen_url = live_screen_server.get_public_screen_url() or live_screen_server.get_screen_url()
                local_screen_url = live_screen_server.get_screen_url()
                kb = {
                    "inline_keyboard": [
                        [{"text": "🌐 Open Real-Time Touch Screen (Works Anywhere)", "url": screen_url}],
                        [{"text": "🖐️ Open Full-Screen Glass Trackpad", "url": url}],
                        [{"text": "🖥️ In-Telegram Virtual Screen", "callback_data": "act:mouse:vscreen:25"}],
                        [{"text": "🔙 Main Menu", "callback_data": "act:cmd:menu"}]
                    ]
                }
                self._reply(
                    chat_id,
                    f"🌐 <b>Friday Real-Time Touch Screen & 30 FPS Stream</b>\n\n"
                    f"• <b>Live Touch Screen:</b> <a href=\"{screen_url}\">{screen_url}</a>\n"
                    f"• <b>Local Wi-Fi Link:</b> <code>{local_screen_url}</code>\n"
                    f"• <b>Gestures:</b> 1-finger slide to move mouse, tap to click, press &amp; hold to drag, 2-finger slide to scroll, 2-finger tap to right-click.",
                    on_reply,
                    reply_markup=kb
                )
            except Exception as e:
                self._reply(chat_id, f"⚠️ Stream server error: {html.escape(str(e)[:40])}", on_reply)
            return True

        # /mouse, /trackpad (Tier 0 Remote Virtual Mouse & Trackpad)
        # /mouse, /trackpad, /vscreen, /virtualscreen (Tier 0 Remote Virtual Mouse & Virtual Screen)
        if (
            lower in ("/mouse", "/trackpad", "/virtualmouse", "mouse", "trackpad", "/vscreen", "/virtualscreen", "vscreen", "virtualscreen")
            or lower.startswith(("/mouse", "/trackpad", "/vscreen", "/virtualscreen"))
        ):
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/mouse", args=raw, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            try:
                from ghost_cursor import ghost_cursor
                parts = lower.split()
                if lower.startswith(("/vscreen", "/virtualscreen")) or (len(parts) >= 2 and parts[1] in ("screen", "vscreen", "live", "view")):
                    if self.bot_bridge:
                        from telegram_extensions import send_live_virtual_screen
                        send_live_virtual_screen(self.bot_bridge, chat_id, zoom=("zoom" in lower))
                    else:
                        self._reply(chat_id, "🖥️ Live Virtual Screen is available via Telegram bot bridge, Sir.", on_reply)
                    return True
                elif len(parts) >= 2 and parts[1] in ("zoom", "loupe"):
                    if self.bot_bridge:
                        from telegram_extensions import send_live_virtual_screen
                        send_live_virtual_screen(self.bot_bridge, chat_id, zoom=True)
                    else:
                        self._reply(chat_id, "🔍 Precision Loupe is available via Telegram bot bridge, Sir.", on_reply)
                    return True
                elif len(parts) >= 3 and parts[1].isdigit() and parts[2].isdigit():
                    tx, ty = int(parts[1]), int(parts[2])
                    ok, msg = ghost_cursor.move_to(tx, ty, smooth=True)
                    self._reply(chat_id, f"🖱️ <b>Virtual Mouse:</b> {html.escape(msg)}", on_reply)
                    return True
                elif len(parts) == 2 and parts[1] == "click":
                    ok, msg = ghost_cursor.click()
                    self._reply(chat_id, f"🖱️ <b>Virtual Mouse:</b> {html.escape(msg)}", on_reply)
                    return True
                elif len(parts) == 2 and parts[1] in ("rightclick", "right"):
                    ok, msg = ghost_cursor.right_click()
                    self._reply(chat_id, f"🖱️ <b>Virtual Mouse:</b> {html.escape(msg)}", on_reply)
                    return True
                elif len(parts) == 2 and parts[1] in ("doubleclick", "double"):
                    ok, msg = ghost_cursor.double_click()
                    self._reply(chat_id, f"🖱️ <b>Virtual Mouse:</b> {html.escape(msg)}", on_reply)
                    return True

                if len(parts) >= 2 and parts[1] in ("text", "pad", "trackpad"):
                    if self.bot_bridge:
                        from telegram_extensions import send_mouse_trackpad_menu
                        send_mouse_trackpad_menu(self.bot_bridge, chat_id)
                    else:
                        st = ghost_cursor.get_status()
                        self._reply(chat_id, f"🖱️ <b>Virtual Mouse Trackpad</b>\n• Cursor: ({st['x']}, {st['y']})\n• Screen: {st['screen_width']}x{st['screen_height']}\n• Ghost Cursor: {'Enabled' if st['overlay_enabled'] else 'Disabled'}\nUse Telegram interactive trackpad or <code>/mouse &lt;x&gt; &lt;y&gt;</code>, Sir.", on_reply)
                    return True

                if self.bot_bridge:
                    from telegram_extensions import send_live_virtual_screen
                    send_live_virtual_screen(self.bot_bridge, chat_id, step=25)
                else:
                    st = ghost_cursor.get_status()
                    self._reply(chat_id, f"🖱️ <b>Virtual Mouse Trackpad</b>\n• Cursor: ({st['x']}, {st['y']})\n• Screen: {st['screen_width']}x{st['screen_height']}\n• Ghost Cursor: {'Enabled' if st['overlay_enabled'] else 'Disabled'}\nUse Telegram interactive trackpad or <code>/mouse &lt;x&gt; &lt;y&gt;</code>, Sir.", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Virtual mouse error: {html.escape(str(e)[:40])}", on_reply)
            return True

        # /voicevol, /vvol (Tier 0 Friday Voice Volume Control)
        if lower.startswith(("/voicevol", "/voice_volume", "/vvol")):
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/voicevol", args=raw, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            try:
                nums = re.findall(r"\d+", lower)
                if nums:
                    vol_val = max(0, min(100, int(nums[0])))
                    try:
                        from tts_engine import tts_engine
                        tts_engine.set_volume(vol_val)
                    except Exception:
                        pass
                    try:
                        cfg = load_config()
                        cfg["voice_volume"] = vol_val
                        save_config(cfg)
                    except Exception:
                        pass
                    if self.island_app:
                        try:
                            self.island_app.voice_volume = vol_val
                        except Exception:
                            pass
                    filled = int(round(vol_val / 10))
                    bar = "█" * filled + "░" * (10 - filled)
                    self._reply(chat_id, f"🗣️ <b>Friday Voice Volume Adjusted</b>\n\nLevel: <b>{vol_val}%</b> <code>[{bar}]</code>\nSpeech volume updated on workstation, Sir.", on_reply)
                    return True

                if self.bot_bridge:
                    from telegram_extensions import send_voice_volume_menu
                    send_voice_volume_menu(self.bot_bridge, chat_id)
                else:
                    v = load_config().get("voice_volume", 100)
                    self._reply(chat_id, f"🗣️ <b>Friday Voice Volume:</b> {v}%\nSend <code>/voicevol &lt;0-100&gt;</code> to adjust, Sir.", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Voice volume error: {html.escape(str(e)[:40])}", on_reply)
            return True

        # /permissions, /perms (Tier 0 Security Permissions Hub)
        if lower in ("/permissions", "/perms", "permissions"):
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/permissions", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            try:
                if self.bot_bridge:
                    from telegram_extensions import send_permissions_summary_menu
                    send_permissions_summary_menu(self.bot_bridge, chat_id)
                else:
                    from permissions import get_user_permissions
                    p = get_user_permissions()
                    lines = [f"• {k}: {'Enabled' if v else 'Disabled'}" for k, v in p.items()]
                    self._reply(chat_id, f"🛡️ <b>Friday Permissions Hub:</b>\n\n" + "\n".join(lines), on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Permissions error: {html.escape(str(e)[:40])}", on_reply)
            return True

        # /audit [n]
        if lower.startswith("/audit") and not lower.startswith("/auditverify"):
            parts = lower.split()
            count = 10
            if len(parts) > 1 and parts[1].isdigit():
                count = int(parts[1])
            entries = audit_logger.get_recent_entries(count)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id_str, source=source, command="/audit",
                args=f"count={count}", tier=TIER_0, approval="none", result="ok", duration_ms=dur
            )
            if not entries:
                self._reply(chat_id, "📋 <i>Audit log is currently empty, Sir.</i>", on_reply)
                return True

            lines = ["📋 <b>Recent Audit Records:</b>"]
            for e in entries:
                d = e.get("data", {})
                ts = d.get("timestamp", "").split("T")[-1][:8]
                cmd = d.get("command", "")
                res = d.get("result", "")
                tier = d.get("tier", 0)
                icon = "✅" if res == "ok" else ("❌" if res == "denied" else "⚠️")
                lines.append(f"{icon} <code>{ts}</code> [T{tier}] <b>{html.escape(cmd)}</b>: {res}")
            self._reply(chat_id, "\n".join(lines), on_reply)
            return True

        # /auditverify
        if lower == "/auditverify":
            ok, msg = audit_logger.verify_chain()
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id_str, source=source, command="/auditverify",
                args=None, tier=TIER_0, approval="none", result="ok" if ok else "error",
                error=None if ok else msg, duration_ms=dur
            )
            icon = "🛡️" if ok else "⚠️"
            self._reply(chat_id, f"{icon} <b>Audit Chain Integrity:</b>\n{html.escape(msg)}", on_reply)
            return True

        # /stop or cancel
        if lower in ("/stop", "stop", "cancel", "abort"):
            count = approval_manager.cancel_all()
            try:
                from routines import routine_manager
                routine_manager.stop_current_routine()
            except Exception:
                pass
            if self.island_app:
                self.island_app.after(0, self.island_app.interrupt_and_stop)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id_str, source=source, command="/stop",
                args=f"cancelled_approvals={count}", tier=TIER_0, approval="none", result="ok", duration_ms=dur
            )
            self._reply(chat_id, f"⏹ <b>Stopped, Sir.</b> All operations & {count} pending approvals cancelled.", on_reply)
            self._drive_aura("IDLE")
            return True

        # /get <path or name>
        if lower.startswith("/get"):
            target_query = raw[4:].strip()
            from file_transfer import file_transfer
            file_transfer.register_bridge(self.bot_bridge)
            file_transfer.request_get_file(user_id_str, chat_id, target_query, on_reply=lambda t: self._reply(chat_id, t, on_reply))
            return True

        # /send <path or name> [from <folder>]
        if lower.startswith(("/send ", "/sendfile ", "/senddoc ")):
            body = re.sub(r"^/(?:send|sendfile|senddoc)\s+", "", raw, flags=re.IGNORECASE).strip()
            folder_hint = None
            if " from " in body.lower():
                parts = re.split(r"\s+from\s+", body, flags=re.IGNORECASE, maxsplit=1)
                target_query = parts[0].strip().strip("'\"")
                folder_hint = parts[1].strip().strip("'\"")
            else:
                target_query = body.strip().strip("'\"")

            from file_transfer import file_transfer
            file_transfer.register_bridge(self.bot_bridge)
            file_transfer.send_file_to_telegram(
                user_id=user_id_str,
                chat_id=chat_id,
                filename_or_path=target_query,
                folder_hint=folder_hint,
                on_reply=lambda t: self._reply(chat_id, t, on_reply)
            )
            return True

        # /delete <path>
        if lower.startswith("/delete"):
            target_path = raw[7:].strip()
            from file_transfer import file_transfer
            file_transfer.register_bridge(self.bot_bridge)
            file_transfer.delete_file(user_id_str, chat_id, target_path, on_reply=lambda t: self._reply(chat_id, t, on_reply))
            return True

        # /inbox
        if lower == "/inbox":
            from file_transfer import file_transfer
            files = file_transfer.get_inbox_files(limit=10)
            if not files:
                self._reply(chat_id, "📥 <i>Your Friday Inbox is currently empty, Sir.</i>", on_reply)
                return True
            lines = ["📥 <b>Recent Files in Friday Inbox:</b>"]
            for i, f in enumerate(files, 1):
                m_time = time.strftime("%b %d %H:%M", time.localtime(f["mtime"]))
                lines.append(f"{i}. <code>{f['name']}</code> ({f['size_mb']:.2f} MB) - {m_time}")
            kb = {
                "inline_keyboard": [
                    [{"text": "📂 Open Inbox Folder", "callback_data": "act:open_inbox"}]
                ]
            }
            if self.bot_bridge:
                self.bot_bridge.send_message(chat_id, "\n".join(lines), reply_markup=kb)
            else:
                self._reply(chat_id, "\n".join(lines), on_reply)
            return True

        # /battery (Tier 0 Workstation Battery Status)
        if lower in ("/battery", "/power", "battery", "power"):
            from battery_service import battery_service
            status = battery_service.get_battery_status()
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/battery", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            if not status.get("available"):
                self._reply(chat_id, "🖥️ <b>System Power Status</b>\n\nThis workstation is running on direct desktop AC power.\nNo mobile battery detected, Sir.", on_reply)
            else:
                pct = status.get("percent", 100)
                bar = status.get("progress_bar", "██████████")
                state = "⚡ Charging" if status.get("plugged") else "🔋 On Battery"
                summary = status.get("summary", f"Sir, your battery is at {pct}%.")
                time_left = status.get("time_left_str", "")
                time_line = f"\n• <b>Estimate:</b> {html.escape(time_left)}" if time_left else ""
                prot_status = "Active (95% Cutoff)" if status.get("protection_enabled") else "Disabled"
                msg = f"🔋 <b>Workstation Battery Telemetry</b>\n\n• <b>Level:</b> {pct}% <code>[{bar}]</code>\n• <b>State:</b> {state}\n• <b>Protection:</b> {prot_status}{time_line}\n• <b>Summary:</b> <i>{html.escape(summary)}</i>"
                self._reply(chat_id, msg, on_reply)
            return True

        # /battery_protect (Tier 0 95% Battery Charge Protection)
        if lower in ("/battery_protect", "/protect_battery", "battery protect", "stop charging", "/stopcharging") or lower.startswith("/battery_protect"):
            from battery_service import battery_service
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/battery_protect", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            is_off = "off" in lower or "disable" in lower
            if is_off:
                battery_service.set_charge_protection(enabled=False)
                self._reply(chat_id, "🛡️ <b>Battery Protection Disabled</b>\n\nAutomatic 95% charging limit protection has been deactivated, Sir.", on_reply)
            else:
                battery_service.set_charge_protection(enabled=True, threshold_pct=95)
                st = battery_service.get_battery_status()
                pct = st.get("percent", 100)
                plugged = st.get("plugged", False)
                state = "⚡ Charging" if plugged else "🔋 On Battery"
                self._reply(
                    chat_id,
                    "🛡️ <b>95% Battery Protection Active</b>\n\n"
                    f"• Target Threshold: <b>95%</b>\n"
                    f"• Current Level: <b>{pct}%</b>\n"
                    f"• Power State: <b>{state}</b>\n\n"
                    f"<i>Friday will automatically prevent overcharging and signal cut-off when 95% is reached while Friday is active.</i>",
                    on_reply
                )
            return True

        # /volume, /mute, /unmute (Tier 0 Master Audio Controls)
        if lower.startswith(("/volume", "/mute", "/unmute")):
            from permissions import is_action_permitted
            ok, reason = is_action_permitted("VOLUME_SET")
            if not ok:
                self._reply(chat_id, f"🛡️ <b>Permission Denied</b>\n\n{reason}", on_reply)
                return True
            from sound_controller import sound_controller, make_volume_progress_bar
            dur = (time.perf_counter() - t0) * 1000
            if lower.startswith("/mute"):
                sound_controller.mute()
                curr_vol, _ = sound_controller.get_volume()
                bar = make_volume_progress_bar(curr_vol)
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/mute", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                self._reply(chat_id, f"🔇 <b>Master Audio Muted</b>\n\nLevel: <b>{curr_vol}%</b> <code>[{bar}]</code>\nUse <code>/unmute</code> to restore sound, Sir.", on_reply)
                return True
            elif lower.startswith("/unmute"):
                sound_controller.unmute()
                curr_vol, _ = sound_controller.get_volume()
                bar = make_volume_progress_bar(curr_vol)
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/unmute", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                self._reply(chat_id, f"🔊 <b>Master Audio Unmuted</b>\n\nLevel: <b>{curr_vol}%</b> <code>[{bar}]</code>\nSound restored, Sir.", on_reply)
                return True
            else:
                parts = lower.split()
                if len(parts) > 1 and parts[1].isdigit():
                    lvl = int(parts[1])
                    sound_controller.set_volume(lvl)
                    curr_vol, is_muted = sound_controller.get_volume()
                    bar = make_volume_progress_bar(curr_vol)
                    state_str = "🔇 Muted" if is_muted else "🔊 Active"
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/volume", args=f"level={lvl}", tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                    self._reply(chat_id, f"🔊 <b>Volume Adjusted</b>\n\nLevel: <b>{curr_vol}%</b> <code>[{bar}]</code>\nState: <b>{state_str}</b>", on_reply)
                else:
                    curr_vol, is_muted = sound_controller.get_volume()
                    bar = make_volume_progress_bar(curr_vol)
                    state_str = "🔇 Muted" if is_muted else "🔊 Active"
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/volume", args="query", tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                    self._reply(chat_id, f"🔊 <b>Current Sound Level</b>\n\nLevel: <b>{curr_vol}%</b> <code>[{bar}]</code>\nState: <b>{state_str}</b>\n\n<i>Tip: Send <code>/volume 80</code> or <code>/mute</code>.</i>", on_reply)
                return True

        # /scroll [up|down|top|bottom] (Tier 0 Screen Scroll)
        if lower.startswith("/scroll"):
            from screen_interactor import screen_interactor
            parts = lower.split()
            direction = "down"
            if len(parts) > 1 and parts[1] in ("up", "down", "top", "bottom"):
                direction = parts[1]
            ok, msg = screen_interactor.scroll(direction=direction)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/scroll", args=direction, tier=TIER_0, approval="none", result="ok" if ok else "error", duration_ms=dur)
            self._reply(chat_id, f"📜 <b>Screen Scroll:</b> {html.escape(msg)}", on_reply)
            return True

        # /readscreen or /screenread (Tier 0 Screen OCR Read)
        if lower in ("/readscreen", "/screenread", "readscreen", "read screen"):
            from screen_interactor import screen_interactor
            ok, text_read = screen_interactor.read_screen_text()
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/readscreen", args=None, tier=TIER_0, approval="none", result="ok" if ok else "error", duration_ms=dur)
            icon = "📖" if ok else "⚠️"
            self._reply(chat_id, f"{icon} <b>Text on Your Desktop Screen:</b>\n\n{html.escape(text_read)}", on_reply)
            return True

        # /vision or /analyze (Tier 0 AI Screen Inspection)
        if lower.startswith(("/vision", "/analyze", "/screenlook")):
            from screen_interactor import screen_interactor
            parts = raw.split(maxsplit=1)
            q = parts[1].strip() if len(parts) > 1 else "What is currently visible on my desktop screen?"
            ok, answer = screen_interactor.analyze_screen_with_ai(q)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/vision", args=q, tier=TIER_0, approval="none", result="ok" if ok else "error", duration_ms=dur)
            self._reply(chat_id, f"👁️ <b>Screen Vision Analysis:</b>\n\n{html.escape(answer)}", on_reply)
            return True

        # /click <target> (Tier 0 Precision GUI Click)
        if lower.startswith("/click"):
            from screen_interactor import screen_interactor
            parts = raw.split(maxsplit=1)
            target = parts[1].strip() if len(parts) > 1 else ""
            if not target:
                self._reply(chat_id, "Usage: <code>/click &lt;button/text name&gt;</code>, Sir.", on_reply)
                return True
            ok, msg = screen_interactor.click_target(target)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/click", args=target, tier=TIER_0, approval="none", result="ok" if ok else "error", duration_ms=dur)
            icon = "🎯" if ok else "⚠️"
            self._reply(chat_id, f"{icon} <b>Screen Click:</b> {html.escape(msg)}", on_reply)
            return True

        # /music, /musicmode, /exitmusic (Tier 0 Friday Interactive Music Player)
        if lower in ("/music", "/musicmode", "music mode"):
            if self.island_app and hasattr(self.island_app, "open_music_player_mode"):
                self.island_app.after(0, lambda: self.island_app.open_music_player_mode(spoken_reply="Music mode activated from Telegram, Sir."))
                self._reply(chat_id, "🎵 <b>Friday Music Player Mode Activated on Desktop, Sir.</b>\nExpanded player with dancing equalizer and controls is visible on your screen.", on_reply)
            else:
                self._reply(chat_id, "🎵 <b>Music Mode Activated, Sir.</b>", on_reply)
            return True
        if lower in ("/exitmusic", "/closemusic", "exit music mode"):
            if self.island_app and hasattr(self.island_app, "exit_music_mode"):
                self.island_app.after(0, self.island_app.exit_music_mode)
                self._reply(chat_id, "🎵 <b>Exited Music Player Mode on Desktop, Sir.</b>", on_reply)
            else:
                self._reply(chat_id, "🎵 <b>Exited Music Mode, Sir.</b>", on_reply)
            return True

        # /play <query>, /pause, /resume, /next, /prev (Tier 0 Media & Spotify Controls)
        if lower.startswith("/play ") or lower in ("/pause", "/resume", "/next", "/prev", "/previous"):
            try:
                from spotify_controller import spotify_controller
                dur = (time.perf_counter() - t0) * 1000
                if lower.startswith("/play "):
                    query = raw[6:].strip()
                    spotify_controller.play_music(query)
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/play", args=query, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                    self._reply(chat_id, f"🎵 <b>Playing:</b> {html.escape(query)}, Sir.", on_reply)
                elif lower == "/pause":
                    spotify_controller.pause_music()
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/pause", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                    self._reply(chat_id, "⏸️ <b>Media paused, Sir.</b>", on_reply)
                elif lower == "/resume":
                    spotify_controller.resume_music()
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/resume", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                    self._reply(chat_id, "▶️ <b>Media resumed, Sir.</b>", on_reply)
                elif lower == "/next":
                    spotify_controller.next_track()
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/next", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                    self._reply(chat_id, "⏭️ <b>Skipped to next track, Sir.</b>", on_reply)
                elif lower in ("/prev", "/previous"):
                    spotify_controller.previous_track()
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/prev", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                    self._reply(chat_id, "⏮️ <b>Returned to previous track, Sir.</b>", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Media control error: {html.escape(str(e)[:40])}", on_reply)
            return True

        # /cache, /clearcache, /clear_cache, /cleartemp (Tier 0 Cache & Storage Maintenance)
        if lower in ("/cache", "/clearcache", "/clear_cache", "/cleartemp", "cache", "clearcache"):
            try:
                from cache_manager import cache_manager
                dur = (time.perf_counter() - t0) * 1000
                if lower in ("/cache", "cache"):
                    stats = cache_manager.get_cache_stats()
                    cat_lines = []
                    for cat_name, cat_info in stats.get("categories", {}).items():
                        cat_lines.append(
                            f"• <b>{cat_name.replace('_', ' ').title()}:</b> "
                            f"{cat_info.get('count', 0)} item(s) ({cat_info.get('mb', 0.0):.2f} MB)"
                        )
                    cat_str = "\n".join(cat_lines) if cat_lines else "• Cache is completely empty."
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/cache", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                    self._reply(
                        chat_id,
                        f"💾 <b>Friday Cache Telemetry</b>\n\n"
                        f"• <b>Total Items:</b> {stats.get('total_files', 0)}\n"
                        f"• <b>Total Size:</b> {stats.get('total_mb', 0.0):.2f} MB\n\n"
                        f"{cat_str}\n\n"
                        f"<i>Send /clearcache to wipe all temporary files, screenshots, and past orders.</i>",
                        on_reply,
                    )
                else:
                    res = cache_manager.clear_cache()
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/clearcache", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                    self._reply(
                        chat_id,
                        f"🧹 <b>Friday Cache Purged</b>\n\n"
                        f"• <b>Items Removed:</b> {res.get('files_deleted', 0)}\n"
                        f"• <b>Space Freed:</b> {res.get('mb_freed', 0.0):.2f} MB\n"
                        f"• <b>Categories Cleared:</b> All temporary files, screenshots, voice clips, logs & memory history.",
                        on_reply,
                    )
            except Exception as e:
                self._reply(chat_id, f"⚠️ Cache operation failed: {html.escape(str(e)[:40])}", on_reply)
            return True

        # /sleep (Tier 1 Sleep Workstation)
        if lower == "/sleep":
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/sleep", args=None, tier=TIER_1, approval="none", result="ok", duration_ms=dur)
            try:
                if os.environ.get("FRIDAY_TEST_MODE") == "1":
                    self._reply(chat_id, "🌙 <b>PC Sleep triggered (test mode), Sir.</b>", on_reply)
                else:
                    from system_power import sleep_pc
                    self._reply(chat_id, "🌙 <b>Putting PC to sleep, Sir.</b>", on_reply)
                    threading.Thread(target=sleep_pc, daemon=True).start()
            except Exception as e:
                self._reply(chat_id, f"⚠️ Sleep error: {html.escape(str(e)[:40])}", on_reply)
            return True

        # /contacts or /savecontact (Tier 0 Contact Book)
        if lower.startswith(("/contacts", "/savecontact", "/contact")):
            from app_brain import app_brain
            dur = (time.perf_counter() - t0) * 1000
            if lower.startswith("/savecontact") or lower.startswith("/contact save"):
                parts = raw.split()
                name, phone = "", ""
                if lower.startswith("/savecontact") and len(parts) >= 3:
                    name, phone = parts[1], parts[2]
                elif lower.startswith("/contact save") and len(parts) >= 4:
                    name, phone = parts[2], parts[3]
                if not name or not phone:
                    self._reply(chat_id, "Usage: <code>/savecontact &lt;name&gt; &lt;phone&gt;</code>, Sir.", on_reply)
                    return True
                ok, msg = app_brain.save_contact(name, phone)
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/savecontact", args=f"{name}:{phone}", tier=TIER_0, approval="none", result="ok" if ok else "error", duration_ms=dur)
                self._reply(chat_id, f"📇 <b>Contact Saved:</b> {html.escape(msg)}", on_reply)
                return True
            else:
                contacts = app_brain.list_contacts()
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/contacts", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                if contacts:
                    lines = ["📇 <b>Saved Contacts:</b>"]
                    for k, v in contacts.items():
                        lines.append(f"• <b>{html.escape(k.title())}</b>: <code>{html.escape(v)}</code>")
                    self._reply(chat_id, "\n".join(lines), on_reply)
                else:
                    self._reply(chat_id, "📇 <i>No contacts saved yet, Sir. Use /savecontact <name> <phone>.</i>", on_reply)
                return True

        # /whatsapp (Tier 0 WhatsApp Messaging)
        if lower.startswith("/whatsapp"):
            from app_brain import app_brain
            parts = raw.split(maxsplit=2)
            if len(parts) < 3:
                self._reply(chat_id, "Usage: <code>/whatsapp &lt;contact&gt; &lt;message&gt;</code>, Sir.", on_reply)
                return True
            contact, message_text = parts[1].strip(), parts[2].strip()
            ok, msg = app_brain.send_whatsapp(contact, message_text)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/whatsapp", args=f"{contact}:{message_text}", tier=TIER_0, approval="none", result="ok" if ok else "error", duration_ms=dur)
            self._reply(chat_id, f"💬 <b>WhatsApp:</b> {html.escape(msg)}", on_reply)
            return True

        # /location, /whereami, /gps, /near (Tier 0 Location & Proximity)
        if lower.startswith(("/location", "/whereami", "/gps", "/near")):
            from location_service import location_service
            dur = (time.perf_counter() - t0) * 1000
            if lower in ("/location stop", "/gps stop"):
                location_service.stop_live_tracking()
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/location stop", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                self._reply(chat_id, "⏹️ <b>Continuous live GPS tracking has been stopped, Sir.</b>", on_reply)
                return True
            elif lower in ("/location live", "/gps live"):
                is_active = location_service.is_live_tracking_active()
                loc = location_service.get_location() or {}
                if is_active:
                    rem_sec = max(0, int(loc.get("live_expires_at", 0) - time.time()))
                    hrs = rem_sec // 3600
                    mins = (rem_sec % 3600) // 60
                    addr = loc.get("address", "Current area")
                    lat = loc.get("latitude", 0.0)
                    lon = loc.get("longitude", 0.0)
                    self._reply(chat_id, f"🟢 <b>Live Tracking Active ({hrs}h {mins}m)</b>\nArea: {html.escape(addr)}\nCoords: <code>{lat:.4f}, {lon:.4f}</code>", on_reply)
                else:
                    self._reply(chat_id, "📍 <i>Live GPS tracking is inactive, Sir. Share live location in Telegram to activate.</i>", on_reply)
                return True
            elif lower.startswith("/near"):
                parts = raw.split(maxsplit=1)
                cat = parts[1].strip() if len(parts) > 1 else "medicals"
                res = location_service.find_nearby_places(cat)
                places = res.get("places", [])
                summary = res.get("voice_summary", "")
                lines = [f"📍 <b>{cat.title()} Near You:</b>", f"<i>{html.escape(summary)}</i>\n"]
                for i, p in enumerate(places[:5], 1):
                    lines.append(f"{i}. <b>{html.escape(p['name'])}</b> ({html.escape(p['distance_str'])})\n   <code>{html.escape(p['address'])}</code>")
                self._reply(chat_id, "\n".join(lines), on_reply)
                return True
            else:
                loc = location_service.get_location()
                if loc and location_service.is_location_granted():
                    lat = loc.get("latitude")
                    lon = loc.get("longitude")
                    addr = loc.get("address", "Current Area")
                    maps_url = f"https://www.google.com/maps/@{lat},{lon},15z"
                    self._reply(chat_id, f"📍 <b>Current Location:</b>\n{html.escape(addr)}\nCoords: <code>{lat:.4f}, {lon:.4f}</code>\n🔗 {maps_url}", on_reply)
                else:
                    bot_token = self.bot_bridge.bot_token if self.bot_bridge else ""
                    location_service.request_location_from_telegram(bot_token, chat_id)
                    self._reply(chat_id, "📍 <i>Location not yet authorized, Sir. Please send your location using the Telegram attachment menu (📎 -> Location).</i>", on_reply)
                return True

        # /hide, /show (Tier 0 Friday Dynamic Island Visibility)
        if lower in ("/hide", "hide friday", "hide island", "hide"):
            if self.island_app and hasattr(self.island_app, "_update_visibility"):
                self.island_app.is_manually_hidden = True
                self.island_app.after(0, self.island_app._update_visibility)
                self._reply(chat_id, "🙈 <b>Friday Dynamic Island is now hidden on your desktop, Sir.</b>\nUse <code>/show</code> to reveal it anytime.", on_reply)
            else:
                self._reply(chat_id, "🙈 <b>Friday Hidden, Sir.</b>", on_reply)
            return True
        if lower in ("/show", "show friday", "show island", "show"):
            if self.island_app and hasattr(self.island_app, "_update_visibility"):
                self.island_app.is_manually_hidden = False
                self.island_app.after(0, self.island_app._update_visibility)
                self._reply(chat_id, "✨ <b>Friday Dynamic Island is now restored on your desktop, Sir.</b>", on_reply)
            else:
                self._reply(chat_id, "✨ <b>Friday Restored, Sir.</b>", on_reply)
            return True

        # /layout [coding|tile|focus] (Tier 0 Desktop Window Layouts)
        if lower.startswith("/layout") or lower in ("/coding", "/tile", "/focuswin"):
            from window_automator import arrange_coding_layout, tile_split_50_50, focus_active_window
            l_type = "coding"
            if "tile" in lower or lower == "/tile":
                l_type = "tile"
            elif "focus" in lower or lower == "/focuswin":
                l_type = "focus"
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/layout", args=l_type, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            if l_type == "coding":
                count = arrange_coding_layout()
                self._reply(chat_id, f"📐 <b>Coding Layout Applied:</b> Arranged {count} windows (IDE 55% Left & Browser 45% Right), Sir.", on_reply)
            elif l_type == "tile":
                count = tile_split_50_50()
                self._reply(chat_id, f"📐 <b>Tile Split Applied:</b> Arranged {count} windows side-by-side (50/50), Sir.", on_reply)
            elif l_type == "focus":
                count = focus_active_window()
                self._reply(chat_id, f"🎯 <b>Focus Mode Applied:</b> Minimized {count} background windows, Sir.", on_reply)
            return True

        # /minimize, /maximize, /restore (Tier 0 Window State Control)
        if lower.startswith(("/minimize", "/minimise", "/maximize", "/maximise", "/restore")):
            from window_automator import set_window_state
            parts = raw.strip().split(maxsplit=1)
            cmd_word = parts[0].lstrip("/").lower()
            act = "minimize" if cmd_word.startswith("minim") else ("maximize" if cmd_word.startswith("maxim") else "restore")
            tgt = parts[1].strip() if len(parts) > 1 else ""
            ok, msg = set_window_state(act, tgt)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command=f"/{act}", args=tgt or None, tier=TIER_0, approval="none", result="ok" if ok else "error", duration_ms=dur)
            icon = ("🗖" if act == "maximize" else "🗕") if ok else "⚠️"
            self._reply(chat_id, f"{icon} <b>Window {act.title()}:</b> {html.escape(msg)}", on_reply)
            return True

        # /alerts [on|off]
        if lower.startswith("/alerts"):
            parts = lower.split()
            cfg = load_config()
            alerts_cfg = cfg.setdefault("alerts", {})
            if len(parts) > 1:
                sub = parts[1]
                if sub in ("on", "enable", "true"):
                    alerts_cfg["enabled"] = True
                    save_config(cfg)
                    self._reply(chat_id, "🔔 <b>Phone Alerts Enabled, Sir.</b>", on_reply)
                    return True
                elif sub in ("off", "disable", "false"):
                    alerts_cfg["enabled"] = False
                    save_config(cfg)
                    self._reply(chat_id, "🔕 <b>Phone Alerts Disabled, Sir.</b>", on_reply)
                    return True
            st = "Enabled" if alerts_cfg.get("enabled", True) else "Disabled"
            q = alerts_cfg.get("quiet_hours", "23:30-07:00")
            self._reply(chat_id, f"🔔 <b>Phone Alerts Status:</b> {st}\n• Quiet Hours: <code>{q}</code>\nUse <code>/alerts on|off</code> or <code>/quiet &lt;start-end&gt;</code>.", on_reply)
            return True

        # /quiet <start-end|off>
        if lower.startswith("/quiet"):
            parts = raw.split(maxsplit=1)
            cfg = load_config()
            alerts_cfg = cfg.setdefault("alerts", {})
            if len(parts) > 1:
                arg = parts[1].strip()
                if arg.lower() in ("off", "disable", "none"):
                    alerts_cfg["quiet_hours"] = "off"
                    save_config(cfg)
                    self._reply(chat_id, "🔔 <b>Quiet Hours Disabled, Sir.</b>", on_reply)
                    return True
                else:
                    alerts_cfg["quiet_hours"] = arg
                    save_config(cfg)
                    self._reply(chat_id, f"🌙 <b>Quiet Hours Set, Sir:</b> <code>{arg}</code>\nNon-critical notifications will be silenced during this window.", on_reply)
                    return True
            cur_q = alerts_cfg.get("quiet_hours", "23:30-07:00")
            self._reply(chat_id, f"🌙 Current Quiet Hours: <code>{cur_q}</code>\nUsage: <code>/quiet 23:00-08:00</code> or <code>/quiet off</code>.", on_reply)
            return True

        # /clip read (Tier 0 direct PC clipboard read)
        if lower in ("/clip read", "clip read"):
            from clipboard_sync import clipboard_sync
            clipboard_sync.handle_read_clip(user_id_str, chat_id, on_reply=lambda t: self._reply(chat_id, t, on_reply))
            return True

        # /clip Family (Clipboard History Management, Tier 1 / Tier 2)
        if lower == "/clip" or lower.startswith("/clip "):
            cfg = load_config()
            if not cfg.get("clipboard_history_enabled", True):
                self._reply(chat_id, "Clipboard history is off. Turn it on in Friday settings.", on_reply)
                return True

            from clipboard_manager import clipboard_manager, is_secret_like
            from clipboard_sync import looks_like_secret

            # /clip clear (Tier 2, PIN + Approve)
            if lower in ("/clip clear", "clip clear"):
                if not pin_security.is_unlocked():
                    self._reply(chat_id, "🔒 <b>Tier 2 Authorization Required</b>\nPlease send your PIN to unlock clipboard clearing, Sir.", on_reply)
                    return True
                desc = "Clear all clipboard history"
                def _do_clear():
                    cnt = clipboard_manager.history_store.clear(keep_pinned=False)
                    dur = (time.perf_counter() - t0) * 1000
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/clip clear", args=None, tier=TIER_2, approval="approved", result="ok", duration_ms=dur)
                    self._reply(chat_id, f"🧹 <b>Clipboard History Cleared, Sir:</b> Removed {cnt} items.", on_reply)
                approval = approval_manager.create_approval(
                    action=desc, tier=TIER_2, user_id=user_id_str, chat_id=chat_id,
                    payload={"command": "/clip clear"}, on_approve=_do_clear,
                    on_deny=lambda r="": self._reply(chat_id, f"❌ Clipboard clear cancelled: {r}", on_reply)
                )
                if self.bot_bridge:
                    kb = approval_manager.build_inline_keyboard(approval.token_id)
                    self.bot_bridge.send_message(chat_id, f"🚨 <b>HIGH-RISK ACTION (Tier 2):</b>\nClear all clipboard history?", reply_markup=kb, parse_mode="HTML")
                elif on_reply:
                    on_reply("🚨 Approval Required (Tier 2): Clear all clipboard history?")
                return True

            # /clip copy <n> (Tier 1)
            if lower.startswith("/clip copy"):
                parts = lower.split()
                if len(parts) < 3 or not parts[2].isdigit():
                    self._reply(chat_id, "Usage: <code>/clip copy &lt;n&gt;</code>, Sir.", on_reply)
                    return True
                n = int(parts[2])
                desc = f"Copy clipboard item #{n} to PC"
                def _do_copy():
                    items = [i for i in clipboard_manager.history_store.get_recent(limit=50) if not is_secret_like(i.get("text", "")) and not looks_like_secret(i.get("text", ""))]
                    if 1 <= n <= len(items):
                        item = items[n - 1]
                        from clipboard_manager import set_clipboard_text
                        ok = set_clipboard_text(item["text"])
                        dur = (time.perf_counter() - t0) * 1000
                        audit_logger.log_entry(user_id=user_id_str, source=source, command="/clip copy", args=f"n={n}", tier=TIER_1, approval="approved", result="ok" if ok else "error", duration_ms=dur)
                        if ok:
                            self._reply(chat_id, f"📋 <b>Copied Item #{n} to PC Clipboard, Sir.</b>", on_reply)
                        else:
                            self._reply(chat_id, f"⚠️ Failed to copy item #{n} to PC clipboard.", on_reply)
                    else:
                        self._reply(chat_id, f"⚠️ Item #{n} not found in clipboard history, Sir.", on_reply)
                approval = approval_manager.create_approval(
                    action=desc, tier=TIER_1, user_id=user_id_str, chat_id=chat_id,
                    payload={"command": f"/clip copy {n}"}, on_approve=_do_copy,
                    on_deny=lambda r="": self._reply(chat_id, f"❌ Copy cancelled: {r}", on_reply)
                )
                if self.bot_bridge:
                    kb = approval_manager.build_inline_keyboard(approval.token_id)
                    self.bot_bridge.send_message(chat_id, f"⚠️ <b>Approval Required (Tier 1):</b>\nCopy clipboard item #{n} to PC clipboard?", reply_markup=kb, parse_mode="HTML")
                elif on_reply:
                    on_reply(f"⚠️ Approval Required (Tier 1): Copy clipboard item #{n} to PC?")
                return True

            # /clip pin <n> (Tier 1)
            if lower.startswith("/clip pin"):
                parts = lower.split()
                if len(parts) < 3 or not parts[2].isdigit():
                    self._reply(chat_id, "Usage: <code>/clip pin &lt;n&gt;</code>, Sir.", on_reply)
                    return True
                n = int(parts[2])
                desc = f"Pin clipboard item #{n}"
                def _do_pin():
                    items = [i for i in clipboard_manager.history_store.get_recent(limit=50) if not is_secret_like(i.get("text", "")) and not looks_like_secret(i.get("text", ""))]
                    if 1 <= n <= len(items):
                        item = items[n - 1]
                        ok = clipboard_manager.history_store.pin_item(item["id"])
                        dur = (time.perf_counter() - t0) * 1000
                        audit_logger.log_entry(user_id=user_id_str, source=source, command="/clip pin", args=f"n={n}", tier=TIER_1, approval="approved", result="ok" if ok else "error", duration_ms=dur)
                        self._reply(chat_id, f"📌 <b>Item #{n} pinned in clipboard history, Sir.</b>", on_reply)
                    else:
                        self._reply(chat_id, f"⚠️ Item #{n} not found in clipboard history, Sir.", on_reply)
                approval = approval_manager.create_approval(
                    action=desc, tier=TIER_1, user_id=user_id_str, chat_id=chat_id,
                    payload={"command": f"/clip pin {n}"}, on_approve=_do_pin,
                    on_deny=lambda r="": self._reply(chat_id, f"❌ Pin cancelled: {r}", on_reply)
                )
                if self.bot_bridge:
                    kb = approval_manager.build_inline_keyboard(approval.token_id)
                    self.bot_bridge.send_message(chat_id, f"⚠️ <b>Approval Required (Tier 1):</b>\nPin clipboard item #{n} in history?", reply_markup=kb, parse_mode="HTML")
                elif on_reply:
                    on_reply(f"⚠️ Approval Required (Tier 1): Pin clipboard item #{n}?")
                return True

            # /clip delete <n> (Tier 1)
            if lower.startswith("/clip delete"):
                parts = lower.split()
                if len(parts) < 3 or not parts[2].isdigit():
                    self._reply(chat_id, "Usage: <code>/clip delete &lt;n&gt;</code>, Sir.", on_reply)
                    return True
                n = int(parts[2])
                desc = f"Delete clipboard item #{n}"
                def _do_del():
                    items = [i for i in clipboard_manager.history_store.get_recent(limit=50) if not is_secret_like(i.get("text", "")) and not looks_like_secret(i.get("text", ""))]
                    if 1 <= n <= len(items):
                        item = items[n - 1]
                        ok = clipboard_manager.history_store.delete_item(item["id"])
                        dur = (time.perf_counter() - t0) * 1000
                        audit_logger.log_entry(user_id=user_id_str, source=source, command="/clip delete", args=f"n={n}", tier=TIER_1, approval="approved", result="ok" if ok else "error", duration_ms=dur)
                        self._reply(chat_id, f"🗑️ <b>Item #{n} deleted from clipboard history, Sir.</b>", on_reply)
                    else:
                        self._reply(chat_id, f"⚠️ Item #{n} not found in clipboard history, Sir.", on_reply)
                approval = approval_manager.create_approval(
                    action=desc, tier=TIER_1, user_id=user_id_str, chat_id=chat_id,
                    payload={"command": f"/clip delete {n}"}, on_approve=_do_del,
                    on_deny=lambda r="": self._reply(chat_id, f"❌ Delete cancelled: {r}", on_reply)
                )
                if self.bot_bridge:
                    kb = approval_manager.build_inline_keyboard(approval.token_id)
                    self.bot_bridge.send_message(chat_id, f"⚠️ <b>Approval Required (Tier 1):</b>\nDelete clipboard item #{n} from history?", reply_markup=kb, parse_mode="HTML")
                elif on_reply:
                    on_reply(f"⚠️ Approval Required (Tier 1): Delete clipboard item #{n}?")
                return True

            # /clip search <text> (Tier 1)
            if lower.startswith("/clip search"):
                parts = raw.split(maxsplit=2)
                search_query = parts[2].strip() if len(parts) > 2 else ""
                if not search_query:
                    self._reply(chat_id, "Usage: <code>/clip search &lt;text&gt;</code>, Sir.", on_reply)
                    return True
                desc = f"Search clipboard: {search_query[:25]}"
                def _do_search():
                    raw_hits = clipboard_manager.history_store.search(search_query, limit=10)
                    hits = [h for h in raw_hits if not is_secret_like(h.get("text", "")) and not looks_like_secret(h.get("text", ""))]
                    dur = (time.perf_counter() - t0) * 1000
                    audit_logger.log_entry(user_id=user_id_str, source=source, command="/clip search", args=search_query, tier=TIER_1, approval="approved", result="ok", duration_ms=dur)
                    if not hits:
                        self._reply(chat_id, f"📋 <i>No clipboard items found matching</i> '<b>{html.escape(search_query)}</b>', Sir.", on_reply)
                        return
                    lines = [f"📋 <b>Clipboard Matches for</b> '<code>{html.escape(search_query)}</code>':"]
                    for idx, it in enumerate(hits[:10], 1):
                        tag = it.get("tag") or "TEXT"
                        snip = it.get("text", "").strip().replace("\n", " ")
                        if len(snip) > 45:
                            snip = snip[:42] + "..."
                        pin_mark = "📌 " if it.get("is_pinned") else ""
                        lines.append(f"{idx}. {pin_mark}[<code>{html.escape(tag)}</code>] <i>\"{html.escape(snip)}\"</i>")
                    self._reply(chat_id, "\n".join(lines), on_reply)
                approval = approval_manager.create_approval(
                    action=desc, tier=TIER_1, user_id=user_id_str, chat_id=chat_id,
                    payload={"query": search_query}, on_approve=_do_search,
                    on_deny=lambda r="": self._reply(chat_id, f"❌ Search cancelled: {r}", on_reply)
                )
                if self.bot_bridge:
                    kb = approval_manager.build_inline_keyboard(approval.token_id)
                    self.bot_bridge.send_message(chat_id, f"⚠️ <b>Approval Required (Tier 1):</b>\nSearch clipboard history for '<b>{html.escape(search_query)}</b>'?", reply_markup=kb, parse_mode="HTML")
                elif on_reply:
                    on_reply(f"⚠️ Approval Required (Tier 1): Search clipboard for '{search_query}'?")
                return True

            # /clip (Show last 5 items, Tier 1)
            desc = "View Clipboard History"
            def _do_show():
                raw_items = clipboard_manager.history_store.get_recent(limit=10)
                items = [i for i in raw_items if not is_secret_like(i.get("text", "")) and not looks_like_secret(i.get("text", ""))][:5]
                dur = (time.perf_counter() - t0) * 1000
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/clip", args="limit=5", tier=TIER_1, approval="approved", result="ok", duration_ms=dur)
                if not items:
                    self._reply(chat_id, "📋 <i>Clipboard history is empty, Sir.</i>", on_reply)
                    return
                lines = ["📋 <b>Recent Clipboard History (Last 5):</b>"]
                for idx, it in enumerate(items, 1):
                    tag = it.get("tag") or "TEXT"
                    snip = it.get("text", "").strip().replace("\n", " ")
                    if len(snip) > 45:
                        snip = snip[:42] + "..."
                    pin_mark = "📌 " if it.get("is_pinned") else ""
                    lines.append(f"{idx}. {pin_mark}[<code>{html.escape(tag)}</code>] <i>\"{html.escape(snip)}\"</i>")
                lines.append("\n<i>Use <code>/clip copy &lt;n&gt;</code>, <code>/clip pin &lt;n&gt;</code>, or <code>/clip delete &lt;n&gt;</code></i>")
                self._reply(chat_id, "\n".join(lines), on_reply)
            approval = approval_manager.create_approval(
                action=desc, tier=TIER_1, user_id=user_id_str, chat_id=chat_id,
                payload={"limit": 5}, on_approve=_do_show,
                on_deny=lambda r="": self._reply(chat_id, f"❌ View cancelled: {r}", on_reply)
            )
            if self.bot_bridge:
                kb = approval_manager.build_inline_keyboard(approval.token_id)
                self.bot_bridge.send_message(chat_id, "⚠️ <b>Approval Required (Tier 1):</b>\nView last 5 clipboard history items?", reply_markup=kb, parse_mode="HTML")
            elif on_reply:
                on_reply("⚠️ Approval Required (Tier 1): View last 5 clipboard history items?")
            return True

        # /setclip <text>
        if lower.startswith("/setclip"):
            clip_text = raw[8:].strip()
            from clipboard_sync import clipboard_sync
            clipboard_sync.register_bridge(self.bot_bridge)
            clipboard_sync.register_island(self.island_app)
            clipboard_sync.request_set_clip(user_id_str, chat_id, clip_text, on_reply=lambda t: self._reply(chat_id, t, on_reply))
            return True

        # /clipsync [on|off]
        if lower.startswith("/clipsync"):
            parts = lower.split()
            from clipboard_sync import clipboard_sync
            clipboard_sync.register_bridge(self.bot_bridge)
            clipboard_sync.register_island(self.island_app)
            cfg = load_config()
            if len(parts) > 1:
                sub = parts[1]
                if sub in ("on", "enable", "true"):
                    cfg["clipboard_sync_auto"] = True
                    save_config(cfg)
                    clipboard_sync.start_auto_sync()
                    self._reply(chat_id, "📋 <b>Clipboard Auto-Sync Activated, Sir:</b> PC clipboard changes will be pushed to Telegram.", on_reply)
                    return True
                elif sub in ("off", "disable", "false"):
                    cfg["clipboard_sync_auto"] = False
                    save_config(cfg)
                    clipboard_sync.stop_auto_sync()
                    self._reply(chat_id, "📋 <b>Clipboard Auto-Sync Deactivated, Sir.</b>", on_reply)
                    return True
            st = "Active" if cfg.get("clipboard_sync_auto", False) else "Inactive"
            self._reply(chat_id, f"📋 <b>Clipboard Auto-Sync:</b> {st}\nUse <code>/clipsync on</code> or <code>/clipsync off</code>.", on_reply)
            return True

        # /wake [on|off] or wake / /wake up / wake up friday
        if lower.startswith("/wake") or lower in (
            "wake", "wake up", "wakeup", "/wakeup",
            "wake friday", "wake up friday", "friday wake", "friday wake up",
            "hey friday wake up", "friday wakeup",
        ):
            parts = lower.split()
            if lower.startswith("/wake") and len(parts) > 1 and parts[1] in ("on", "enable", "true", "off", "disable", "false"):
                from wake_word import wake_word
                sub = parts[1]
                if sub in ("on", "enable", "true"):
                    wake_word.set_enabled(True)
                    self._reply(chat_id, "🎙️ <b>Wake Word Detection Enabled, Sir:</b> Listening for 'Hey Jarvis'.", on_reply)
                    return True
                wake_word.set_enabled(False)
                self._reply(chat_id, "🎙️ <b>Wake Word Detection Disabled, Sir.</b>", on_reply)
                return True

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/wake", args=raw, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            if self.island_app:
                app = self.island_app
                def _wake_ui():
                    try:
                        app.is_manually_hidden = False
                        app.is_game_hidden = False
                        if hasattr(app, "_update_visibility"):
                            app._update_visibility()
                        if hasattr(app, "deiconify"):
                            app.deiconify()
                        if hasattr(app, "lift"):
                            app.lift()
                        if hasattr(app, "wake_up"):
                            app.wake_up("Online and ready, Sir.")
                        elif hasattr(app, "_set_idle"):
                            app.is_sleeping = False
                            app._set_idle()
                    except Exception as wake_err:
                        print(f"[Dispatcher] Wake UI error: {wake_err}")
                if hasattr(app, "after"):
                    app.after(0, _wake_ui)
                elif hasattr(app, "run_on_ui"):
                    app.run_on_ui(_wake_ui)
                else:
                    _wake_ui()
                self._reply(chat_id, "✨ <b>Friday is Awake & Online!</b>\n\nRestored from sleep mode and ready for your commands, Sir.", on_reply)
            else:
                self._reply(chat_id, "✨ <b>Friday is active and listening, Sir.</b>", on_reply)
            return True

        # /schedule [free <time> | add <title> at <time>]
        if lower == "/schedule" or lower.startswith("/schedule "):
            arg = raw.split(maxsplit=1)[1].strip() if " " in raw else ""
            try:
                from google_calendar import calendar_manager, parse_natural_time
                if arg.lower().startswith("free "):
                    _, msg_f = calendar_manager.is_free_at(arg[5:].strip())
                    self._reply(chat_id, f"📅 {html.escape(msg_f)}", on_reply)
                elif arg.lower().startswith("add ") and " at " in arg.lower():
                    body = arg[4:].strip()
                    idx = body.lower().rfind(" at ")
                    title_part, time_part = body[:idx].strip(), body[idx + 4:].strip()
                    dt = parse_natural_time(time_part)
                    if dt:
                        _, msg_c, _ = calendar_manager.create_event(title_part, dt)
                        self._reply(chat_id, f"📅 {html.escape(msg_c)}", on_reply)
                    else:
                        self._reply(chat_id, "⚠️ Could not parse time. Example: <code>/schedule add Sync at 4 PM</code>", on_reply)
                else:
                    self._reply(chat_id, f"📅 <pre>{html.escape(calendar_manager.format_today_schedule())}</pre>", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Calendar error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /digest [morning|evening]
        if lower == "/digest" or lower.startswith("/digest "):
            try:
                from assistant_tools import build_daily_digest
                period = "evening" if "evening" in lower else "morning"
                self._reply(chat_id, f"☀️ <pre>{html.escape(build_daily_digest(period))}</pre>", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Digest error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /voicenote <text> | /voicenotes (leave /note for Quick_Notes.txt)
        if lower == "/voicenotes" or lower == "/voicenote" or lower.startswith("/voicenote "):
            try:
                from voice_notes import voice_notes_manager
                if lower in ("/voicenotes", "/voicenote"):
                    self._reply(chat_id, f"📝 <pre>{html.escape(voice_notes_manager.format_notes())}</pre>", on_reply)
                else:
                    entry = voice_notes_manager.take_note(raw.split(maxsplit=1)[1].strip())
                    self._reply(chat_id, f"📝 Saved voice note <code>{entry['id']}</code>, Sir.", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Notes error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /screencontext [question] (leave /screen for Tier-1 screenshot approval)
        if lower == "/screencontext" or lower.startswith("/screencontext "):
            try:
                from screen_context import analyze_active_screen
                q = raw.split(maxsplit=1)[1].strip() if " " in raw else ""
                res = analyze_active_screen(question=q)
                self._reply(chat_id, f"🖥️ <b>{html.escape(res.get('window') or 'Screen Context')}</b>\n\n{html.escape(res['reply'])}", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Screen context error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /focus <coding|night|off> (leave bare /focus for app_awareness status)
        if lower.startswith("/focus ") and lower.split(maxsplit=1)[1].strip() in ("coding", "night", "off", "work", "focus", "normal"):
            try:
                from routines import activate_focus_profile
                prof = raw.split(maxsplit=1)[1].strip()
                _, msg_p = activate_focus_profile(prof)
                self._reply(chat_id, f"🛡️ {html.escape(msg_p)}", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Focus error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /wol [MAC]
        if lower == "/wol" or lower.startswith("/wol "):
            try:
                from wol_helper import send_magic_packet
                mac = raw.split(maxsplit=1)[1].strip() if " " in raw else ""
                _, msg_w = send_magic_packet(mac)
                self._reply(chat_id, f"⚡ {html.escape(msg_w)}", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ WoL error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /drop <url_or_path>
        if lower.startswith("/drop "):
            try:
                from phone_drop import handle_phone_drop
                _, msg_d, _ = handle_phone_drop(raw.split(maxsplit=1)[1].strip())
                self._reply(chat_id, f"📥 {html.escape(msg_d)}", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Drop error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /health
        if lower == "/health":
            try:
                import psutil
                cpu = psutil.cpu_percent(interval=0.1)
                ram = psutil.virtual_memory().percent
                bat = psutil.sensors_battery()
                b_str = f"{int(bat.percent)}% ({'AC' if bat.power_plugged else 'Battery'})" if bat else "Desktop/AC"
                self._reply(chat_id, f"💓 <b>PC Health:</b> CPU {cpu:.0f}% | RAM {ram:.0f}% | Power: {b_str}", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Health error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /recall <query>
        if lower.startswith("/recall "):
            try:
                from conversation_memory import memory_manager
                ans = memory_manager.recall_answer(raw.split(maxsplit=1)[1].strip())
                self._reply(chat_id, f"🧠 {html.escape(ans)}", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Recall error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /update
        if lower == "/update":
            try:
                from auto_updater import check_for_updates
                u = check_for_updates()
                if u.get("update_available"):
                    self._reply(chat_id, f"⬆️ <b>Update Available:</b> v{u['latest']} (current v{u['current']})\n{u['url']}", on_reply)
                else:
                    self._reply(chat_id, f"✅ Friday v{u.get('current', '2.1.2')} is up to date, Sir.", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Update check error: {html.escape(str(e)[:60])}", on_reply)
            return True

        # /do <name> (Palette execution, tier of target action)
        if lower == "/do" or lower.startswith("/do "):
            parts = raw.split(maxsplit=1)
            cmd_query = parts[1].strip() if len(parts) > 1 else ""
            if not cmd_query:
                self._reply(chat_id, "Usage: <code>/do &lt;command name&gt;</code>, Sir.", on_reply)
                return True
            from palette import CommandPalette
            pal = CommandPalette()
            matches = pal.filter_commands(cmd_query)
            if not matches:
                self._reply(chat_id, f"❌ No command matching '<code>{html.escape(cmd_query)}</code>' found in palette, Sir.", on_reply)
                return True

            # Check for exact or single high-confidence match
            exact_match = None
            q_norm = cmd_query.lower()
            for m in matches:
                if m.title.lower() == q_norm or m.command_str.lower() == q_norm:
                    exact_match = m
                    break

            if exact_match or len(matches) == 1:
                target = exact_match or matches[0]
                self.dispatch_remote_command(user_id=user_id_str, chat_id=chat_id, text=target.command_str, source="telegram_palette", on_reply=on_reply)
                return True

            # Ambiguous match: show up to 5 choice buttons
            top_matches = matches[:5]
            lines = [f"⚡ <b>Ambiguous command:</b> '<code>{html.escape(cmd_query)}</code>'\nChoose which command to run, Sir:"]
            kb_rows = []
            for m in top_matches:
                kb_rows.append([{"text": f"{m.title[:30]}", "callback_data": f"act:do_cmd:{m.cmd_id}"}])
            reply_markup = {"inline_keyboard": kb_rows}
            self._reply(chat_id, "\n".join(lines), on_reply, reply_markup=reply_markup)
            return True

        # /tasks (Tier 0)
        if lower in ("/tasks", "tasks"):
            from task_coordinator import task_coordinator
            curr = getattr(task_coordinator, "_current_task", None)
            with task_coordinator._lock:
                queued = list(task_coordinator._queue)
            recent = task_coordinator.get_task_history(limit=5)

            lines = ["📋 <b>Friday Tasks Status:</b>"]
            has_tasks = False

            if curr and curr.state.value in ("RUNNING", "WAITING_APPROVAL"):
                has_tasks = True
                dur = time.time() - curr.start_time if curr.start_time else 0.0
                lines.append(f"▶️ <b>Running:</b> <code>{html.escape(curr.task_id[:12])}</code> - {html.escape(curr.description)} ({dur:.1f}s)")

            if queued:
                has_tasks = True
                lines.append("\n⏳ <b>Queued:</b>")
                for q in queued[:5]:
                    lines.append(f"• <code>{html.escape(q.task_id[:12])}</code> - {html.escape(q.description)}")
                if len(queued) > 5:
                    lines.append(f"<i>...and {len(queued) - 5} more queued</i>")

            if recent:
                has_tasks = True
                lines.append("\n⏱ <b>Recent:</b>")
                for r in recent[:5]:
                    d = r.duration_sec
                    icon = "✅" if r.state.value == "COMPLETED" else ("⏹" if r.state.value == "CANCELLED" else "❌")
                    lines.append(f"{icon} <code>{html.escape(r.description[:26])}</code> ({r.state.value}) - {d:.1f}s")

            if not has_tasks:
                self._reply(chat_id, "📋 <i>No active, queued or recent tasks found, Sir.</i>", on_reply)
            else:
                self._reply(chat_id, "\n".join(lines), on_reply)

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/tasks", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            return True

        # /cancel [id] (Tier 0)
        if lower.startswith("/cancel"):
            parts = raw.split(maxsplit=1)
            target_id = parts[1].strip() if len(parts) > 1 else ""
            from task_coordinator import task_coordinator

            if not target_id:
                task_coordinator.cancel_all()
                count = approval_manager.cancel_all()
                if self.island_app:
                    self.island_app.after(0, self.island_app.interrupt_and_stop)
                msg = f"⏹ <b>Current Task Cancelled, Sir.</b> ({count} approvals halted)"
            else:
                cancelled = False
                with task_coordinator._lock:
                    curr = getattr(task_coordinator, "_current_task", None)
                    if curr and curr.task_id.startswith(target_id):
                        task_coordinator._cancel_event.set()
                        cancelled = True
                    else:
                        new_q = []
                        while not task_coordinator._queue.empty():
                            t_item = task_coordinator._queue.get()
                            if t_item.task_id.startswith(target_id):
                                cancelled = True
                            else:
                                new_q.append(t_item)
                        for item in new_q:
                            task_coordinator._queue.put(item)
                if cancelled:
                    msg = f"⏹ <b>Task Cancelled:</b> <code>{html.escape(target_id)}</code> stopped, Sir."
                else:
                    msg = f"⚠️ <b>Task Not Found:</b> No active task matching <code>{html.escape(target_id)}</code>."

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/cancel", args=target_id or "current", tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            self._reply(chat_id, msg, on_reply)
            return True

        # /history (Tier 0)
        if lower in ("/history", "history"):
            from history_view import history_viewer
            hist = history_viewer.get_history(limit=10)
            if not hist:
                self._reply(chat_id, "📜 <i>No recent task history available, Sir.</i>", on_reply)
            else:
                lines = ["📜 <b>Recent Task History:</b>"]
                for i, h in enumerate(hist[:10], 1):
                    act = h.get("action", "task")
                    st = h.get("status", "UNKNOWN")
                    icon = "✅" if st in ("SUCCESS", "COMPLETED", "ok") else ("❌" if st in ("FAILED", "denied", "error") else "⏳")
                    dt_str = h.get("datetime", "")[-8:] or "recently"
                    dur_s = f" ({h.get('duration_ms', 0)/1000:.1f}s)" if h.get("duration_ms") else ""
                    lines.append(f"{icon} {i}. <b>{html.escape(act[:24])}</b> [<code>{html.escape(dt_str)}</code>]{dur_s}")
                self._reply(chat_id, "\n".join(lines), on_reply)

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/history", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            return True

        # /diag (Tier 0)
        if lower in ("/diag", "diag", "/diagnostics", "diagnostics"):
            import diagnostics
            d = diagnostics.run_diagnostics()
            lines = ["🩺 <b>Friday Diagnostics:</b>"]

            vers = d.get("versions", {})
            whisper_st = "✅" if vers.get("faster_whisper") != "Not Installed" else "❌"
            pypdf_st = "✅" if vers.get("pypdf") != "Not Installed" else "❌"
            lines.append(f"{whisper_st} Whisper: <code>{html.escape(str(vers.get('faster_whisper', 'N/A')))}</code>")
            lines.append(f"{pypdf_st} PDF Engine: <code>{html.escape(str(vers.get('pypdf', 'N/A')))}</code>")

            res = d.get("resources", {})
            ram_free = res.get("ram_free_gb", 0)
            ram_icon = "✅" if ram_free >= 1.0 else "⚠️"
            lines.append(f"{ram_icon} RAM: <code>{ram_free:.1f} GB free</code> / {res.get('ram_total_gb', 0):.1f} GB")
            lines.append(f"✅ CPU: <code>{res.get('cpu_percent', 0)}%</code> | Disk: <code>{res.get('disk_free_gb', 0):.1f} GB free</code>")

            aud = d.get("audit_status", {})
            aud_icon = "🛡️" if aud.get("chain_valid") else "⚠️"
            lines.append(f"{aud_icon} Audit Chain: <code>{aud.get('entries_count', 0)} records (Valid: {aud.get('chain_valid')})</code>")

            off = d.get("offline_checks", {})
            net_icon = "🔒" if off.get("no_external_cloud_calls") else "⚠️"
            lines.append(f"{net_icon} Offline Mode: Local only")

            self._reply(chat_id, "\n".join(lines), on_reply)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/diag", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            return True

        # /focus (Tier 0)
        if lower in ("/focus", "focus"):
            from app_awareness import app_awareness
            if not app_awareness.is_enabled():
                self._reply(chat_id, "App awareness is off. Turn it on in Friday settings.", on_reply)
            else:
                app_info = app_awareness.get_foreground_app()
                if isinstance(app_info, dict):
                    app_name = app_info.get("process_name", "Desktop / Idle")
                else:
                    app_name = str(app_info or "Desktop / Idle")
                self._reply(chat_id, f"🎯 <b>Foreground App:</b> <code>{html.escape(app_name)}</code>", on_reply)

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/focus", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            return True

        # /find <text> (Tier 0)
        if lower.startswith("/find ") or (lower.startswith("/find") and len(raw) > 5 and raw[5] == " "):
            q = raw[6:].strip()
            from file_finder import file_finder
            if not file_finder.is_enabled():
                self._reply(chat_id, "File index is off. Turn it on in Friday settings.", on_reply)
                return True

            if not q:
                self._reply(chat_id, "Usage: <code>/find &lt;filename&gt;</code>, Sir.", on_reply)
                return True

            hits = file_finder.search_files(q, mode="filename", limit=20)
            if not hits:
                self._reply(chat_id, f"🔍 <i>No files found matching</i> '<b>{html.escape(q)}</b>', Sir.", on_reply)
            else:
                if self.bot_bridge:
                    self.bot_bridge._last_find_hits = hits
                    self.bot_bridge._last_find_type = "find"
                    self.bot_bridge._last_find_query = q

                page_hits = hits[:10]
                lines = [f"🔍 <b>Found {len(hits)} file(s) for</b> '<code>{html.escape(q)}</code>':"]
                kb_rows = []
                for i, h in enumerate(page_hits, 1):
                    fn = h.get("filename", "")
                    sz_mb = h.get("size_bytes", 0) / (1024 * 1024)
                    m_time = time.strftime("%b %d %H:%M", time.localtime(h.get("modified", time.time())))
                    lines.append(f"{i}. <code>{html.escape(fn)}</code> ({sz_mb:.2f} MB, {m_time})")
                    kb_rows.append([{"text": f"📥 Get {fn[:24]}", "callback_data": f"act:pick_file:{i-1}:{fn[:24]}"}])

                if len(hits) > 10:
                    kb_rows.append([
                        {"text": "1/2", "callback_data": "noop"},
                        {"text": "Next ➡️", "callback_data": "page:find:1"}
                    ])

                reply_markup = {"inline_keyboard": kb_rows} if kb_rows else None
                self._reply(chat_id, "\n".join(lines), on_reply, reply_markup=reply_markup)

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/find", args=q, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            return True

        # /findin <text> (Tier 0)
        if lower.startswith("/findin ") or (lower.startswith("/findin") and len(raw) > 7 and raw[7] == " "):
            q = raw[8:].strip()
            from file_finder import file_finder
            if not file_finder.is_enabled():
                self._reply(chat_id, "File index is off. Turn it on in Friday settings.", on_reply)
                return True

            if not q:
                self._reply(chat_id, "Usage: <code>/findin &lt;text to search inside files&gt;</code>, Sir.", on_reply)
                return True

            hits = file_finder.search_files(q, mode="content", limit=20)
            if not hits:
                self._reply(chat_id, f"📄 <i>No document content found matching</i> '<b>{html.escape(q)}</b>', Sir.", on_reply)
            else:
                if self.bot_bridge:
                    self.bot_bridge._last_find_hits = hits
                    self.bot_bridge._last_find_type = "findin"
                    self.bot_bridge._last_find_query = q

                page_hits = hits[:10]
                lines = [f"📄 <b>Document matches for</b> '<code>{html.escape(q)}</code>':"]
                kb_rows = []
                for i, h in enumerate(page_hits, 1):
                    fn = h.get("filename", "")
                    pg = h.get("page")
                    pg_str = f" (Page {pg})" if pg else ""
                    ex = h.get("excerpt", "").strip().replace("\n", " ")
                    if len(ex) > 55:
                        ex = ex[:52] + "..."
                    lines.append(f'{i}. <b>{html.escape(fn)}</b>{pg_str}\n   <i>"{html.escape(ex)}"</i>')
                    kb_rows.append([{"text": f"📥 Get {fn[:24]}", "callback_data": f"act:pick_file:{i-1}:{fn[:24]}"}])

                if len(hits) > 10:
                    kb_rows.append([
                        {"text": "1/2", "callback_data": "noop"},
                        {"text": "Next ➡️", "callback_data": "page:findin:1"}
                    ])

                reply_markup = {"inline_keyboard": kb_rows} if kb_rows else None
                self._reply(chat_id, "\n".join(lines), on_reply, reply_markup=reply_markup)

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/findin", args=q, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            return True

        # /notes <question> (Tier 0)
        if lower.startswith("/notes"):
            q = raw[6:].strip() if len(raw) > 6 else ""
            cfg = load_config()
            notes_dir = cfg.get("notes_dir")

            if not notes_dir or not os.path.exists(notes_dir):
                self._reply(chat_id, "Notes is off. Turn it on in Friday settings.", on_reply)
                return True

            if not q:
                self._reply(chat_id, "Usage: <code>/notes &lt;search query&gt;</code>, Sir.", on_reply)
                return True

            matches = []
            for root, _, files in os.walk(notes_dir):
                for f in files:
                    if f.lower().endswith((".txt", ".md")):
                        fp = os.path.join(root, f)
                        try:
                            with open(fp, "r", encoding="utf-8", errors="ignore") as fh:
                                c = fh.read()
                                if q.lower() in c.lower():
                                    idx = c.lower().find(q.lower())
                                    snippet = c[max(0, idx - 20):min(len(c), idx + len(q) + 30)].strip().replace("\n", " ")
                                    matches.append((f, snippet))
                        except Exception:
                            pass
            if not matches:
                self._reply(chat_id, f"📝 <i>No notes found mentioning '{html.escape(q)}', Sir.</i>", on_reply)
            else:
                lines = [f"📝 <b>Notes matching '{html.escape(q)}':</b>"]
                for fn, snip in matches[:5]:
                    lines.append(f'• <b>{html.escape(fn)}</b>: <i>"{html.escape(snip)}"</i>')
                self._reply(chat_id, "\n".join(lines), on_reply)

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/notes", args=q, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            return True

        # /run <routine_id> (Step T1/T2)
        if lower.startswith("/run ") or (lower.startswith("/run") and len(raw) > 4 and raw[4] == " ") or lower == "/run":
            if lower == "/run":
                self._reply(chat_id, "Usage: <code>/run &lt;routine_id&gt;</code>, Sir.", on_reply)
                return True
            r_id = raw[5:].strip()
            from routines import routine_manager
            routine_manager.register_bridge(self.bot_bridge)
            routine_manager.register_island(self.island_app)
            routine_manager.run_routine(r_id, user_id=user_id_str, chat_id=chat_id, on_reply=lambda t: self._reply(chat_id, t, on_reply))
            return True

        # /prompt <text> or /ask <text> (Antigravity Direct Injection, Tier 0)
        if lower.startswith("/prompt ") or lower.startswith("/ask "):
            parts = raw.split(maxsplit=1)
            prompt_text = parts[1].strip() if len(parts) > 1 else ""
            if not prompt_text:
                self._reply(chat_id, "Usage: <code>/prompt &lt;instruction for Antigravity&gt;</code>, Sir.", on_reply)
                return True
            if prompt_text.startswith(('"', "'", "“", "”")) and prompt_text.endswith(('"', "'", "“", "”")) and len(prompt_text) >= 2:
                prompt_text = prompt_text[1:-1].strip()

            from bridge import inject_prompt_to_antigravity
            ok = inject_prompt_to_antigravity(prompt_text)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/prompt", args=prompt_text, tier=TIER_0, approval="none", result="ok" if ok else "error", duration_ms=dur)
            if ok:
                msg = f"🚀 <b>Prompt Sent to Antigravity:</b>\n\n\"{html.escape(prompt_text)}\"\n\n<i>Delivered directly to Antigravity, Sir.</i>"
                self._reply(chat_id, msg, on_reply)
            else:
                self._reply(chat_id, "⚠️ <i>Could not inject prompt to Antigravity, Sir. Make sure Antigravity is open.</i>", on_reply)
            return True

        # /type <text> or /write <text> (Desktop Active Window / Antigravity Type, Tier 0)
        if lower.startswith("/type ") or lower.startswith("/write "):
            parts = raw.split(maxsplit=1)
            text_to_type = parts[1].strip() if len(parts) > 1 else ""
            if not text_to_type:
                self._reply(chat_id, "Usage: <code>/type &lt;text to write&gt;</code>, Sir.", on_reply)
                return True
            if text_to_type.startswith(('"', "'", "“", "”")) and text_to_type.endswith(('"', "'", "“", "”")) and len(text_to_type) >= 2:
                text_to_type = text_to_type[1:-1].strip()

            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            hwnd = user32.GetForegroundWindow()
            buf = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, buf, 512)
            active_title = buf.value or "Active Desktop Window"

            # If Antigravity is focused, inject directly via CDP
            if "antigravity" in active_title.lower():
                from bridge import inject_prompt_to_antigravity
                ok = inject_prompt_to_antigravity(text_to_type)
                dur = (time.perf_counter() - t0) * 1000
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/type", args=text_to_type, tier=TIER_0, approval="none", result="ok" if ok else "error", duration_ms=dur)
                if ok:
                    msg = f"🚀 <b>Injected into Antigravity:</b>\n\n\"{html.escape(text_to_type)}\""
                    self._reply(chat_id, msg, on_reply)
                else:
                    self._reply(chat_id, "⚠️ <i>Could not inject prompt to Antigravity, Sir.</i>", on_reply)
                return True

            # Desktop typing into foreground window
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
                dur = (time.perf_counter() - t0) * 1000
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/type", args=text_to_type, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                msg = f"⌨️ <b>Typed into {html.escape(active_title)}:</b>\n<pre>{html.escape(text_to_type)}</pre>"
                self._reply(chat_id, msg, on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Typing error: {html.escape(str(e))}", on_reply)
            return True

        # /note <text> or /notes add <text> (Save Note, Tier 0)
        if lower.startswith("/note ") or lower.startswith("/notes add "):
            prefix_len = len("/notes add ") if lower.startswith("/notes add ") else len("/note ")
            note_content = raw[prefix_len:].strip()
            cfg = load_config()
            notes_dir = cfg.get("notes_dir")
            if not notes_dir or not os.path.exists(notes_dir):
                self._reply(chat_id, "Notes is off. Turn it on in Friday settings.", on_reply)
                return True
            if not note_content:
                self._reply(chat_id, "Usage: <code>/note &lt;text to save&gt;</code>, Sir.", on_reply)
                return True
            if note_content.startswith(('"', "'", "“", "”")) and note_content.endswith(('"', "'", "“", "”")) and len(note_content) >= 2:
                note_content = note_content[1:-1].strip()

            timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
            note_file = os.path.join(notes_dir, "Quick_Notes.txt")
            try:
                with open(note_file, "a", encoding="utf-8") as f:
                    f.write(f"\n[{timestamp}] {note_content}\n")
                dur = (time.perf_counter() - t0) * 1000
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/note", args=note_content, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
                self._reply(chat_id, f"📝 <b>Note Saved, Sir:</b>\n<i>\"{html.escape(note_content)}\"</i>\nAdded to <code>Quick_Notes.txt</code>.", on_reply)
            except Exception as e:
                self._reply(chat_id, f"⚠️ Failed to save note: {html.escape(str(e))}", on_reply)
            return True

                # Record command and general activity into habit store
        try:
            from memory_store import memory_store
            memory_store.record_command(raw.split()[0] if raw.startswith("/") else raw)
            memory_store.record_activity()
        except Exception:
            pass

        # /memory and /memory forget <n> (Tier 1)
        if lower == "/memory" or lower.startswith("/memory "):
            from conversation_memory import conversation_memory
            if not conversation_memory.is_enabled():
                self._reply(chat_id, "Memory is off. Turn it on in Friday settings.", on_reply)
                return True

            parts = lower.split()
            # /memory forget <n>
            if len(parts) >= 3 and parts[1] == "forget" and parts[2].isdigit():
                n = int(parts[2])
                facts = conversation_memory.list_facts()
                if 1 <= n <= len(facts):
                    target_fact = facts[n - 1]
                    fact_key = target_fact["key"]
                    fact_val = target_fact["value"]
                    desc = f"Forget memory: {fact_key}"
                    def _do_forget_fact():
                        conversation_memory.delete_fact(fact_key)
                        dur = (time.perf_counter() - t0) * 1000
                        audit_logger.log_entry(user_id=user_id_str, source=source, command="/memory forget", args=f"key={fact_key}", tier=TIER_1, approval="approved", result="ok", duration_ms=dur)
                        self._reply(chat_id, f"🧹 <b>Memory Forgotten, Sir:</b> Removed fact <i>{html.escape(fact_key.replace('_', ' ').title())}</i>.", on_reply)
                    approval = approval_manager.create_approval(
                        action=desc, tier=TIER_1, user_id=user_id_str, chat_id=chat_id,
                        payload={"fact_key": fact_key}, on_approve=_do_forget_fact,
                        on_deny=lambda r="": self._reply(chat_id, f"❌ Forget cancelled: {r}", on_reply)
                    )
                    if self.bot_bridge:
                        kb = approval_manager.build_inline_keyboard(approval.token_id)
                        self.bot_bridge.send_message(
                            chat_id,
                            f"⚠️ <b>Approval Required (Tier 1):</b>\nForget saved memory <b>{html.escape(fact_key.replace('_', ' ').title())}</b> (<i>\"{html.escape(fact_val[:40])}\"</i>)?",
                            reply_markup=kb, parse_mode="HTML"
                        )
                    elif on_reply:
                        on_reply(f"⚠️ Approval Required (Tier 1): Forget memory {fact_key}?")
                    return True
                else:
                    self._reply(chat_id, f"⚠️ Memory #{n} not found, Sir.", on_reply)
                    return True

            # /memory (Inspect facts & habits, Tier 1)
            desc = "View Memory Bank"
            def _do_show_memory():
                facts = conversation_memory.list_facts()
                dur = (time.perf_counter() - t0) * 1000
                audit_logger.log_entry(user_id=user_id_str, source=source, command="/memory", args=None, tier=TIER_1, approval="approved", result="ok", duration_ms=dur)
                lines = ["🧠 <b>Friday Memory Bank:</b>"]
                if facts:
                    lines.append("\n<b>Learned Facts:</b>")
                    for idx, f in enumerate(facts[:10], 1):
                        k_display = f["key"].replace("_", " ").title()
                        v_display = f["value"]
                        lines.append(f"{idx}. <b>{html.escape(k_display)}</b>: <i>{html.escape(v_display)}</i>")
                    if len(facts) > 10:
                        lines.append(f"<i>...and {len(facts) - 10} more</i>")
                else:
                    lines.append("<i>No facts remembered yet, Sir.</i>")

                # Habit telemetry summary
                try:
                    from memory_store import memory_store
                    s = memory_store.get_summary()
                    if s.get("top_apps"):
                        lines.append("\n<b>Top Applications:</b>")
                        for app, cnt in s["top_apps"][:3]:
                            lines.append(f"• <code>{app.title()}</code> ({cnt} launches)")
                except Exception:
                    pass

                lines.append("\n<i>Use <code>/memory forget &lt;n&gt;</code> to remove a fact.</i>")
                self._reply(chat_id, "\n".join(lines), on_reply)

            approval = approval_manager.create_approval(
                action=desc, tier=TIER_1, user_id=user_id_str, chat_id=chat_id,
                payload={}, on_approve=_do_show_memory,
                on_deny=lambda r="": self._reply(chat_id, f"❌ Memory inspection cancelled: {r}", on_reply)
            )
            if self.bot_bridge:
                kb = approval_manager.build_inline_keyboard(approval.token_id)
                self.bot_bridge.send_message(
                    chat_id,
                    "⚠️ <b>Approval Required (Tier 1):</b>\nInspect saved facts and habit memory?",
                    reply_markup=kb, parse_mode="HTML"
                )
            elif on_reply:
                on_reply("⚠️ Approval Required (Tier 1): Inspect saved facts and habit memory?")
            return True

        # /forget <app|music|all>
        if lower.startswith("/forget"):
            parts = lower.split()
            cat = parts[1] if len(parts) > 1 else "all"
            desc = f"Clear Friday habit memory ({cat})"

            def _do_forget():
                from memory_store import memory_store
                res = memory_store.forget(cat)
                audit_logger.log_entry(
                    user_id=user_id_str, source=source, command="/forget",
                    args=f"category={cat}", tier=TIER_1, approval="approved", result="ok"
                )
                self._reply(chat_id, f"🧹 {res}", on_reply)

            approval = approval_manager.create_approval(
                action=desc, tier=TIER_1, user_id=user_id_str, chat_id=chat_id,
                payload={"category": cat},
                on_approve=_do_forget,
                on_deny=lambda r="": self._reply(chat_id, f"❌ Memory wipe cancelled: {r}", on_reply)
            )
            if self.bot_bridge:
                kb = approval_manager.build_inline_keyboard(approval.token_id)
                self.bot_bridge.send_message(
                    chat_id,
                    f"⚠️ <b>Approval Required (Tier 1)</b>\nWipe habit telemetry for <b>{cat}</b>?",
                    reply_markup=kb
                )
            return True

        # /routines
        if lower in ("/routines", "/routine list"):
            from routines import routine_manager
            raw_routines = routine_manager.list_routines()
            if not raw_routines:
                self._reply(chat_id, "📋 <i>No routines configured yet, Sir.</i>", on_reply)
                return True
            r_list = list(raw_routines.values()) if isinstance(raw_routines, dict) else list(raw_routines)
            page_size = 10
            total_pages = max(1, (len(r_list) + page_size - 1) // page_size)
            lines = [f"⚡ <b>Available Routines:</b> (Page 1/{total_pages})\nTap to execute directly, Sir:"]
            kb_rows = []
            for r in r_list[:page_size]:
                badge = "🛡️ Safe" if r.get("safe", False) else "⚠️ Tier 1/2"
                name = r.get("name", "Routine")
                r_id = r.get("id", "")
                lines.append(f"• <b>{html.escape(name)}</b> (<code>{html.escape(r_id)}</code>) - {badge}")
                kb_rows.append([{"text": f"▶️ Run {name[:22]}", "callback_data": f"act:run_routine:{r_id}"}])
            if len(r_list) > page_size:
                kb_rows.append([
                    {"text": f"1/{total_pages}", "callback_data": "noop"},
                    {"text": "Next ➡️", "callback_data": "page:routines:1"}
                ])
            reply_markup = {"inline_keyboard": kb_rows} if kb_rows else None
            self._reply(chat_id, "\n".join(lines), on_reply, reply_markup=reply_markup)
            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(user_id=user_id_str, source=source, command="/routines", args=None, tier=TIER_0, approval="none", result="ok", duration_ms=dur)
            return True

        # /routine <subcommand>
        if lower.startswith("/routine"):
            parts = raw.split(maxsplit=2)
            from routines import routine_manager
            sub = parts[1].lower() if len(parts) > 1 else "list"

            if sub == "run":
                r_id = parts[2].strip() if len(parts) > 2 else ""
                routine_manager.register_bridge(self.bot_bridge)
                routine_manager.register_island(self.island_app)
                routine_manager.run_routine(r_id, user_id=user_id_str, chat_id=chat_id, on_reply=lambda t: self._reply(chat_id, t, on_reply))
                return True

            elif sub == "show":
                r_id = parts[2].strip() if len(parts) > 2 else ""
                r = routine_manager.get_routine(r_id)
                if not r:
                    self._reply(chat_id, f"❌ Routine '<code>{r_id}</code>' not found, Sir.", on_reply)
                    return True
                json_str = json.dumps(r, indent=2)
                self._reply(chat_id, f"📋 <b>Routine: {r['name']}</b>\n<pre>{html.escape(json_str)}</pre>", on_reply)
                return True

            elif sub == "add":
                json_raw = raw[len("/routine add"):].strip()
                try:
                    obj = json.loads(json_raw)
                    ok, msg = routine_manager.add_routine(obj)
                    self._reply(chat_id, f"{'✅' if ok else '❌'} {msg}", on_reply)
                except Exception as e:
                    self._reply(chat_id, f"❌ Invalid JSON payload: {e}", on_reply)
                return True

            elif sub == "delete":
                r_id = parts[2].strip() if len(parts) > 2 else ""
                desc = f"Delete routine: {r_id}"
                def _do_del():
                    ok, msg = routine_manager.delete_routine(r_id)
                    self._reply(chat_id, f"{'✅' if ok else '❌'} {msg}", on_reply)
                approval = approval_manager.create_approval(
                    action=desc, tier=TIER_1, user_id=user_id_str, chat_id=chat_id,
                    payload={"routine_id": r_id}, on_approve=_do_del
                )
                if self.bot_bridge:
                    kb = approval_manager.build_inline_keyboard(approval.token_id)
                    self.bot_bridge.send_message(chat_id, f"⚠️ <b>Approval Required (Tier 1)</b>\nDelete routine <code>{r_id}</code>?", reply_markup=kb)
                return True

        # 4. Standard Command Classification
        t_route_start = time.perf_counter()
        plan = assistant_router.classify_and_route(raw)
        dur_route_ms = (time.perf_counter() - t_route_start) * 1000
        plan["_route_latency_ms"] = round(dur_route_ms, 2)
        p_type = plan.get("type", "UNKNOWN")
        short_lbl = plan.get("short_label") or assistant_router.get_short_label(plan)

        # 5. Determine Action Tier
        action_name = self._resolve_action_name(plan, raw)
        tier = get_action_tier(action_name, plan)

        # 6. Execute based on Tier
        if tier == TIER_0:
            self._execute_tier_0(user_id_str, chat_id, action_name, plan, raw, source, t0, on_reply)
        elif tier == TIER_1:
            self._request_tier_1_approval(user_id_str, chat_id, action_name, plan, raw, source, on_reply)
        elif tier == TIER_2:
            self._request_tier_2_approval(user_id_str, chat_id, action_name, plan, raw, source, on_reply)

        return True

    def _resolve_action_name(self, plan: Dict[str, Any], raw: str) -> str:
        p_type = plan.get("type", "")
        if p_type == "FILE_SEND":
            return "file_send"
        if p_type == "SYSTEM_POWER":
            return plan.get("action", "").lower()
        if p_type == "APP_LAUNCH":
            return "app_launch"
        if p_type == "APP_CLOSE":
            return "app_close"
        if p_type == "SPOTIFY_PLAY":
            return "spotify_play"
        if p_type == "SPOTIFY_CONTROL":
            return "spotify_control"
        if p_type == "WEB_SEARCH":
            return "web_search"
        if p_type in ("TIMER", "CANCEL_TIMER", "CUSTOM_TIMER_PROMPT"):
            return "timer"
        if p_type == "ANTIGRAVITY_AGENT":
            return "antigravity_agent"
        if p_type == "TYPE_TEXT":
            return "type_text"
        if p_type == "NOTE_CREATE":
            return "note_create"
        if p_type == "BATTERY_STATUS":
            return "battery_status"
        if p_type == "BATTERY_PROTECT":
            return "battery_protect"
        if p_type.startswith("VOLUME_"):
            return "volume_control"
        if p_type.startswith("SCREEN_"):
            return "screen_control"
        if p_type.startswith("LOCATION_"):
            return "location_service"
        if p_type in ("CONTACT_SAVE", "CONTACT_LIST", "WHATSAPP_SEND"):
            return "contact_service"
        if p_type in ("FRIDAY_MUSIC_MODE", "FRIDAY_EXIT_MUSIC_MODE"):
            return "music_mode"
        if p_type in ("FRIDAY_HIDE", "FRIDAY_SHOW"):
            return "island_visibility"
        if p_type in ("WINDOW_LAYOUT", "WINDOW_STATE"):
            return "window_layout"
        if raw.startswith("/"):
            return raw.split()[0].lower()
        return p_type.lower()

    def _reply(self, chat_id: str, html_text: str, on_reply: Optional[Callable[[str], None]], reply_markup: Optional[Dict[str, Any]] = None):
        if self.bot_bridge:
            self.bot_bridge.send_message(chat_id, html_text, reply_markup=reply_markup, parse_mode="HTML")
        elif on_reply:
            on_reply(html_text)

    # ---------------- Execution Handlers ----------------
    def _execute_tier_0(self, user_id: str, chat_id: str, action: str,
                        plan: Dict[str, Any], raw: str, source: str,
                        t0: float, on_reply: Optional[Callable[[str], None]]):
        short_lbl = plan.get("short_label") or assistant_router.get_short_label(plan)
        self._drive_aura("WORKING", short_lbl)

        def _run():
            error_str = None
            res_str = "ok"
            try:
                p_type = plan.get("type", "")
                from permissions import is_action_permitted
                perm_ok, perm_reason = is_action_permitted(p_type, plan)
                if not perm_ok:
                    self._drive_aura("IDLE")
                    self._reply(chat_id, f"🛡️ <b>Permission Denied</b>\n\n{perm_reason}", on_reply)
                    audit_logger.log_entry(
                        user_id=user_id, source=source, command=action,
                        args=plan, tier=TIER_0, approval="denied",
                        result="blocked", error=perm_reason, duration_ms=0
                    )
                    return

                if p_type == "MORNING_BRIEFING":
                    from email_brief import build_morning_briefing
                    from tts_engine import tts_engine
                    build_morning_briefing(
                        telegram_bridge=self.bot_bridge,
                        tts_engine=tts_engine,
                        chat_id=chat_id,
                        speak_headline=(source != "telegram"),
                        on_reply=lambda t: self._reply(chat_id, t, on_reply),
                    )
                elif p_type == "REMINDER_SET":
                    from reminders import reminder_manager
                    ok, info = reminder_manager.add_reminder(plan.get("raw", raw), kind=plan.get("kind", "reminder"))
                    if ok:
                        self._reply(chat_id, f"⏰ <b>{info['kind'].title()} Set:</b> {html.escape(info['message'])} at <code>{html.escape(info['due_str'])}</code>, Sir.", on_reply)
                    else:
                        self._reply(chat_id, f"⚠️ {html.escape(info.get('error', 'Invalid reminder time.'))}", on_reply)
                elif p_type == "REMINDER_LIST":
                    from reminders import reminder_manager
                    items = reminder_manager.list_pending()
                    if not items:
                        self._reply(chat_id, "⏰ No pending reminders or alarms, Sir.", on_reply)
                    else:
                        lines = [f"⏰ <b>Pending Reminders ({len(items)}):</b>"] + [f"• {html.escape(r['message'])} (<code>{html.escape(r['due_str'])}</code>)" for r in items]
                        self._reply(chat_id, "\n".join(lines), on_reply)
                elif p_type == "REMINDER_CLEAR":
                    from reminders import reminder_manager
                    n = reminder_manager.clear_all()
                    self._reply(chat_id, f"🧹 Cleared {n} reminder(s), Sir.", on_reply)
                elif p_type == "SYSTEM_TOGGLE":
                    import system_toggles
                    tgt, val = plan.get("target"), plan.get("value")
                    fn_map = {
                        "brightness": lambda: system_toggles.set_brightness(int(val)),
                        "dark_mode": lambda: system_toggles.set_dark_mode(bool(val)),
                        "wifi": lambda: system_toggles.set_wifi(bool(val)),
                        "bluetooth": lambda: system_toggles.set_bluetooth(bool(val)),
                        "dnd": lambda: system_toggles.set_dnd(bool(val)),
                    }
                    ok, msg = fn_map[tgt]() if tgt in fn_map else (False, "Unknown toggle")
                    self._reply(chat_id, f"{'✅' if ok else '⚠️'} {html.escape(msg)}", on_reply)
                elif p_type == "WEATHER":
                    from assistant_tools import get_weather_summary
                    ok, msg = get_weather_summary(plan.get("city", ""))
                    self._reply(chat_id, f"{'🌤️' if ok else '⚠️'} {html.escape(msg)}", on_reply)
                elif p_type == "CALCULATE_CONVERT":
                    self._reply(chat_id, f"🧮 <b>{html.escape(plan.get('reply', ''))}</b>", on_reply)
                elif p_type == "EMAIL_BRIEF":
                    from email_brief import check_and_deliver_email_brief
                    from tts_engine import tts_engine
                    check_and_deliver_email_brief(
                        telegram_bridge=self.bot_bridge,
                        tts_engine=tts_engine,
                        chat_id=chat_id,
                        speak_headline=(source != "telegram"),
                        on_reply=lambda t: self._reply(chat_id, t, on_reply),
                        include_recent_if_empty=True,
                    )
                elif p_type == "EMAIL_READ":
                    from email_brief import fetch_emails_by_query, format_single_email_read
                    cfg = load_config()
                    addr = cfg.get("email_address", "").strip()
                    pwd = cfg.get("email_app_password", "").strip()
                    q = plan.get("query", "latest")
                    if not addr or not pwd:
                        self._reply(chat_id, "⚠️ Gmail credentials are not configured in Settings, Sir.", on_reply)
                    else:
                        items = fetch_emails_by_query(addr, pwd, query=q, limit=1, include_read=True)
                        if not items:
                            self._reply(chat_id, f"📭 No matching email found for <code>{html.escape(q)}</code>, Sir.", on_reply)
                        else:
                            for ch in format_single_email_read(items[0]):
                                self._reply(chat_id, ch, on_reply)
                elif p_type == "EMAIL_SEND":
                    from email_brief import draft_email_with_ai, send_gmail_message
                    to_addr = plan.get("to", "").strip()
                    instr = plan.get("instruction", "").strip()
                    if not to_addr:
                        self._reply(chat_id, "⚠️ Please include the recipient's email address, Sir.", on_reply)
                    else:
                        draft = draft_email_with_ai(to_addr, instr)
                        def _approve_send_t0():
                            ok, msg = send_gmail_message(draft["to"], draft["subject"], draft["body"])
                            self._reply(chat_id, f"{'✅' if ok else '⚠️'} {html.escape(msg)}", on_reply)
                        ap = approval_manager.create_approval(
                            action=f"Send email to {draft['to']}", tier=TIER_1, user_id=user_id,
                            chat_id=chat_id, payload=draft, on_approve=_approve_send_t0,
                        )
                        preview = (
                            f"✉️ <b>Email Draft Ready — Confirm to Send:</b>\n"
                            f"• <b>To:</b> <code>{html.escape(draft['to'])}</code>\n"
                            f"• <b>Subject:</b> {html.escape(draft['subject'])}\n\n"
                            f"<pre>{html.escape(draft['body'][:1200])}</pre>"
                        )
                        if self.bot_bridge:
                            kb = approval_manager.build_inline_keyboard(ap.token_id)
                            self.bot_bridge.send_message(chat_id, preview, reply_markup=kb, parse_mode="HTML")
                        else:
                            self._reply(chat_id, preview, on_reply)
                elif p_type == "FILE_SEND":
                    from file_transfer import file_transfer
                    file_transfer.register_bridge(self.bot_bridge)
                    file_transfer.send_file_to_telegram(
                        user_id=user_id,
                        chat_id=chat_id,
                        filename_or_path=plan.get("filename", ""),
                        folder_hint=plan.get("folder"),
                        on_reply=lambda t: self._reply(chat_id, t, on_reply)
                    )
                # Forward to island or local executor
                elif self.bot_bridge:
                    self.bot_bridge._execute_plan_direct(chat_id, plan, raw)
                else:
                    self._reply(chat_id, f"✨ {html.escape(plan.get('reply', 'Executed, Sir.'))}", on_reply)
                self._drive_aura("DONE", "Done, Sir")
            except Exception as e:
                error_str = str(e)
                res_str = "error"
                self._drive_aura("IDLE")
                self._reply(chat_id, f"⚠️ Execution error: {html.escape(error_str[:50])}", on_reply)

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id, source=source, command=action,
                args=plan, tier=TIER_0, approval="none",
                result=res_str, error=error_str, duration_ms=dur
            )

        threading.Thread(target=_run, daemon=True).start()

    def _request_tier_1_approval(self, user_id: str, chat_id: str, action: str,
                                plan: Dict[str, Any], raw: str, source: str,
                                on_reply: Optional[Callable[[str], None]]):
        p_type = plan.get("type", action)
        from permissions import is_action_permitted
        perm_ok, perm_reason = is_action_permitted(p_type, plan)
        if not perm_ok:
            self._reply(chat_id, f"🛡️ <b>Permission Denied</b>\n\n{perm_reason}", on_reply)
            return

        desc = plan.get("title") or action.replace("_", " ").title()
        action_detail = plan.get("reply") or f"Execute {action}"

        def _on_approved():
            t0 = time.perf_counter()
            self._drive_aura("WORKING", desc[:30])
            error_str = None
            res_str = "ok"
            try:
                if self.bot_bridge:
                    self.bot_bridge._execute_plan_direct(chat_id, plan, raw)
                else:
                    self._reply(chat_id, f"✨ <b>Executed:</b> {html.escape(action_detail)}", on_reply)
                self._drive_aura("DONE", "Done, Sir")
            except Exception as e:
                error_str = str(e)
                res_str = "error"
                self._drive_aura("IDLE")
                self._reply(chat_id, f"⚠️ Error: {html.escape(error_str[:50])}", on_reply)

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id, source=source, command=action,
                args=plan, tier=TIER_1, approval="approved",
                result=res_str, error=error_str, duration_ms=dur
            )

        def _on_denied(reason=""):
            self._drive_aura("IDLE")
            audit_logger.log_entry(
                user_id=user_id, source=source, command=action,
                args=plan, tier=TIER_1, approval="denied",
                result="denied", error=reason, duration_ms=0
            )

        approval = approval_manager.create_approval(
            action=desc, tier=TIER_1, user_id=user_id, chat_id=chat_id,
            payload=plan, on_approve=_on_approved, on_deny=_on_denied
        )

        kb = approval_manager.build_inline_keyboard(approval.id)
        msg_text = (
            f"⚠️ <b>Approval Required (Tier 1):</b>\n"
            f"<b>Action:</b> <i>{html.escape(desc)}</i>\n"
            f"<b>Detail:</b> {html.escape(action_detail[:120])}\n\n"
            f"<i>Tap below within 60s to confirm:</i>"
        )
        if self.bot_bridge:
            sent_msg = self.bot_bridge.send_message(chat_id, msg_text, reply_markup=kb, parse_mode="HTML")
            if sent_msg and isinstance(sent_msg, dict):
                approval.message_id = sent_msg.get("message_id")
        elif on_reply:
            on_reply(msg_text)

    def _request_tier_2_approval(self, user_id: str, chat_id: str, action: str,
                                plan: Dict[str, Any], raw: str, source: str,
                                on_reply: Optional[Callable[[str], None]]):
        p_type = plan.get("type", action)
        from permissions import is_action_permitted
        perm_ok, perm_reason = is_action_permitted(p_type, plan)
        if not perm_ok:
            self._reply(chat_id, f"🛡️ <b>Permission Denied</b>\n\n{perm_reason}", on_reply)
            return

        desc = plan.get("title") or action.replace("_", " ").title()
        action_detail = plan.get("reply") or f"Critical: {action}"

        def _on_approved():
            t0 = time.perf_counter()
            self._drive_aura("WORKING", desc[:30])
            error_str = None
            res_str = "ok"
            try:
                if self.bot_bridge:
                    self.bot_bridge._execute_plan_direct(chat_id, plan, raw)
                else:
                    self._reply(chat_id, f"⏻ <b>Executed:</b> {html.escape(action_detail)}", on_reply)
                self._drive_aura("DONE", "Done, Sir")
            except Exception as e:
                error_str = str(e)
                res_str = "error"
                self._drive_aura("IDLE")
                self._reply(chat_id, f"⚠️ Error: {html.escape(error_str[:50])}", on_reply)

            dur = (time.perf_counter() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id, source=source, command=action,
                args=plan, tier=TIER_2, approval="approved",
                result=res_str, error=error_str, duration_ms=dur
            )

        def _on_denied(reason=""):
            self._drive_aura("IDLE")
            audit_logger.log_entry(
                user_id=user_id, source=source, command=action,
                args=plan, tier=TIER_2, approval="denied",
                result="denied", error=reason, duration_ms=0
            )

        approval = approval_manager.create_approval(
            action=desc, tier=TIER_2, user_id=user_id, chat_id=chat_id,
            payload=plan, on_approve=_on_approved, on_deny=_on_denied
        )

        kb = approval_manager.build_inline_keyboard(approval.id)
        pin_status = "🔓 <i>Session is currently PIN-unlocked.</i>" if pin_security.is_unlocked() else "🔒 <b>Session is locked!</b> Send your PIN in chat to unlock before tapping Approve."

        msg_text = (
            f"🚨 <b>HIGH-RISK ACTION (Tier 2):</b>\n"
            f"<b>Action:</b> <i>{html.escape(desc)}</i>\n"
            f"<b>Detail:</b> {html.escape(action_detail[:120])}\n\n"
            f"{pin_status}\n\n"
            f"<i>Tap below within 60s to authorize:</i>"
        )
        if self.bot_bridge:
            sent_msg = self.bot_bridge.send_message(chat_id, msg_text, reply_markup=kb, parse_mode="HTML")
            if sent_msg and isinstance(sent_msg, dict):
                approval.message_id = sent_msg.get("message_id")
        elif on_reply:
            on_reply(msg_text)


dispatcher = CommandDispatcher()
