"""
Unit tests for Milestone M7: App Awareness and Desktop Automation
1. App awareness settings (disable switch & exclude list)
2. Window title redaction unless approved
3. App awareness listener registration & quiet change dispatch
4. Verified automation step execution with bounded timeouts & cancel checks
5. Structured AutomationResult record (status, verification, duration, error categorization)
6. Step sequences halting on first failure with accurate progress reporting
7. Safe file delete via Send2Trash (Recycle Bin)
8. Automated backup before overwrite & atomic file replacement
9. Reversible rename/move and undo restoration
10. Honest handling of irreversible actions
11. Telegram bridge zero-diff regression check
"""
import os
import sys
import time
import subprocess
import pytest

from app_awareness import AppAwareness
from window_automator import (
    execute_automation_step, execute_step_sequence, AutomationResult
)
from undo_manager import UndoManager


# ---------------- 1. App Awareness Tests ----------------

def test_app_awareness_disabled_and_exclude(monkeypatch):
    """When disabled or on excluded apps, foreground sampling returns None."""
    awareness = AppAwareness()

    # Disabled
    monkeypatch.setattr("app_awareness.load_config", lambda: {
        "app_awareness_enabled": False,
        "app_awareness_exclude": ["lockapp.exe"]
    })
    assert awareness.is_enabled() is False
    assert awareness.sample_foreground() is None

    # Excluded process
    monkeypatch.setattr("app_awareness.load_config", lambda: {
        "app_awareness_enabled": True,
        "app_awareness_exclude": ["test_excluded.exe"],
        "app_awareness_store_titles": False
    })
    # Mock Win32 foreground query
    monkeypatch.setattr("app_awareness.win32gui.GetForegroundWindow", lambda: 12345)
    monkeypatch.setattr("app_awareness.win32process.GetWindowThreadProcessId", lambda hwnd: (0, 999))
    monkeypatch.setattr("app_awareness.psutil.Process", lambda pid: type("Proc", (), {"name": lambda self: "test_excluded.exe"})())

    assert awareness.sample_foreground() is None


def test_window_title_redaction_unless_approved(monkeypatch):
    """Window titles must be redacted as [Redacted Title] unless explicitly authorized."""
    awareness = AppAwareness()

    monkeypatch.setattr("app_awareness.win32gui.GetForegroundWindow", lambda: 12345)
    monkeypatch.setattr("app_awareness.win32process.GetWindowThreadProcessId", lambda hwnd: (0, 999))
    monkeypatch.setattr("app_awareness.psutil.Process", lambda pid: type("Proc", (), {"name": lambda self: "editor.exe"})())
    monkeypatch.setattr("app_awareness.win32gui.GetClassName", lambda hwnd: "EditorWindow")
    monkeypatch.setattr("app_awareness.win32gui.GetWindowText", lambda hwnd: "Private Confidential File.txt - Editor")

    # Case A: Title storage disabled (default)
    monkeypatch.setattr("app_awareness.load_config", lambda: {
        "app_awareness_enabled": True,
        "app_awareness_exclude": [],
        "app_awareness_store_titles": False
    })
    info_redacted = awareness.sample_foreground()
    assert info_redacted is not None
    assert info_redacted["process_name"] == "editor.exe"
    assert info_redacted["title"] == "[Redacted Title]"

    # Case B: Title storage approved
    monkeypatch.setattr("app_awareness.load_config", lambda: {
        "app_awareness_enabled": True,
        "app_awareness_exclude": [],
        "app_awareness_store_titles": True
    })
    info_approved = awareness.sample_foreground()
    assert info_approved is not None
    assert info_approved["title"] == "Private Confidential File.txt - Editor"


def test_app_awareness_listeners_quiet_dispatch(monkeypatch):
    """Registers listeners and verifies quiet change callbacks."""
    awareness = AppAwareness()
    dispatched = []

    def _listener(info):
        dispatched.append(info)

    awareness.register_listener(_listener)

    # Simulate app poll
    monkeypatch.setattr(awareness, "sample_foreground", lambda: {
        "process_name": "chrome.exe",
        "pid": 555,
        "class_name": "Chrome_WidgetWin_1",
        "title": "[Redacted Title]",
        "hwnd": 777,
        "timestamp": time.time()
    })

    awareness.poll_once()
    assert len(dispatched) == 1
    assert dispatched[0]["process_name"] == "chrome.exe"

    # Second poll with same hwnd and process does not re-dispatch
    awareness.poll_once()
    assert len(dispatched) == 1

    # Unregister listener
    awareness.unregister_listener(_listener)
    monkeypatch.setattr(awareness, "sample_foreground", lambda: {
        "process_name": "code.exe",
        "pid": 666,
        "class_name": "VSCode",
        "title": "[Redacted Title]",
        "hwnd": 888,
        "timestamp": time.time()
    })
    awareness.poll_once()
    assert len(dispatched) == 1  # Not called after unregister


# ---------------- 2. Desktop Automation Execution Tests ----------------

def test_automation_step_execution_and_result_record():
    """Verified automation step returns structured AutomationResult with correct status."""
    # 1. Success with verification
    res_ok = execute_automation_step(
        action_name="type_text",
        action_fn=lambda: True,
        verify_fn=lambda: True,
        verification_method="control_state"
    )
    assert res_ok.status == "SUCCESS"
    assert res_ok.error_category is None
    assert res_ok.verification_method == "control_state"
    assert res_ok.duration_ms >= 0

    # 2. Action failure
    res_act_fail = execute_automation_step(
        action_name="click_button",
        action_fn=lambda: False,
        verify_fn=lambda: True
    )
    assert res_act_fail.status == "FAILED"
    assert res_act_fail.error_category == "ACTION_FAILED"

    # 3. Verification failure
    res_ver_fail = execute_automation_step(
        action_name="open_menu",
        action_fn=lambda: True,
        verify_fn=lambda: False
    )
    assert res_ver_fail.status == "FAILED"
    assert res_ver_fail.error_category == "VERIFICATION_FAILED"

    # 4. Cancelled step
    res_cancel = execute_automation_step(
        action_name="slow_task",
        action_fn=lambda: True,
        verify_fn=lambda: True,
        is_cancelled_fn=lambda: True
    )
    assert res_cancel.status == "CANCELLED"
    assert res_cancel.error_category == "CANCELLED"


def test_multi_step_sequence_halts_on_failure():
    """Sequences must halt immediately when any step fails and report what completed."""
    execution_log = []

    steps = [
        {
            "action_name": "step_1_focus",
            "action_fn": lambda: (execution_log.append("step_1") or True),
            "verify_fn": lambda: True
        },
        {
            "action_name": "step_2_submit",
            "action_fn": lambda: (execution_log.append("step_2") or False),  # Action fails
            "verify_fn": lambda: True
        },
        {
            "action_name": "step_3_finish",
            "action_fn": lambda: (execution_log.append("step_3") or True),
            "verify_fn": lambda: True
        }
    ]

    ok, results = execute_step_sequence(steps)
    assert ok is False
    assert len(results) == 2
    assert results[0].status == "SUCCESS"
    assert results[1].status == "FAILED"
    assert "step_3" not in execution_log


# ---------------- 3. Safe Undo & Recovery Tests ----------------

def test_safe_delete_routes_to_recycle_bin(tmp_path):
    """File delete uses Send2Trash to move file to Windows Recycle Bin."""
    mgr = UndoManager()
    f = tmp_path / "scratch_delete.txt"
    f.write_text("Disposable text", encoding="utf-8")
    assert f.exists()

    ok, msg = mgr.safe_delete_file(str(f))
    assert ok is True
    assert not f.exists()
    assert "Recycle Bin" in msg
    assert len(mgr._history) == 1
    assert mgr._history[0]["action"] == "FILE_TRASH"


def test_backup_before_overwrite_and_atomic_replace(tmp_path):
    """Automated backup before overwrite and atomic file replacement."""
    mgr = UndoManager()
    target_file = tmp_path / "document.txt"
    target_file.write_text("Version 1.0 Content", encoding="utf-8")

    # 1. Create backup
    bak_path = mgr.backup_before_overwrite(str(target_file))
    assert bak_path is not None
    assert os.path.exists(bak_path)
    with open(bak_path, "r", encoding="utf-8") as bf:
        assert bf.read() == "Version 1.0 Content"

    # 2. Atomic write Version 2.0
    write_ok = mgr.atomic_write_file(str(target_file), "Version 2.0 Content")
    assert write_ok is True
    with open(target_file, "r", encoding="utf-8") as f:
        assert f.read() == "Version 2.0 Content"


def test_reversible_rename_and_undo(tmp_path):
    """File renames can be cleanly undone using recorded metadata."""
    mgr = UndoManager()
    old_file = tmp_path / "data_old.txt"
    new_file = tmp_path / "data_new.txt"
    old_file.write_text("My Data", encoding="utf-8")

    # Rename
    ok, _ = mgr.safe_rename(str(old_file), str(new_file))
    assert ok is True
    assert not old_file.exists()
    assert new_file.exists()

    # Undo rename
    undo_ok, undo_msg = mgr.undo_last()
    assert undo_ok is True
    assert old_file.exists()
    assert not new_file.exists()
    assert "restored" in undo_msg.lower()


def test_honest_irreversible_actions():
    """States honestly when an action cannot be undone automatically."""
    mgr = UndoManager()

    # Form submits, shutdown, purchase are irreversible
    assert mgr.is_action_reversible("form_submit") is False
    assert mgr.is_action_reversible("shutdown") is False
    assert mgr.is_action_reversible("purchase") is False

    mgr.record_irreversible_action("PURCHASE", "cart_item_123")
    ok, msg = mgr.undo_last()
    assert ok is False
    assert "cannot be undone automatically" in msg


def test_telegram_bridge_untouched():
    """Telegram bridge must have exactly zero git diff across all milestones."""
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    assert res.returncode == 0, f"telegram_bridge.py was modified: {res.stdout}"
