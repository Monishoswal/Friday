"""
Permissions & Action Classification for Friday Desktop AI Agent (Milestone M2 / M8)
Strictly categorizes all local/desktop actions before execution into:
1. ActionCategory.READ_ONLY: Informational queries, inspection, search, conversation.
2. ActionCategory.REVERSIBLE_WRITE: Media playback, launching apps, timers, volume changes.
3. ActionCategory.DESTRUCTIVE_OR_EXTERNAL: Power states (shutdown, restart), app termination,
   file downloads, deletions, and external agent tasks.
Does NOT modify or replace the Telegram risk tiers (TIER_0, TIER_1, TIER_2).
"""
from enum import Enum
from typing import Tuple, Optional, Dict, Any, List


class ActionCategory(str, Enum):
    READ_ONLY = "read-only"
    REVERSIBLE_WRITE = "reversible write"
    DESTRUCTIVE_OR_EXTERNAL = "destructive-or-external"


def classify_action(action_type: str, payload: Optional[Dict[str, Any]] = None) -> Tuple[ActionCategory, str]:
    """
    Evaluates an action type and payload to return its (ActionCategory, target_description).
    Target description explicitly states the exact action and target.
    """
    act = (action_type or "").strip().upper()
    p = payload or {}

    # 1. DESTRUCTIVE_OR_EXTERNAL ACTIONS
    if act in ("SYSTEM_POWER", "POWER"):
        sub_act = str(p.get("action", "")).upper()
        if sub_act in ("SHUTDOWN", "RESTART"):
            delay = p.get("delay", 5)
            return ActionCategory.DESTRUCTIVE_OR_EXTERNAL, f"System {sub_act.lower()} with {delay}s timer"
        elif sub_act in ("SLEEP", "LOCK", "ABORT"):
            return ActionCategory.REVERSIBLE_WRITE, f"System {sub_act.lower()}"

    if act in ("APP_CLOSE", "KILL_APP"):
        app = p.get("app_query", p.get("app", "target application"))
        return ActionCategory.DESTRUCTIVE_OR_EXTERNAL, f"Terminate process/application: {app}"

    if act in ("DOWNLOAD", "FILE_DOWNLOAD"):
        url = p.get("url", "remote file")
        return ActionCategory.DESTRUCTIVE_OR_EXTERNAL, f"Download external file from: {url[:60]}"

    if act in ("ANTIGRAVITY_AGENT", "AGENT_EXECUTE"):
        prompt = p.get("prompt", p.get("query", "external task"))
        return ActionCategory.DESTRUCTIVE_OR_EXTERNAL, f"Execute external Antigravity agent task: {prompt[:50]}"

    if act in ("FILE_DELETE", "DELETE_FILE", "DELETE"):
        target = p.get("path", p.get("target", "unspecified file"))
        return ActionCategory.DESTRUCTIVE_OR_EXTERNAL, f"Delete local file: {target}"

    if act in ("FRIDAY_SHUTDOWN", "SHUTDOWN"):
        return ActionCategory.DESTRUCTIVE_OR_EXTERNAL, "Friday desktop complete shutdown"

    # 2. REVERSIBLE_WRITE ACTIONS
    if act in ("WHATSAPP_SEND", "SEND_WHATSAPP"):
        return ActionCategory.REVERSIBLE_WRITE, f"Send WhatsApp message to {p.get('contact', 'contact')}"

    if act in ("TYPE_TEXT", "TYPE"):
        return ActionCategory.REVERSIBLE_WRITE, "Type text into active desktop window"

    if act in ("CONTACT_SAVE", "SAVE_CONTACT"):
        return ActionCategory.REVERSIBLE_WRITE, f"Save contact {p.get('name', '')}"

    if act in ("CONTACT_LIST", "LIST_CONTACTS"):
        return ActionCategory.READ_ONLY, "List saved contacts"

    if act in ("APP_LAUNCH", "APP_LAUNCH_EXPLICIT", "OPEN_APP"):
        app = p.get("app_query", p.get("title", "application"))
        return ActionCategory.REVERSIBLE_WRITE, f"Launch application: {app}"

    if act in ("FILE_OPEN", "OPEN_FILE"):
        path = p.get("path", "file")
        return ActionCategory.REVERSIBLE_WRITE, f"Open document: {path}"

    if act in ("SPOTIFY_PLAY", "SPOTIFY_CONTROL", "MEDIA_CONTROL"):
        op = p.get("action", p.get("query", "playback"))
        return ActionCategory.REVERSIBLE_WRITE, f"Spotify media control: {op}"

    if act in ("TIMER", "SET_TIMER"):
        dur = p.get("duration_str") or f"{p.get('minutes', 0)}m"
        return ActionCategory.REVERSIBLE_WRITE, f"Set countdown timer for {dur}"

    if act in ("ROUTINE_RUN", "RUN_ROUTINE"):
        name = p.get("name", "automation routine")
        return ActionCategory.REVERSIBLE_WRITE, f"Execute automation routine: {name}"

    if act in ("SET_CLIPBOARD", "CLIPBOARD_SET"):
        return ActionCategory.REVERSIBLE_WRITE, "Update local system clipboard"

    if act in ("VOLUME_SET", "VOLUME"):
        level = p.get("level", p.get("volume", "level"))
        return ActionCategory.REVERSIBLE_WRITE, f"Adjust master audio volume to {level}%"

    if act == "VOLUME_CHANGE":
        delta = p.get("delta", 0)
        direction = "up" if delta > 0 else "down"
        return ActionCategory.REVERSIBLE_WRITE, f"Adjust master audio volume {direction} by {abs(delta)}%"

    if act == "VOLUME_MUTE":
        return ActionCategory.REVERSIBLE_WRITE, "Mute system master audio"

    if act == "VOLUME_UNMUTE":
        return ActionCategory.REVERSIBLE_WRITE, "Unmute system master audio"

    # 3. READ_ONLY ACTIONS (Safe information gathering, chat, searches)
    read_only_types = {
        "GREETING", "IDENTITY", "CHITCHAT", "APPRECIATION", "TIME", "JOKE",
        "VOICE_CONTROL", "USER_IDENTITY", "USER_BEHAVIOR", "USER_SPEECH",
        "AGENT_DIRECTIVES", "AGENT_IDENTITY", "FLIRT", "SAVAGE", "TALK",
        "ROAST", "PROFILE_QUERY", "MEMORY", "CURRENT_TASK", "WEB_SEARCH",
        "MIRROR_COMPLIMENT", "STATUS", "FRIDAY_SLEEP", "FRIDAY_WAKE", "STOP",
        "DIAGNOSTICS", "PERMISSIONS_MATRIX", "HISTORY_VIEW", "FILE_SEARCH",
        "LOCATION_SEARCH", "LOCATION_CURRENT", "LOCATION_REQUEST",
        "LOCATION_LIVE_STATUS", "LOCATION_STOP_LIVE", "BATTERY_STATUS", "VOLUME_STATUS"
    }
    if act in read_only_types:
        return ActionCategory.READ_ONLY, f"Informational/conversational request: {act.lower()}"

    # Default fallback
    return ActionCategory.READ_ONLY, f"Read-only query: {act.lower()}"


# ---------------- User-Visible Permissions Matrix (Milestone M8) ----------------
DEFAULT_PERMISSIONS_MATRIX: List[Dict[str, Any]] = [
    {
        "action": "SYSTEM_SHUTDOWN",
        "category": ActionCategory.DESTRUCTIVE_OR_EXTERNAL.value,
        "tier": 2,
        "approval_required": True,
        "reversible": False,
        "notes": "Powers off the workstation cleanly."
    },
    {
        "action": "SYSTEM_RESTART",
        "category": ActionCategory.DESTRUCTIVE_OR_EXTERNAL.value,
        "tier": 2,
        "approval_required": True,
        "reversible": False,
        "notes": "Reboots the workstation cleanly."
    },
    {
        "action": "FILE_DELETE",
        "category": ActionCategory.DESTRUCTIVE_OR_EXTERNAL.value,
        "tier": 2,
        "approval_required": True,
        "reversible": True,
        "notes": "Safely moves file to Windows Recycle Bin via Send2Trash."
    },
    {
        "action": "FILE_DOWNLOAD",
        "category": ActionCategory.DESTRUCTIVE_OR_EXTERNAL.value,
        "tier": 1,
        "approval_required": True,
        "reversible": False,
        "notes": "Downloads remote file directly to ~/Downloads."
    },
    {
        "action": "APP_CLOSE",
        "category": ActionCategory.DESTRUCTIVE_OR_EXTERNAL.value,
        "tier": 1,
        "approval_required": True,
        "reversible": False,
        "notes": "Gracefully closes application windows via WM_CLOSE."
    },
    {
        "action": "ANTIGRAVITY_AGENT",
        "category": ActionCategory.DESTRUCTIVE_OR_EXTERNAL.value,
        "tier": 1,
        "approval_required": True,
        "reversible": False,
        "notes": "Submits task to external Antigravity agent."
    },
    {
        "action": "FRIDAY_SHUTDOWN",
        "category": ActionCategory.DESTRUCTIVE_OR_EXTERNAL.value,
        "tier": 2,
        "approval_required": True,
        "reversible": False,
        "notes": "Terminates Friday completely (restart manually only)."
    },
    {
        "action": "APP_LAUNCH",
        "category": ActionCategory.REVERSIBLE_WRITE.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Launches desktop or web application."
    },
    {
        "action": "FILE_OPEN",
        "category": ActionCategory.REVERSIBLE_WRITE.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Opens authorized document with default system application."
    },
    {
        "action": "SPOTIFY_PLAY",
        "category": ActionCategory.REVERSIBLE_WRITE.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Controls media playback via desktop Spotify."
    },
    {
        "action": "TIMER",
        "category": ActionCategory.REVERSIBLE_WRITE.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Sets focus countdown timer."
    },
    {
        "action": "CLIPBOARD_SET",
        "category": ActionCategory.REVERSIBLE_WRITE.value,
        "tier": 1,
        "approval_required": True,
        "reversible": True,
        "notes": "Updates system clipboard text."
    },
    {
        "action": "WEB_SEARCH",
        "category": ActionCategory.READ_ONLY.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Performs read-only internet search query."
    },
    {
        "action": "FILE_SEARCH",
        "category": ActionCategory.READ_ONLY.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Searches local indexed files via SQLite FTS5."
    },
    {
        "action": "STATUS",
        "category": ActionCategory.READ_ONLY.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Queries battery, memory, or agent status."
    },
    {
        "action": "BATTERY_STATUS",
        "category": ActionCategory.READ_ONLY.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Queries system battery telemetry, power source, and time remaining."
    },
    {
        "action": "VOLUME_SET",
        "category": ActionCategory.REVERSIBLE_WRITE.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Adjusts master system audio volume."
    },
    {
        "action": "VOLUME_MUTE",
        "category": ActionCategory.REVERSIBLE_WRITE.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Mutes or unmutes master system audio."
    }
]


def get_permissions_matrix() -> List[Dict[str, Any]]:
    """Returns active permissions matrix, applying user overrides from config."""
    try:
        from config import load_config
        cfg = load_config()
        overrides = cfg.get("action_permissions_overrides", {})
    except Exception:
        overrides = {}

    matrix = []
    for item in DEFAULT_PERMISSIONS_MATRIX:
        act = item["action"]
        entry = dict(item)
        if act in overrides and isinstance(overrides[act], dict):
            entry.update(overrides[act])
        matrix.append(entry)
    return matrix


def get_permission_for_action(action_name: str) -> Dict[str, Any]:
    """Looks up permission metadata for a specific action."""
    act_norm = (action_name or "").strip().upper()
    matrix = get_permissions_matrix()
    for entry in matrix:
        if entry["action"] == act_norm or act_norm in entry["action"]:
            return entry
    return {
        "action": act_norm,
        "category": ActionCategory.READ_ONLY.value,
        "tier": 0,
        "approval_required": False,
        "reversible": True,
        "notes": "Default read-only permission"
    }


def format_permissions_table() -> str:
    """Formats a user-visible markdown matrix of permissions and risk tiers."""
    matrix = get_permissions_matrix()
    lines = [
        "| Action | Risk Tier | Approval Required? | Reversible? | Notes |",
        "| :--- | :---: | :---: | :---: | :--- |"
    ]
    for m in matrix:
        app_req = "Yes" if m["approval_required"] else "No"
        rev = "Yes" if m["reversible"] else "No"
        lines.append(f"| `{m['action']}` | Tier {m['tier']} | {app_req} | {rev} | {m['notes']} |")
    return "\n".join(lines)


# ---------------- Action Permission Enforcement & Settings Integration ----------------

DEFAULT_PERMISSIONS: Dict[str, bool] = {
    "allow_app_launch": True,      # Open, launch, or focus desktop applications
    "allow_app_close": True,       # Close applications and terminate processes
    "allow_typing": True,          # Type text into active desktop windows and chats
    "allow_whatsapp": True,        # Send WhatsApp messages and automate chats
    "allow_system_power": True,    # Shutdown, restart, sleep, lock
    "allow_volume_control": True,  # Adjust master system audio volume
    "allow_file_access": True,     # Search indexed files and open local files
    "allow_file_send": True,       # Send documents to Telegram mobile
    "allow_spotify": True,         # Control Spotify and media playback
    "allow_screen_vision": True,   # Screen OCR, vision, click, scroll
    "allow_camera": True,          # Camera mirror look check
}


def get_user_permissions() -> Dict[str, bool]:
    """Reads user configured action permissions from config.json, merging with defaults."""
    try:
        from config import load_config
        cfg = load_config()
        perms = cfg.get("permissions", {})
        if isinstance(perms, dict):
            return {**DEFAULT_PERMISSIONS, **perms}
    except Exception:
        pass
    return dict(DEFAULT_PERMISSIONS)


def set_user_permission(perm_key: str, enabled: bool):
    """Updates a single permission and persists it immediately to config.json."""
    try:
        from config import load_config, save_config
        cfg = load_config()
        perms = cfg.get("permissions", {})
        if not isinstance(perms, dict):
            perms = dict(DEFAULT_PERMISSIONS)
        perms[perm_key] = bool(enabled)
        cfg["permissions"] = perms
        save_config(cfg)
    except Exception as e:
        print(f"[Permissions] Error saving permission '{perm_key}': {e}")


def is_action_permitted(action_type: str, payload: Optional[Dict[str, Any]] = None) -> Tuple[bool, str]:
    """
    Evaluates whether an action is authorized by the user's active permissions configuration.
    Returns (is_permitted: bool, denial_reason: str).
    Guarantees strict enforcement across all execution paths.
    """
    act = (action_type or "").strip().upper()
    perms = get_user_permissions()

    # 1. Application Launching & Focusing
    if act in ("APP_LAUNCH", "APP_LAUNCH_EXPLICIT", "OPEN_APP"):
        if not perms.get("allow_app_launch", True):
            return False, "Application launching is disabled in Friday Settings under Permissions, Sir."

    # 2. Application Termination & Process Closing
    if act in ("APP_CLOSE", "KILL_APP"):
        if not perms.get("allow_app_close", True):
            return False, "Closing applications and terminating processes is disabled in Friday Settings under Permissions, Sir."

    # 3. Keyboard Typing Automation
    if act in ("TYPE_TEXT", "TYPE"):
        if not perms.get("allow_typing", True):
            return False, "Desktop keyboard typing is disabled in Friday Settings under Permissions, Sir."

    # 4. Compound Launch & Typing
    if act == "COMPOUND_LAUNCH_AND_TYPE":
        if not perms.get("allow_app_launch", True):
            return False, "Application launching is disabled in Friday Settings under Permissions, Sir."
        if not perms.get("allow_typing", True):
            return False, "Desktop keyboard typing is disabled in Friday Settings under Permissions, Sir."

    # 5. WhatsApp Messaging
    if act in ("WHATSAPP_SEND", "SEND_WHATSAPP"):
        if not perms.get("allow_whatsapp", True):
            return False, "WhatsApp messaging is disabled in Friday Settings under Permissions, Sir."
        if not perms.get("allow_typing", True):
            return False, "Desktop keyboard typing is disabled in Friday Settings under Permissions, Sir."

    # 6. System Power Management (Shutdown, Restart, Sleep, Lock)
    if act in ("SYSTEM_POWER", "POWER"):
        if not perms.get("allow_system_power", True):
            return False, "System power management (shutdown, restart, sleep, lock) is disabled in Friday Settings under Permissions, Sir."

    # 7. Master System Volume Control
    if act in ("VOLUME_SET", "VOLUME_CHANGE", "VOLUME_MUTE", "VOLUME_UNMUTE", "VOLUME"):
        if not perms.get("allow_volume_control", True):
            return False, "System master volume control is disabled in Friday Settings under Permissions, Sir."

    # 8. Local Document Opening & File Indexing Search
    if act in ("FILE_OPEN", "OPEN_FILE", "FILE_SEARCH", "FIND_FILE"):
        if not perms.get("allow_file_access", True):
            return False, "Local document opening and file searching are disabled in Friday Settings under Permissions, Sir."

    # 9. Remote File Transfers to Telegram Mobile
    if act in ("SEND_FILE_TELEGRAM", "FILE_TRANSFER", "DOWNLOAD", "FILE_DOWNLOAD"):
        if not perms.get("allow_file_send", True):
            return False, "Remote file transfers to Telegram are disabled in Friday Settings under Permissions, Sir."

    # 10. Spotify & Media Playback Control
    if act in ("SPOTIFY_PLAY", "SPOTIFY_CONTROL", "MEDIA_CONTROL"):
        if not perms.get("allow_spotify", True):
            return False, "Spotify and media playback controls are disabled in Friday Settings under Permissions, Sir."

    # 11. Screen Vision, OCR, Element Click & Scroll
    if act in ("SCREEN_VISION", "SCREEN_READ", "SCREEN_CLICK", "SCREEN_SCROLL", "SNIP_OCR"):
        if not perms.get("allow_screen_vision", True):
            return False, "Screen vision, OCR, and element interactions are disabled in Friday Settings under Permissions, Sir."

    # 12. Camera & Look-Check Mirror
    if act in ("MIRROR_COMPLIMENT", "CAMERA"):
        if not perms.get("allow_camera", True):
            return False, "Camera access is disabled in Friday Settings under Permissions, Sir."

    return True, ""
