"""
Unit Tests for Friday Standalone Settings Window (macOS Split-Pane Architecture)
Verifies settings window initialization, categories, toggle switches, persistence, and intent routing.
"""

import sys
import os
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

from assistant_router import assistant_router
from config import DEFAULT_CONFIG


class TestSettingsWindow(unittest.TestCase):
    """Test suite for the dedicated Friday Settings Window."""

    def test_router_classifies_settings_intents(self):
        """Verify natural language requests to open settings route to FRIDAY_OPEN_SETTINGS."""
        phrases = [
            "settings",
            "/settings",
            "open settings",
            "open friday settings",
            "show settings",
            "show settings window",
            "preferences",
            "open preferences",
            "friday config window",
            "launch friday settings",
        ]
        for phrase in phrases:
            plan = assistant_router.classify_and_route(phrase)
            self.assertEqual(
                plan.get("type"), "FRIDAY_OPEN_SETTINGS",
                f"Phrase '{phrase}' failed to classify as FRIDAY_OPEN_SETTINGS"
            )
            self.assertEqual(plan.get("short_label"), "Settings")

    def test_settings_window_data_binding_and_save(self):
        """Verify settings window initializes variables and calls on_save callback."""
        from settings_window import SettingsWindow

        save_called = []
        def _mock_save(new_cfg):
            save_called.append(new_cfg)

        with patch("settings_window.save_config") as mock_save_cfg, \
             patch("tkinter.Toplevel") as mock_toplevel, \
             patch("tkinter.Tk") as mock_tk:

            mock_win = MagicMock()
            mock_toplevel.return_value = mock_win
            mock_tk.return_value = mock_win

            # Test instantiate
            win = SettingsWindow.__new__(SettingsWindow)
            win.parent = None
            win.window = mock_win
            win.on_save_callback = _mock_save
            win.cfg = DEFAULT_CONFIG.copy()

            win.categories = [
                ("audio", "🎙️ Audio & Voice", "Microphone, TTS speech synthesis & volume"),
                ("ai", "🧠 AI Intelligence", "Groq Cloud LLM, models & local Ollama"),
                ("telegram", "📱 Telegram Remote", "Bot connection, user authorization & sentinel"),
                ("island", "🎨 Dynamic Island", "Appearance styles, theme accents & animations"),
                ("hotkeys", "⌨️ Hotkeys", "Global summon, hide & window shortcuts"),
                ("battery", "🔋 Battery & Alerts", "Charge protection limits & power notices"),
                ("system", "🚀 System & Boot", "Windows autostart, background daemon & cache"),
            ]
            win.current_category = "audio"
            win.sidebar_buttons = {cid: MagicMock() for cid, _, _ in win.categories}
            win.lbl_cat_title = MagicMock()
            win.lbl_cat_sub = MagicMock()
            win.cards_frame = MagicMock()
            win.canvas_scroll = MagicMock()
            win.lbl_toast = MagicMock()

            # Mock variables
            win.v_sound_enabled = MagicMock(get=lambda: False)
            win.v_tts_enabled = MagicMock(get=lambda: False)
            win.v_voice_rate = MagicMock(get=lambda: 1.05)
            win.v_voice_volume = MagicMock(get=lambda: 90)
            win.v_active_hearing = MagicMock(get=lambda: True)
            win.v_mute_during_music = MagicMock(get=lambda: True)
            win.v_mic_device = MagicMock(get=lambda: "Default Mic")

            win.v_groq_enabled = MagicMock(get=lambda: True)
            win.v_groq_api_key = MagicMock(get=lambda: "gsk_test123")
            win.v_groq_model = MagicMock(get=lambda: "llama-3.3-70b-versatile")
            win.v_local_ai_enabled = MagicMock(get=lambda: False)
            win.v_local_ai_model = MagicMock(get=lambda: "llama3.2:3b")
            win.v_local_ai_host = MagicMock(get=lambda: "http://localhost:11434")

            win.v_telegram_enabled = MagicMock(get=lambda: True)
            win.v_telegram_bot_token = MagicMock(get=lambda: "12345:token")
            win.v_telegram_user_id = MagicMock(get=lambda: "6352973948")

            win.v_ui_style = MagicMock(get=lambda: "apple")
            win.v_ui_accent = MagicMock(get=lambda: "#64D2FF")
            win.v_ui_eye_scale = MagicMock(get=lambda: 1.0)
            win.v_eye_style = MagicMock(get=lambda: "cyber")
            win.v_auto_sleep_sec = MagicMock(get=lambda: 60)
            win.v_reduced_motion = MagicMock(get=lambda: False)
            win.v_fixed_size = MagicMock(get=lambda: True)

            win.v_hotkey_prompt = MagicMock(get=lambda: "Ctrl+Shift+Space")
            win.v_hotkey_toggle = MagicMock(get=lambda: "Ctrl+Shift+H")
            win.v_hotkey_settings = MagicMock(get=lambda: "Ctrl+Shift+S")

            win.v_battery_low = MagicMock(get=lambda: 20)
            win.v_battery_crit = MagicMock(get=lambda: 10)
            win.v_charge_protection = MagicMock(get=lambda: True)
            win.v_charger_alerts = MagicMock(get=lambda: True)
            win.v_quiet_hours = MagicMock(get=lambda: "23:30-07:00")

            # Permissions
            win.v_perm_app_launch = MagicMock(get=lambda: True)
            win.v_perm_app_close = MagicMock(get=lambda: True)
            win.v_perm_typing = MagicMock(get=lambda: True)
            win.v_perm_whatsapp = MagicMock(get=lambda: True)
            win.v_perm_system_power = MagicMock(get=lambda: False)
            win.v_perm_volume_control = MagicMock(get=lambda: True)
            win.v_perm_file_access = MagicMock(get=lambda: True)
            win.v_perm_file_send = MagicMock(get=lambda: True)
            win.v_perm_spotify = MagicMock(get=lambda: True)
            win.v_perm_screen_vision = MagicMock(get=lambda: True)
            win.v_perm_camera = MagicMock(get=lambda: True)

            win.v_app_awareness = MagicMock(get=lambda: True)
            win.v_clipboard_history = MagicMock(get=lambda: True)

            # Test switching categories
            win._select_category("ai")
            self.assertEqual(win.current_category, "ai")
            win.lbl_cat_title.configure.assert_called_with(text="🧠 AI Intelligence")

            win._select_category("audio")
            self.assertEqual(win.current_category, "audio")

            # Trigger save
            win._save_changes()

            self.assertTrue(mock_save_cfg.called)
            self.assertEqual(len(save_called), 1)
            saved_dict = save_called[0]
            self.assertFalse(saved_dict.get("tts_enabled"))
            self.assertEqual(saved_dict.get("groq_model"), "llama-3.3-70b-versatile")
            self.assertEqual(saved_dict.get("groq_api_key"), "gsk_test123")

    def test_apple_toggle_switch_logic(self):
        """Verify custom AppleToggle logic toggles boolean state."""
        from settings_window import AppleToggle

        mock_canvas = MagicMock(spec=AppleToggle)
        mock_var = MagicMock()
        mock_var.get.return_value = True

        command_log = []
        mock_canvas.var = mock_var
        mock_canvas.command = lambda v: command_log.append(v)
        mock_canvas.draw = MagicMock()

        # Simulate toggle click logic
        AppleToggle._on_click(mock_canvas)
        mock_var.set.assert_called_with(False)
        self.assertTrue(mock_canvas.draw.called)

    def test_notch_settings_button_drawing_and_click(self):
        """Verify the notch draws a single Settings button and handles click."""
        from island import AntigravityIsland

        mock_app = MagicMock(spec=AntigravityIsland)
        mock_canvas = MagicMock()
        mock_app.canvas = mock_canvas
        mock_app.is_visible = True
        mock_app.is_music_mode = False
        mock_app.is_prompt_bar_open = False
        mock_app.pending_approval = None
        mock_app.ui_style = "apple"
        mock_app.ui_accent = "#64D2FF"
        mock_app.open_settings_window = MagicMock()
        mock_app._update_mode_targets = MagicMock()

        # 1. Draw button
        AntigravityIsland._draw_notch_settings_button(mock_app, w=180.0, h=34.0, x1=50.0, x2=230.0, mx=None, my=None)
        self.assertIsNotNone(mock_app._settings_btn_pos)
        bx, by, br = mock_app._settings_btn_pos
        self.assertEqual(bx, 206.0)  # x2 (230) - 24
        self.assertEqual(by, 17.0)

        # 2. Test click event on the settings button
        mock_event = MagicMock(x=bx, y=by)
        mock_canvas.find_overlapping.return_value = [10]
        mock_canvas.gettags.return_value = ("ui", "act_nav_settings", "btn_settings")

        AntigravityIsland._on_canvas_click(mock_app, mock_event)
        self.assertTrue(mock_app.open_settings_window.called)

    def test_voice_volume_router_intents(self):
        """Verify voice settings and direct voice volume commands route correctly."""
        # 1. Voice Settings Window intent
        for phrase in ["voice settings", "open voice settings", "show audio settings"]:
            plan = assistant_router.classify_and_route(phrase)
            self.assertEqual(plan.get("type"), "FRIDAY_OPEN_SETTINGS")
            self.assertEqual(plan.get("initial_category"), "audio")

        # 2. Direct Voice Volume Control intent
        test_cases = [
            ("friday set voice volume to 80%", 80),
            ("set voice volume 50", 50),
            ("voice volume to 30%", 30),
            ("friday voice volume 100", 100),
            ("change voice volume to 0%", 0),
        ]
        for phrase, expected_vol in test_cases:
            plan = assistant_router.classify_and_route(phrase)
            self.assertEqual(plan.get("type"), "FRIDAY_SET_VOICE_VOLUME", f"Failed for {phrase}")
            self.assertEqual(plan.get("volume"), expected_vol, f"Volume mismatch for {phrase}")

    def test_voice_volume_engine_sync(self):
        """Verify TTSEngine and VoiceCloner maintain and clamp volume correctly."""
        from tts_engine import tts_engine
        from voice_cloner import voice_cloner

        # Setting volume clamps between 0 and 100
        tts_engine.set_volume(85)
        self.assertEqual(tts_engine.get_volume(), 85)
        if voice_cloner:
            self.assertEqual(voice_cloner.get_voice_volume(), 85.0)

        tts_engine.set_volume(150)
        self.assertEqual(tts_engine.get_volume(), 100)

        tts_engine.set_volume(-10)
        self.assertEqual(tts_engine.get_volume(), 0)

        # Restore default
        tts_engine.set_volume(100)

    def test_island_voice_volume_cycling(self):
        """Verify AntigravityIsland cycles voice volume through preset steps: 100 -> 75 -> 50 -> 25 -> 0 -> 100."""
        from island import AntigravityIsland

        mock_app = MagicMock(spec=AntigravityIsland)
        mock_app.config_data = {"voice_volume": 100}
        mock_app.voice_volume = 100
        mock_app.draw = MagicMock()
        mock_app._show_reply = MagicMock()

        # Call real set_voice_volume and _cycle_voice_volume
        mock_app.set_voice_volume = lambda vol, speak_confirm=True: AntigravityIsland.set_voice_volume(mock_app, vol, speak_confirm=speak_confirm)
        mock_app._cycle_voice_volume = lambda: AntigravityIsland._cycle_voice_volume(mock_app)

        # Cycle from 100 -> 75
        mock_app._cycle_voice_volume()
        self.assertEqual(mock_app.voice_volume, 75)

        # Cycle from 75 -> 50
        mock_app._cycle_voice_volume()
        self.assertEqual(mock_app.voice_volume, 50)

        # Cycle from 50 -> 25
        mock_app._cycle_voice_volume()
        self.assertEqual(mock_app.voice_volume, 25)

        # Cycle from 25 -> 0
        mock_app._cycle_voice_volume()
        self.assertEqual(mock_app.voice_volume, 0)

        # Cycle from 0 -> 100
        mock_app._cycle_voice_volume()
        self.assertEqual(mock_app.voice_volume, 100)

    def test_settings_window_volume_row_widget_creation(self):
        """Verify _add_voice_volume_row creates the volume container and preset controls."""
        from settings_window import SettingsWindow

        win = SettingsWindow.__new__(SettingsWindow)
        val_store = [80]
        win.v_voice_volume = MagicMock()
        win.v_voice_volume.get.side_effect = lambda: val_store[0]
        win.v_voice_volume.set.side_effect = lambda v: val_store.__setitem__(0, v)

        # Mock card and widgets
        with patch("tkinter.Frame") as mock_frame, \
             patch("tkinter.Label") as mock_label, \
             patch("tkinter.Button") as mock_btn, \
             patch("settings_window.AppleSlider") as mock_slider:

            container = win._add_voice_volume_row(mock_frame())
            self.assertIsNotNone(container)
            self.assertEqual(win.v_voice_volume.get(), 80)

    def test_permissions_settings_intent_router(self):
        """Verify natural language requests for permissions settings route to FRIDAY_OPEN_SETTINGS with initial_category='permissions'."""
        phrases = [
            "permission settings",
            "permissions settings",
            "action permissions",
            "open permissions",
            "open permissions window",
            "security settings",
        ]
        for phrase in phrases:
            plan = assistant_router.classify_and_route(phrase)
            self.assertEqual(plan.get("type"), "FRIDAY_OPEN_SETTINGS", f"Failed for {phrase}")
            self.assertEqual(plan.get("initial_category"), "permissions", f"Failed category for {phrase}")

    def test_is_action_permitted_strict_enforcement(self):
        """Verify is_action_permitted strictly follows user permissions configuration."""
        from permissions import is_action_permitted

        # Test 1: All allowed by default
        with patch("permissions.get_user_permissions", return_value={
            "allow_app_launch": True,
            "allow_app_close": True,
            "allow_typing": True,
            "allow_whatsapp": True,
            "allow_system_power": True,
            "allow_volume_control": True,
            "allow_file_access": True,
            "allow_file_send": True,
            "allow_spotify": True,
            "allow_screen_vision": True,
            "allow_camera": True,
        }):
            ok, _ = is_action_permitted("APP_LAUNCH", {"app_query": "notepad"})
            self.assertTrue(ok)
            ok, _ = is_action_permitted("WHATSAPP_SEND", {"contact": "Monish"})
            self.assertTrue(ok)
            ok, _ = is_action_permitted("SYSTEM_POWER", {"action": "SHUTDOWN"})
            self.assertTrue(ok)
            ok, _ = is_action_permitted("TYPE_TEXT", {"text": "hello"})
            self.assertTrue(ok)
            ok, _ = is_action_permitted("VOLUME_SET", {"level": 80})
            self.assertTrue(ok)
            ok, _ = is_action_permitted("SCREEN_VISION", {})
            self.assertTrue(ok)
            ok, _ = is_action_permitted("MIRROR_COMPLIMENT", {})
            self.assertTrue(ok)
            ok, _ = is_action_permitted("SEND_FILE_TELEGRAM", {})
            self.assertTrue(ok)

        # Test 2: Granular denial strictly enforced
        with patch("permissions.get_user_permissions", return_value={
            "allow_app_launch": False,
            "allow_app_close": False,
            "allow_typing": False,
            "allow_whatsapp": False,
            "allow_system_power": False,
            "allow_volume_control": False,
            "allow_file_access": False,
            "allow_file_send": False,
            "allow_spotify": False,
            "allow_screen_vision": False,
            "allow_camera": False,
        }):
            # App launch blocked
            ok, reason = is_action_permitted("APP_LAUNCH", {"app_query": "notepad"})
            self.assertFalse(ok)
            self.assertIn("Application launching is disabled", reason)

            # App close blocked
            ok, reason = is_action_permitted("APP_CLOSE", {"app": "calc"})
            self.assertFalse(ok)
            self.assertIn("Closing applications", reason)

            # Typing blocked
            ok, reason = is_action_permitted("TYPE_TEXT", {"text": "hello"})
            self.assertFalse(ok)
            self.assertIn("Desktop keyboard typing is disabled", reason)

            # WhatsApp blocked
            ok, reason = is_action_permitted("WHATSAPP_SEND", {"contact": "Mom"})
            self.assertFalse(ok)
            self.assertIn("WhatsApp messaging is disabled", reason)

            # Power actions blocked
            ok, reason = is_action_permitted("SYSTEM_POWER", {"action": "SHUTDOWN"})
            self.assertFalse(ok)
            self.assertIn("System power management", reason)

            # Volume control blocked
            ok, reason = is_action_permitted("VOLUME_SET", {"level": 50})
            self.assertFalse(ok)
            self.assertIn("System master volume control is disabled", reason)

            # File access blocked
            ok, reason = is_action_permitted("FILE_OPEN", {"path": "C:\\doc.pdf"})
            self.assertFalse(ok)
            self.assertIn("Local document opening", reason)

            # File transfer to Telegram blocked
            ok, reason = is_action_permitted("SEND_FILE_TELEGRAM", {"filename": "test.txt"})
            self.assertFalse(ok)
            self.assertIn("Remote file transfers", reason)

            # Spotify blocked
            ok, reason = is_action_permitted("SPOTIFY_PLAY", {"query": "chill"})
            self.assertFalse(ok)
            self.assertIn("Spotify and media playback", reason)

            # Screen vision blocked
            ok, reason = is_action_permitted("SCREEN_VISION", {})
            self.assertFalse(ok)
            self.assertIn("Screen vision", reason)

            # Camera blocked
            ok, reason = is_action_permitted("MIRROR_COMPLIMENT", {})
            self.assertFalse(ok)
            self.assertIn("Camera access is disabled", reason)

    def test_island_blocks_unauthorized_actions(self):
        """Verify AntigravityIsland._execute_plan halts and warns user when action permission is denied."""
        from island import AntigravityIsland

        mock_app = MagicMock(spec=AntigravityIsland)
        mock_app._show_reply = MagicMock()
        mock_app.mascot = MagicMock()
        mock_app.set_state = MagicMock()

        unauthorized_plan = {
            "type": "APP_LAUNCH",
            "app_query": "calculator",
            "title": "Open Calculator",
            "reply": "Opening Calculator..."
        }

        # Mock is_action_permitted to return False
        with patch("permissions.is_action_permitted", return_value=(False, "Application launching is disabled in Friday Settings under Permissions, Sir.")), \
             patch("island.audit_logger") as mock_audit:

            AntigravityIsland._execute_plan(mock_app, unauthorized_plan, "open calculator")

            # Verify _show_reply called with blocked warning
            mock_app._show_reply.assert_called_once()
            call_args = mock_app._show_reply.call_args[0]
            self.assertEqual(call_args[0], "🛡️ Action Blocked")
            self.assertIn("Application launching is disabled", call_args[1])
            self.assertTrue(mock_app._show_reply.call_args[1].get("speak"))

            # Verify mascot mood updated to concerned
            mock_app.mascot.set_mood.assert_called_with("concerned")

            # Verify audit logged as blocked
            mock_audit.log_event.assert_any_call(
                action="blocked:APP_LAUNCH",
                user_id="local_console",
                tier=2,
                detail="[PERMISSION_DENIED] Application launching is disabled in Friday Settings under Permissions, Sir."
            )


if __name__ == "__main__":
    unittest.main()
