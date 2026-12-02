"""
File Transfer Engine for Friday Desktop AI Agent
1. Remote file retrieval (/get <path or name>) with recursive search & multi-match picker
2. Secure incoming file receiver (documents, photos) with path traversal sanitization,
   dangerous extension isolation (.blocked), duplicate handling, and size caps
3. Safe file deletion (/delete <path>) using send2trash (Recycle Bin only, never permanent)
4. /inbox inspection of recently received files
"""
import os
import re
import time
import hashlib
import html
from typing import List, Dict, Any, Optional, Tuple, Callable

from send2trash import send2trash
from config import load_config, get_default_allowed_dirs
from security import (
    TIER_0, TIER_1, TIER_2,
    validate_path, is_executable_file, pin_security,
    RESERVED_WIN_NAMES
)
from approvals import approval_manager, PendingApproval
from audit import audit_logger

DEFAULT_MAX_SEND_MB = 50
DEFAULT_MAX_RECEIVE_MB = 20

def get_inbox_directory() -> str:
    """Returns the canonical path to Friday_Inbox, creating it if needed."""
    cfg = load_config()
    inbox_dir = cfg.get("inbox_dir")
    if not inbox_dir:
        home = os.path.expanduser("~")
        inbox_dir = os.path.join(home, "Friday_Inbox")
    inbox_dir = os.path.abspath(inbox_dir)
    os.makedirs(inbox_dir, exist_ok=True)
    return inbox_dir

def sanitize_filename(filename: str) -> str:
    """
    Sanitizes an incoming filename:
    1. Removes directory separators and path traversal
    2. Replaces reserved Windows characters (: * ? \" < > |)
    3. Replaces reserved Windows device names (CON, NUL, AUX, etc.)
    4. Strips trailing dots and spaces
    """
    if not filename:
        return "unnamed_file"

    # Basename only
    clean = os.path.basename(filename.strip().replace("\\", "/"))

    # Replace forbidden Windows characters
    clean = re.sub(r'[:*?"<>|/]', '_', clean)

    # Strip trailing dots and spaces
    clean = clean.strip(". ")
    if not clean:
        clean = "unnamed_file"

    # Check reserved device names
    base_no_ext, ext = os.path.splitext(clean)
    if base_no_ext.upper() in RESERVED_WIN_NAMES:
        clean = f"safe_{base_no_ext}{ext}"

    return clean

def get_unique_filepath(target_dir: str, filename: str) -> str:
    """
    Generates a unique file path in target_dir. If filename exists,
    appends (1), (2), etc.
    """
    base, ext = os.path.splitext(filename)
    candidate = os.path.join(target_dir, filename)
    counter = 1
    while os.path.exists(candidate):
        candidate = os.path.join(target_dir, f"{base} ({counter}){ext}")
        counter += 1
    return candidate

def compute_sha256(filepath: str, max_mb: int = 1) -> str:
    """Computes SHA-256 for a file (first max_mb megabytes if large)."""
    h = hashlib.sha256()
    bytes_read = 0
    max_bytes = max_mb * 1024 * 1024
    with open(filepath, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
            bytes_read += len(chunk)
            if bytes_read >= max_bytes:
                break
    return h.hexdigest()

def search_allowed_dirs(query_name: str, allowed_dirs: Optional[List[str]] = None, max_depth: int = 3) -> List[str]:
    """
    Recursively searches allowed_dirs up to max_depth for files matching query_name.
    Returns up to 8 matched canonical paths.
    """
    if allowed_dirs is None:
        cfg = load_config()
        allowed_dirs = cfg.get("allowed_dirs") or get_default_allowed_dirs()

    matches = []
    norm_query = query_name.lower().strip()

    for root_dir in allowed_dirs:
        root_dir = os.path.abspath(root_dir)
        if not os.path.exists(root_dir):
            continue

        base_depth = root_dir.rstrip(os.sep).count(os.sep)
        for cur_dir, dirs, files in os.walk(root_dir):
            cur_depth = cur_dir.rstrip(os.sep).count(os.sep) - base_depth
            if cur_depth >= max_depth:
                dirs.clear()  # Do not descend further

            for f in files:
                if norm_query in f.lower():
                    full_p = os.path.join(cur_dir, f)
                    if full_p not in matches:
                        matches.append(full_p)
                        if len(matches) >= 8:
                            return matches

    return matches

class FileTransferManager:
    def __init__(self, bot_bridge=None):
        self.bot_bridge = bot_bridge

    def register_bridge(self, bot_bridge):
        self.bot_bridge = bot_bridge

    def request_get_file(self, user_id: str, chat_id: str, target_query: str,
                         on_reply: Optional[Callable[[str], None]] = None,
                         allowed_dirs: Optional[List[str]] = None,
                         tier: int = TIER_2) -> Tuple[bool, Optional[PendingApproval]]:
        """
        Handles /get <path or name> (Tier 2 direct) and button pick (Tier 1):
        1. Resolves path or searches allowed_dirs
        2. Validates path guard
        3. Enforces Tier risk policies (Tier 2 requires PIN unlocked; Tier 1 does not)
        4. Checks max_send_mb and sends file
        """
        target = target_query.strip()
        if not target:
            if on_reply:
                on_reply("Usage: <code>/get &lt;path or filename&gt;</code>, Sir.")
            return False, None

        cfg = load_config()
        if allowed_dirs is None:
            allowed_dirs = cfg.get("allowed_dirs") or get_default_allowed_dirs()
            inbox = get_inbox_directory()
            if inbox not in allowed_dirs:
                allowed_dirs.append(inbox)

        # Check if direct path or query name
        is_direct_path = ("\\" in target or "/" in target or os.path.isabs(target))

        if is_direct_path:
            ok, msg, resolved = validate_path(target, allowed_dirs)
            if not ok or not resolved:
                if on_reply:
                    on_reply(f"❌ {msg}")
                return False, None
            matched_file = resolved
        else:
            matches = search_allowed_dirs(target, allowed_dirs, max_depth=3)
            if not matches:
                if on_reply:
                    on_reply(f"❌ No matching file found for '<code>{target}</code>' inside authorized folders, Sir.")
                return False, None
            if len(matches) > 1:
                # Multiple choices: prompt user with list
                lines = [f"Found {len(matches)} matching files, Sir. Please specify the exact path:"]
                for i, m in enumerate(matches, 1):
                    lines.append(f"{i}. <code>{m}</code>")
                if on_reply:
                    on_reply("\n".join(lines))
                return True, None
            matched_file = matches[0]

        if not os.path.isfile(matched_file):
            if on_reply:
                on_reply("❌ Specified target is not a valid file, Sir.")
            return False, None

        # File size check
        max_send = cfg.get("max_send_mb", DEFAULT_MAX_SEND_MB)
        file_size_mb = os.path.getsize(matched_file) / (1024 * 1024)
        if file_size_mb > max_send:
            if on_reply:
                on_reply(f"❌ File is too large ({file_size_mb:.1f} MB). Telegram limit is {max_send} MB, Sir.")
            return False, None

        # Tier 2 requirement: Check PIN session
        if tier == TIER_2 and not pin_security.is_unlocked():
            if on_reply:
                on_reply("🔒 <b>Tier 2 Authorization Required</b>\nPlease send your PIN to unlock file downloads, Sir.")
            return False, None

        # Create approval (Tier 1 for button pick, Tier 2 for direct /get)
        filename = os.path.basename(matched_file)
        desc = f"Send file: {filename} ({file_size_mb:.1f} MB)"

        def _do_send():
            t0 = time.time()
            try:
                ext = os.path.splitext(matched_file)[1].lower()
                is_img = ext in (".png", ".jpg", ".jpeg", ".webp")
                caption = f"📄 <b>{filename}</b> ({file_size_mb:.2f} MB)"

                if self.bot_bridge:
                    if is_img:
                        self.bot_bridge.send_photo(chat_id, matched_file, caption=caption)
                    else:
                        self.bot_bridge.send_document(chat_id, matched_file, caption=caption)
                
                duration = (time.time() - t0) * 1000
                f_hash = compute_sha256(matched_file, max_mb=1)
                audit_logger.log_entry(
                    user_id=user_id, source="telegram", command="/get",
                    args={"file": matched_file, "size_mb": round(file_size_mb, 2), "hash": f_hash},
                    tier=tier, approval="approved", result="ok", duration_ms=duration
                )
                if on_reply:
                    on_reply(f"✅ Dispatched <code>{filename}</code> ({file_size_mb:.2f} MB), Sir.")
            except Exception as e:
                audit_logger.log_entry(
                    user_id=user_id, source="telegram", command="/get",
                    args={"file": matched_file}, tier=tier, approval="approved",
                    result="error", error=str(e)
                )
                if on_reply:
                    on_reply(f"❌ Failed to send file: {e}")

        approval = approval_manager.create_approval(
            action=desc, tier=tier, user_id=user_id, chat_id=chat_id,
            payload={"filepath": matched_file},
            on_approve=_do_send,
            on_deny=lambda r="": on_reply(f"❌ File transfer denied: {r}") if on_reply else None
        )

        # Send inline keyboard
        if self.bot_bridge:
            kb = approval_manager.build_inline_keyboard(approval.token_id)
            self.bot_bridge.send_message(
                chat_id,
                f"⚠️ <b>Approval Required (Tier {tier})</b>\n{desc}\nApprove transmission?",
                reply_markup=kb
            )

        return True, approval

    def resolve_search_directories(self, folder_hint: Optional[str] = None) -> List[str]:
        """
        Resolves an ordered list of search directories based on optional folder_hint.
        Prioritizes hinted folder (e.g. 'downloads', 'desktop', 'documents', or custom directory),
        followed by all standard user folders, allowed_dirs, and user home.
        """
        home = os.path.expanduser("~")
        std_dirs = {
            "downloads": os.path.join(home, "Downloads"),
            "download": os.path.join(home, "Downloads"),
            "dl": os.path.join(home, "Downloads"),
            "desktop": os.path.join(home, "Desktop"),
            "desk": os.path.join(home, "Desktop"),
            "documents": os.path.join(home, "Documents"),
            "docs": os.path.join(home, "Documents"),
            "doc": os.path.join(home, "Documents"),
            "inbox": get_inbox_directory(),
            "friday_inbox": get_inbox_directory(),
            "pictures": os.path.join(home, "Pictures"),
            "pics": os.path.join(home, "Pictures"),
            "photos": os.path.join(home, "Pictures"),
            "images": os.path.join(home, "Pictures"),
            "videos": os.path.join(home, "Videos"),
            "vids": os.path.join(home, "Videos"),
            "movies": os.path.join(home, "Videos"),
            "music": os.path.join(home, "Music"),
            "songs": os.path.join(home, "Music"),
            "audio": os.path.join(home, "Music"),
        }

        cfg = load_config()
        configured_allowed = cfg.get("allowed_dirs") or get_default_allowed_dirs()
        inbox_dir = get_inbox_directory()

        ordered_dirs: List[str] = []

        if folder_hint:
            hint_norm = folder_hint.strip().lower()
            # 1. Alias lookup
            if hint_norm in std_dirs and os.path.exists(std_dirs[hint_norm]):
                ordered_dirs.append(os.path.abspath(std_dirs[hint_norm]))
            else:
                # 2. Check if hint is an existing directory path or under user home
                expanded = os.path.expanduser(folder_hint.strip())
                if os.path.isdir(expanded):
                    ordered_dirs.append(os.path.abspath(expanded))
                else:
                    sub_home = os.path.join(home, folder_hint.strip())
                    if os.path.isdir(sub_home):
                        ordered_dirs.append(os.path.abspath(sub_home))

        # Standard priority list
        base_priority = [
            std_dirs["downloads"],
            std_dirs["desktop"],
            std_dirs["documents"],
            inbox_dir,
            std_dirs["pictures"],
            std_dirs["videos"],
            std_dirs["music"],
        ]

        for d in base_priority + configured_allowed + [home]:
            if d and os.path.exists(d):
                abs_d = os.path.abspath(d)
                if abs_d not in ordered_dirs:
                    ordered_dirs.append(abs_d)

        return ordered_dirs

    def find_matching_file(self, query: str, search_dirs: List[str], max_depth: int = 4) -> Tuple[Optional[str], List[str]]:
        """
        Locates a file across search directories.
        Supports exact filename, extension-less stem match, prefix match, and substring match.
        Scores by (match_tier, directory_priority, newest_mtime) to ensure hinted folders
        and exact names take precedence over distant or older partial matches.
        Returns (best_match_path, all_candidate_paths).
        """
        target = query.strip().strip("'\"")
        if not target:
            return None, []

        # Direct file check (relative or absolute)
        if os.path.isfile(target):
            abs_p = os.path.abspath(target)
            return abs_p, [abs_p]

        expanded = os.path.expanduser(target)
        if os.path.isfile(expanded):
            abs_p = os.path.abspath(expanded)
            return abs_p, [abs_p]

        target_lower = target.lower()
        target_name_lower = os.path.basename(target).lower()
        target_stem_lower = os.path.splitext(target_name_lower)[0]

        # Candidates: list of (tier, dir_idx, -mtime, full_path)
        # Tier: 0 = exact, 1 = stem, 2 = prefix, 3 = substring
        candidates: List[Tuple[int, int, float, str]] = []

        skip_dirs = {
            ".git", "node_modules", "$recycle.bin", "system volume information",
            "appdata", "__pycache__", ".venv", "venv", ".idea", ".vscode"
        }

        seen_paths = set()

        for dir_idx, root_dir in enumerate(search_dirs):
            if not os.path.exists(root_dir) or not os.path.isdir(root_dir):
                continue

            base_depth = root_dir.rstrip(os.sep).count(os.sep)
            for cur_dir, dirs, files in os.walk(root_dir):
                # Filter out system and hidden directories
                dirs[:] = [d for d in dirs if d.lower() not in skip_dirs and not d.startswith(".")]

                cur_depth = cur_dir.rstrip(os.sep).count(os.sep) - base_depth
                if cur_depth >= max_depth:
                    dirs.clear()

                for f in files:
                    full_p = os.path.join(cur_dir, f)
                    if full_p in seen_paths:
                        continue

                    f_lower = f.lower()
                    f_stem_lower = os.path.splitext(f_lower)[0]

                    tier = None
                    if f_lower == target_name_lower or f_lower == target_lower:
                        tier = 0
                    elif f_stem_lower == target_stem_lower or f_stem_lower == target_name_lower:
                        tier = 1
                    elif f_lower.startswith(target_stem_lower):
                        tier = 2
                    elif target_stem_lower in f_lower or target_lower in f_lower:
                        tier = 3

                    if tier is not None:
                        seen_paths.add(full_p)
                        try:
                            mtime = os.path.getmtime(full_p)
                        except Exception:
                            mtime = 0.0
                        candidates.append((tier, dir_idx, -mtime, full_p))

        if not candidates:
            return None, []

        candidates.sort(key=lambda c: (c[0], c[1], c[2]))
        all_paths = [c[3] for c in candidates]
        return all_paths[0], all_paths

    def send_file_to_telegram(
        self,
        user_id: str,
        chat_id: str,
        filename_or_path: str,
        folder_hint: Optional[str] = None,
        on_reply: Optional[Callable[[str], None]] = None
    ) -> Tuple[bool, str]:
        """
        Dispatches any requested file/document to the user's phone via Telegram.
        1. Resolves search directories based on folder_hint or standard locations
        2. Locates matching file in any format (.pdf, .docx, .pptx, .xlsx, .txt, .zip, etc.)
        3. Enforces 50 MB Telegram document limit
        4. Transmits document with smart format emoji and file size metadata
        5. Logs audit entry
        """
        bridge = self.bot_bridge
        if bridge is None:
            try:
                from telegram_bridge import telegram_bridge
                bridge = telegram_bridge
                self.bot_bridge = bridge
            except Exception:
                pass

        search_dirs = self.resolve_search_directories(folder_hint)
        matched_file, all_matches = self.find_matching_file(filename_or_path, search_dirs)

        folder_desc = f"'{folder_hint}'" if folder_hint else "your directories"
        if not matched_file:
            msg = f"❌ Could not find <code>{html.escape(filename_or_path)}</code> in {folder_desc}, Sir."
            if on_reply:
                on_reply(msg)
            return False, msg

        if not os.path.isfile(matched_file):
            msg = f"❌ Specified target <code>{html.escape(matched_file)}</code> is not a valid file, Sir."
            if on_reply:
                on_reply(msg)
            return False, msg

        cfg = load_config()
        max_send = cfg.get("max_send_mb", DEFAULT_MAX_SEND_MB)
        file_size_bytes = os.path.getsize(matched_file)
        file_size_mb = file_size_bytes / (1024 * 1024)

        filename = os.path.basename(matched_file)
        if file_size_mb > max_send:
            msg = f"❌ File <code>{html.escape(filename)}</code> ({file_size_mb:.1f} MB) exceeds Telegram's {max_send} MB document limit, Sir."
            if on_reply:
                on_reply(msg)
            return False, msg

        # Smart format emoji
        ext = os.path.splitext(matched_file)[1].lower()
        emoji_map = {
            ".pdf": "📕",
            ".doc": "📘", ".docx": "📘",
            ".ppt": "📊", ".pptx": "📊",
            ".xls": "📈", ".xlsx": "📈", ".csv": "📈",
            ".txt": "📝", ".md": "📝", ".rtf": "📝", ".log": "📝",
            ".json": "📝", ".py": "📝", ".html": "📝", ".css": "📝", ".js": "📝",
            ".xml": "📝", ".yaml": "📝", ".yml": "📝",
            ".zip": "📦", ".rar": "📦", ".7z": "📦", ".tar": "📦", ".gz": "📦",
            ".png": "🖼️", ".jpg": "🖼️", ".jpeg": "🖼️", ".webp": "🖼️", ".gif": "🖼️",
            ".bmp": "🖼️", ".svg": "🖼️",
            ".mp4": "🎬", ".mkv": "🎬", ".mov": "🎬", ".avi": "🎬", ".webm": "🎬",
            ".mp3": "🎵", ".wav": "🎵", ".m4a": "🎵", ".flac": "🎵", ".aac": "🎵", ".ogg": "🎵",
        }
        emoji = emoji_map.get(ext, "📄")

        # Indicate action
        if bridge and hasattr(bridge, "send_chat_action"):
            try:
                bridge.send_chat_action(chat_id, "upload_document")
            except Exception:
                pass

        caption = f"{emoji} <b>{html.escape(filename)}</b> ({file_size_mb:.2f} MB)"
        t0 = time.time()
        sent_ok = False

        if bridge and hasattr(bridge, "send_document"):
            try:
                sent_ok = bridge.send_document(chat_id, matched_file, caption=caption)
            except Exception as e:
                sent_ok = False

        dur = (time.time() - t0) * 1000
        res_str = "ok" if sent_ok else "error"
        err_str = None if sent_ok else "Telegram API transmission failed"

        audit_logger.log_entry(
            user_id=str(user_id),
            source="telegram",
            command="/send",
            args={"file": matched_file, "size_mb": round(file_size_mb, 2), "folder_hint": folder_hint},
            tier=TIER_0,
            approval="none",
            result=res_str,
            error=err_str,
            duration_ms=dur
        )

        if sent_ok:
            success_msg = f"✅ Dispatched {emoji} <b>{html.escape(filename)}</b> ({file_size_mb:.2f} MB) to your phone, Sir."
            if on_reply:
                on_reply(success_msg)
            return True, success_msg
        else:
            fail_msg = f"❌ Unable to transmit <code>{html.escape(filename)}</code> via Telegram, Sir."
            if on_reply:
                on_reply(fail_msg)
            return False, fail_msg

    def process_incoming_file(self, user_id: str, chat_id: str, raw_filename: str,
                             file_size: int, download_data_fn: Callable[[], bytes],
                             on_reply: Optional[Callable[[str], None]] = None) -> Tuple[bool, Optional[PendingApproval]]:
        """
        Receives an uploaded file from Telegram:
        1. Checks max_receive_mb
        2. Sanitizes filename & checks executable extensions
        3. Requests approval (Tier 1 for standard, Tier 2 + PIN for executables)
        4. Saves to inbox_dir with unique name (.blocked if executable)
        5. Replies with SHA-256 and [Open folder] button (Never auto-runs!)
        """
        cfg = load_config()
        max_recv = cfg.get("max_receive_mb", DEFAULT_MAX_RECEIVE_MB)
        file_size_mb = file_size / (1024 * 1024)

        if file_size_mb > max_recv:
            if on_reply:
                on_reply(f"❌ Incoming file exceeds maximum size limit ({file_size_mb:.1f} MB > {max_recv} MB), Sir.")
            return False, None

        clean_name = sanitize_filename(raw_filename)
        is_exec = is_executable_file(clean_name)
        tier = TIER_2 if is_exec else TIER_1

        if is_exec and not pin_security.is_unlocked():
            if on_reply:
                on_reply(f"🔒 <b>Executable File Detected ({clean_name})</b>\nTier 2 PIN authorization is required before saving executables, Sir.")
            return False, None

        desc = f"Save incoming file: {clean_name} ({file_size_mb:.2f} MB)"

        def _do_save():
            t0 = time.time()
            try:
                inbox_dir = get_inbox_directory()
                save_name = clean_name
                if is_exec:
                    save_name = clean_name + ".blocked"

                final_path = get_unique_filepath(inbox_dir, save_name)
                data = download_data_fn()
                with open(final_path, "wb") as f:
                    f.write(data)

                f_hash = hashlib.sha256(data).hexdigest()
                duration = (time.time() - t0) * 1000

                audit_logger.log_entry(
                    user_id=user_id, source="telegram", command="file_receive",
                    args={"file": final_path, "size_mb": round(file_size_mb, 2), "hash": f_hash, "blocked": is_exec},
                    tier=tier, approval="approved", result="ok", duration_ms=duration
                )

                note = "\n<i>(Saved with .blocked extension for security, Sir)</i>" if is_exec else ""
                msg = (
                    f"📥 <b>File Saved to Inbox, Sir</b>\n"
                    f"• Name: <code>{os.path.basename(final_path)}</code>\n"
                    f"• Size: {file_size_mb:.2f} MB\n"
                    f"• SHA-256: <code>{f_hash[:16]}...</code>{note}"
                )
                kb = {
                    "inline_keyboard": [
                        [{"text": "📂 Open folder", "callback_data": "act:open_inbox"}]
                    ]
                }
                if self.bot_bridge:
                    self.bot_bridge.send_message(chat_id, msg, reply_markup=kb)
                elif on_reply:
                    on_reply(msg)

            except Exception as e:
                audit_logger.log_entry(
                    user_id=user_id, source="telegram", command="file_receive",
                    args={"file": clean_name}, tier=tier, approval="approved",
                    result="error", error=str(e)
                )
                if on_reply:
                    on_reply(f"❌ Failed to save incoming file: {e}")

        approval = approval_manager.create_approval(
            action=desc, tier=tier, user_id=user_id, chat_id=chat_id,
            payload={"filename": clean_name, "is_executable": is_exec},
            on_approve=_do_save,
            on_deny=lambda r: on_reply(f"❌ Incoming file rejected: {r}") if on_reply else None
        )

        if self.bot_bridge:
            kb = approval_manager.build_inline_keyboard(approval.token_id)
            self.bot_bridge.send_message(
                chat_id,
                f"📥 <b>Incoming File Approval ({'Tier 2' if is_exec else 'Tier 1'})</b>\n{desc}\nAccept file?",
                reply_markup=kb
            )

        return True, approval

    def delete_file(self, user_id: str, chat_id: str, target_path: str,
                    on_reply: Optional[Callable[[str], None]] = None,
                    allowed_dirs: Optional[List[str]] = None) -> Tuple[bool, Optional[PendingApproval]]:
        """
        Handles /delete <path>:
        1. Validates path strictly inside allowed_dirs
        2. Requires Tier 2 PIN unlock
        3. Moves file to Recycle Bin using send2trash (never permanent remove!)
        """
        cfg = load_config()
        if allowed_dirs is None:
            allowed_dirs = cfg.get("allowed_dirs") or get_default_allowed_dirs()
            inbox = get_inbox_directory()
            if inbox not in allowed_dirs:
                allowed_dirs.append(inbox)

        ok, msg, resolved = validate_path(target_path, allowed_dirs)
        if not ok or not resolved:
            if on_reply:
                on_reply(f"❌ {msg}")
            return False, None

        if not os.path.exists(resolved):
            if on_reply:
                on_reply("❌ File does not exist, Sir.")
            return False, None

        if not pin_security.is_unlocked():
            if on_reply:
                on_reply("🔒 <b>Tier 2 Authorization Required</b>\nPlease send your PIN before deleting files, Sir.")
            return False, None

        filename = os.path.basename(resolved)
        desc = f"Move to Recycle Bin: {filename}"

        def _do_delete():
            t0 = time.time()
            try:
                send2trash(resolved)
                duration = (time.time() - t0) * 1000
                audit_logger.log_entry(
                    user_id=user_id, source="telegram", command="/delete",
                    args={"file": resolved}, tier=TIER_2, approval="approved",
                    result="ok", duration_ms=duration
                )
                if on_reply:
                    on_reply(f"🗑️ Moved to Recycle Bin, Sir: <code>{filename}</code>")
            except Exception as e:
                audit_logger.log_entry(
                    user_id=user_id, source="telegram", command="/delete",
                    args={"file": resolved}, tier=TIER_2, approval="approved",
                    result="error", error=str(e)
                )
                if on_reply:
                    on_reply(f"❌ Failed to delete file: {e}")

        approval = approval_manager.create_approval(
            action=desc, tier=TIER_2, user_id=user_id, chat_id=chat_id,
            payload={"filepath": resolved},
            on_approve=_do_delete,
            on_deny=lambda r: on_reply(f"❌ Deletion cancelled: {r}") if on_reply else None
        )

        if self.bot_bridge:
            kb = approval_manager.build_inline_keyboard(approval.token_id)
            self.bot_bridge.send_message(
                chat_id,
                f"🗑️ <b>Approval Required (Tier 2)</b>\nMove <code>{filename}</code> to Recycle Bin?",
                reply_markup=kb
            )

        return True, approval

    def get_inbox_files(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Returns list of the most recent files in inbox_dir."""
        inbox_dir = get_inbox_directory()
        if not os.path.exists(inbox_dir):
            return []

        entries = []
        try:
            for item in os.scandir(inbox_dir):
                if item.is_file():
                    stat = item.stat()
                    entries.append({
                        "name": item.name,
                        "path": item.path,
                        "size_bytes": stat.st_size,
                        "size_mb": stat.st_size / (1024 * 1024),
                        "mtime": stat.st_mtime
                    })
        except Exception:
            pass

        # Sort newest first
        entries.sort(key=lambda x: x["mtime"], reverse=True)
        return entries[:limit]


file_transfer = FileTransferManager()

def handle_incoming_file(bridge, msg: dict):
    """Bridge adapter function for incoming telegram messages containing files or photos."""
    user_id = str(msg.get("from", {}).get("id", ""))
    chat_id = str(msg.get("chat", {}).get("id", ""))
    doc = msg.get("document")
    photos = msg.get("photo")

    file_id = None
    filename = "downloaded_file"
    file_size = 0

    if doc:
        file_id = doc.get("file_id")
        filename = doc.get("file_name", "document")
        file_size = doc.get("file_size", 0)
    elif photos:
        photo = photos[-1]
        file_id = photo.get("file_id")
        filename = f"photo_{int(time.time())}.jpg"
        file_size = photo.get("file_size", 0)

    if not file_id:
        return

    def _download_data() -> bytes:
        r = bridge._api_request("GET", f"getFile?file_id={file_id}")
        if not r or r.status_code != 200:
            raise RuntimeError("Failed to resolve file path from Telegram API")
        file_path = r.json().get("result", {}).get("file_path")
        download_url = f"https://api.telegram.org/file/bot{bridge.bot_token}/{file_path}"
        resp = bridge.session.get(download_url, timeout=30)
        if resp.status_code != 200:
            raise RuntimeError(f"HTTP {resp.status_code} while downloading file")
        return resp.content

    file_transfer.register_bridge(bridge)
    file_transfer.process_incoming_file(
        user_id=user_id,
        chat_id=chat_id,
        raw_filename=filename,
        file_size=file_size,
        download_data_fn=_download_data,
        on_reply=lambda t: bridge.send_message(chat_id, t)
    )

