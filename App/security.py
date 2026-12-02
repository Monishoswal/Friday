"""
Security Core for Friday Desktop AI Agent
1. Action Risk Tiers (TIER 0, TIER 1, TIER 2)
2. Salted Hash PIN/Passphrase Management (PBKDF2-HMAC-SHA256 / scrypt, constant-time compare, session unlock, lockout)
3. Path Guard (Traversal prevention, UNC rejection, Windows reserved names, allowed_dirs enforcement)
"""
import os
import re
import time
import json
import hmac
import hashlib
import secrets
from typing import Tuple, Optional, List, Dict, Any
from config import load_config, save_config, get_config_val, set_config_val, get_default_allowed_dirs

# ----------------- 1. RISK TIERS -----------------
TIER_0 = 0  # No confirmation: open app, music controls, volume, lock PC, /stop, status, /clip read, safe routines
TIER_1 = 1  # Inline Approve/Deny: screenshot (/screen), sleep PC, /clip set, receiving file, routine with Tier 1 step
TIER_2 = 2  # PIN + Inline Approve/Deny: shutdown, restart, delete files, /get any file, save executable, Tier 2 routine steps

# Dangerous executable file extensions
EXECUTABLE_EXTENSIONS = {
    ".exe", ".msi", ".bat", ".cmd", ".ps1", ".vbs", ".js", ".jse",
    ".wsf", ".scr", ".lnk", ".dll", ".com", ".reg", ".hta", ".jar"
}

# Windows reserved device names
RESERVED_WIN_NAMES = {
    "CON", "PRN", "AUX", "NUL",
    "COM1", "COM2", "COM3", "COM4", "COM5", "COM6", "COM7", "COM8", "COM9",
    "LPT1", "LPT2", "LPT3", "LPT4", "LPT5", "LPT6", "LPT7", "LPT8", "LPT9"
}

def is_executable_file(path_or_name: str) -> bool:
    """Returns True if the file has an executable or script extension."""
    if not path_or_name:
        return False
    _, ext = os.path.splitext(path_or_name.lower())
    return ext in EXECUTABLE_EXTENSIONS

def get_action_tier(action: str, payload: Optional[Dict[str, Any]] = None) -> int:
    """
    Returns the required Risk Tier for any remote or local action.
    """
    act = action.strip().lower()
    p = payload or {}

    # Tier 2 actions
    if act in ("shutdown", "restart", "shutdown pc", "restart pc", "delete", "delete file", "get_file", "/delete", "/get", "/get file", "/clip clear", "clip clear", "clip_clear"):
        return TIER_2
    if act in ("file_receive", "receive file"):
        filename = p.get("filename", "")
        if is_executable_file(filename):
            return TIER_2
        return TIER_1
    if act in ("routine_run", "routine", "/run", "run"):
        steps = p.get("steps")
        if steps is None and "routine_id" in p:
            try:
                from routines import routine_manager
                r = routine_manager.get_routine(p["routine_id"])
                if r:
                    steps = r.get("steps", [])
            except Exception:
                steps = []
        if steps:
            max_tier = TIER_0
            for s in steps:
                s_action = s.get("action", "")
                s_tier = get_action_tier(s_action, s)
                if s_tier > max_tier:
                    max_tier = s_tier
            return max_tier
        return TIER_0

    # /do command adopts the risk tier of its target action
    if act in ("/do", "do") or act.startswith("/do "):
        target = p.get("target_action") or p.get("command") or p.get("command_str")
        if not target and len(act) > 4:
            target = act[4:].strip()
        if target:
            return get_action_tier(str(target), p)
        return TIER_0

    # Tier 1 actions
    if act in (
        "screen", "screenshot", "/screen", "sleep", "sleep pc",
        "/setclip", "setclip", "/clip set", "file_receive", "forget", "/forget", "routine_delete",
        "/clip", "clip", "/clip search", "clip search", "/clip copy", "clip copy",
        "/clip pin", "clip pin", "/clip delete", "clip delete",
        "/memory", "memory", "/memory forget", "memory forget",
        "pick_file", "/get_pick"
    ) or act.startswith("/clip search ") or act.startswith("/clip copy ") or act.startswith("/clip pin ") or act.startswith("/clip delete ") or act.startswith("/memory forget "):
        return TIER_1

    # Tier 0 actions (explicitly registered read-only & informational controls)
    if act in (
        "/menu", "menu", "/commands", "commands", "/start", "start", "/help", "help",
        "/tasks", "tasks", "/cancel", "cancel", "/history", "history",
        "/diag", "diag", "/diagnostics", "diagnostics",
        "/routines", "routines", "/focus", "focus",
        "/find", "find", "/findin", "findin", "/notes", "notes",
        "/prompt", "prompt", "antigravity_agent", "/type", "type", "/write", "write", "type_text",
        "/note", "note_create",
        "/battery", "battery", "battery_status",
        "/battery_protect", "battery_protect", "/protect_battery", "protect_battery", "battery_protection",
        "/volume", "volume", "/mute", "mute", "/unmute", "unmute", "volume_set", "volume_change", "volume_mute", "volume_unmute", "volume_status",
        "/scroll", "scroll", "screen_scroll",
        "/screenread", "screenread", "/readscreen", "readscreen", "screen_read",
        "/vision", "vision", "/analyze", "analyze", "/screenlook", "screenlook", "screen_vision",
        "/click", "click", "screen_click",
        "/music", "music", "/musicmode", "musicmode", "/exitmusic", "exitmusic", "friday_music_mode", "friday_exit_music_mode",
        "/location", "location", "/whereami", "whereami", "/gps", "gps", "/near", "near", "location_current", "location_search", "location_request", "location_live_status", "location_stop_live",
        "/contacts", "contacts", "/savecontact", "savecontact", "contact_save", "contact_list",
        "/whatsapp", "whatsapp", "whatsapp_send",
        "/hide", "hide", "friday_hide", "/show", "show", "friday_show",
        "/layout", "layout", "/coding", "coding", "/tile", "tile", "window_layout",
        "file_send", "/send", "send", "/sendfile", "sendfile", "/senddoc", "senddoc",
        "/mouse", "mouse", "/trackpad", "trackpad", "/virtualmouse", "virtual_mouse", "virtual_mouse_control", "ghost_cursor", "friday_ghost_cursor",
        "/vscreen", "vscreen", "/virtualscreen", "virtualscreen", "virtual_screen",
        "/voicevol", "voicevol", "/voice_volume", "voice_volume", "/vvol", "vvol", "friday_set_voice_volume",
        "/permissions", "permissions", "/perms", "perms", "permissions_matrix",
        "/facestatus", "facestatus", "/facelock", "facelock", "/biometrics", "biometrics", "friday_face_unlock", "friday_lock_session"
    ):
        return TIER_0

    # Default for read/info/safe controls
    return TIER_0


# ----------------- 2. PIN / PASSPHRASE SECURITY -----------------
class PinSecurity:
    def __init__(self, cfg_path: Optional[str] = None):
        self.cfg_path = cfg_path
        self.unlocked_until: float = 0.0
        self.failed_attempts: int = 0

    def _load_cfg(self) -> Dict[str, Any]:
        if self.cfg_path and os.path.exists(self.cfg_path):
            try:
                with open(self.cfg_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return load_config()

    def _save_cfg(self, cfg: Dict[str, Any]):
        if self.cfg_path:
            with open(self.cfg_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
        else:
            save_config(cfg)

    def _hash_pin(self, pin: str, salt_bytes: bytes) -> str:
        """
        Derives a salted hash using PBKDF2-HMAC-SHA256 with 200,000 iterations.
        Fallback to hashlib.scrypt if supported.
        """
        try:
            dk = hashlib.scrypt(pin.encode("utf-8"), salt=salt_bytes, n=16384, r=8, p=1, maxmem=0)
            return "scrypt$" + dk.hex()
        except (AttributeError, ValueError):
            dk = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt_bytes, 200000)
            return "pbkdf2$" + dk.hex()

    def set_pin(self, pin: str) -> Tuple[bool, str]:
        """
        Sets a new PIN/passphrase (6 to 32 characters).
        Stores only a random 16-byte salt and derived hash in config.json.
        """
        pin = pin.strip()
        if len(pin) < 6 or len(pin) > 32:
            return False, "PIN/passphrase must be between 6 and 32 characters, Sir."

        salt = secrets.token_bytes(16)
        hashed = self._hash_pin(pin, salt)

        cfg = self._load_cfg()
        cfg["pin_salt"] = salt.hex()
        cfg["pin_hash"] = hashed
        cfg["pin_lockout_until"] = 0.0
        self._save_cfg(cfg)

        self.failed_attempts = 0
        self.unlocked_until = time.time() + (cfg.get("pin_unlock_minutes", 5) * 60)
        return True, "PIN successfully set and session unlocked for 5 minutes, Sir."

    def change_pin(self, old_pin: str, new_pin: str) -> Tuple[bool, str]:
        """
        Changes an existing PIN. Requires verification of old PIN.
        """
        ok, msg = self.verify_pin(old_pin, unlock_on_success=False)
        if not ok:
            return False, f"Old PIN verification failed: {msg}"
        return self.set_pin(new_pin)

    def is_pin_set(self) -> bool:
        cfg = self._load_cfg()
        return bool(cfg.get("pin_hash") and cfg.get("pin_salt"))

    def is_locked_out(self) -> Tuple[bool, int]:
        """
        Returns (is_locked_out, remaining_seconds).
        Lockout state survives restart via persisted timestamp in config.
        """
        cfg = self._load_cfg()
        lockout_until = float(cfg.get("pin_lockout_until", 0.0))
        now = time.time()
        if lockout_until > now:
            return True, int(lockout_until - now)
        return False, 0

    def is_unlocked(self) -> bool:
        """Checks if current session is active and not locked out."""
        locked_out, _ = self.is_locked_out()
        if locked_out:
            return False
        return time.time() < self.unlocked_until

    def lock_session(self):
        """Immediately locks the session."""
        self.unlocked_until = 0.0

    def lock(self):
        """Alias for lock_session."""
        self.lock_session()

    def verify_pin(self, pin: str, unlock_on_success: bool = True) -> Tuple[bool, str]:
        """
        Verifies a user-provided PIN using constant-time comparison.
        Applies lockout rules on repeated failures.
        """
        locked_out, remaining_sec = self.is_locked_out()
        if locked_out:
            mins = max(1, (remaining_sec + 59) // 60)
            return False, f"Security lockout active, Sir. Please wait {mins} minute(s) before trying again."

        cfg = self._load_cfg()
        stored_hash = cfg.get("pin_hash", "")
        stored_salt_hex = cfg.get("pin_salt", "")

        if not stored_hash or not stored_salt_hex:
            return False, "No PIN is configured yet, Sir. Use /setpin <pin> to create one."

        try:
            salt_bytes = bytes.fromhex(stored_salt_hex)
        except ValueError:
            return False, "Configured PIN salt is corrupted, Sir."

        # Compute candidate hash
        if stored_hash.startswith("scrypt$"):
            try:
                candidate = "scrypt$" + hashlib.scrypt(pin.encode("utf-8"), salt=salt_bytes, n=16384, r=8, p=1, maxmem=0).hex()
            except Exception:
                candidate = ""
        elif stored_hash.startswith("pbkdf2$"):
            candidate = "pbkdf2$" + hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt_bytes, 200000).hex()
        else:
            candidate = ""

        # Constant-time comparison
        if candidate and hmac.compare_digest(candidate, stored_hash):
            self.failed_attempts = 0
            cfg["pin_lockout_until"] = 0.0
            self._save_cfg(cfg)
            if unlock_on_success:
                unlock_mins = cfg.get("pin_unlock_minutes", 1440)
                self.unlocked_until = time.time() + (unlock_mins * 60)
                if unlock_mins >= 60:
                    hours = unlock_mins // 60
                    return True, f"Session unlocked for {hours} hour(s), Sir."
                return True, f"Unlocked for {unlock_mins} minutes, Sir."
            return True, "PIN verified, Sir."

        # Failed attempt
        self.failed_attempts += 1
        max_attempts = cfg.get("pin_max_attempts", 3)
        if self.failed_attempts >= max_attempts:
            lock_mins = cfg.get("pin_lockout_minutes", 5)
            lock_until = time.time() + (lock_mins * 60)
            cfg["pin_lockout_until"] = lock_until
            self._save_cfg(cfg)
            self.failed_attempts = 0
            return False, f"Too many failed attempts. Security lockout active for {lock_mins} minutes, Sir."

        remaining = max_attempts - self.failed_attempts
        return False, f"Incorrect PIN, Sir. {remaining} attempt(s) remaining before lockout."

    # ----------------- Biometric Face Lock Integration -----------------
    def is_face_lock_enrolled(self) -> bool:
        """Checks if BruceB has enrolled biometric face data."""
        try:
            from face_security import face_security
            return face_security.is_enrolled()
        except Exception:
            return False

    def is_face_lock_enabled(self) -> bool:
        """Checks if Face Lock is active and enrolled."""
        try:
            from face_security import face_security
            return face_security.is_enabled()
        except Exception:
            return False

    def verify_face_and_unlock(self, frame=None, timeout_sec: float = 3.5) -> Tuple[bool, str]:
        """
        Attempts biometric face verification to unlock the active session.
        Respects lockout state: locked out users must wait for lockout expiration.
        """
        locked_out, remaining_sec = self.is_locked_out()
        if locked_out:
            mins = max(1, (remaining_sec + 59) // 60)
            return False, f"Security lockout active, Sir. Please wait {mins} minute(s) before trying again."

        try:
            from face_security import face_security
            ok, msg = face_security.verify_and_unlock(frame=frame, timeout_sec=timeout_sec)
            if ok:
                self.failed_attempts = 0
                cfg = self._load_cfg()
                cfg["pin_lockout_until"] = 0.0
                self._save_cfg(cfg)
                unlock_mins = cfg.get("pin_unlock_minutes", 1440)
                self.unlocked_until = time.time() + (unlock_mins * 60)
                return True, "Welcome back, Sir! Face recognition verified."
            return False, msg
        except Exception as e:
            return False, f"Face verification encountered an error: {str(e)[:40]}, Sir."


pin_security = PinSecurity()

try:
    from face_security import face_security
except ImportError:
    face_security = None


# ----------------- 3. PATH GUARD -----------------
def validate_path(user_path: str, allowed_dirs: Optional[List[str]] = None) -> Tuple[bool, str, Optional[str]]:
    """
    Strict path traversal and boundary guard:
    1. Rejects UNC network paths (\\\\server\\share or //server/share)
    2. Rejects raw or encoded directory traversal tricks (..)
    3. Rejects Windows reserved device names (CON, NUL, AUX, etc.)
    4. Rejects trailing dots and spaces in path segments
    5. Resolves real canonical path (os.path.realpath resolves symlinks & junctions)
    6. Ensures real canonical path resides strictly inside allowed_dirs
    """
    if not user_path or not user_path.strip():
        return False, "Path is empty, Sir.", None

    raw = user_path.strip()

    # 1. Reject UNC network paths
    if raw.startswith(("\\\\", "//")):
        return False, "Access denied: UNC network paths are prohibited, Sir.", None

    # 2. Reject raw traversal components
    segments = re.split(r"[\\/]+", raw)
    for seg in segments:
        if seg == "..":
            return False, "Access denied: Directory traversal (..) is prohibited, Sir.", None
        # 3. Reject trailing dots or spaces on segments (Windows quirk exploit)
        if seg and (seg.endswith(".") or seg.endswith(" ")):
            return False, "Access denied: Trailing dots or spaces in path names are prohibited, Sir.", None
        # 4. Reject reserved Windows device names
        seg_base = os.path.splitext(seg)[0].upper()
        if seg_base in RESERVED_WIN_NAMES:
            return False, f"Access denied: Reserved system name '{seg}' is prohibited, Sir.", None

    # 5. Resolve realpath
    try:
        real = os.path.realpath(raw)
    except Exception as e:
        return False, f"Access denied: Could not resolve path: {str(e)[:40]}", None

    # Double check for traversal after realpath resolution
    if ".." in real.replace("/", "\\").split("\\"):
        return False, "Access denied: Resolved path contains invalid traversal, Sir.", None

    # 6. Check against allowed directories
    if allowed_dirs is None:
        cfg = load_config()
        allowed_dirs = cfg.get("allowed_dirs") or get_default_allowed_dirs()

    normalized_real = os.path.normcase(real)

    for ad in allowed_dirs:
        try:
            norm_ad = os.path.normcase(os.path.realpath(ad))
            common = os.path.commonpath([normalized_real, norm_ad])
            if common == norm_ad:
                return True, "Path authorized, Sir.", real
        except Exception:
            continue

    return False, "Access denied: Path is outside authorized directories, Sir.", None
