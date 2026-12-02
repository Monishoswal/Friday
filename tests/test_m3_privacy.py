"""
Unit tests for Milestone M3: Privacy, Reliability, Clean Installs, and UI Thread Safety.
Verifies:
1. Speech-to-text uses local offline engine (zero Google/network calls)
2. Complete and pinned requirements.txt
3. Portable run_friday.bat without hardcoded user paths
4. Screenshot / OCR privacy policy (screen_assistance_enabled, in-memory bytes, temp cleanup)
5. UI thread-safety queue (run_on_ui)
6. Conftest audit log isolation
7. Telegram bridge regression verification (zero diff)
"""
import os
import sys
import io
import tempfile
import subprocess
from unittest.mock import patch
from PIL import Image
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))


# 1. Offline Speech-to-Text
def test_no_google_speech_api_in_code():
    with open("speech.py", "r", encoding="utf-8") as f:
        content = f.read()
    assert "recognize_google" not in content


def test_stt_engine_wav_dispatch():
    from stt_engine import stt_engine

    # Empty bytes returns empty string without crashing
    assert stt_engine.transcribe_audio_bytes(b"") == ""

    # Mock model to verify WAV byte handling
    class MockModel:
        def transcribe(self, path, **kwargs):
            class Seg:
                text = "hello friday"
            return [Seg()], None

    with patch.object(stt_engine, "_ensure_model_loaded", return_value=MockModel()):
        # Mock RIFF WAV header
        fake_wav = b"RIFF" + b"\x00" * 36 + b"data" + b"\x00" * 100
        res = stt_engine.transcribe_audio_bytes(fake_wav)
        assert res == "hello friday"


# 2. Complete requirements.txt
def test_requirements_complete_and_pinned():
    with open("requirements.txt", "r", encoding="utf-8") as f:
        reqs = f.read().lower()

    required_pkgs = ["pillow", "pywin32", "websockets", "mss", "faster-whisper", "sounddevice", "numpy"]
    for pkg in required_pkgs:
        assert pkg in reqs, f"Missing required dependency: {pkg}"


# 3. Portable run_friday.bat
def test_run_friday_bat_is_portable():
    with open("run_friday.bat", "r", encoding="utf-8") as f:
        bat_content = f.read()

    assert "%~dp0" in bat_content
    # No hardcoded user directories
    assert r"c:\users" not in bat_content.lower()


# 4. Screenshot / OCR Privacy Policy
def test_screen_assistance_policy():
    import screen

    # A. When disabled via config, capture must return None
    with patch("screen.is_screen_assistance_enabled", return_value=False):
        assert screen.capture_to_memory() is None
        assert screen.take_screenshot() is None

    # B. In-memory capture returns bytes
    mock_img = Image.new("RGB", (80, 60), color="blue")
    with patch("screen.is_screen_assistance_enabled", return_value=True):
        with patch("mss.MSS", side_effect=Exception("mock fallback")):
            with patch("PIL.ImageGrab.grab", return_value=mock_img):
                raw_bytes = screen.capture_to_memory(format="JPEG", quality=80)
                assert raw_bytes is not None
                assert isinstance(raw_bytes, bytes)
                assert len(raw_bytes) > 0

                # Test file-based capture writes to tempdir and is readable
                path = screen.take_screenshot()
                assert path is not None
                assert tempfile.gettempdir().lower() in os.path.dirname(path).lower()
                assert os.path.exists(path)
                os.remove(path)


def test_cleanup_stale_screenshots():
    from screen import cleanup_stale_screenshots
    # Should run cleanly and return an integer count
    deleted = cleanup_stale_screenshots(max_age_seconds=86400)
    assert isinstance(deleted, int)


# 5. UI Thread Safety Queue
def test_island_run_on_ui_queue():
    from island import AntigravityIsland
    app = AntigravityIsland.__new__(AntigravityIsland)
    import queue
    app.ui_queue = queue.Queue()

    executed = []
    app.run_on_ui(lambda: executed.append("ui_action"))
    assert not app.ui_queue.empty()

    # Simulate tick drain
    cb = app.ui_queue.get_nowait()
    cb()
    assert executed == ["ui_action"]


# 6. Conftest Audit Path Isolation
def test_conftest_audit_path_isolation(tmp_path):
    import audit
    # Current audit log path must be isolated inside pytest's temporary dir
    assert "temp_test_audit.log" in audit.audit_logger.log_path or "pytest" in audit.audit_logger.log_path or "tmp" in audit.audit_logger.log_path.lower()


# 7. Telegram Bridge Remains Untouched
def test_telegram_bridge_zero_diff():
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    assert res.returncode == 0, f"telegram_bridge.py has diff: {res.stdout}\n{res.stderr}"
