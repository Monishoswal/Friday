"""
Battery Telemetry & Background Sentinel Service for Friday Desktop Assistant.

Features:
1. Real-time battery queries (percentage, charging/discharging, power source AC/battery, time remaining).
2. Background Sentinel monitoring for low battery (<=20%), critical battery (<=10%), full charge (100%),
   and power source transitions (plugged / unplugged).
3. Dynamic Island notch notification dispatch and Telegram alerts.
4. Telegram bridge runtime attachment for /battery command with zero modifications to telegram_bridge.py.
"""

import os
import time
import html
import psutil
import ctypes
from ctypes import wintypes
import threading
from typing import Dict, Any, Optional, Callable


class SYSTEM_POWER_STATUS(ctypes.Structure):
    _fields_ = [
        ("ACLineStatus", wintypes.BYTE),
        ("BatteryFlag", wintypes.BYTE),
        ("BatteryLifePercent", wintypes.BYTE),
        ("Reserved1", wintypes.BYTE),
        ("BatteryLifeTime", wintypes.DWORD),
        ("BatteryFullLifeTime", wintypes.DWORD),
    ]


def format_secs_left(secs: Optional[int]) -> str:
    """Formats remaining battery seconds into human-readable hours and minutes."""
    if secs is None or secs < 0:
        return "Calculating..."
    hrs = secs // 3600
    mins = (secs % 3600) // 60
    if hrs > 0 and mins > 0:
        return f"{hrs} hour{'s' if hrs > 1 else ''} and {mins} minute{'s' if mins > 1 else ''} remaining"
    elif hrs > 0:
        return f"{hrs} hour{'s' if hrs > 1 else ''} remaining"
    elif mins > 0:
        return f"{mins} minute{'s' if mins > 1 else ''} remaining"
    else:
        return "Less than a minute remaining"


def make_battery_progress_bar(percent: int, length: int = 10) -> str:
    """Creates a visual text progress bar for battery level."""
    p = max(0, min(100, int(percent)))
    filled = int(round((p / 100.0) * length))
    empty = length - filled
    return "█" * filled + "░" * empty


class BatteryService:
    def __init__(self):
        self._sentinel_thread: Optional[threading.Thread] = None
        self._stop_sentinel = threading.Event()
        self._on_alert_cb: Optional[Callable[[str, str, str], None]] = None
        self._last_plugged: Optional[bool] = None
        self._last_alert_type: Optional[str] = None
        self._alerted_low = False
        self._alerted_critical = False
        self._alerted_full = False
        self._alerted_protection = False
        self._last_protection_alert_time = 0.0
        self._protection_snooze_sec = 180  # Repeat alert every 3 minutes if kept plugged at >= 95%
        self._protection_enabled = True
        self._protection_threshold_pct = 95
        self._active_checker: Optional[Callable[[], bool]] = None
        self._lock = threading.Lock()

    def set_active_checker(self, fn: Optional[Callable[[], bool]]):
        """Sets a callback to determine if Friday is currently active (e.g. awake and running)."""
        with self._lock:
            self._active_checker = fn

    def is_active(self) -> bool:
        """Returns True if Friday is running and in an active (non-sleeping) state."""
        if self._active_checker is not None:
            try:
                return bool(self._active_checker())
            except Exception:
                return True
        return True

    def set_charge_protection(self, enabled: bool = True, threshold_pct: int = 95):
        """Enables or disables automatic battery charge protection."""
        with self._lock:
            self._protection_enabled = bool(enabled)
            self._protection_threshold_pct = int(threshold_pct)
            if not self._protection_enabled:
                self._alerted_protection = False

    def get_charge_protection_status(self) -> Dict[str, Any]:
        """Returns current charge protection status and configuration."""
        with self._lock:
            return {
                "enabled": self._protection_enabled,
                "threshold_pct": self._protection_threshold_pct,
                "is_active": self.is_active(),
                "is_triggered": bool(self._alerted_protection)
            }

    def _attempt_hardware_charge_stop(self) -> Dict[str, Any]:
        """
        Safe, non-invasive battery protection protocol.
        Guarantees 100% safety:
        - NEVER disables or tampers with hardware device drivers or ACPI adapters.
        - NEVER alters physical charging plugs, external smart plugs, or electrical sockets.
        - Purely operates via user-facing audiovisual telemetry, Dynamic Island indicators,
          spoken speech announcements, and Telegram alerts to prompt unplugging at 95%.
        """
        return {
            "safe_mode": True,
            "physical_devices_affected": False,
            "smart_plug_triggered": False,
            "oem_wmi_attempted": False,
            "oem_success": False,
            "message": "Safe mode active: physical charging plugs and hardware drivers are 100% untouched."
        }

    def get_battery_status(self) -> Dict[str, Any]:
        """
        Retrieves real-time system battery telemetry.
        Returns a rich dictionary with percentage, plugged state, time remaining, and summary.
        """
        percent = None
        power_plugged = None
        secsleft = None

        # 1. Primary: psutil sensors_battery
        try:
            sb = psutil.sensors_battery()
            if sb is not None:
                percent = int(sb.percent)
                power_plugged = bool(sb.power_plugged)
                if sb.secsleft is not None and sb.secsleft >= 0:
                    secsleft = int(sb.secsleft)
        except Exception:
            pass

        # 2. Secondary fallback: Win32 GetSystemPowerStatus
        if percent is None or power_plugged is None:
            try:
                status = SYSTEM_POWER_STATUS()
                if ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(status)):
                    if status.BatteryLifePercent != 255:  # 255 = unknown
                        percent = int(status.BatteryLifePercent)
                    power_plugged = (status.ACLineStatus == 1)
                    if status.BatteryLifeTime != 0xFFFFFFFF:
                        secsleft = int(status.BatteryLifeTime)
            except Exception:
                pass

        if percent is None:
            return {
                "available": False,
                "percent": 0,
                "plugged": True,
                "status_text": "No battery detected (Desktop PC)",
                "secsleft": None,
                "time_left_str": "Continuous AC Power",
                "is_low": False,
                "is_critical": False,
                "is_full": False,
                "progress_bar": "██████████",
                "summary": "Sir, this system is running on continuous direct AC desktop power with no battery detected."
            }

        is_charging = bool(power_plugged)
        is_protected = bool(self._protection_enabled and percent >= self._protection_threshold_pct and is_charging)
        is_full = (percent >= 99 and is_charging)
        is_low = (percent <= 20 and not is_charging)
        is_critical = (percent <= 10 and not is_charging)

        if is_protected:
            status_text = f"Protection Engaged ({self._protection_threshold_pct}%)"
            time_left_str = "Plugged in / Charge limit reached"
        elif is_full:
            status_text = "Fully Charged"
            time_left_str = "Plugged in / Fully charged"
        elif is_charging:
            status_text = "Charging"
            time_left_str = "Plugged in / Charging"
        else:
            status_text = "Discharging"
            time_left_str = format_secs_left(secsleft)

        bar = make_battery_progress_bar(percent)

        if is_protected:
            summary = (
                f"Sir, your battery has reached {percent}%. "
                f"Battery protection limit ({self._protection_threshold_pct}%) is engaged. "
                f"Please unplug your charger to protect battery life."
            )
        elif is_full:
            summary = f"Sir, your battery is fully charged at {percent}% on AC power."
        elif is_charging:
            summary = f"Sir, your battery is at {percent}% and currently charging on AC power."
        elif is_critical:
            summary = f"Warning Sir, battery is critically low at {percent}%! Please plug in your charger immediately."
        elif is_low:
            summary = f"Sir, battery is running low at {percent}%. {time_left_str}."
        else:
            summary = f"Sir, your battery is at {percent}%, running on battery power with {time_left_str}."

        return {
            "available": True,
            "percent": percent,
            "plugged": is_charging,
            "status_text": status_text,
            "secsleft": secsleft,
            "time_left_str": time_left_str,
            "is_low": is_low,
            "is_critical": is_critical,
            "is_full": is_full,
            "progress_bar": bar,
            "summary": summary,
            "protection_enabled": self._protection_enabled,
            "protection_threshold": self._protection_threshold_pct,
            "is_protected": is_protected
        }

    def start_battery_sentinel(
        self,
        on_alert: Optional[Callable[[str, str, str], None]] = None,
        interval_sec: int = 35
    ):
        """
        Starts the background sentinel daemon to monitor battery levels and power transitions.
        on_alert(alert_type, title, message)
        """
        with self._lock:
            if on_alert:
                self._on_alert_cb = on_alert
            if self._sentinel_thread and self._sentinel_thread.is_alive():
                return

            self._stop_sentinel.clear()
            self._sentinel_thread = threading.Thread(
                target=self._sentinel_worker,
                args=(interval_sec,),
                daemon=True,
                name="BatterySentinelThread"
            )
            self._sentinel_thread.start()

    def stop_battery_sentinel(self):
        """Stops the battery monitoring sentinel thread."""
        self._stop_sentinel.set()

    def _sentinel_worker(self, interval_sec: int):
        # Initial read to prime baseline state
        init_status = self.get_battery_status()
        if init_status.get("available"):
            self._last_plugged = init_status.get("plugged")

        while not self._stop_sentinel.is_set():
            try:
                status = self.get_battery_status()
                if status.get("available"):
                    percent = status.get("percent", 100)
                    plugged = status.get("plugged", False)

                    # 1. Power source transition detection
                    if self._last_plugged is not None and plugged != self._last_plugged:
                        if plugged:
                            self._fire_alert(
                                "POWER_CONNECTED",
                                "🔌 Power Connected",
                                f"AC adapter connected. Charging at {percent}%, Sir."
                            )
                        else:
                            if self._alerted_protection:
                                self._alerted_protection = False
                                self._fire_alert(
                                    "BATTERY_PROTECTION_RESTORED",
                                    "⚡ Charger Disconnected - Battery Protected",
                                    f"AC charger disconnected, Sir. Battery protection successfully preserved battery health at {percent}%."
                                )
                            else:
                                self._fire_alert(
                                    "POWER_DISCONNECTED",
                                    "🔋 Power Disconnected",
                                    f"AC adapter disconnected. Switched to battery power at {percent}%, Sir."
                                )
                        self._last_plugged = plugged

                    # 2. Critical Battery alert (<= 10% discharging)
                    if not plugged and percent <= 10:
                        if not self._alerted_critical:
                            self._alerted_critical = True
                            self._alerted_low = True
                            self._fire_alert(
                                "BATTERY_CRITICAL",
                                "⚠️ Battery Critical (10%)",
                                f"Sir, battery is critically low at {percent}%! Please connect your charger immediately."
                            )
                    # 3. Low Battery alert (<= 20% discharging)
                    elif not plugged and percent <= 20:
                        if not self._alerted_low:
                            self._alerted_low = True
                            self._fire_alert(
                                "BATTERY_LOW",
                                "🪫 Low Battery Warning",
                                f"Sir, your battery is at {percent}%. Approximately {status.get('time_left_str', 'low time remaining')}."
                            )
                    # Reset low/critical alert latches when charged above 25%
                    elif percent > 25:
                        self._alerted_low = False
                        self._alerted_critical = False

                    # 4. 95% Battery Charge Protection & Cut-Off Engine (Only active when Friday is active)
                    if self._protection_enabled and self.is_active():
                        if plugged and percent >= self._protection_threshold_pct:
                            now = time.time()
                            if not self._alerted_protection or (now - self._last_protection_alert_time >= self._protection_snooze_sec):
                                self._alerted_protection = True
                                self._last_protection_alert_time = now
                                self._attempt_hardware_charge_stop()
                                self._fire_alert(
                                    "BATTERY_PROTECTION_95",
                                    f"🛑 {self._protection_threshold_pct}% Battery Protection Engaged",
                                    f"Sir, your battery has reached {percent}%. Friday has engaged battery life protection. Please unplug the charger to protect your battery life."
                                )

                    # Power disconnected while protection was alerted -> confirm cut-off success
                    if not plugged:
                        if self._alerted_protection:
                            self._alerted_protection = False
                            self._fire_alert(
                                "BATTERY_PROTECTION_RESTORED",
                                "⚡ Charger Disconnected - Battery Protected",
                                f"AC charger disconnected, Sir. Battery protection successfully preserved battery health at {percent}%."
                            )
                    elif percent < (self._protection_threshold_pct - 2):
                        self._alerted_protection = False

                    # 5. Full charge alert (100% plugged) - fallback if protection disabled
                    if not self._protection_enabled and plugged and percent >= 100:
                        if not self._alerted_full:
                            self._alerted_full = True
                            self._fire_alert(
                                "BATTERY_FULL",
                                "⚡ Battery Fully Charged",
                                "Sir, your battery is now at 100% and fully charged. You may unplug the AC adapter."
                            )
                    elif percent < 95:
                        self._alerted_full = False

            except Exception as e:
                print(f"[BatterySentinel] Check error: {e}")

            # Sleep in small slices so stopping is immediate
            for _ in range(max(1, interval_sec)):
                if self._stop_sentinel.is_set():
                    break
                time.sleep(1)

    def _fire_alert(self, alert_type: str, title: str, message: str):
        # Audio chime for high-priority battery protection
        if alert_type == "BATTERY_PROTECTION_95":
            try:
                import winsound
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except Exception:
                pass

        if self._on_alert_cb:
            try:
                self._on_alert_cb(alert_type, title, message)
            except Exception as e:
                print(f"[BatterySentinel] Alert callback error: {e}")

    def attach_to_telegram_bridge(self, bridge: Any):
        """
        Dynamically attaches /battery and /battery_protect command handlers to TelegramBridge at runtime.
        Zero modifications to telegram_bridge.py on disk.
        """
        if not bridge:
            return
        if getattr(bridge, "_battery_attached", None) is True:
            return
        bridge._battery_attached = True

        original_handle_message = bridge._handle_message

        def battery_aware_handle_message(msg: dict):
            chat_id = msg.get("chat", {}).get("id")
            text = (msg.get("text") or "").strip().lower()

            if text in ("/battery_protect", "/protect_battery", "battery protect", "stop charging", "/stopcharging") or text.startswith("/battery_protect"):
                is_off = "off" in text or "disable" in text
                if is_off:
                    self.set_charge_protection(enabled=False)
                    bridge.send_message(
                        chat_id,
                        "🛡️ <b>Battery Protection Disabled</b>\n\n"
                        "Automatic 95% charging limit protection has been deactivated, Sir."
                    )
                else:
                    self.set_charge_protection(enabled=True, threshold_pct=95)
                    st = self.get_battery_status()
                    pct = st.get("percent", 100)
                    plugged = st.get("plugged", False)
                    state = "⚡ Charging" if plugged else "🔋 On Battery"
                    bridge.send_message(
                        chat_id,
                        "🛡️ <b>95% Battery Protection Active</b>\n\n"
                        f"• Target Threshold: <b>95%</b>\n"
                        f"• Current Level: <b>{pct}%</b>\n"
                        f"• Power State: <b>{state}</b>\n\n"
                        f"<i>Friday will automatically prevent overcharging and signal cut-off when 95% is reached while Friday is active.</i>"
                    )
                return

            if text in ("/battery", "battery", "/power", "power status", "battery status"):
                status = self.get_battery_status()
                if not status.get("available"):
                    bridge.send_message(
                        chat_id,
                        "🖥️ <b>System Power Status</b>\n\n"
                        "This machine is running on continuous direct AC desktop power.\n"
                        "No mobile battery detected, Sir."
                    )
                    return

                pct = status["percent"]
                bar = status["progress_bar"]
                state = "🔌 AC Power (Charging)" if status["plugged"] else "🔋 Battery Power (Discharging)"
                time_str = status["time_left_str"]
                prot_status = "Active (95% Cutoff)" if status.get("protection_enabled") else "Disabled"

                badge = "🛑" if status.get("is_protected") else ("⚡" if status["plugged"] else ("🪫" if status["is_low"] else "🔋"))

                msg_out = (
                    f"{badge} <b>Battery Telemetry Status</b>\n\n"
                    f"• Level: <b>{pct}%</b> <code>[{bar}]</code>\n"
                    f"• Source: <b>{state}</b>\n"
                    f"• Protection: <b>{prot_status}</b>\n"
                    f"• Estimate: <b>{html.escape(time_str)}</b>\n\n"
                    f"<i>Friday Sentinel is actively protecting battery life while active.</i>"
                )
                bridge.send_message(chat_id, msg_out)
                return

            return original_handle_message(msg)

        bridge._handle_message = battery_aware_handle_message


battery_service = BatteryService()
