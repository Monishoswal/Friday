"""
Configuration & Persistence for Antigravity Island
Saves user preferences (sound, hotkeys) across sessions.
"""
import os
import json

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

def get_default_allowed_dirs():
    user_home = os.path.expanduser("~")
    return [
        os.path.realpath(os.path.join(user_home, "Desktop")),
        os.path.realpath(os.path.join(user_home, "Documents")),
        os.path.realpath(os.path.join(user_home, "Downloads")),
        os.path.realpath(os.path.join(user_home, "Friday_Inbox")),
    ]

def get_default_inbox_dir():
    return os.path.realpath(os.path.join(os.path.expanduser("~"), "Friday_Inbox"))

def get_default_downloads_dir():
    return os.path.realpath(os.path.join(os.path.expanduser("~"), "Downloads"))

DEFAULT_PERMISSIONS = {
    "allow_app_launch": True,
    "allow_app_close": True,
    "allow_typing": True,
    "allow_whatsapp": True,
    "allow_system_power": True,
    "allow_volume_control": True,
    "allow_file_access": True,
    "allow_file_send": True,
    "allow_spotify": True,
    "allow_screen_vision": True,
    "allow_camera": True,
}

DEFAULT_CONFIG = {
    "sound_enabled": False,
    "tts_enabled": True,
    "voice_rate": 1.05,
    "voice_volume": 100,
    "hotkey_prompt": "Ctrl+Shift+Space",
    "hotkey_toggle": "Ctrl+Shift+H",
    "active_hearing": True,
    "compact_width": 290,
    "expanded_width": 480,
    "telegram_bot_token": os.environ.get("FRIDAY_TELEGRAM_BOT_TOKEN", os.environ.get("TELEGRAM_BOT_TOKEN", "")),
    "telegram_allowed_user_id": os.environ.get("FRIDAY_TELEGRAM_ALLOWED_USER_ID", os.environ.get("TELEGRAM_ALLOWED_USER_ID", "")),
    "telegram_enabled": True,
    "email_enabled": False,
    "email_address": os.environ.get("FRIDAY_EMAIL_ADDRESS", ""),
    "email_app_password": os.environ.get("FRIDAY_EMAIL_APP_PASSWORD", ""),
    "email_lookback_hours": 48,
    "aura_enabled": True,
    "aura_auto_sleep_seconds": 60,
    "aura_reduced_motion": False,
    "aura_true_glow": False,
    "pin_hash": "",
    "pin_salt": "",
    "pin_unlock_minutes": 5,
    "pin_max_attempts": 3,
    "pin_lockout_minutes": 5,
    "pin_lockout_until": 0.0,
    "allowed_dirs": get_default_allowed_dirs(),
    "inbox_dir": get_default_inbox_dir(),
    "max_send_mb": 50,
    "max_receive_mb": 20,
    "alerts": {
        "battery_low_pct": 20,
        "battery_critical_pct": 10,
        "long_task_seconds": 10,
        "downloads_dir": get_default_downloads_dir(),
        "quiet_hours": "23:30-07:00",
        "charger_alerts": True
    },
    "clipboard_sync_auto": False,
    "clipboard_history_enabled": True,
    "clipboard_history_limit": 200,
    "clipboard_history_expiry_days": 30,
    "stt_model": "base.en",
    "language_mode": "auto",
    "friday_gender": "female",
    "hinglish_hindi_ratio": 0.4,
    "stt_language_hint": "auto",
    "stt_model_hinglish": "base",
    "tts_hinglish_mode": "hindi_voice",
    "telegram_language": "en",
    "wake_word_enabled": False,
    "wake_word_model": "",
    "wake_word_threshold": 0.5,
    "memory_enabled": True,
    "file_index_enabled": False,
    "file_index_dirs": [],
    "file_index_max_file_mb": 25,
    "app_awareness_enabled": True,
    "app_awareness_exclude": ["lockapp.exe", "logonui.exe"],
    "app_awareness_store_titles": False,
    "local_ai_enabled": False,
    "local_ai_model": "llama3.2:3b",
    "local_ai_host": "http://localhost:11434",
    "groq_api_key": os.environ.get("GROQ_API_KEY", os.environ.get("FRIDAY_GROQ_API_KEY", "")),
    "groq_model": "qwen/qwen3.8-27b",
    "groq_enabled": True,
    "active_persona": "default",
    "ui_style": "apple",
    "ui_accent": "#64D2FF",
    "ui_eye_scale": 1.0,
    "fixed_size": True,
    "face_lock_enabled": False,
    "face_lock_enrolled": False,
    "face_lock_confidence_threshold": 68.0,
    "permissions": DEFAULT_PERMISSIONS.copy()
}

_CONFIG_CACHE = {"path": None, "mtime": None, "data": None}


def load_config():
    if os.path.exists(CONFIG_PATH):
        try:
            mtime = os.path.getmtime(CONFIG_PATH)
            if (
                _CONFIG_CACHE["path"] == CONFIG_PATH
                and _CONFIG_CACHE["mtime"] == mtime
                and _CONFIG_CACHE["data"] is not None
                and not any(k in os.environ for k in ("FRIDAY_TELEGRAM_BOT_TOKEN", "TELEGRAM_BOT_TOKEN", "FRIDAY_GROQ_API_KEY", "GROQ_API_KEY"))
            ):
                return dict(_CONFIG_CACHE["data"])
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                merged = {**DEFAULT_CONFIG, **data}
                # Deep merge alerts dict
                if "alerts" in data and isinstance(data["alerts"], dict):
                    merged["alerts"] = {**DEFAULT_CONFIG["alerts"], **data["alerts"]}
                # Deep merge permissions dict
                if "permissions" in data and isinstance(data["permissions"], dict):
                    merged["permissions"] = {**DEFAULT_PERMISSIONS, **data["permissions"]}
                else:
                    merged["permissions"] = DEFAULT_PERMISSIONS.copy()

                for sk in SECRET_KEYS:
                    if isinstance(merged.get(sk), str) and merged[sk].startswith("dpapi:"):
                        merged[sk] = dpapi_decrypt(merged[sk])

                _CONFIG_CACHE["path"] = CONFIG_PATH
                _CONFIG_CACHE["mtime"] = mtime
                _CONFIG_CACHE["data"] = dict(merged)

                # Dynamic environment variable overrides
                if "FRIDAY_TELEGRAM_BOT_TOKEN" in os.environ:
                    merged["telegram_bot_token"] = os.environ["FRIDAY_TELEGRAM_BOT_TOKEN"]
                elif "TELEGRAM_BOT_TOKEN" in os.environ:
                    merged["telegram_bot_token"] = os.environ["TELEGRAM_BOT_TOKEN"]

                if "FRIDAY_TELEGRAM_ALLOWED_USER_ID" in os.environ:
                    merged["telegram_allowed_user_id"] = os.environ["FRIDAY_TELEGRAM_ALLOWED_USER_ID"]
                elif "TELEGRAM_ALLOWED_USER_ID" in os.environ:
                    merged["telegram_allowed_user_id"] = os.environ["TELEGRAM_ALLOWED_USER_ID"]

                if "FRIDAY_GROQ_API_KEY" in os.environ:
                    merged["groq_api_key"] = os.environ["FRIDAY_GROQ_API_KEY"]
                elif "GROQ_API_KEY" in os.environ:
                    merged["groq_api_key"] = os.environ["GROQ_API_KEY"]
                return merged
        except Exception:
            pass
    cfg = DEFAULT_CONFIG.copy()
    if "FRIDAY_TELEGRAM_BOT_TOKEN" in os.environ:
        cfg["telegram_bot_token"] = os.environ["FRIDAY_TELEGRAM_BOT_TOKEN"]
    elif "TELEGRAM_BOT_TOKEN" in os.environ:
        cfg["telegram_bot_token"] = os.environ["TELEGRAM_BOT_TOKEN"]

    if "FRIDAY_TELEGRAM_ALLOWED_USER_ID" in os.environ:
        cfg["telegram_allowed_user_id"] = os.environ["FRIDAY_TELEGRAM_ALLOWED_USER_ID"]
    elif "TELEGRAM_ALLOWED_USER_ID" in os.environ:
        cfg["telegram_allowed_user_id"] = os.environ["TELEGRAM_ALLOWED_USER_ID"]

    if "FRIDAY_GROQ_API_KEY" in os.environ:
        cfg["groq_api_key"] = os.environ["FRIDAY_GROQ_API_KEY"]
    elif "GROQ_API_KEY" in os.environ:
        cfg["groq_api_key"] = os.environ["GROQ_API_KEY"]
    return cfg

SECRET_KEYS = ("groq_api_key", "telegram_bot_token", "email_app_password")


def dpapi_encrypt(plaintext: str) -> str:
    """Encrypts a secret string using Windows DPAPI (CryptProtectData) for the current user."""
    if not plaintext or plaintext.startswith("dpapi:") or os.name != "nt":
        return plaintext
    try:
        import base64
        import ctypes
        import ctypes.wintypes as wt

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        raw = plaintext.encode("utf-8")
        buf = ctypes.create_string_buffer(raw, len(raw))
        blob_in = DATA_BLOB(len(raw), buf)
        blob_out = DATA_BLOB()
        if ctypes.windll.crypt32.CryptProtectData(ctypes.byref(blob_in), "FridaySecret", None, None, None, 0, ctypes.byref(blob_out)):
            try:
                enc = ctypes.string_at(blob_out.pbData, blob_out.cbData)
                return "dpapi:" + base64.b64encode(enc).decode("ascii")
            finally:
                ctypes.windll.kernel32.LocalFree(blob_out.pbData)
    except Exception:
        pass
    return plaintext


def dpapi_decrypt(blob_str: str) -> str:
    """Decrypts a 'dpapi:...' string using Windows DPAPI (CryptUnprotectData)."""
    if not blob_str or not blob_str.startswith("dpapi:") or os.name != "nt":
        return blob_str
    try:
        import base64
        import ctypes
        import ctypes.wintypes as wt

        class DATA_BLOB(ctypes.Structure):
            _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]

        raw = base64.b64decode(blob_str[6:])
        buf = ctypes.create_string_buffer(raw, len(raw))
        blob_in = DATA_BLOB(len(raw), buf)
        blob_out = DATA_BLOB()
        if ctypes.windll.crypt32.CryptUnprotectData(ctypes.byref(blob_in), None, None, None, None, 0, ctypes.byref(blob_out)):
            try:
                dec = ctypes.string_at(blob_out.pbData, blob_out.cbData)
                return dec.decode("utf-8")
            finally:
                ctypes.windll.kernel32.LocalFree(blob_out.pbData)
    except Exception:
        pass
    return ""


def save_config(cfg):
    try:
        to_write = dict(cfg)
        for sk in SECRET_KEYS:
            val = to_write.get(sk)
            if isinstance(val, str) and val and not val.startswith("dpapi:"):
                to_write[sk] = dpapi_encrypt(val)
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(to_write, f, indent=2)
        _CONFIG_CACHE["data"] = None
    except Exception as e:
        print(f"Error saving config: {e}")


def export_config_backup(dest_path: str, include_secrets: bool = False) -> bool:
    """Exports Friday config to a backup JSON file (secrets redacted by default)."""
    try:
        cfg = load_config()
        if not include_secrets:
            for sk in SECRET_KEYS:
                if cfg.get(sk):
                    cfg[sk] = ""
        with open(dest_path, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2)
        return True
    except Exception:
        return False


def import_config_backup(src_path: str) -> bool:
    """Restores Friday config from a backup JSON file, preserving existing secrets if redacted."""
    try:
        with open(src_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return False
        curr = load_config()
        for sk in SECRET_KEYS:
            if not data.get(sk) and curr.get(sk):
                data[sk] = curr[sk]
        merged = {**DEFAULT_CONFIG, **data}
        save_config(merged)
        return True
    except Exception:
        return False

def get_config_val(key, default=None):
    cfg = load_config()
    return cfg.get(key, default)

def set_config_val(key, val):
    cfg = load_config()
    cfg[key] = val
    save_config(cfg)

