"""
Phone Alerts Engine for Friday Desktop AI Agent
1. Background sentinel thread with 2s tick and clean shutdown
2. Long task completion alerts (duration >= long_task_seconds, default 10s)
3. Download completion monitor with 3-tick size stabilization and temp extension filtering
4. Battery monitor (psutil) with hysteresis, critical bypass, charger unplugs, and full charge alerts
5. Quiet hours window with midnight rollover and critical bypass
6. Dual rate limiter (max 1/type/60s, max 10/hour rolling window)
"""
import os
import time
import datetime
import threading
from typing import Optional, Dict, Any, List, Tuple, Callable

import psutil
from config import load_config, save_config

class RateLimiter:
    def __init__(self, type_cooldown_sec: float = 60.0, hourly_max: int = 10):
        self.type_cooldown = type_cooldown_sec
        self.hourly_max = hourly_max
        self.last_sent: Dict[str, float] = {}
        self.hourly_history: List[float] = []
        self._lock = threading.Lock()

    def can_send(self, alert_type: str, now: Optional[float] = None) -> bool:
        t = now or time.time()
        with self._lock:
            # Check per-type cooldown
            last_t = self.last_sent.get(alert_type, 0.0)
            if t - last_t < self.type_cooldown:
                return False

            # Check rolling hourly window
            cutoff = t - 3600.0
            self.hourly_history = [ts for ts in self.hourly_history if ts > cutoff]
            if len(self.hourly_history) >= self.hourly_max:
                return False

            return True

    def record_sent(self, alert_type: str, now: Optional[float] = None):
        t = now or time.time()
        with self._lock:
            self.last_sent[alert_type] = t
            self.hourly_history.append(t)


class QuietHoursManager:
    @staticmethod
    def is_in_quiet_hours(quiet_str: str, check_time: Optional[datetime.time] = None) -> bool:
        """
        Parses quiet hours window (e.g. '23:30-07:00' or '22:00-06:00').
        Correctly handles midnight rollover.
        """
        if not quiet_str or quiet_str.strip().lower() in ("off", "none", "false", ""):
            return False

        try:
            parts = quiet_str.strip().split("-")
            if len(parts) != 2:
                return False
            start_parts = [int(p) for p in parts[0].strip().split(":")]
            end_parts = [int(p) for p in parts[1].strip().split(":")]

            start_t = datetime.time(start_parts[0], start_parts[1])
            end_t = datetime.time(end_parts[0], end_parts[1])

            now_t = check_time or datetime.datetime.now().time()

            if start_t <= end_t:
                # Normal window (e.g. 01:00-06:00)
                return start_t <= now_t <= end_t
            else:
                # Midnight rollover (e.g. 23:30-07:00)
                return now_t >= start_t or now_t <= end_t
        except Exception:
            return False


class AlertNotifier:
    def __init__(self, bot_bridge=None):
        self.bot_bridge = bot_bridge
        self._stop_event = threading.Event()
        self._worker_thread: Optional[threading.Thread] = None
        self.rate_limiter = RateLimiter(type_cooldown_sec=60.0, hourly_max=10)

        # Battery tracking state
        self.battery_low_alerted = False
        self.battery_crit_alerted = False
        self.battery_full_alerted = False
        self.last_plugged_state: Optional[bool] = None

        # Download tracking state
        self.download_candidates: Dict[str, List[int]] = {}  # filepath -> [size, size, size]
        self.seen_downloads: set = set()

    def register_bridge(self, bot_bridge):
        self.bot_bridge = bot_bridge

    def start(self):
        if self._worker_thread and self._worker_thread.is_alive():
            return
        self._stop_event.clear()
        self._worker_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._worker_thread.start()

    def stop(self):
        self._stop_event.set()
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=3.0)

    def send_alert(self, alert_type: str, message: str, is_critical: bool = False) -> bool:
        """Sends an alert through Telegram if permitted by quiet hours and rate limiter."""
        cfg = load_config()
        alerts_cfg = cfg.get("alerts", {})
        enabled = alerts_cfg.get("enabled", True)
        if not enabled:
            return False

        chat_id = cfg.get("telegram_allowed_user_id")
        if not chat_id or not self.bot_bridge:
            return False

        quiet_window = alerts_cfg.get("quiet_hours", "23:30-07:00")
        in_quiet = QuietHoursManager.is_in_quiet_hours(quiet_window)

        # Critical alerts (<= 10% battery) bypass quiet hours
        if in_quiet and not is_critical:
            return False

        if not self.rate_limiter.can_send(alert_type):
            return False

        try:
            self.bot_bridge.send_message(chat_id, message)
            self.rate_limiter.record_sent(alert_type)
            return True
        except Exception:
            return False

    def notify_long_task(self, task_label: str, duration_sec: float) -> bool:
        """Alerts when a task finishes that took longer than threshold."""
        cfg = load_config()
        threshold = cfg.get("alerts", {}).get("long_task_seconds", 10)
        if duration_sec < threshold:
            return False

        msg = f"⏱ <b>Task Complete, Sir:</b> <i>{task_label}</i> finished in {duration_sec:.1f}s."
        return self.send_alert("long_task", msg)

    def _monitor_loop(self):
        # Initialize initial downloads baseline
        self._init_downloads_baseline()

        while not self._stop_event.is_set():
            try:
                self._check_battery()
                self._check_downloads()
            except Exception:
                pass
            self._stop_event.wait(2.0)

    def _check_battery(self):
        try:
            battery = psutil.sensors_battery()
            if battery is None:
                return  # Desktop PC without battery

            percent = battery.percent
            plugged = battery.power_plugged

            cfg = load_config()
            alerts_cfg = cfg.get("alerts", {})
            low_pct = alerts_cfg.get("battery_low_pct", 20)
            crit_pct = alerts_cfg.get("battery_critical_pct", 10)

            # Charger unplugged while < 50%
            if self.last_plugged_state is True and not plugged and percent < 50:
                self.send_alert(
                    "charger_unplugged",
                    f"🔌 <b>Charger Unplugged, Sir:</b> Battery is at {percent}%.",
                    is_critical=False
                )

            # Fully charged (100% and plugged in)
            if plugged and percent >= 100:
                if not self.battery_full_alerted:
                    self.send_alert(
                        "battery_full",
                        "⚡ <b>Battery Fully Charged, Sir:</b> 100% reached. You may unplug the charger.",
                        is_critical=False
                    )
                    self.battery_full_alerted = True
            elif percent < 95:
                self.battery_full_alerted = False

            # On battery discharge alerts
            if not plugged:
                # Critical Battery (<= 10%)
                if percent <= crit_pct:
                    if not self.battery_crit_alerted:
                        self.send_alert(
                            "battery_critical",
                            f"🪫 <b>CRITICAL BATTERY: {percent}%</b>\nPlease connect charger immediately, Sir!",
                            is_critical=True
                        )
                        self.battery_crit_alerted = True
                # Low Battery (<= 20%)
                elif percent <= low_pct:
                    if not self.battery_low_alerted:
                        self.send_alert(
                            "battery_low",
                            f"🪫 <b>Battery Low, Sir:</b> Battery has reached {percent}%.",
                            is_critical=False
                        )
                        self.battery_low_alerted = True

                # Hysteresis reset: must rise >= threshold + 5% to re-arm
                if percent >= (crit_pct + 5):
                    self.battery_crit_alerted = False
                if percent >= (low_pct + 5):
                    self.battery_low_alerted = False
            else:
                if percent >= (crit_pct + 5):
                    self.battery_crit_alerted = False
                if percent >= (low_pct + 5):
                    self.battery_low_alerted = False

            self.last_plugged_state = plugged

        except Exception:
            pass

    def _init_downloads_baseline(self):
        try:
            dl_dir = self._get_downloads_dir()
            if os.path.exists(dl_dir):
                for entry in os.scandir(dl_dir):
                    if entry.is_file():
                        self.seen_downloads.add(entry.path)
        except Exception:
            pass

    def _get_downloads_dir(self) -> str:
        cfg = load_config()
        configured = cfg.get("alerts", {}).get("downloads_dir")
        if configured and os.path.exists(configured):
            return configured
        home = os.path.expanduser("~")
        standard_dl = os.path.join(home, "Downloads")
        if os.path.exists(standard_dl):
            return standard_dl
        return home

    def _check_downloads(self):
        dl_dir = self._get_downloads_dir()
        if not os.path.exists(dl_dir):
            return

        ignored_exts = {".crdownload", ".part", ".tmp", ".download"}
        current_files = {}

        try:
            for entry in os.scandir(dl_dir):
                if entry.is_file():
                    _, ext = os.path.splitext(entry.name.lower())
                    if ext in ignored_exts:
                        continue
                    if entry.path not in self.seen_downloads:
                        try:
                            current_files[entry.path] = entry.stat().st_size
                        except Exception:
                            pass
        except Exception:
            return

        # Track sizes over consecutive ticks
        active_candidates = list(self.download_candidates.keys())
        for path in active_candidates:
            if path not in current_files:
                del self.download_candidates[path]

        for path, cur_size in current_files.items():
            if cur_size == 0:
                continue

            sizes = self.download_candidates.setdefault(path, [])
            sizes.append(cur_size)

            # 3 consecutive ticks of identical stable size
            if len(sizes) >= 3:
                if sizes[-1] == sizes[-2] == sizes[-3]:
                    # Download complete!
                    size_mb = cur_size / (1024 * 1024)
                    filename = os.path.basename(path)
                    self.seen_downloads.add(path)
                    del self.download_candidates[path]

                    size_str = f"{size_mb:.1f} MB" if size_mb >= 1.0 else f"{cur_size / 1024:.0f} KB"
                    self.send_alert(
                        "download_complete",
                        f"📥 <b>Download Complete, Sir:</b> <code>{filename}</code> ({size_str})"
                    )


notifier = AlertNotifier()
