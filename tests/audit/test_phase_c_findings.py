import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
import pytest

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "App"
if str(APP_DIR) not in sys.path:
    sys.path.insert(0, str(APP_DIR))


def test_f001_negative_phrases_do_not_trigger_destructive_actions():
    from assistant_router import assistant_router
    with patch("groq_client.groq_client.is_enabled", return_value=False):
        assert assistant_router.classify_and_route("what the hell is going on").get("type") != "FRIDAY_SHUTDOWN"
        assert assistant_router.classify_and_route("shutdown is a Windows command").get("type") != "FRIDAY_SHUTDOWN"
        assert assistant_router.classify_and_route("shut down google chrome").get("type") != "FRIDAY_SHUTDOWN"
        assert assistant_router.classify_and_route("the server went into sleep mode in the story").get("type") != "FRIDAY_SLEEP"
        assert assistant_router.classify_and_route("maximize your potential").get("type") != "WINDOW_STATE"


def test_f006_audit_logger_multi_instance_chain_integrity():
    from audit import AuditLogger
    with tempfile.TemporaryDirectory() as td:
        log_p = str(Path(td) / "audit_test.jsonl")
        a1 = AuditLogger(log_path=log_p)
        a2 = AuditLogger(log_path=log_p)
        a1.log_event("act1", "u1", detail="first")
        a2.log_event("act2", "u1", detail="second")
        a1.log_event("act3", "u1", detail="third")
        ok, msg = a1.verify_chain()
        assert ok, msg


def test_f007_clipboard_is_secret_like_blocks_secrets():
    from clipboard_manager import is_secret_like
    assert is_secret_like("gsk_abcdefghijklmnopqrstuvwxyz123456")
    assert is_secret_like("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0In0.sig")
    assert is_secret_like("password=MySecretValue123")
    assert is_secret_like("123456")
    assert not is_secret_like("https://example.com/docs/getting-started")


def test_f008_no_shell_true_or_os_system_in_fixed_modules():
    for fname in ("mirror_assistant.py", "setup_telegram.py", "spotify_controller.py"):
        src = (APP_DIR / fname).read_text(encoding="utf-8")
        assert "shell=True" not in src, f"shell=True still in {fname}"
        assert "os.system(" not in src, f"os.system still in {fname}"


def test_f003_hotkey_config_key_consistency():
    import config
    island_src = (APP_DIR / "island.py").read_text(encoding="utf-8")
    assert "hotkey_toggle_visibility" not in island_src
    assert "hotkey_toggle" in config.DEFAULT_CONFIG


def test_f004_short_media_and_volume_commands():
    from assistant_router import assistant_router
    with patch("groq_client.groq_client.is_enabled", return_value=False):
        assert assistant_router.classify_and_route("Pause the music").get("type") == "SPOTIFY_CONTROL"
        assert assistant_router.classify_and_route("resume").get("type") == "SPOTIFY_CONTROL"
        assert assistant_router.classify_and_route("continue playing").get("type") == "SPOTIFY_CONTROL"
        assert assistant_router.classify_and_route("volume 50 percent").get("type") == "VOLUME_SET"
        assert assistant_router.classify_and_route("vol 50").get("type") == "VOLUME_SET"
        assert assistant_router.classify_and_route("turn volume up").get("type") == "VOLUME_CHANGE"
        assert assistant_router.classify_and_route("turn it down a bit").get("type") == "VOLUME_CHANGE"


def test_f009_speech_is_offline_first_and_tts_chunks_sentences():
    speech_src = (APP_DIR / "speech.py").read_text(encoding="utf-8")
    assert "recognize_google" not in speech_src
    assert "adjust_for_ambient_noise" not in speech_src
    assert "stt_engine.transcribe_numpy" in speech_src

    from voice_cloner import voice_cloner
    sample = "First sentence is ready right away for playback without any delay. Second sentence continues with helpful details about your desktop task and status. Third sentence wraps up nicely for you, Sir."
    chunks = voice_cloner._split_into_chunks(sample, max_chars=180)
    assert len(chunks) >= 2
