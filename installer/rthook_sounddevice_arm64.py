"""
PyInstaller runtime hook: ensures x64 frozen Friday.exe running on Windows 11 ARM64
(via Prism x64 emulation) loads libportaudio64bit.dll instead of failing to look for
a non-existent libportaudioarm64.dll when platform.machine() reports 'ARM64'.
"""
import os
import platform
import struct
import sys

if sys.platform == "win32" and struct.calcsize("P") == 8:
    _orig_machine = platform.machine
    if _orig_machine().lower() in ("arm64", "aarch64"):
        _meipass = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        _pa_dir = os.path.join(_meipass, "_sounddevice_data", "portaudio-binaries")
        _has_x64 = os.path.exists(os.path.join(_pa_dir, "libportaudio64bit.dll"))
        _has_arm64 = os.path.exists(os.path.join(_pa_dir, "libportaudioarm64.dll"))
        if _has_x64 and not _has_arm64:
            platform.machine = lambda: "AMD64"
            try:
                import sounddevice  # noqa: F401
            except Exception:
                pass
            finally:
                platform.machine = _orig_machine
