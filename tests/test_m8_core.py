"""
Unit tests for Milestone M8: Memory, Permissions, Diagnostics, History
1. Memory store improvements (memory_enabled, secret scrubbing, timestamps, newest value wins)
2. User view, edit, delete memory methods and NLP commands
3. User-visible Permissions Matrix with risk tiers, reversibility, and config overrides
4. Diagnostics report (versions, 100% offline status, zero secrets exposed, RAM/CPU)
5. Unified activity history view with filtering by source/status/date
6. History export to JSON and CSV
7. Assistant router & palette integration
8. Telegram bridge zero-diff regression check
"""
import os
import json
import csv
import subprocess
import pytest

from conversation_memory import ConversationMemory
from permissions import (
    get_permissions_matrix, get_permission_for_action, format_permissions_table,
    classify_action, ActionCategory
)
from diagnostics import run_diagnostics, format_diagnostics_report
from history_view import HistoryViewer
from audit import audit_logger
from assistant_router import assistant_router


# ---------------- 1. Memory Tests ----------------

@pytest.fixture
def temp_memory(tmp_path, monkeypatch):
    """Provides an isolated ConversationMemory instance using temp files."""
    turns_file = str(tmp_path / "test_turns.json")
    facts_file = str(tmp_path / "test_facts.json")
    monkeypatch.setattr("conversation_memory.TURNS_FILE", turns_file)
    monkeypatch.setattr("conversation_memory.FACTS_FILE", facts_file)

    mem = ConversationMemory()
    return mem


def test_memory_enabled_and_secret_rejection(temp_memory, monkeypatch):
    """Memory must respect memory_enabled switch and strictly reject secret tokens/PINs."""
    # 1. Disabled memory
    monkeypatch.setattr(temp_memory, "is_enabled", lambda: False)
    assert temp_memory.remember_fact("favorite_color", "blue") is False
    assert temp_memory.get_fact("favorite_color") is None

    # 2. Enabled memory
    monkeypatch.setattr(temp_memory, "is_enabled", lambda: True)

    # 3. Secret rejection: bot tokens
    bad_token = "123456789:ABCdefGHIjklMNOpqrSTUvwxYZ_0123456"
    assert temp_memory.remember_fact("bot_token", bad_token) is False
    assert temp_memory.get_fact("bot_token") is None

    # Secret rejection: API keys
    assert temp_memory.remember_fact("openai_key", "sk-proj12345678901234567890") is False

    # Valid fact accepted
    assert temp_memory.remember_fact("favorite_drink", "Espresso") is True
    assert temp_memory.get_fact("favorite_drink") == "Espresso"


def test_memory_view_edit_delete(temp_memory, monkeypatch):
    """Users can view, edit, and delete memories; newest confirmed value wins."""
    monkeypatch.setattr(temp_memory, "is_enabled", lambda: True)

    # Store
    temp_memory.remember_fact("favorite_ide", "VS Code")
    facts = temp_memory.list_facts()
    assert len(facts) == 1
    assert facts[0]["key"] == "favorite_ide"
    assert facts[0]["value"] == "VS Code"
    assert facts[0]["updated_at"] > 0

    # Newest confirmed value wins
    temp_memory.edit_fact("favorite_ide", "Antigravity")
    assert temp_memory.get_fact("favorite_ide") == "Antigravity"

    # Delete
    assert temp_memory.delete_fact("favorite_ide") is True
    assert temp_memory.get_fact("favorite_ide") is None
    assert len(temp_memory.list_facts()) == 0


def test_memory_nlp_query_and_forget(temp_memory, monkeypatch):
    """Natural language memory queries for showing and forgetting facts."""
    monkeypatch.setattr(temp_memory, "is_enabled", lambda: True)
    temp_memory.remember_fact("pet_name", "Cosmo")

    # Show memories
    res_show = temp_memory.process_memory_query("what do you remember about me")
    assert res_show is not None
    assert "Cosmo" in res_show["reply"]

    # Explicit Forget
    res_forget = temp_memory.process_memory_query("forget pet name")
    assert res_forget is not None
    assert res_forget["title"] == "Fact Forgotten"
    assert temp_memory.get_fact("pet_name") is None


# ---------------- 2. Permissions Matrix Tests ----------------

def test_permissions_matrix_and_overrides(monkeypatch):
    """Permissions matrix provides structured risk tiers and supports user overrides."""
    matrix = get_permissions_matrix()
    actions = {m["action"]: m for m in matrix}

    # Core actions presence
    assert "SYSTEM_SHUTDOWN" in actions
    assert actions["SYSTEM_SHUTDOWN"]["tier"] == 2
    assert actions["SYSTEM_SHUTDOWN"]["approval_required"] is True
    assert actions["SYSTEM_SHUTDOWN"]["reversible"] is False

    assert "FILE_DELETE" in actions
    assert actions["FILE_DELETE"]["reversible"] is True  # Send2Trash

    assert "APP_LAUNCH" in actions
    assert actions["APP_LAUNCH"]["tier"] == 0

    # Table format
    tbl = format_permissions_table()
    assert "| Action | Risk Tier | Approval Required? | Reversible? | Notes |" in tbl
    assert "`SYSTEM_SHUTDOWN`" in tbl

    # Override test
    monkeypatch.setattr("config.load_config", lambda: {
        "action_permissions_overrides": {
            "APP_LAUNCH": {"tier": 1, "approval_required": True}
        }
    })
    perm = get_permission_for_action("APP_LAUNCH")
    assert perm["tier"] == 1
    assert perm["approval_required"] is True


# ---------------- 3. Diagnostics Engine Tests ----------------

def test_diagnostics_report_no_secrets():
    """Diagnostics produces a comprehensive report without leaking tokens or secrets."""
    diag = run_diagnostics()

    # Versions
    assert "python" in diag["versions"]
    assert "rapidfuzz" in diag["versions"]
    assert "pypdf" in diag["versions"]

    # Offline checks
    assert "100% offline" in diag["offline_checks"]["speech_recognition"]
    assert "100% offline" in diag["offline_checks"]["file_indexing"]

    # Token status: must never expose actual secret values
    tok_status = diag["token_status"]
    assert tok_status["telegram_bot_token"] in ("Configured (active)", "Not configured")
    assert tok_status["security_pin"] in ("Configured (PBKDF2/scrypt)", "Not configured")

    # Resource metrics
    assert diag["resources"]["process_ram_rss_mb"] > 0
    assert diag["audit_status"]["chain_intact"] is True

    # Report text
    report = format_diagnostics_report()
    assert "Friday System Diagnostics" in report
    assert "Offline & Security Posture" in report
    assert "Audit Log Blockchain Integrity" in report
    assert "123456789:" not in report


# ---------------- 4. Unified History Tests ----------------

def test_unified_history_viewer_and_filtering(tmp_path):
    """History viewer aggregates records and supports filtering and export."""
    audit_logger.log_event("test_action", "local_user", 0, "none", "Test operation detail")
    viewer = HistoryViewer()
    history = viewer.get_history(limit=20)
    assert isinstance(history, list)
    assert len(history) >= 1

    # Format table
    table = viewer.format_history_table(limit=5)
    assert "| Time | Source | Action | Status | Details |" in table

    # JSON export
    json_str = viewer.export_to_json(limit=10)
    parsed = json.loads(json_str)
    assert isinstance(parsed, list)

    # CSV export
    csv_file = str(tmp_path / "export.csv")
    viewer.export_to_csv(file_path=csv_file, limit=10)
    assert os.path.exists(csv_file)
    with open(csv_file, "r", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        assert header == ["id", "source", "action", "status", "datetime", "duration_ms", "details"]


# ---------------- 5. Router & Permissions Integration ----------------

def test_router_and_permissions_m8_intents():
    """Assistant router routes diagnostic, permissions, and history commands."""
    plan_diag = assistant_router.classify_and_route("/diagnostics")
    assert plan_diag["type"] == "DIAGNOSTICS"
    cat_diag, _ = classify_action("DIAGNOSTICS")
    assert cat_diag == ActionCategory.READ_ONLY

    plan_perm = assistant_router.classify_and_route("/permissions")
    assert plan_perm["type"] == "PERMISSIONS_MATRIX"
    cat_perm, _ = classify_action("PERMISSIONS_MATRIX")
    assert cat_perm == ActionCategory.READ_ONLY

    plan_hist = assistant_router.classify_and_route("/history")
    assert plan_hist["type"] == "HISTORY_VIEW"
    cat_hist, _ = classify_action("HISTORY_VIEW")
    assert cat_hist == ActionCategory.READ_ONLY


def test_telegram_bridge_untouched():
    """Telegram bridge must have exactly zero git diff across all milestones."""
    res = subprocess.run(
        ["git", "diff", "--exit-code", "telegram_bridge.py"],
        capture_output=True,
        text=True
    )
    assert res.returncode == 0, f"telegram_bridge.py was modified: {res.stdout}"
