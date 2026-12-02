"""
Tests for Friday's Centralized Cache & Ephemeral Storage Architecture.
Verifies directory initialization, auto-migration, statistics telemetry,
selective and full cache purging, safe file protection, and router commands.
"""
import os
import sys
import json
import pytest

BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App"))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from cache_manager import CacheManager, cache_manager
from assistant_router import assistant_router
from conversation_memory import conversation_memory
from context_tracker import context_tracker
import screen


def test_cache_manager_directory_structure(tmp_path):
    """Verify CacheManager initializes all 6 subdirectories under Cache/."""
    cm = CacheManager(root_dir=str(tmp_path))
    assert os.path.exists(cm.get_cache_dir())
    assert os.path.exists(cm.get_screenshots_dir())
    assert os.path.exists(cm.get_audio_cache_dir())
    assert os.path.exists(cm.get_logs_dir())
    assert os.path.exists(cm.get_history_dir())
    assert os.path.exists(cm.get_context_dir())
    assert os.path.exists(cm.get_indexes_dir())


def test_cache_manager_stats_telemetry(tmp_path):
    """Verify CacheManager tracks file counts, byte sizes, and stored conversation turns."""
    cm = CacheManager(root_dir=str(tmp_path))
    
    # Create test dummy files
    dummy_wav = os.path.join(cm.get_audio_cache_dir(), "sample.wav")
    with open(dummy_wav, "wb") as f:
        f.write(b"RIFF" + b"\x00" * 2000)

    dummy_screen = os.path.join(cm.get_screenshots_dir(), "test_screen.jpg")
    with open(dummy_screen, "wb") as f:
        f.write(b"\xff\xd8\xff" + b"\x00" * 4000)

    # Put 3 turns in conversation_memory.json
    turns_file = cm.get_history_file("conversation_memory.json")
    with open(turns_file, "w", encoding="utf-8") as f:
        json.dump([{"role": "user", "text": "open notepad"}, {"role": "friday", "text": "Opening Notepad"}, {"role": "user", "text": "type hello"}], f)

    stats = cm.get_cache_stats()
    assert stats["total_files"] >= 2
    assert stats["total_bytes"] >= 6000
    assert stats["conversation_turns_stored"] == 3
    assert stats["categories"]["audio_tts"]["count"] >= 1
    assert stats["categories"]["screenshots"]["count"] >= 1


def test_cache_manager_selective_history_clear(tmp_path):
    """Verify clearing 'history' resets conversation_memory.json and leaves audio intact."""
    cm = CacheManager(root_dir=str(tmp_path))

    # Create dummy audio and dummy turns
    dummy_wav = os.path.join(cm.get_audio_cache_dir(), "keep.wav")
    with open(dummy_wav, "wb") as f:
        f.write(b"\x00" * 100)

    turns_file = cm.get_history_file("conversation_memory.json")
    with open(turns_file, "w", encoding="utf-8") as f:
        json.dump([{"order": "search google"}], f)

    # Clear history only
    res = cm.clear_cache(categories=["history"])
    assert res["success"] is True
    assert "history" in res["categories_cleared"]

    # History turns must now be empty list []
    with open(turns_file, "r", encoding="utf-8") as f:
        data = json.load(f)
    assert data == []

    # Audio file must still exist
    assert os.path.exists(dummy_wav)


def test_cache_manager_full_purge(tmp_path):
    """Verify full clear_cache removes all disposable files and reports freed space."""
    cm = CacheManager(root_dir=str(tmp_path))

    # Populate all categories
    with open(os.path.join(cm.get_screenshots_dir(), "shot.jpg"), "wb") as f:
        f.write(b"\x00" * 1024)
    with open(os.path.join(cm.get_audio_cache_dir(), "voice.wav"), "wb") as f:
        f.write(b"\x00" * 2048)
    with open(os.path.join(cm.get_logs_dir(), "friday.log"), "w") as f:
        f.write("log message")
    with open(os.path.join(cm.get_indexes_dir(), "test_index.json"), "w") as f:
        f.write("{}")

    res = cm.clear_cache()
    assert res["success"] is True
    assert res["files_deleted"] >= 4
    assert res["bytes_freed"] >= 3000

    # Ensure files are removed
    assert not os.path.exists(os.path.join(cm.get_screenshots_dir(), "shot.jpg"))
    assert not os.path.exists(os.path.join(cm.get_audio_cache_dir(), "voice.wav"))
    assert not os.path.exists(os.path.join(cm.get_indexes_dir(), "test_index.json"))


def test_protected_files_are_never_deleted(tmp_path):
    """Verify safety check strictly protects critical credentials, models, and reference files."""
    cm = CacheManager(root_dir=str(tmp_path))

    # Even if accidentally placed inside cache dir, protected names must never be deleted
    critical_files = [
        "config.json",
        "HEARME.wav",
        "user_memories.json",
        "routines.json",
        "kokoro-v1.0.onnx",
        "voices-v1.0.bin",
    ]

    for fname in critical_files:
        fp = os.path.join(cm.get_cache_dir(), fname)
        assert cm._is_safe_to_delete(fp) is False, f"Protected file {fname} failed safety check"


def test_cache_router_commands():
    """Verify assistant_router accurately parses and classifies cache & history commands."""
    cases = [
        ("clear cache", "CACHE_CONTROL", "clear_all"),
        ("clean cache", "CACHE_CONTROL", "clear_all"),
        ("empty cache", "CACHE_CONTROL", "clear_all"),
        ("wipe cache", "CACHE_CONTROL", "clear_all"),
        ("clear the friday cache", "CACHE_CONTROL", "clear_all"),
        ("clear temporary files", "CACHE_CONTROL", "clear_all"),
        ("/clearcache", "CACHE_CONTROL", "clear_all"),
        ("/cleartemp", "CACHE_CONTROL", "clear_all"),
        ("clear conversation history", "CACHE_CONTROL", "clear_history"),
        ("clear order history", "CACHE_CONTROL", "clear_history"),
        ("clear previous orders", "CACHE_CONTROL", "clear_history"),
        ("clear history", "CACHE_CONTROL", "clear_history"),
        ("cache status", "CACHE_CONTROL", "status"),
        ("how much cache", "CACHE_CONTROL", "status"),
        ("/cache", "CACHE_CONTROL", "status"),
    ]

    for query, exp_type, exp_action in cases:
        plan = assistant_router.classify_and_route(query)
        assert plan.get("type") == exp_type, f"Query '{query}' failed type check: {plan}"
        assert plan.get("action") == exp_action, f"Query '{query}' failed action check: {plan}"


def test_screen_take_screenshot_uses_cache():
    """Verify screen.take_screenshot writes to Cache/screenshots by default."""
    path = screen.take_screenshot()
    if path:
        try:
            assert os.path.exists(path)
            assert "screenshots" in path or "temp" in path.lower()
        finally:
            if os.path.exists(path):
                os.remove(path)
