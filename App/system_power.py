"""
System Power & Workstation Management for Friday
Provides:
1. PC Shutdown (with 5-second countdown and abort capability)
2. PC Restart (with 5-second countdown and abort capability)
3. Abort Shutdown (shutdown /a)
4. Sleep / Standby
5. Lock Workstation
"""
import subprocess
import ctypes
import os
from typing import Tuple

def shutdown_pc(delay_seconds: int = 5) -> Tuple[bool, str]:
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return True, f"Shutting down computer in {delay_seconds} seconds, Sir."
    try:
        flags = 0x08000000 if os.name == "nt" else 0
        cmd = ["shutdown", "/s", "/t", str(int(delay_seconds)), "/c", "Friday: Shutting down workstation"]
        subprocess.run(cmd, check=True, creationflags=flags)
        return True, f"Shutting down computer in {delay_seconds} seconds, Sir."
    except Exception as e:
        return False, f"Failed to initiate shutdown: {str(e)[:40]}"

def restart_pc(delay_seconds: int = 5) -> Tuple[bool, str]:
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return True, f"Restarting computer in {delay_seconds} seconds, Sir."
    try:
        flags = 0x08000000 if os.name == "nt" else 0
        cmd = ["shutdown", "/r", "/t", str(int(delay_seconds)), "/c", "Friday: Restarting workstation"]
        subprocess.run(cmd, check=True, creationflags=flags)
        return True, f"Restarting computer in {delay_seconds} seconds, Sir."
    except Exception as e:
        return False, f"Failed to initiate restart: {str(e)[:40]}"

def abort_shutdown() -> Tuple[bool, str]:
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return True, "Shutdown sequence cancelled, Sir."
    try:
        flags = 0x08000000 if os.name == "nt" else 0
        res = subprocess.run(["shutdown", "/a"], capture_output=True, text=True, creationflags=flags)
        if res.returncode == 0:
            return True, "Shutdown sequence cancelled, Sir."
        return False, "No active shutdown was in progress, Sir."
    except Exception as e:
        return False, f"Could not abort shutdown: {str(e)[:40]}"

def sleep_pc() -> Tuple[bool, str]:
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return True, "Putting computer to sleep, Sir."
    try:
        # SetSuspendState(bHibernate, bForce, bWakeupEventsDisabled)
        ctypes.windll.powrprof.SetSuspendState(0, 1, 0)
        return True, "Putting computer to sleep, Sir."
    except Exception as e:
        return False, f"Failed to enter sleep mode: {str(e)[:40]}"

def lock_pc() -> Tuple[bool, str]:
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return True, "Locking workstation, Sir."
    try:
        ctypes.windll.user32.LockWorkStation()
        return True, "Workstation locked, Sir."
    except Exception as e:
        return False, f"Failed to lock PC: {str(e)[:40]}"
