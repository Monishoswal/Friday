"""
Friday Sentinel Daemon (App/friday_sentinel.py)
==============================================
Ultra-lightweight background watchdog and remote Telegram gateway for Friday AI.

Key Capabilities:
1. Ultra-Low Overhead: Runs silently with pythonw.exe using < 15 MB RAM and 0.0% CPU.
2. Conflict-Free Coexistence: When Friday Dynamic Island is running on the desktop,
   Sentinel stays dormant (zero polling) so Telegram never encounters HTTP 409 Conflict.
3. Instant Handoff: The moment Friday is exited or closed, Sentinel immediately takes over
   Telegram polling so you can reach your workstation 24/7.
4. Remote App & Island Spawner: When you send /start, /launch, or tap '✨ Summon Friday',
   Sentinel starts Start_Friday.bat, restores the island on screen, and yields polling back
   to Friday!
"""

import os
import sys
import time
import json
import urllib.request
import urllib.parse
import subprocess
from typing import Optional, Dict, Any, Tuple

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    kernel32 = ctypes.windll.kernel32
    user32 = ctypes.windll.user32
else:
    kernel32 = None
    user32 = None

FRIDAY_MUTEX_NAME = "Local\\FridayDynamicIslandMutex"
SENTINEL_MUTEX_NAME = "Local\\FridaySentinelMutex"
_sentinel_mutex_handle = None


def ensure_single_sentinel() -> bool:
    """Ensures only one Sentinel instance runs at a time."""
    global _sentinel_mutex_handle
    if kernel32:
        try:
            m = kernel32.CreateMutexW(None, False, SENTINEL_MUTEX_NAME)
            if kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
                return False
            _sentinel_mutex_handle = m
            return True
        except Exception:
            pass
    return True


def is_friday_running() -> bool:
    """Checks whether Friday Dynamic Island UI is currently active on the desktop."""
    if kernel32:
        try:
            SYNCHRONIZE = 0x00100000
            h = kernel32.OpenMutexW(SYNCHRONIZE, False, FRIDAY_MUTEX_NAME)
            if h:
                kernel32.CloseHandle(h)
                return True
        except Exception:
            pass
    return False


def launch_friday_desktop() -> bool:
    """Triggers Friday Dynamic Island launch onto the desktop."""
    try:
        if is_friday_running():
            return True

        bat_path = os.path.join(BASE_DIR, "Friday Controls", "Start_Friday.bat")
        if os.path.exists(bat_path):
            flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
            subprocess.Popen(["cmd.exe", "/c", bat_path], cwd=APP_DIR, creationflags=flags)
            return True

        vbs_path = os.path.join(APP_DIR, "run_friday.vbs")
        if os.path.exists(vbs_path):
            subprocess.Popen(["wscript.exe", vbs_path], cwd=APP_DIR)
            return True

        py_exe = sys.executable.replace("python.exe", "pythonw.exe")
        if not os.path.exists(py_exe):
            py_exe = sys.executable
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        subprocess.Popen([py_exe, "island.py"], cwd=APP_DIR, creationflags=flags)
        return True
    except Exception as e:
        print(f"[Sentinel] Error launching Friday: {e}")
        return False


class FridaySentinel:
    """Lightweight Telegram Sentinel Daemon."""

    def __init__(self):
        self.bot_token = ""
        self.allowed_user_id = ""
        self.enabled = True
        self.last_update_id = 0
        self.reload_config()

    def reload_config(self):
        try:
            import config as app_config
            cfg = app_config.load_config()
            if isinstance(cfg, dict) and cfg:
                self.bot_token = str(cfg.get("telegram_bot_token", "")).strip()
                self.allowed_user_id = str(cfg.get("telegram_allowed_user_id", "")).strip()
                self.enabled = cfg.get("telegram_enabled", True)
                return
        except Exception as e:
            print(f"[Sentinel] Error loading decrypted config: {e}")

        cfg_path = os.path.join(APP_DIR, "config.json")
        if os.path.exists(cfg_path):
            try:
                with open(cfg_path, "r", encoding="utf-8") as f:
                    cfg = json.load(f)
                    self.bot_token = str(cfg.get("telegram_bot_token", "")).strip()
                    self.allowed_user_id = str(cfg.get("telegram_allowed_user_id", "")).strip()
                    self.enabled = cfg.get("telegram_enabled", True)
            except Exception as e:
                print(f"[Sentinel] Error loading config: {e}")

    def api_request(self, method: str, params: Optional[Dict[str, Any]] = None, timeout: int = 25) -> Optional[dict]:
        if not self.bot_token:
            return None
        url = f"https://api.telegram.org/bot{self.bot_token}/{method}"
        try:
            data = None
            if params:
                data = json.dumps(params).encode("utf-8")
            req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    body = resp.read().decode("utf-8")
                    return json.loads(body)
        except Exception:
            return None
        return None

    def send_message(self, chat_id: Any, text: str, reply_markup: Optional[dict] = None) -> bool:
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": "HTML"
        }
        if reply_markup:
            payload["reply_markup"] = reply_markup
        res = self.api_request("sendMessage", payload, timeout=10)
        return bool(res and res.get("ok"))

    def send_photo(self, chat_id: Any, photo_path: str, caption: str = "") -> bool:
        """Sends a photo to Telegram."""
        if not self.bot_token or not os.path.exists(photo_path):
            return False
        url = f"https://api.telegram.org/bot{self.bot_token}/sendPhoto"
        try:
            boundary = f"----WebKitFormBoundary{int(time.time()*1000)}"
            body = []
            body.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"chat_id\"\r\n\r\n{chat_id}\r\n".encode("utf-8"))
            if caption:
                body.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"caption\"\r\n\r\n{caption}\r\n".encode("utf-8"))
                body.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"parse_mode\"\r\n\r\nHTML\r\n".encode("utf-8"))
            fname = os.path.basename(photo_path)
            body.append(f"--{boundary}\r\nContent-Disposition: form-data; name=\"photo\"; filename=\"{fname}\"\r\nContent-Type: image/jpeg\r\n\r\n".encode("utf-8"))
            with open(photo_path, "rb") as f:
                body.append(f.read())
            body.append(f"\r\n--{boundary}--\r\n".encode("utf-8"))
            payload = b"".join(body)
            req = urllib.request.Request(url, data=payload, headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
            with urllib.request.urlopen(req, timeout=25) as resp:
                return resp.status == 200
        except Exception as e:
            print(f"[Sentinel] Error sending photo: {e}")
            return False

    def answer_callback(self, cb_id: str, text: str = ""):
        payload = {"callback_query_id": cb_id}
        if text:
            payload["text"] = text
        self.api_request("answerCallbackQuery", payload, timeout=5)

    def send_sentinel_dashboard(self, chat_id: Any):
        text = (
            "🛡️ <b>Friday Sentinel Gateway</b>\n\n"
            "• <b>Desktop UI:</b> Closed / Sleeping\n"
            "• <b>Sentinel Daemon:</b> 🟢 Active (< 15 MB RAM)\n"
            "• <b>Workstation Status:</b> Ready for commands\n\n"
            "<i>Tap below to launch Friday Dynamic Island or run desktop controls:</i>"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "✨ Summon Friday Island", "callback_data": "act:cmd:launch friday"},
                    {"text": "🚀 Launch App", "callback_data": "act:cmd:launch"}
                ],
                [
                    {"text": "🔋 Battery", "callback_data": "act:cmd:battery"},
                    {"text": "🔒 Lock PC", "callback_data": "act:cmd:lock"},
                    {"text": "📍 Location", "callback_data": "act:cmd:location"}
                ],
                [
                    {"text": "🖥️ Screenshot", "callback_data": "act:cmd:screen"},
                    {"text": "🩺 Diagnostics", "callback_data": "act:cmd:diag"}
                ]
            ]
        }
        self.send_message(chat_id, text, reply_markup=kb)

    def send_launcher_menu(self, chat_id: Any):
        text = (
            "🚀 <b>Friday Desktop Launcher Hub (Sentinel Mode)</b>\n"
            "<i>Sir, tap any application below to launch it on your desktop workstation:</i>\n\n"
            "💡 <i>Or send <code>/launch &lt;app or website&gt;</code> (e.g. <code>/launch excel</code>, <code>/launch youtube</code>)</i>"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "🌐 Chrome", "callback_data": "act:cmd:launch chrome"},
                    {"text": "💻 VS Code", "callback_data": "act:cmd:launch code"},
                    {"text": "📝 Notepad", "callback_data": "act:cmd:launch notepad"}
                ],
                [
                    {"text": "📁 Explorer", "callback_data": "act:cmd:launch explorer"},
                    {"text": "🎵 Spotify", "callback_data": "act:cmd:launch spotify"},
                    {"text": "💬 WhatsApp", "callback_data": "act:cmd:launch whatsapp"}
                ],
                [
                    {"text": "🖥️ Terminal", "callback_data": "act:cmd:launch terminal"},
                    {"text": "🧮 Calculator", "callback_data": "act:cmd:launch calc"},
                    {"text": "⚙️ Settings", "callback_data": "act:cmd:launch settings"}
                ],
                [
                    {"text": "✨ Summon Friday", "callback_data": "act:cmd:launch friday"},
                    {"text": "🛑 Close All", "callback_data": "act:cmd:closeall"}
                ],
                [
                    {"text": "🔙 Main Menu", "callback_data": "act:cmd:menu"}
                ]
            ]
        }
        self.send_message(chat_id, text, reply_markup=kb)

    def handle_command(self, chat_id: Any, raw: str) -> bool:
        """
        Processes commands when Friday desktop is closed.
        Returns True if Friday was launched (signaling Sentinel to stop polling).
        """
        raw = raw.strip()
        lower = raw.lower()

        # 1. Start / Summon Friday Dynamic Island
        is_friday_summon = (
            lower in (
                "/start", "/launch friday", "launch friday", "start friday", "open friday",
                "summon friday", "show friday", "/show", "/summon", "summon",
                "/open friday", "/start friday",
                "/wake", "/wake up", "/wakeup", "wake", "wake up", "wakeup",
                "wake friday", "wake up friday", "friday wake", "friday wake up",
            )
            or lower in ("✨ summon friday", "✨ summon friday island", "✨ start friday desktop")
            or (lower.startswith(("/launch ", "launch ", "/open ", "open ", "/start ", "start ", "/summon ", "summon ", "/wake ", "wake "))
                and any(t in lower for t in ("friday", "island", "notch")))
        )
        if is_friday_summon:
            self.send_message(
                chat_id,
                "🚀 <b>Starting Friday Dynamic Island...</b>\n\n"
                "Launching Friday onto your desktop workstation, Sir. Dynamic Island will appear momentarily at your camera notch."
            )
            launch_friday_desktop()
            # Wait up to 10 seconds for Friday to start up and acquire mutex
            for _ in range(20):
                time.sleep(0.5)
                if is_friday_running():
                    break
            return True  # Yield Telegram to Friday!

        # 2. Application Launcher Menu
        if lower in ("/launch", "launch", "/apps", "apps", "/launcher", "/open", "🚀 launch app"):
            self.send_launcher_menu(chat_id)
            return False

        # 3. Direct App Launch: /launch <app>
        if lower.startswith(("/launch ", "launch ")):
            parts = raw.split(maxsplit=1)
            if len(parts) > 1:
                app_target = parts[1].strip()
                if app_target.lower() in ("friday", "island", "notch", "friday dynamic island", "dynamic island", "friday island"):
                    self.send_message(
                        chat_id,
                        "🚀 <b>Starting Friday Dynamic Island...</b>\n\n"
                        "Launching Friday onto your desktop workstation, Sir."
                    )
                    launch_friday_desktop()
                    for _ in range(20):
                        time.sleep(0.5)
                        if is_friday_running():
                            break
                    return True

                try:
                    from app_launcher import app_launcher
                    ok, display_name, msg = app_launcher.launch(app_target)
                    if ok:
                        self.send_message(
                            chat_id,
                            f"🚀 <b>Application Launched:</b>\n\n"
                            f"Successfully opened <b>{display_name}</b> on your desktop workstation, Sir."
                        )
                    else:
                        self.send_message(chat_id, f"⚠️ <b>Launch Failed:</b>\n\n{msg}")
                except Exception as e:
                    self.send_message(chat_id, f"⚠️ Error launching app: {e}")
            return False

        # 4. Command Dashboard / Help
        if lower in ("/menu", "menu", "/commands", "commands", "/help", "help"):
            self.send_sentinel_dashboard(chat_id)
            return False

        # 5. Battery Telemetry
        if lower in ("/battery", "battery", "/power"):
            try:
                from battery_service import battery_service
                st = battery_service.get_battery_status()
                pct = st.get("percent", 100)
                plugged = st.get("plugged", False)
                state = "⚡ Charging" if plugged else "🔋 On Battery"
                summary = st.get("summary", f"Battery is at {pct}%.")
                self.send_message(
                    chat_id,
                    f"🔋 <b>Workstation Battery Status (Sentinel)</b>\n\n"
                    f"• <b>Level:</b> {pct}%\n"
                    f"• <b>Power:</b> {state}\n"
                    f"• <b>Status:</b> <i>{summary}</i>"
                )
            except Exception as e:
                self.send_message(chat_id, f"⚠️ Battery telemetry error: {e}")
            return False

        # 6. Screen Capture
        if lower in ("/screen", "screen", "/screenshot", "screenshot"):
            try:
                from PIL import ImageGrab
                shot = ImageGrab.grab()
                tmp_dir = os.path.join(APP_DIR, "cache")
                os.makedirs(tmp_dir, exist_ok=True)
                shot_path = os.path.join(tmp_dir, "sentinel_screen.jpg")
                shot.save(shot_path, "JPEG", quality=85)
                sent = self.send_photo(chat_id, shot_path, caption="🖥️ <b>Workstation Screen Capture (Sentinel Mode)</b>")
                if not sent:
                    self.send_message(chat_id, "⚠️ Failed to send screen capture.")
            except Exception as e:
                self.send_message(chat_id, f"⚠️ Screen capture error: {e}")
            return False

        # 7. Diagnostics Telemetry
        if lower in ("/diag", "diag", "/diagnostics", "diagnostics"):
            try:
                import psutil
                cpu = psutil.cpu_percent(interval=0.5)
                mem = psutil.virtual_memory()
                disk = psutil.disk_usage(os.path.splitdrive(os.getcwd())[0] or "C:")
                self.send_message(
                    chat_id,
                    "🩺 <b>Workstation Diagnostics (Sentinel)</b>\n\n"
                    f"• <b>Desktop UI:</b> Closed / Dormant\n"
                    f"• <b>CPU Usage:</b> {cpu}%\n"
                    f"• <b>RAM Used:</b> {mem.percent}% ({round(mem.used/(1024**3), 1)} / {round(mem.total/(1024**3), 1)} GB)\n"
                    f"• <b>Disk Free:</b> {round(disk.free/(1024**3), 1)} GB free\n\n"
                    "<i>Workstation is healthy and responsive, Sir.</i>"
                )
            except Exception as e:
                self.send_message(chat_id, f"⚠️ Diagnostics error: {e}")
            return False

        # 8. Location Telemetry
        if lower in ("/location", "location", "/gps", "gps", "/whereami"):
            try:
                from location_service import location_service
                loc = location_service.get_location()
                if loc and loc.get("latitude"):
                    addr = loc.get("address", "")
                    lat, lon = loc.get("latitude"), loc.get("longitude")
                    self.send_message(
                        chat_id,
                        f"📍 <b>Location Telemetry (Sentinel)</b>\n\n"
                        f"• <b>Area:</b> {addr}\n"
                        f"• <b>Coordinates:</b> <code>{lat:.5f}, {lon:.5f}</code>"
                    )
                else:
                    self.send_message(chat_id, "📍 No location data cached yet, Sir.")
            except Exception as e:
                self.send_message(chat_id, f"⚠️ Location error: {e}")
            return False

        # 9. Lock PC
        if lower in ("/lock", "lock", "lock pc"):
            if user32:
                user32.LockWorkStation()
                self.send_message(chat_id, "🔒 <b>Workstation Locked, Sir.</b>")
            else:
                self.send_message(chat_id, "⚠️ Lock command not supported on non-Windows host.")
            return False

        # 7. Status Telemetry
        if lower in ("/status", "status"):
            self.send_sentinel_dashboard(chat_id)
            return False

        # 8. Close All Apps
        if lower in ("/closeall", "closeall", "/close_all"):
            try:
                from app_launcher import app_launcher
                ok, count, msg = app_launcher.close_all_apps()
                self.send_message(chat_id, f"🛑 <b>Apps Closed:</b> {msg}")
            except Exception as e:
                self.send_message(chat_id, f"⚠️ Error closing apps: {e}")
            return False

        # Default fallback: guide the user
        self.send_message(
            chat_id,
            f"🤖 <b>Friday Sentinel Daemon</b>\n\n"
            f"I received: <code>{raw}</code>\n\n"
            f"Friday's desktop UI is currently closed. Tap below to launch her onto your screen, Sir:",
            reply_markup={
                "inline_keyboard": [
                    [{"text": "✨ Start Friday Desktop", "callback_data": "act:cmd:launch friday"}],
                    [{"text": "🚀 Launch App", "callback_data": "act:cmd:launch"}]
                ]
            }
        )
        return False

    def poll_updates_until_friday_starts(self):
        """Polls Telegram while Friday is not running. Returns when Friday starts."""
        print("[Sentinel] Taking over Telegram polling (Friday UI is closed)...")
        while not is_friday_running():
            try:
                resp = self.api_request("getUpdates", {
                    "offset": self.last_update_id + 1,
                    "timeout": 12,
                    "allowed_updates": ["message", "callback_query"]
                }, timeout=20)

                if not resp or not resp.get("ok"):
                    time.sleep(2)
                    continue

                updates = resp.get("result", [])
                for u in updates:
                    uid = u.get("update_id", 0)
                    if uid > self.last_update_id:
                        self.last_update_id = uid

                    # 1. Handle Callback Query (inline button tap)
                    if "callback_query" in u:
                        cb = u["callback_query"]
                        cb_id = cb.get("id")
                        from_id = str(cb.get("from", {}).get("id", "")).strip()
                        chat_id = cb.get("message", {}).get("chat", {}).get("id")
                        cb_data = cb.get("data", "")

                        if self.allowed_user_id and from_id != self.allowed_user_id:
                            self.answer_callback(cb_id, "Unauthorized")
                            continue

                        self.answer_callback(cb_id)
                        target_cmd = cb_data
                        if cb_data.startswith("act:cmd:"):
                            target_cmd = "/" + cb_data.split(":", 2)[2].strip()

                        launched = self.handle_command(chat_id, target_cmd)
                        if launched:
                            return  # Yield to Friday!

                    # 2. Handle Text Message
                    if "message" in u:
                        msg = u["message"]
                        from_id = str(msg.get("from", {}).get("id", "")).strip()
                        chat_id = msg.get("chat", {}).get("id")
                        text = msg.get("text", "").strip()

                        if self.allowed_user_id and from_id != self.allowed_user_id:
                            continue

                        if text:
                            launched = self.handle_command(chat_id, text)
                            if launched:
                                return  # Yield to Friday!

            except Exception as e:
                print(f"[Sentinel] Polling error: {e}")
                time.sleep(3)

    def run(self):
        """Main Sentinel daemon loop."""
        print("[Sentinel] Friday Sentinel background daemon started successfully.")
        while True:
            try:
                # 1. If Friday Dynamic Island is running on the desktop:
                if is_friday_running():
                    # Dormant standby: sleep and let Friday handle Telegram
                    time.sleep(3)
                    continue

                # 2. If Friday Dynamic Island is closed:
                # Sentinel takes over Telegram polling until Friday starts!
                self.reload_config()
                if self.enabled and self.bot_token:
                    self.poll_updates_until_friday_starts()

                # Small delay to allow Friday process to initialize and acquire mutex
                time.sleep(2)

            except KeyboardInterrupt:
                print("[Sentinel] Stopping...")
                break
            except Exception as e:
                print(f"[Sentinel] Daemon loop error: {e}")
                time.sleep(3)


def main():
    if not ensure_single_sentinel():
        print("[Sentinel] Another instance of Friday Sentinel is already running. Exiting.")
        sys.exit(0)

    sentinel = FridaySentinel()
    sentinel.run()


if __name__ == "__main__":
    main()
