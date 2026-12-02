"""
Unit tests for Milestone M5: Command Palette, Clipboard 2.0, and Task Coordinator.
Verifies:
1. Command Palette registry, deterministic filtering, and destructive flags
2. Clipboard 2.0 type tagging, secret filtering, and SQLite FTS5 search
3. Task Coordinator bounded queue, deduplication, cancellation, and crash recovery
4. Telegram bridge zero diff
"""
import os
import sys
import time
import tempfile
import subprocess
from unittest.mock import patch
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from palette import CommandPalette, STATIC_COMMANDS
from clipboard_manager import detect_tag, is_secret_like, ClipboardHistoryStore
from task_coordinator import TaskCoordinator, TaskState


# 1. Command Palette Tests
def test_palette_registry_and_filtering():
    pal = CommandPalette()
    all_cmds = pal.get_all_commands()
    assert len(all_cmds) >= len(STATIC_COMMANDS)

    # Filter for "timer"
    matches = pal.filter_commands("timer")
    assert any("timer" in c.title.lower() for c in matches)

    # Verify destructive flags
    shutdown_cmd = next(c for c in STATIC_COMMANDS if c.cmd_id == "sys_shutdown")
    assert shutdown_cmd.is_destructive is True

    lock_cmd = next(c for c in STATIC_COMMANDS if c.cmd_id == "sys_lock")
    assert lock_cmd.is_destructive is False


# 2. Clipboard 2.0 Tests
def test_clipboard_tagging():
    assert detect_tag("https://github.com/trending") == "URL"
    assert detect_tag("contact@example.com") == "EMAIL"
    assert detect_tag("+1 (555) 019-2834") == "PHONE"
    assert detect_tag('{"key": "value", "count": 42}') == "JSON"
    assert detect_tag("Traceback (most recent call last):\n  File 'test.py', line 1") == "STACK_TRACE"
    assert detect_tag("def calculate_total(items: list) -> float:\n    return sum(items)") == "CODE"
    assert detect_tag("Hello this is plain text note.") == "TEXT"


def test_clipboard_secret_filter():
    assert is_secret_like("ghp_1234567890abcdefghijklmnopqrstuvwxyz") is True
    assert is_secret_like("sk-abcdefghijklmnopqrstuvwxyz123456") is True
    assert is_secret_like("password=MySuperSecretPassword123!") is True
    assert is_secret_like("123456") is True  # PIN
    assert is_secret_like("Just a normal shopping list: apples, milk, bread") is False


def test_clipboard_sqlite_fts5_history(tmp_path):
    db_file = str(tmp_path / "test_clipboard.db")
    store = ClipboardHistoryStore(db_path=db_file)

    with patch("clipboard_manager.load_config", return_value={"clipboard_history_enabled": True, "clipboard_history_limit": 50}):
        # Add items
        id1 = store.add("First important python code: def hello(): pass", "CODE")
        id2 = store.add("Second note about shopping and apples", "TEXT")
        assert id1 is not None
        assert id2 is not None

        # Search via FTS5
        results = store.search("python")
        assert len(results) >= 1
        assert "python" in results[0]["text"].lower()

        # Deduplication test
        id1_dup = store.add("First important python code: def hello(): pass", "CODE")
        assert id1_dup == id1

        # Pin / Unpin
        assert store.pin_item(id1) is True
        pinned = store.get_recent(limit=10)
        assert any(item["id"] == id1 and item["is_pinned"] == 1 for item in pinned)

        # Clear unpinned
        cleared = store.clear(keep_pinned=True)
        assert cleared >= 1
        remaining = store.get_recent(limit=10)
        assert len(remaining) == 1
        assert remaining[0]["id"] == id1


# 3. Task Coordinator Tests
def test_task_coordinator_lifecycle_and_dedup(tmp_path):
    hist_file = str(tmp_path / "test_tasks.json")
    coordinator = TaskCoordinator(history_file=hist_file)

    executed = []
    ok, msg, task_id = coordinator.submit_task(
        action="test_action",
        category="reversible write",
        execute_fn=lambda: executed.append("run"),
        summary="Test task execution"
    )
    assert ok is True
    assert task_id is not None

    # Immediate duplicate submit within 2s should be blocked
    ok_dup, msg_dup, _ = coordinator.submit_task(
        action="test_action",
        category="reversible write",
        execute_fn=lambda: executed.append("run2"),
        summary="Test task execution"
    )
    assert ok_dup is False
    assert "duplicate" in msg_dup.lower()

    # Wait for execution
    for _ in range(20):
        if len(executed) > 0:
            break
        time.sleep(0.05)

    assert executed == ["run"]


def test_task_coordinator_cancellation(tmp_path):
    hist_file = str(tmp_path / "test_cancel.json")
    coordinator = TaskCoordinator(history_file=hist_file)

    def slow_task():
        time.sleep(1.0)

    # Fill queue
    with patch("task_coordinator.load_config", return_value={"task_queue_limit": 5}):
        for i in range(3):
            coordinator.submit_task(
                action=f"task_{i}",
                category="read-only",
                execute_fn=slow_task,
                summary=f"Task {i}"
            )

    cancelled = coordinator.cancel_all()
    assert cancelled >= 1


def test_task_coordinator_crash_recovery(tmp_path):
    hist_file = str(tmp_path / "test_crash.json")
    # Simulate unfinished tasks from previous crash
    import json
    unf = [
        {"task_id": "c1", "action": "send_file", "category": "destructive", "state": "RUNNING", "created_at": time.time(), "summary": "Unfinished send"}
    ]
    with open(hist_file, "w", encoding="utf-8") as f:
        json.dump(unf, f)

    coordinator = TaskCoordinator(history_file=hist_file)
    interrupted = coordinator.get_interrupted_tasks()
    assert len(interrupted) == 1
    assert interrupted[0]["task_id"] == "c1"
    assert interrupted[0]["state"] == TaskState.INTERRUPTED.value


# 4. Telegram Bridge Zero Diff Verification
def test_telegram_bridge_remains_untouched():
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    assert res.returncode == 0, f"telegram_bridge.py has diff: {res.stdout}\n{res.stderr}"
