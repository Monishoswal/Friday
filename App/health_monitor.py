"""
Live PC Health & Battery Alert Monitor for Friday AI (App/health_monitor.py)
Monitors:
- Laptop battery < 15% (discharging)
- Sustained CPU > 90% or RAM > 90% for >= 120 seconds
Sends cooldown-protected alerts so Telegram is never spammed.
"""
from __future__ import annotations

import time
from typing import Dict, List, Optional


class HealthMonitor:
    def __init__(
        self,
        battery_low_pct: float = 15.0,
        high_load_pct: float = 90.0,
        sustained_seconds: float = 120.0,
        cooldown_seconds: float = 600.0,
    ):
        self.battery_low_pct = float(battery_low_pct)
        self.high_load_pct = float(high_load_pct)
        self.sustained_seconds = float(sustained_seconds)
        self.cooldown_seconds = float(cooldown_seconds)
        self._cpu_high_since: Optional[float] = None
        self._ram_high_since: Optional[float] = None
        self._last_alert_t: Dict[str, float] = {}

    def _can_alert(self, key: str, now: float) -> bool:
        prev = self._last_alert_t.get(key, -1e9)
        if now - prev >= self.cooldown_seconds:
            self._last_alert_t[key] = now
            return True
        return False

    def check_health(
        self,
        now: Optional[float] = None,
        cpu_pct: Optional[float] = None,
        ram_pct: Optional[float] = None,
        battery_pct: Optional[float] = None,
        plugged: Optional[bool] = None,
    ) -> List[str]:
        """Evaluates system health metrics and returns human-readable alert strings."""
        t = time.monotonic() if now is None else float(now)
        alerts: List[str] = []

        if cpu_pct is None or ram_pct is None or battery_pct is None:
            try:
                import psutil
                if cpu_pct is None:
                    cpu_pct = psutil.cpu_percent(interval=None)
                if ram_pct is None:
                    ram_pct = psutil.virtual_memory().percent
                if battery_pct is None:
                    bat = psutil.sensors_battery()
                    if bat is not None:
                        battery_pct = bat.percent
                        if plugged is None:
                            plugged = bat.power_plugged
            except Exception:
                pass

        # 1. Battery alert
        if battery_pct is not None and plugged is False and float(battery_pct) < self.battery_low_pct:
            if self._can_alert("battery_low", t):
                alerts.append(f"Battery Low Alert: Laptop is at {int(round(battery_pct))}% and unplugged, Sir.")

        # 2. Sustained CPU alert
        if cpu_pct is not None and float(cpu_pct) >= self.high_load_pct:
            if self._cpu_high_since is None:
                self._cpu_high_since = t
            elif (t - self._cpu_high_since) >= self.sustained_seconds and self._can_alert("cpu_high", t):
                alerts.append(f"High CPU Alert: CPU usage has stayed above {int(cpu_pct)}% for over 2 minutes, Sir.")
        else:
            self._cpu_high_since = None

        # 3. Sustained RAM alert
        if ram_pct is not None and float(ram_pct) >= self.high_load_pct:
            if self._ram_high_since is None:
                self._ram_high_since = t
            elif (t - self._ram_high_since) >= self.sustained_seconds and self._can_alert("ram_high", t):
                alerts.append(f"High Memory Alert: RAM usage has stayed above {int(ram_pct)}% for over 2 minutes, Sir.")
        else:
            self._ram_high_since = None

        return alerts


health_monitor = HealthMonitor()
