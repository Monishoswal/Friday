r"""
Windows Startup Manager for Friday (Antigravity Island)
Enables launching automatically when Windows boots using:
1. Windows Task Scheduler ("FridayIsland" task with 5s delay at user logon)
2. Windows Registry Run Key (HKCU\Software\Microsoft\Windows\CurrentVersion\Run)
   - Visible in Windows Settings -> Apps -> Startup & Task Manager -> Startup Apps
3. Windows Startup Folder (shell:startup -> Start_Friday.bat)
"""
import os
import sys
import shutil
import subprocess
import winreg

ISLAND_DIR = os.path.dirname(os.path.abspath(__file__))
ISLAND_PY = os.path.join(ISLAND_DIR, "island.py")
VBS_LAUNCHER = os.path.join(ISLAND_DIR, "run_friday.vbs")
SENTINEL_VBS = os.path.join(ISLAND_DIR, "run_sentinel.vbs")

def get_pythonw_executable() -> str:
    """Finds pythonw.exe prioritizing working App Execution Alias or sys.executable folder."""
    local_app_data = os.environ.get("LOCALAPPDATA", "")
    winapps_pyw = os.path.join(local_app_data, r"Microsoft\WindowsApps\pythonw.exe")
    if os.path.exists(winapps_pyw):
        return winapps_pyw

    cand = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if os.path.isfile(cand):
        return cand

    which = shutil.which("pythonw.exe")
    if which:
        return which

    return "pythonw.exe"

PYTHONW_EXE = get_pythonw_executable()
STARTUP_DIR = os.path.join(os.environ.get("APPDATA", ""), r"Microsoft\Windows\Start Menu\Programs\Startup")
STARTUP_BAT = os.path.join(STARTUP_DIR, "Start_Friday.bat")
LEGACY_BAT = os.path.join(STARTUP_DIR, "AntigravityIsland.bat")
REG_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APP_NAME = "AntigravityIsland"
TASK_NAME = "FridayIsland"
SENTINEL_APP = "FridaySentinel"
SENTINEL_TASK = "FridaySentinel"

def is_startup_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY, 0, winreg.KEY_READ) as k:
            val, _ = winreg.QueryValueEx(k, APP_NAME)
            if val:
                return True
    except Exception:
        pass
    return os.path.exists(STARTUP_BAT) or os.path.exists(LEGACY_BAT)

def enable_startup():
    success = False
    run_cmd = f'wscript.exe "{VBS_LAUNCHER}"'
    sentinel_cmd = f'wscript.exe "{SENTINEL_VBS}"'

    # 1. Register in HKCU Run Key (shows in Task Manager Startup Apps)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, APP_NAME, 0, winreg.REG_SZ, run_cmd)
            if os.path.exists(SENTINEL_VBS):
                winreg.SetValueEx(k, SENTINEL_APP, 0, winreg.REG_SZ, sentinel_cmd)
            success = True
    except Exception as e:
        print(f"Registry startup error: {e}")

    # 2. Write Startup folder batch file (shell:startup)
    try:
        os.makedirs(STARTUP_DIR, exist_ok=True)
        content = (
            "@echo off\r\n"
            f"cd /d \"{ISLAND_DIR}\"\r\n"
            f"start \"\" wscript.exe \"{VBS_LAUNCHER}\"\r\n"
            f"start \"\" wscript.exe \"{SENTINEL_VBS}\"\r\n"
            "exit\r\n"
        )
        with open(STARTUP_BAT, "w", encoding="utf-8") as f:
            f.write(content)
        if os.path.exists(LEGACY_BAT):
            try:
                os.remove(LEGACY_BAT)
            except Exception:
                pass
        success = True
    except Exception as e:
        print(f"Batch startup error: {e}")

    # 3. Register in Windows Task Scheduler (resilient against boot delay)
    try:
        sch_cmd = [
            "schtasks.exe", "/create",
            "/tn", TASK_NAME,
            "/tr", f'wscript.exe "{VBS_LAUNCHER}"',
            "/sc", "onlogon",
            "/delay", "0000:05",
            "/f"
        ]
        flags = 0x08000000 if os.name == "nt" else 0
        res = subprocess.run(sch_cmd, capture_output=True, text=True, timeout=5, creationflags=flags)
        if res.returncode == 0:
            success = True

        if os.path.exists(SENTINEL_VBS):
            sch_sentinel = [
                "schtasks.exe", "/create",
                "/tn", SENTINEL_TASK,
                "/tr", f'wscript.exe "{SENTINEL_VBS}"',
                "/sc", "onlogon",
                "/delay", "0000:08",
                "/f"
            ]
            subprocess.run(sch_sentinel, capture_output=True, text=True, timeout=5, creationflags=flags)
    except Exception as e:
        print(f"Task Scheduler error: {e}")

    return success

def disable_startup():
    # 1. Remove from Registry
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, APP_NAME)
    except Exception:
        pass
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, REG_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.DeleteValue(k, SENTINEL_APP)
    except Exception:
        pass

    # 2. Remove Batch files
    for b in [STARTUP_BAT, LEGACY_BAT]:
        try:
            if os.path.exists(b):
                os.remove(b)
        except Exception:
            pass

    # 3. Remove Task Scheduler tasks
    flags = 0x08000000 if os.name == "nt" else 0
    try:
        subprocess.run(["schtasks.exe", "/delete", "/tn", TASK_NAME, "/f"], capture_output=True, timeout=5, creationflags=flags)
    except Exception:
        pass
    try:
        subprocess.run(["schtasks.exe", "/delete", "/tn", SENTINEL_TASK, "/f"], capture_output=True, timeout=5, creationflags=flags)
    except Exception:
        pass

    return True

def toggle_startup():
    if is_startup_enabled():
        disable_startup()
        return False
    else:
        enable_startup()
        return True

if __name__ == "__main__":
    enable_startup()
    print("Startup enabled:", is_startup_enabled())
    print("Executable:", get_pythonw_executable())
    print("Batch exists:", os.path.exists(STARTUP_BAT))
