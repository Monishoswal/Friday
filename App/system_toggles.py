"""
Native Windows Quick Controls for Friday:
- Screen Brightness (0-100%)
- Dark / Light Theme Mode (HKCU Personalize)
- Wi-Fi & Bluetooth Radio Toggles (WinRT / NetAdapter, shell=False)
- Do Not Disturb / Quiet Hours Toggle
"""
import os
import subprocess
from typing import Tuple

_NO_WINDOW = 0x08000000 if os.name == "nt" else 0


def _run_ps(script: str, timeout: float = 6.0) -> Tuple[bool, str]:
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True,
            text=True,
            timeout=timeout,
            creationflags=_NO_WINDOW,
            shell=False,
        )
        out = (res.stdout or res.stderr or "").strip()
        return res.returncode == 0, out
    except Exception as e:
        return False, str(e)


def set_brightness(level: int) -> Tuple[bool, str]:
    lvl = max(0, min(100, int(level)))
    ok, out = _run_ps(
        f"(Get-WmiObject -Namespace root/WMI -Class WmiMonitorBrightnessMethods).WmiSetBrightness(1, {lvl})"
    )
    if ok:
        return True, f"Screen brightness set to {lvl}%, Sir."
    return False, f"Could not adjust brightness on this display ({out[:60]})."


def set_dark_mode(enable: bool = True) -> Tuple[bool, str]:
    val = 0 if enable else 1
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize"
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "AppsUseLightTheme", 0, winreg.REG_DWORD, val)
            winreg.SetValueEx(k, "SystemUsesLightTheme", 0, winreg.REG_DWORD, val)
        return True, f"Switched Windows to {'Dark' if enable else 'Light'} Mode, Sir."
    except Exception as e:
        return False, f"Theme toggle failed: {str(e)[:60]}"


def set_wifi(enable: bool = True) -> Tuple[bool, str]:
    verb = "Enable-NetAdapter" if enable else "Disable-NetAdapter"
    ok, out = _run_ps(
        f"Get-NetAdapter -Name '*Wi-Fi*','*WLAN*','*Wireless*' -ErrorAction SilentlyContinue | {verb} -Confirm:$false"
    )
    if ok:
        return True, f"Wi-Fi {'enabled' if enable else 'disabled'}, Sir."
    return False, f"Wi-Fi toggle requires elevated permissions or supported adapter ({out[:50]})."


def set_bluetooth(enable: bool = True) -> Tuple[bool, str]:
    state = "On" if enable else "Off"
    script = (
        "Add-Type -AssemblyName System.Runtime.WindowsRuntime; "
        "$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | ? { $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]; "
        "Function Await($WinRtTask, $ResultType) { $netTask = $asTask.MakeGenericMethod($ResultType).Invoke($null, @($WinRtTask)); $netTask.Wait(-1) | Out-Null; $netTask.Result }; "
        "[Windows.Devices.Radios.Radio,Windows.System.Devices,ContentType=WindowsRuntime] | Out-Null; "
        "$radios = Await ([Windows.Devices.Radios.Radio]::GetRadiosAsync()) ([System.Collections.Generic.IReadOnlyList[Windows.Devices.Radios.Radio]]); "
        f"$bt = $radios | ? {{ $_.Kind -eq 'Bluetooth' }}; if ($bt) {{ Await ($bt[0].SetStateAsync('{state}')) ([Windows.Devices.Radios.RadioAccessStatus]) }}"
    )
    ok, out = _run_ps(script, timeout=8.0)
    if ok:
        return True, f"Bluetooth turned {state.lower()}, Sir."
    return False, f"Bluetooth toggle unavailable ({out[:50]})."


def set_dnd(enable: bool = True) -> Tuple[bool, str]:
    val = 0 if enable else 1
    try:
        import winreg
        key_path = r"Software\Microsoft\Windows\CurrentVersion\Notifications\Settings"
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, key_path) as k:
            winreg.SetValueEx(k, "NOC_GLOBAL_SETTING_TOASTS_ENABLED", 0, winreg.REG_DWORD, val)
        return True, f"Do Not Disturb {'enabled' if enable else 'disabled'}, Sir."
    except Exception as e:
        return False, f"Do Not Disturb toggle failed: {str(e)[:60]}"
