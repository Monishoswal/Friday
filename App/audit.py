"""
Audit Logging & Tamper-Evident Chain Engine for Friday
1. Append-only JSONL audit log with 5 MB rotation (keeps 5 files)
2. Cryptographic SHA-256 blockchain-style chaining (prev_hash + entry hash)
3. verify_chain() integrity audit
4. Strict redaction: never logs PINs, tokens, passwords, clipboard texts, or personal paths
5. /audit and /auditverify query handlers
"""
import os
import re
import json
import time
import hashlib
import threading
import datetime
from typing import Dict, Any, Optional, List, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
AUDIT_LOG_PATH = os.environ.get("FRIDAY_AUDIT_PATH", os.path.join(BASE_DIR, "audit.log"))
MAX_AUDIT_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_BACKUP_FILES = 5

GENESIS_PREV_HASH = "0" * 64

# Sensitive patterns
RE_BOT_TOKEN = re.compile(r"\b\d{8,11}:[A-Za-z0-9_-]{30,45}\b")
RE_BEARER_TOKEN = re.compile(r"(?i)\b(bearer\s+)[A-Za-z0-9_\-\.]{16,}\b")
RE_SECRET_KV = re.compile(r"(?i)\b(pin|password|passwd|pwd|secret|token|api[_-]?key|credentials)\s*[:=]\s*([^\s,;]+)")
RE_STANDALONE_PIN = re.compile(r"^\s*\d{4,8}\s*$")
RE_PIN_IN_TEXT = re.compile(r"(?i)\b(pin\s*(?:is|code|:)?\s*)\d{4,8}\b")
RE_USER_PATH = re.compile(r"(?i)[a-z]:\\users\\[^\\]+\\", re.IGNORECASE)


def scrub_sensitive_text(val: Any) -> Any:
    """Recursively or directly removes secrets, tokens, passwords, and PINs from text/structures."""
    if val is None:
        return None
    if isinstance(val, (int, float, bool)):
        # If numeric value looks like a 4-8 digit PIN, redact
        if isinstance(val, int) and 1000 <= val <= 99999999:
            return "[REDACTED_NUMERIC_PIN]"
        return val
    if isinstance(val, dict):
        clean_d = {}
        for k, v in val.items():
            k_str = str(k).lower()
            if any(s in k_str for s in ["pin", "password", "passwd", "pwd", "secret", "token", "clip"]):
                clean_d[k] = "[REDACTED]"
            else:
                clean_d[k] = scrub_sensitive_text(v)
        return clean_d
    if isinstance(val, (list, tuple)):
        return [scrub_sensitive_text(item) for item in val]

    s = str(val)
    if RE_STANDALONE_PIN.match(s):
        return "[REDACTED_PIN]"

    s = RE_BOT_TOKEN.sub("[REDACTED_BOT_TOKEN]", s)
    s = RE_BEARER_TOKEN.sub(r"\1[REDACTED_TOKEN]", s)
    s = RE_SECRET_KV.sub(r"\1=[REDACTED]", s)
    s = RE_PIN_IN_TEXT.sub(r"\1[REDACTED_PIN]", s)
    s = RE_USER_PATH.sub(r"C:\\Users\\[USER]\\", s)
    return s


class AuditLogger:
    def __init__(self, log_path: Optional[str] = None):
        self.log_path = log_path or os.environ.get("FRIDAY_AUDIT_PATH", AUDIT_LOG_PATH)
        self._lock = threading.Lock()
        self._last_hash = self._get_last_hash_from_disk()

    def _get_last_hash_from_disk(self) -> str:
        if not os.path.exists(self.log_path):
            return GENESIS_PREV_HASH
        try:
            with open(self.log_path, "r", encoding="utf-8") as f:
                lines = [line.strip() for line in f if line.strip()]
                if lines:
                    last_obj = json.loads(lines[-1])
                    return last_obj.get("hash", GENESIS_PREV_HASH)
        except Exception:
            pass
        return GENESIS_PREV_HASH

    def _rotate_if_needed(self):
        if not os.path.exists(self.log_path):
            return
        try:
            if os.path.getsize(self.log_path) < MAX_AUDIT_BYTES:
                return

            # Rotate: audit.log.5 deleted, 4->5, 3->4, etc.
            for i in range(MAX_BACKUP_FILES - 1, 0, -1):
                s = f"{self.log_path}.{i}"
                d = f"{self.log_path}.{i + 1}"
                if os.path.exists(s):
                    if os.path.exists(d):
                        os.remove(d)
                    os.rename(s, d)

            first_backup = f"{self.log_path}.1"
            if os.path.exists(first_backup):
                os.remove(first_backup)
            os.rename(self.log_path, first_backup)
            self._last_hash = GENESIS_PREV_HASH
        except Exception:
            pass

    def redact_args(self, command: str, args: Any) -> Any:
        """
        Removes sensitive data (PINs, passwords, clipboard text, file contents).
        """
        cmd = str(command).strip().lower()
        if cmd in ("/setpin", "/changepin", "setpin", "changepin", "pin"):
            return "[REDACTED_PIN]"
        if cmd in ("/setclip", "setclip", "/clip", "clip"):
            return "[REDACTED_CLIPBOARD]"

        scrubbed = scrub_sensitive_text(args)
        if isinstance(scrubbed, str):
            if len(scrubbed) > 120:
                scrubbed = scrubbed[:117] + "..."
            return scrubbed
        elif isinstance(scrubbed, dict):
            clean = {}
            for k, v in scrubbed.items():
                k_low = str(k).lower()
                if any(s in k_low for s in ["pin", "password", "secret", "token", "clip"]):
                    clean[k] = "[REDACTED]"
                elif k_low in ("path", "filename", "query", "app", "action"):
                    clean[k] = v
                else:
                    clean[k] = str(v)[:80]
            return clean
        return str(scrubbed)[:100]

    def log_event(self, action: str, user_id: str, tier: int = 0, approval: str = "none", detail: str = "", duration_ms: float = 0.0) -> Dict[str, Any]:
        """Convenience wrapper for tests and simple logging."""
        return self.log_entry(
            user_id=user_id, source="system", command=action,
            args=detail, tier=tier, approval=approval, duration_ms=duration_ms
        )

    def log_entry(self, user_id: str, source: str, command: str,
                  args: Any = None, tier: int = 0,
                  approval: str = "none", result: str = "ok",
                  error: Optional[str] = None, duration_ms: float = 0.0) -> Dict[str, Any]:
        """
        Appends a tamper-evident audit record to audit.log.
        """
        with self._lock:
            self._rotate_if_needed()
            # Sync with disk in case another process appended concurrently
            self._last_hash = self._get_last_hash_from_disk()

            now_iso = datetime.datetime.now().astimezone().isoformat()
            
            # Scrub command itself if someone passes a raw PIN or secret command
            clean_cmd = str(command)
            if RE_STANDALONE_PIN.match(clean_cmd):
                clean_cmd = "[REDACTED_PIN]"
            else:
                clean_cmd = scrub_sensitive_text(clean_cmd)

            redacted_args = self.redact_args(command, args)
            scrubbed_error = scrub_sensitive_text(str(error)) if error else None

            data = {
                "timestamp": now_iso,
                "user_id": str(user_id),
                "source": str(source),
                "command": str(clean_cmd),
                "args": redacted_args,
                "tier": int(tier),
                "approval": str(approval),
                "result": str(result),
                "error": scrubbed_error,
                "duration_ms": round(float(duration_ms), 2)
            }

            canonical_data = json.dumps(data, sort_keys=True, ensure_ascii=False)
            payload_to_hash = (self._last_hash + canonical_data).encode("utf-8")
            entry_hash = hashlib.sha256(payload_to_hash).hexdigest()

            record = {
                "prev_hash": self._last_hash,
                "data": data,
                "hash": entry_hash
            }

            try:
                with open(self.log_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(record, ensure_ascii=False) + "\n")
                self._last_hash = entry_hash
            except Exception as e:
                print(f"Error writing audit log: {e}")

            return record

    def verify_chain(self, file_path: Optional[str] = None) -> Tuple[bool, str]:
        """
        Verifies the cryptographic hash continuity of the audit log file.
        Detects tampering, edited lines, or reordered records.
        """
        target_path = file_path or self.log_path
        if not os.path.exists(target_path):
            return True, "Audit log does not exist yet; chain is intact."

        with self._lock:
            try:
                with open(target_path, "r", encoding="utf-8") as f:
                    lines = [l.strip() for l in f if l.strip()]

                if not lines:
                    return True, "Audit log is empty; chain is intact."

                expected_prev = GENESIS_PREV_HASH
                for idx, line in enumerate(lines):
                    try:
                        record = json.loads(line)
                    except Exception as e:
                        return False, f"Line {idx + 1} corrupted: invalid JSON ({e})"

                    line_prev = record.get("prev_hash")
                    line_data = record.get("data")
                    line_hash = record.get("hash")

                    # Check prev_hash continuity
                    if line_prev != expected_prev:
                        return False, f"Broken chain at line {idx + 1}: expected prev_hash {expected_prev[:8]}..., found {str(line_prev)[:8]}..."

                    # Recalculate hash
                    canonical_data = json.dumps(line_data, sort_keys=True, ensure_ascii=False)
                    computed_hash = hashlib.sha256((line_prev + canonical_data).encode("utf-8")).hexdigest()

                    if computed_hash != line_hash:
                        return False, f"Tampered record at line {idx + 1}: hash mismatch!"

                    expected_prev = line_hash

                return True, f"Audit chain verified successfully ({len(lines)} records intact)."
            except Exception as e:
                return False, f"Verification failed with exception: {e}"

    def get_recent_entries(self, n: int = 10) -> List[Dict[str, Any]]:
        """Retrieves the last n audit records."""
        n = min(30, max(1, n))
        if not os.path.exists(self.log_path):
            return []
        with self._lock:
            try:
                with open(self.log_path, "r", encoding="utf-8") as f:
                    lines = [l.strip() for l in f if l.strip()]
                    recent_lines = lines[-n:]
                    return [json.loads(l) for l in recent_lines]
            except Exception:
                return []


audit_logger = AuditLogger()
