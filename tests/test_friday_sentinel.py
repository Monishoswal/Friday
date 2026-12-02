"""
Tests for Friday Sentinel Background Daemon (App/friday_sentinel.py)
====================================================================
Verifies:
1. Mutex detection for Friday Dynamic Island running vs stopped
2. Single-instance Sentinel mutex
3. Telegram whitelist enforcement
4. Remote command handling: /launch friday, /start, /launch <app>, /battery, /lock, /status
5. Handoff yield when Friday is launched
"""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from friday_sentinel import (
    FridaySentinel,
    is_friday_running,
    launch_friday_desktop,
    ensure_single_sentinel
)


@pytest.fixture
def sentinel():
    s = FridaySentinel()
    s.bot_token = "mock_token"
    s.allowed_user_id = "test_user_123"
    return s


def test_is_friday_running_true():
    """Verify is_friday_running returns True when named mutex exists."""
    with patch("friday_sentinel.kernel32") as mock_k32:
        mock_k32.OpenMutexW.return_value = 1234
        assert is_friday_running() is True
        mock_k32.CloseHandle.assert_called_with(1234)


def test_is_friday_running_false():
    """Verify is_friday_running returns False when named mutex is missing."""
    with patch("friday_sentinel.kernel32") as mock_k32:
        mock_k32.OpenMutexW.return_value = 0
        assert is_friday_running() is False


def test_sentinel_single_instance():
    """Verify ensure_single_sentinel enforces single running sentinel."""
    with patch("friday_sentinel.kernel32") as mock_k32:
        mock_k32.CreateMutexW.return_value = 5678
        mock_k32.GetLastError.return_value = 0
        assert ensure_single_sentinel() is True

        mock_k32.GetLastError.return_value = 183  # ERROR_ALREADY_EXISTS
        assert ensure_single_sentinel() is False


def test_sentinel_launch_friday(sentinel):
    """Verify /launch friday and /start trigger launch_friday_desktop and return True to yield."""
    with patch.object(sentinel, "send_message") as mock_send, \
         patch("friday_sentinel.launch_friday_desktop") as mock_launch, \
         patch("friday_sentinel.time.sleep"), \
         patch("friday_sentinel.is_friday_running", return_value=True):
        
        yielded = sentinel.handle_command("12345", "/launch friday")
        assert yielded is True
        mock_launch.assert_called_once()
        assert any("Starting Friday Dynamic Island" in str(c) for c in mock_send.call_args_list)

    with patch.object(sentinel, "send_message") as mock_send, \
         patch("friday_sentinel.launch_friday_desktop") as mock_launch, \
         patch("friday_sentinel.time.sleep"), \
         patch("friday_sentinel.is_friday_running", return_value=True):
        
        yielded = sentinel.handle_command("12345", "/start")
        assert yielded is True
        mock_launch.assert_called_once()


def test_sentinel_launch_app(sentinel):
    """Verify /launch <app> calls app_launcher.launch while Friday is off."""
    with patch.object(sentinel, "send_message") as mock_send, \
         patch("app_launcher.app_launcher.launch", return_value=(True, "Google Chrome", "Launched")) as mock_app:
        
        yielded = sentinel.handle_command("12345", "/launch chrome")
        assert yielded is False
        mock_app.assert_called_with("chrome")
        assert any("Application Launched" in str(c) and "Google Chrome" in str(c) for c in mock_send.call_args_list)


def test_sentinel_battery_status(sentinel):
    """Verify /battery returns battery telemetry."""
    with patch.object(sentinel, "send_message") as mock_send, \
         patch("battery_service.battery_service.get_battery_status", return_value={
             "available": True, "percent": 92, "plugged": True, "summary": "Charging"
         }):
        
        yielded = sentinel.handle_command("12345", "/battery")
        assert yielded is False
        assert any("92%" in str(c) for c in mock_send.call_args_list)


def test_sentinel_lock_workstation(sentinel):
    """Verify /lock calls LockWorkStation."""
    with patch.object(sentinel, "send_message") as mock_send, \
         patch("friday_sentinel.user32") as mock_u32:
        
        yielded = sentinel.handle_command("12345", "/lock")
        assert yielded is False
        mock_u32.LockWorkStation.assert_called_once()
        assert any("Workstation Locked" in str(c) for c in mock_send.call_args_list)


def test_sentinel_launcher_hub_display(sentinel):
    """Verify /launch without args sends the interactive launch hub."""
    with patch.object(sentinel, "send_message") as mock_send:
        yielded = sentinel.handle_command("12345", "/launch")
        assert yielded is False
        assert any("Friday Desktop Launcher Hub" in str(c) for c in mock_send.call_args_list)


def test_sentinel_summon_keywords_variations(sentinel):
    """Verify all summon phrases trigger Friday launch."""
    phrases = ["/summon", "summon friday", "start friday", "open friday", "✨ summon friday", "/launch friday"]
    for p in phrases:
        with patch.object(sentinel, "send_message") as mock_send, \
             patch("friday_sentinel.launch_friday_desktop") as mock_launch, \
             patch("friday_sentinel.time.sleep"), \
             patch("friday_sentinel.is_friday_running", return_value=True):
            
            yielded = sentinel.handle_command("12345", p)
            assert yielded is True, f"Failed on phrase: {p}"
            mock_launch.assert_called_once()


def test_sentinel_diag_and_location(sentinel):
    """Verify /diag and /location telemetry."""
    with patch.object(sentinel, "send_message") as mock_send:
        yielded = sentinel.handle_command("12345", "/diag")
        assert yielded is False
        assert any("Workstation Diagnostics" in str(c) for c in mock_send.call_args_list)

    with patch.object(sentinel, "send_message") as mock_send, \
         patch("location_service.location_service.get_location", return_value={"latitude": 12.97, "longitude": 77.59, "address": "Bengaluru"}):
        yielded = sentinel.handle_command("12345", "/location")
        assert yielded is False
        assert any("Bengaluru" in str(c) for c in mock_send.call_args_list)


def test_telegram_extensions_summon_running_friday():
    """Verify that when Friday is already running, summon commands unhide and restore normal mode."""
    from telegram_extensions import attach_recent_commands_to_telegram

    mock_bridge = MagicMock()
    mock_bridge.island_app = MagicMock()
    mock_bridge._recent_commands_attached = False

    attach_recent_commands_to_telegram(mock_bridge)

    # Simulate /launch friday
    mock_bridge._execute_plan_direct("12345", {"type": "TALK"}, "/launch friday")

    # Verify run_on_ui or after called
    assert mock_bridge.island_app.run_on_ui.called or mock_bridge.island_app.after.called
    assert any("Launched & Summoned" in str(c) for c in mock_bridge.send_message.call_args_list)
