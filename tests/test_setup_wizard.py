"""
test_setup_wizard.py
Verifies zero personal secrets in source files and validates Setup Wizard key handling.
"""

import os
import sys
import tempfile
from unittest.mock import patch

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import setup_wizard


def test_no_hardcoded_personal_secrets_in_source():
    """Ensure personal Telegram IDs, bot tokens, and Groq keys are scrubbed from distributable source files."""
    files_to_check = [
        os.path.join(APP_DIR, "config.py"),
        os.path.join(APP_DIR, "config.example.json"),
        os.path.join(APP_DIR, "island.py"),
        os.path.join(APP_DIR, "telegram_extensions.py"),
    ]
    forbidden = ["6352973948", "9277913975:AAHWPt", "gsk_FbsQt"]
    for fpath in files_to_check:
        with open(fpath, "r", encoding="utf-8") as f:
            content = f.read()
        for secret in forbidden:
            assert secret not in content, f"Secret '{secret}' found in {fpath}!"


def test_validate_groq_key_and_telegram_token():
    os.environ["FRIDAY_TEST_MODE"] = "1"
    ok_g, _ = setup_wizard.validate_groq_key("bad_key")
    assert ok_g is False

    ok_g2, _ = setup_wizard.validate_groq_key("gsk_1234567890abcdefghij")
    assert ok_g2 is True

    ok_t, _ = setup_wizard.validate_telegram_token("not_a_token")
    assert ok_t is False

    ok_t2, _ = setup_wizard.validate_telegram_token("123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ12345")
    assert ok_t2 is True


def test_apply_setup_config_writes_user_keys_only():
    os.environ["FRIDAY_TEST_MODE"] = "1"
    saved_cfg = {}

    def fake_load():
        return {"groq_api_key": "", "telegram_bot_token": "", "telegram_allowed_user_id": ""}

    def fake_save(cfg):
        saved_cfg.update(cfg)

    with tempfile.TemporaryDirectory() as tmpdir:
        with patch.object(setup_wizard, "load_config", side_effect=fake_load), \
             patch.object(setup_wizard, "save_config", side_effect=fake_save), \
             patch.object(setup_wizard, "BASE_DIR", tmpdir):
            ok_bad, _ = setup_wizard.apply_setup_config("gsk_1234567890abcdefghij", "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ12345", "abc")
            assert ok_bad is False

            ok, _ = setup_wizard.apply_setup_config(
                "gsk_1234567890abcdefghij",
                "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ12345",
                "987654321"
            )
            assert ok is True
            assert saved_cfg["groq_api_key"] == "gsk_1234567890abcdefghij"
            assert saved_cfg["telegram_bot_token"] == "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ12345"
            assert saved_cfg["telegram_allowed_user_id"] == "987654321"

            env_content = open(os.path.join(tmpdir, ".env"), "r", encoding="utf-8").read()
            assert "GROQ_API_KEY=gsk_1234567890abcdefghij" in env_content
            assert "TELEGRAM_BOT_TOKEN=123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ12345" in env_content
            assert "TELEGRAM_ALLOWED_USER_ID=987654321" in env_content
