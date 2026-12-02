import os
import sys
import pytest
from unittest.mock import patch, MagicMock

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from assistant_router import assistant_router
from security import get_action_tier, TIER_0
from dispatcher import dispatcher
from telegram_bridge import telegram_bridge
from telegram_extensions import attach_recent_commands_to_telegram

attach_recent_commands_to_telegram(telegram_bridge)


@pytest.fixture(autouse=True)
def setup_allowed_user():
    orig_user = dispatcher.allowed_user_id
    orig_bridge_user = telegram_bridge.allowed_user_id
    orig_bridge = dispatcher.bot_bridge
    dispatcher.allowed_user_id = "test_user_123"
    telegram_bridge.allowed_user_id = "test_user_123"
    dispatcher.register_bridge(telegram_bridge)
    yield
    dispatcher.allowed_user_id = orig_user
    telegram_bridge.allowed_user_id = orig_bridge_user
    dispatcher.bot_bridge = orig_bridge


def test_recent_commands_routing_intents():
    """Verify recently added slash commands and queries route to correct plan types."""
    test_cases = [
        ("/battery", "BATTERY_STATUS"),
        ("battery status", "BATTERY_STATUS"),
        ("/volume 75", "VOLUME_SET"),
        ("/mute", "VOLUME_MUTE"),
        ("/unmute", "VOLUME_UNMUTE"),
        ("/scroll down", "SCREEN_SCROLL"),
        ("/scroll top", "SCREEN_SCROLL"),
        ("/readscreen", "SCREEN_READ"),
        ("/screenread", "SCREEN_READ"),
        ("/vision what is on screen", "SCREEN_VISION"),
        ("/click Submit", "SCREEN_CLICK"),
        ("/music", "FRIDAY_MUSIC_MODE"),
        ("/musicmode", "FRIDAY_MUSIC_MODE"),
        ("/exitmusic", "FRIDAY_EXIT_MUSIC_MODE"),
        ("/location", "LOCATION_REQUEST"),
        ("where am i", "LOCATION_CURRENT"),
        ("/contacts", "CONTACT_LIST"),
        ("/savecontact Bruce 9999999999", "CONTACT_SAVE"),
        ("/whatsapp Bruce Hello Sir", "WHATSAPP_SEND"),
        ("/hide", "FRIDAY_HIDE"),
        ("/show", "FRIDAY_SHOW"),
        ("/layout coding", "WINDOW_LAYOUT"),
        ("/layout tile", "WINDOW_LAYOUT"),
    ]

    for cmd, expected_type in test_cases:
        res = assistant_router.classify_and_route(cmd)
        assert res.get("type") == expected_type, f"Failed for cmd '{cmd}': got {res.get('type')}, expected {expected_type}"


def test_recent_commands_security_tier_0():
    """Ensure all recently added commands are classified as TIER_0 for direct remote execution."""
    actions = [
        "/battery", "battery", "battery_status",
        "/volume", "volume", "/mute", "mute", "/unmute", "unmute",
        "/scroll", "screen_scroll",
        "/screenread", "/readscreen", "screen_read",
        "/vision", "screen_vision",
        "/click", "screen_click",
        "/music", "/exitmusic", "friday_music_mode",
        "/location", "location_current",
        "/contacts", "/savecontact", "contact_save",
        "/whatsapp", "whatsapp_send",
        "/hide", "friday_hide", "/show", "friday_show",
        "/layout", "window_layout"
    ]
    for act in actions:
        tier = get_action_tier(act)
        assert tier == TIER_0, f"Action '{act}' must be TIER_0, got {tier}"


def test_battery_telegram_execution():
    """Verify /battery sends formatted battery telemetry to Telegram."""
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("battery_service.battery_service.get_battery_status", return_value={
            "available": True, "percent": 88, "plugged": True, "progress_bar": "████████░░",
            "summary": "Battery is at 88%", "time_left_str": "Charging rapidly"
        }):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/battery")

    assert len(sent_msgs) == 1
    assert "Battery Telemetry" in sent_msgs[0]
    assert "88%" in sent_msgs[0]
    assert "Charging" in sent_msgs[0]


def test_volume_telegram_execution():
    """Verify /volume, /mute, /unmute send sound adjustment feedback to Telegram."""
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("sound_controller.sound_controller.set_volume", return_value=(True, "Volume set to 65%")), \
             patch("sound_controller.sound_controller.get_volume", return_value=(65, False)):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/volume 65")

    assert any("65%" in m for m in sent_msgs)

    sent_msgs.clear()
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("sound_controller.sound_controller.mute", return_value=(True, "Audio muted")), \
             patch("sound_controller.sound_controller.get_volume", return_value=(65, True)):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/mute")

    assert any("Muted" in m for m in sent_msgs)

    sent_msgs.clear()
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("sound_controller.sound_controller.unmute", return_value=(True, "Audio unmuted")), \
             patch("sound_controller.sound_controller.get_volume", return_value=(65, False)):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/unmute")

    assert any("Unmuted" in m for m in sent_msgs)


def test_screen_commands_telegram_execution():
    """Verify /scroll, /readscreen, /vision, /click execute via screen_interactor."""
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("screen_interactor.screen_interactor.scroll", return_value=(True, "Scrolled down 1 page")):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/scroll down")
    assert any("Scroll" in m and "down" in m for m in sent_msgs)

    sent_msgs.clear()
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("screen_interactor.screen_interactor.read_screen_text", return_value=(True, "Friday Desktop Active")):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/readscreen")
    assert any("Friday Desktop Active" in m for m in sent_msgs)

    sent_msgs.clear()
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("screen_interactor.screen_interactor.analyze_screen_with_ai", return_value=(True, "Detected Python code in Antigravity")):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/vision check this code")
    assert any("Detected Python code" in m for m in sent_msgs)

    sent_msgs.clear()
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("screen_interactor.screen_interactor.click_target", return_value=(True, "Clicked button Submit")):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/click Submit")
    assert any("Clicked button Submit" in m for m in sent_msgs)


def test_music_mode_telegram_execution():
    """Verify /music and /exitmusic trigger island music player mode."""
    sent_msgs = []
    mock_island = MagicMock()
    telegram_bridge.island_app = mock_island
    dispatcher.island_app = mock_island

    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/music")
    assert any("Music Player Mode Activated" in m for m in sent_msgs)
    mock_island.after.assert_called()

    sent_msgs.clear()
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/exitmusic")
    assert any("Exited Music" in m for m in sent_msgs)


def test_contacts_and_whatsapp_telegram_execution():
    """Verify /contacts, /savecontact, and /whatsapp commands."""
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("app_brain.app_brain.save_contact", return_value=(True, "Saved Bruce: +123456789")):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/savecontact Bruce +123456789")
    assert any("Saved Bruce" in m for m in sent_msgs)

    sent_msgs.clear()
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("app_brain.app_brain.list_contacts", return_value={"Bruce": "+123456789"}):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/contacts")
    assert any("Bruce" in m and "+123456789" in m for m in sent_msgs)

    sent_msgs.clear()
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("app_brain.app_brain.send_whatsapp", return_value=(True, "Message delivered to Bruce")):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/whatsapp Bruce Good morning")
    assert any("Message delivered to Bruce" in m for m in sent_msgs)


def test_hide_show_island_telegram_execution():
    """Verify /hide and /show update island visibility."""
    sent_msgs = []
    mock_island = MagicMock()
    telegram_bridge.island_app = mock_island
    dispatcher.island_app = mock_island

    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/hide")
    assert any("hidden on your desktop" in m for m in sent_msgs)
    assert mock_island.is_manually_hidden is True

    sent_msgs.clear()
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/show")
    assert any("restored on your desktop" in m for m in sent_msgs)
    assert mock_island.is_manually_hidden is False


def test_window_layout_telegram_execution():
    """Verify /layout coding and /layout tile arrange desktop windows."""
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("window_automator.arrange_coding_layout", return_value=2):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/layout coding")
    assert any("Coding Layout Applied" in m for m in sent_msgs)


def test_incoming_location_telegram_message():
    """Verify incoming Telegram location payload updates GPS coordinates."""
    sent_msgs = []
    msg = {
        "message_id": 9999,
        "chat": {"id": 12345},
        "from": {"id": "test_user_123"},
        "location": {
            "latitude": 37.7749,
            "longitude": -122.4194,
            "horizontal_accuracy": 15.0
        }
    }

    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("location_service.location_service.update_location", return_value={
            "address": "San Francisco, CA", "latitude": 37.7749, "longitude": -122.4194
        }):
            telegram_bridge._handle_message(msg)

    assert any("GPS Location Granted" in m for m in sent_msgs)
    assert any("San Francisco" in m for m in sent_msgs)


def test_command_dashboard_and_help_menu():
    """Verify dashboard and help menu contain all new commands."""
    sent_payloads = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_payloads.append((text, kw))):
        telegram_bridge._send_command_dashboard("12345")
        telegram_bridge._send_help_menu("12345")

    dash_text, dash_kw = sent_payloads[0]
    help_text, _ = sent_payloads[1]

    # Check dashboard text and buttons
    assert "/battery" in dash_text
    assert "/volume" in dash_text
    assert "/music" in dash_text
    assert "/location" in dash_text
    kb = dash_kw.get("reply_markup", {}).get("inline_keyboard", [])
    flat_btns = [btn["text"] for row in kb for btn in row]
    assert any("Battery" in b for b in flat_btns)
    assert any("Volume" in b for b in flat_btns)
    assert any("Music Mode" in b for b in flat_btns)
    assert any("Screen Vision" in b for b in flat_btns)
    assert any("Read Screen" in b for b in flat_btns)
    assert any("Location" in b for b in flat_btns)

    # Check help menu
    assert "/battery" in help_text
    assert "/volume" in help_text
    assert "/mute" in help_text
    assert "/music" in help_text
    assert "/readscreen" in help_text
    assert "/vision" in help_text
    assert "/click" in help_text
    assert "/scroll" in help_text
    assert "/location" in help_text
    assert "/contacts" in help_text
    assert "/whatsapp" in help_text
    assert "/layout" in help_text
    assert "/hide" in help_text
    assert "/show" in help_text


def test_telegram_app_launcher_dashboard_button():
    """Verify command dashboard includes 🚀 Launch App and ✨ Summon Friday buttons."""
    sent_payloads = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_payloads.append((text, kw))):
        telegram_bridge._send_command_dashboard("12345")

    dash_text, dash_kw = sent_payloads[0]
    assert "/launch" in dash_text
    kb = dash_kw.get("reply_markup", {}).get("inline_keyboard", [])
    flat_btns = [btn["text"] for row in kb for btn in row]
    flat_callbacks = [btn["callback_data"] for row in kb for btn in row]

    assert any("Launch App" in b for b in flat_btns)
    assert any("Summon Friday" in b for b in flat_btns)
    assert "act:cmd:launch" in flat_callbacks
    assert "act:cmd:launch friday" in flat_callbacks


def test_telegram_app_launcher_menu_display():
    """Verify /launch, /apps, and /launcher display the launcher hub with quick buttons."""
    import time
    sent_payloads = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_payloads.append((text, kw))):
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/launch")
        time.sleep(0.08)

    assert len(sent_payloads) == 1
    text, kw = sent_payloads[0]
    assert "Friday Desktop Launcher Hub" in text
    kb = kw.get("reply_markup", {}).get("inline_keyboard", [])
    flat_btns = [btn["text"] for row in kb for btn in row]
    flat_callbacks = [btn["callback_data"] for row in kb for btn in row]

    assert any("Chrome" in b for b in flat_btns)
    assert any("VS Code" in b for b in flat_btns)
    assert any("Notepad" in b for b in flat_btns)
    assert any("Explorer" in b for b in flat_btns)
    assert any("Spotify" in b for b in flat_btns)
    assert any("WhatsApp" in b for b in flat_btns)
    assert any("Terminal" in b for b in flat_btns)
    assert any("Calculator" in b for b in flat_btns)
    assert any("Settings" in b for b in flat_btns)
    assert any("Summon Friday" in b for b in flat_btns)
    assert any("Antigravity" in b for b in flat_btns)
    assert any("Close All" in b for b in flat_btns)

    assert "act:cmd:launch chrome" in flat_callbacks
    assert "act:cmd:launch notepad" in flat_callbacks
    assert "act:cmd:launch code" in flat_callbacks
    assert "act:cmd:launch friday" in flat_callbacks
    assert "act:cmd:closeall" in flat_callbacks


def test_telegram_launch_app_success():
    """Verify /launch <app> calls app_launcher.launch and replies with confirmation."""
    import time
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("app_launcher.app_launcher.launch", return_value=(True, "Google Chrome", "Launched chrome.exe")):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/launch chrome")
            time.sleep(0.08)

    assert any("Application Launched" in m and "Google Chrome" in m for m in sent_msgs)


def test_telegram_launch_app_failure():
    """Verify /launch <invalid> reports failure cleanly."""
    import time
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("app_launcher.app_launcher.launch", return_value=(False, "UnknownApp", "Could not find 'UnknownApp' on your desktop, Sir.")):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/launch unknownapp")
            time.sleep(0.08)

    assert any("Launch Failed" in m and "UnknownApp" in m for m in sent_msgs)


def test_telegram_launch_friday_summon():
    """Verify /launch friday unhides and expands Dynamic Island prompt on desktop."""
    import time
    sent_msgs = []
    mock_island = MagicMock()
    telegram_bridge.island_app = mock_island
    dispatcher.island_app = mock_island

    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/launch friday")
        time.sleep(0.08)

    assert any("Friday Dynamic Island Launched & Summoned" in m for m in sent_msgs)
    assert mock_island.is_manually_hidden is False
    mock_island.after.assert_called()


def test_telegram_close_all_apps():
    """Verify /closeall calls app_launcher.close_all_apps()."""
    import time
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("app_launcher.app_launcher.close_all_apps", return_value=(True, 4, "Closed 4 windows")):
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/closeall")
            time.sleep(0.08)

    assert any("Apps Closed" in m and "Closed 4 windows" in m for m in sent_msgs)


def test_telegram_apps_info():
    """Verify /apps_info displays supported apps reference directory."""
    import time
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/apps_info")
        time.sleep(0.08)

    assert any("Friday Supported Desktop Applications" in m for m in sent_msgs)
    assert any("Chrome" in m and "VS Code" in m for m in sent_msgs)


def test_newly_wired_telegram_commands():
    """Verify /cache, /clearcache, /play, /pause, /resume, /next, /prev, and /sleep are wired in dispatcher."""
    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        with patch("cache_manager.cache_manager.get_cache_stats", return_value={"total_files": 2, "total_mb": 1.5, "categories": {}}), \
             patch("cache_manager.cache_manager.clear_cache", return_value={"files_deleted": 2, "mb_freed": 1.5}), \
             patch("spotify_controller.spotify_controller.play_music") as mock_play, \
             patch("spotify_controller.spotify_controller.pause_music") as mock_pause, \
             patch("spotify_controller.spotify_controller.resume_music") as mock_resume, \
             patch("spotify_controller.spotify_controller.next_track") as mock_next, \
             patch("spotify_controller.spotify_controller.previous_track") as mock_prev:
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/cache")
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/clearcache")
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/play Blinding Lights")
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/pause")
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/resume")
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/next")
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/prev")
            dispatcher.dispatch_remote_command("test_user_123", "12345", "/sleep")

            mock_play.assert_called_once_with("Blinding Lights")
            mock_pause.assert_called_once()
            mock_resume.assert_called_once()
            mock_next.assert_called_once()
            mock_prev.assert_called_once()

    assert any("Friday Cache Telemetry" in m for m in sent_msgs)
    assert any("Friday Cache Purged" in m for m in sent_msgs)
    assert any("PC Sleep triggered" in m for m in sent_msgs)


def test_close_app_verifies_process_and_camera():
    """Verify close_app targets WindowsCamera.exe for Camera and returns False when no process/window closed."""
    from app_launcher import app_launcher
    mock_fail = MagicMock(returncode=128)
    mock_ok = MagicMock(returncode=0)

    # Case 1: Nothing running -> returns False and does not lie
    with patch("subprocess.run", return_value=mock_fail) as mock_run:
        ok, name, msg = app_launcher.close_app("camera")
        assert ok is False
        assert "Could not find" in msg
        called_exes = [call.args[0][2] for call in mock_run.call_args_list]
        assert "WindowsCamera.exe" in called_exes

    # Case 2: taskkill succeeds -> returns True
    with patch("subprocess.run", return_value=mock_ok):
        ok, name, msg = app_launcher.close_app("camera")
        assert ok is True
        assert "Closed" in msg


def test_window_minimize_and_maximize():
    """Verify WINDOW_STATE intent routing and /minimize, /maximize, /restore execution."""
    from assistant_router import assistant_router

    p_min = assistant_router.classify_and_route("minimize my screen")
    assert p_min["type"] == "WINDOW_STATE"
    assert p_min["action"] == "minimize"
    assert p_min["target"] == "all"

    p_max = assistant_router.classify_and_route("maximize chrome")
    assert p_max["type"] == "WINDOW_STATE"
    assert p_max["action"] == "maximize"
    assert p_max["target"] == "chrome"

    sent_msgs = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_msgs.append(text)):
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/minimize all")
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/maximize chrome")
        dispatcher.dispatch_remote_command("test_user_123", "12345", "/restore")

    assert any("Window Minimize" in m for m in sent_msgs)
    assert any("Window Maximize" in m for m in sent_msgs)
    assert any("Window Restore" in m for m in sent_msgs)


