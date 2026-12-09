# -*- mode: python ; coding: utf-8 -*-
# PyInstaller Spec for Friday AI (Offline All-in-One Bundle)
# Strictly excludes personal config.json, .env, face_model.xml, databases, and logs.

import os

block_cipher = None
ROOT_DIR = os.path.abspath(os.path.join(SPECPATH, ".."))
APP_DIR = os.path.join(ROOT_DIR, "App")

datas = [
    (os.path.join(ROOT_DIR, "README.md"), "."),
    (os.path.join(APP_DIR, "config.example.json"), "App"),
    (os.path.join(APP_DIR, "requirements.txt"), "App"),
    (os.path.join(APP_DIR, "run_ocr_native.ps1"), "App"),
    (os.path.join(ROOT_DIR, "models"), "models"),
]

# Include clean App/*.py modules as data/hidden imports where dynamically imported
for fname in os.listdir(APP_DIR):
    if fname.endswith(".py"):
        datas.append((os.path.join(APP_DIR, fname), "App"))

a_friday = Analysis(
    [os.path.join(APP_DIR, "island.py")],
    pathex=[APP_DIR],
    binaries=[],
    datas=datas,
    hiddenimports=[
        "pystray", "PIL", "PIL.Image", "PIL.ImageDraw", "mss", "cv2",
        "websockets", "websockets.sync.server", "pyautogui", "pyperclip",
        "win32gui", "win32con", "win32api", "win32process",
        "setup_wizard", "live_screen_server", "ghost_cursor",
        "telegram_bridge", "telegram_extensions", "dispatcher",
        "email_brief", "imaplib", "smtplib",
        "google_calendar", "voice_notes", "screen_context", "smart_clipboard",
        "wol_helper", "health_monitor", "phone_drop", "custom_shortcuts",
        "auto_updater", "friday_sentinel", "assistant_tools", "reminders",
        "system_toggles",
    ],
    hookspath=[],
    runtime_hooks=[os.path.join(SPECPATH, "rthook_sounddevice_arm64.py")],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

a_setup = Analysis(
    [os.path.join(APP_DIR, "setup_wizard.py")],
    pathex=[APP_DIR],
    binaries=[],
    datas=[(os.path.join(APP_DIR, "config.example.json"), "App")],
    hiddenimports=["config"],
    hookspath=[],
    runtime_hooks=[os.path.join(SPECPATH, "rthook_sounddevice_arm64.py")],
    excludes=[],
    cipher=block_cipher,
)

pyz_friday = PYZ(a_friday.pure, a_friday.zipped_data, cipher=block_cipher)
pyz_setup = PYZ(a_setup.pure, a_setup.zipped_data, cipher=block_cipher)

exe_friday = EXE(
    pyz_friday, a_friday.scripts, [],
    exclude_binaries=True,
    name="Friday",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)

exe_setup = EXE(
    pyz_setup, a_setup.scripts, [],
    exclude_binaries=True,
    name="FridaySetup",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
)

coll = COLLECT(
    exe_friday, a_friday.binaries, a_friday.zipfiles, a_friday.datas,
    exe_setup, a_setup.binaries, a_setup.zipfiles, a_setup.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="Friday",
)
