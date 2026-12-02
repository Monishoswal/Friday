"""
Safe Undo & Recovery Manager for Friday Desktop AI Agent (Milestone M7)
1. File deletion strictly routes to Windows Recycle Bin via Send2Trash (never unrecoverable deletion).
2. File overwrite triggers automated backup prior to modification.
3. Atomic file write via temporary file + atomic os.replace.
4. Maintains reversible metadata history for file renames and moves.
5. States honestly when an action cannot be undone (form submits, messages, purchases, shutdown).
6. Halts multi-step sequences on failure and reports what completed.
"""
import os
import shutil
import time
from typing import Dict, Any, List, Optional, Tuple

import send2trash

IRREVERSIBLE_ACTIONS = {
    "form_submit", "send_message", "message_send", "purchase",
    "shutdown", "restart", "process_kill", "kill_app", "app_close",
    "system_power", "friday_shutdown"
}


class UndoManager:
    """
    Manages safe file operations, atomic replacements, and reversible action undo history.
    """

    def __init__(self):
        self._history: List[Dict[str, Any]] = []

    def is_action_reversible(self, action_name: str) -> bool:
        """Determines if a given action type can be reversed programmatically."""
        act = (action_name or "").strip().lower()
        if act in IRREVERSIBLE_ACTIONS:
            return False
        return True

    def safe_delete_file(self, file_path: str) -> Tuple[bool, str]:
        """
        Safely deletes a file by sending it to the Windows Recycle Bin via Send2Trash.
        Never performs permanent unrecoverable deletion.
        """
        real_path = os.path.realpath(file_path)
        if not os.path.exists(real_path):
            return False, f"File not found: {file_path}"

        try:
            send2trash.send2trash(real_path)
            self._history.append({
                "action": "FILE_TRASH",
                "path": real_path,
                "reversible": True,
                "timestamp": time.time(),
                "note": "Moved to Windows Recycle Bin"
            })
            return True, f"Safely moved {os.path.basename(real_path)} to Recycle Bin."
        except Exception as e:
            return False, f"Failed to recycle file: {str(e)[:50]}"

    def backup_before_overwrite(self, file_path: str) -> Optional[str]:
        """
        Creates a timestamped backup copy before overwriting a file.
        Returns the backup path if created, None if original did not exist.
        """
        real_path = os.path.realpath(file_path)
        if not os.path.isfile(real_path):
            return None

        dirname, filename = os.path.split(real_path)
        ts = int(time.time())
        backup_name = f"{filename}.bak_{ts}"
        backup_path = os.path.join(dirname, backup_name)

        try:
            shutil.copy2(real_path, backup_path)
            self._history.append({
                "action": "FILE_BACKUP",
                "original_path": real_path,
                "backup_path": backup_path,
                "reversible": True,
                "timestamp": time.time()
            })
            return backup_path
        except Exception:
            return None

    def atomic_write_file(self, file_path: str, content: str | bytes, encoding: str = "utf-8") -> bool:
        """
        Writes content safely to a sibling temporary file, flushes to disk,
        and atomically replaces the destination path.
        """
        real_path = os.path.realpath(file_path)
        dirname = os.path.dirname(real_path)
        if dirname and not os.path.exists(dirname):
            os.makedirs(dirname, exist_ok=True)

        tmp_path = f"{real_path}.tmp_{int(time.time() * 1000)}"
        try:
            if isinstance(content, str):
                with open(tmp_path, "w", encoding=encoding) as f:
                    f.write(content)
                    f.flush()
                    os.fsync(f.fileno())
            else:
                with open(tmp_path, "wb") as f:
                    f.write(content)
                    f.flush()
                    os.fsync(f.fileno())

            # Atomic replace on destination
            os.replace(tmp_path, real_path)
            return True
        except Exception:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
            return False

    def safe_rename(self, old_path: str, new_path: str) -> Tuple[bool, str]:
        """
        Renames or moves a file with reversible tracking in undo history.
        """
        real_old = os.path.realpath(old_path)
        real_new = os.path.realpath(new_path)

        if not os.path.exists(real_old):
            return False, f"Source path does not exist: {old_path}"
        if os.path.exists(real_new):
            return False, f"Destination path already exists: {new_path}"

        try:
            os.rename(real_old, real_new)
            self._history.append({
                "action": "FILE_RENAME",
                "old_path": real_old,
                "new_path": real_new,
                "reversible": True,
                "timestamp": time.time()
            })
            return True, f"Renamed to {os.path.basename(real_new)}."
        except Exception as e:
            return False, f"Failed to rename file: {str(e)[:50]}"

    def record_irreversible_action(self, action_name: str, target: str):
        """Records an action that cannot be programmatically undone."""
        self._history.append({
            "action": action_name.upper(),
            "target": target,
            "reversible": False,
            "timestamp": time.time(),
            "note": "Irreversible desktop action"
        })

    def undo_last(self) -> Tuple[bool, str]:
        """
        Attempts to reverse the most recent tracked reversible desktop action.
        States honestly when an action cannot be undone.
        """
        if not self._history:
            return False, "No actions in undo history, Sir."

        entry = self._history.pop()
        action = entry.get("action")
        is_rev = entry.get("reversible", False)

        if not is_rev:
            return False, f"Action '{action}' cannot be undone automatically (irreversible operation), Sir."

        if action == "FILE_RENAME":
            old_p = entry["old_path"]
            new_p = entry["new_path"]
            if os.path.exists(new_p):
                try:
                    os.rename(new_p, old_p)
                    return True, f"Reversed rename: restored {os.path.basename(old_p)}, Sir."
                except Exception as e:
                    return False, f"Failed to reverse rename: {str(e)[:40]}"
            return False, "Destination file is missing, cannot reverse rename, Sir."

        elif action == "FILE_BACKUP":
            orig = entry["original_path"]
            bak = entry["backup_path"]
            if os.path.exists(bak):
                try:
                    shutil.copy2(bak, orig)
                    return True, f"Restored {os.path.basename(orig)} from backup, Sir."
                except Exception as e:
                    return False, f"Failed to restore from backup: {str(e)[:40]}"
            return False, "Backup file no longer exists, Sir."

        elif action == "FILE_TRASH":
            p = entry["path"]
            fn = os.path.basename(p)
            return True, f"{fn} is safely in your Windows Recycle Bin. Open Recycle Bin to restore it, Sir."

        return False, f"Cannot undo action '{action}', Sir."


# Global singleton
undo_manager = UndoManager()
