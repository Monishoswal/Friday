"""
Unit tests for Milestone M2: Internal Safety Fixes & Log Hygiene.
Verifies:
1. Strict redaction in audit.py (PINs, bot tokens, passwords, bearer tokens, paths, error strings)
2. Tamper-evident hash chain integrity in audit.py
3. FRIDAY_AUDIT_PATH environment redirection
4. Laptop-side permission classification (READ_ONLY, REVERSIBLE_WRITE, DESTRUCTIVE_OR_EXTERNAL)
5. Telegram bridge regression verification (zero diff)
"""
import os
import sys
import json
import tempfile
import subprocess
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from audit import AuditLogger, scrub_sensitive_text
from permissions import ActionCategory, classify_action


def test_scrub_sensitive_patterns():
    # 1. Standalone PIN
    assert scrub_sensitive_text("1234") == "[REDACTED_PIN]"
    assert scrub_sensitive_text("98765432") == "[REDACTED_PIN]"

    # 2. Telegram Bot Token
    raw_token = "123456789:ABCdefGhIJKlmNoPQRsTUVwxyZ_1234567"
    scrubbed_token = scrub_sensitive_text(f"Connection failed to {raw_token}")
    assert raw_token not in scrubbed_token
    assert "[REDACTED_BOT_TOKEN]" in scrubbed_token

    # 3. Bearer Token
    raw_bearer = "Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.e30.t-IDcSemACt8x4iTMCda8Yhe3iZaWbvV5XKSTbuAn0M"
    scrubbed_bearer = scrub_sensitive_text(f"Auth: {raw_bearer}")
    assert "eyJhbGci" not in scrubbed_bearer
    assert "[REDACTED_TOKEN]" in scrubbed_bearer

    # 4. Secret key-value
    raw_kv = "api_key=sk-1234567890abcdef and password=SuperSecretPassword123"
    scrubbed_kv = scrub_sensitive_text(raw_kv)
    assert "sk-1234567890" not in scrubbed_kv
    assert "SuperSecretPassword123" not in scrubbed_kv
    assert "[REDACTED]" in scrubbed_kv

    # 5. User Personal Path
    user_path = r"C:\Users\JohnDoe\Documents\sensitive_file.txt"
    scrubbed_path = scrub_sensitive_text(user_path)
    assert "JohnDoe" not in scrubbed_path
    assert r"C:\Users\[USER]\Documents\sensitive_file.txt" == scrubbed_path


def test_audit_log_redaction_and_chain():
    with tempfile.TemporaryDirectory() as tmp_dir:
        log_path = os.path.join(tmp_dir, "test_audit.log")
        logger = AuditLogger(log_path=log_path)

        # Log entry with potential leaks in command, args, and error
        bot_tok = "987654321:XYZabcDefGhIJKlmNoPQRsTUVwxyZ_1234567"
        logger.log_entry(
            user_id="user_admin",
            source="console",
            command="1234",  # Raw PIN as command
            args={"password": "raw_pass", "query": f"find token {bot_tok}"},
            tier=1,
            result="error",
            error=f"Error sending token {bot_tok} to endpoint"
        )

        with open(log_path, "r", encoding="utf-8") as f:
            content = f.read()

        # Verify no leaks on disk
        assert "1234" not in content or "[REDACTED_PIN]" in content
        assert "raw_pass" not in content
        assert bot_tok not in content
        assert "[REDACTED_BOT_TOKEN]" in content

        # Verify cryptographic hash chain is completely intact
        ok, msg = logger.verify_chain()
        assert ok is True
        assert "verified successfully" in msg.lower()


def test_audit_tamper_detection():
    with tempfile.TemporaryDirectory() as tmp_dir:
        log_path = os.path.join(tmp_dir, "tamper_audit.log")
        logger = AuditLogger(log_path=log_path)

        logger.log_entry(user_id="u1", source="test", command="time", args="now")
        logger.log_entry(user_id="u2", source="test", command="status", args="check")

        ok, _ = logger.verify_chain()
        assert ok is True

        # Tamper with the file
        with open(log_path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        tampered_first = json.loads(lines[0])
        tampered_first["data"]["command"] = "malicious_edit"
        lines[0] = json.dumps(tampered_first) + "\n"

        with open(log_path, "w", encoding="utf-8") as f:
            f.writelines(lines)

        ok_tampered, tamper_msg = logger.verify_chain()
        assert ok_tampered is False
        assert "tampered" in tamper_msg.lower() or "broken" in tamper_msg.lower()


def test_permission_classification():
    # 1. DESTRUCTIVE_OR_EXTERNAL
    cat, desc = classify_action("SYSTEM_POWER", {"action": "SHUTDOWN", "delay": 10})
    assert cat == ActionCategory.DESTRUCTIVE_OR_EXTERNAL
    assert "shutdown" in desc.lower()

    cat, desc = classify_action("APP_CLOSE", {"app_query": "notepad"})
    assert cat == ActionCategory.DESTRUCTIVE_OR_EXTERNAL
    assert "notepad" in desc.lower()

    cat, desc = classify_action("DOWNLOAD", {"url": "https://example.com/file.zip"})
    assert cat == ActionCategory.DESTRUCTIVE_OR_EXTERNAL
    assert "download" in desc.lower()

    cat, desc = classify_action("FRIDAY_SHUTDOWN")
    assert cat == ActionCategory.DESTRUCTIVE_OR_EXTERNAL

    # 2. REVERSIBLE_WRITE
    cat, desc = classify_action("APP_LAUNCH", {"app_query": "spotify"})
    assert cat == ActionCategory.REVERSIBLE_WRITE
    assert "spotify" in desc.lower()

    cat, desc = classify_action("SPOTIFY_PLAY", {"query": "hans zimmer"})
    assert cat == ActionCategory.REVERSIBLE_WRITE

    cat, desc = classify_action("TIMER", {"minutes": 25})
    assert cat == ActionCategory.REVERSIBLE_WRITE
    assert "25m" in desc

    # 3. READ_ONLY
    cat, desc = classify_action("TIME")
    assert cat == ActionCategory.READ_ONLY

    cat, desc = classify_action("CHITCHAT")
    assert cat == ActionCategory.READ_ONLY

    cat, desc = classify_action("WEB_SEARCH", {"query": "weather today"})
    assert cat == ActionCategory.READ_ONLY


def test_telegram_bridge_remains_untouched():
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    assert res.returncode == 0, f"telegram_bridge.py has diff: {res.stdout}\n{res.stderr}"
