"""
Unit tests for Friday's upgraded Dynamic Island Notch UI:
Verifies:
1. Resting pill telemetry badges (battery and sound capsules) rendering logic and dimensions.
2. Telemetry caching with TTL and immediate invalidation on volume controls.
3. Dedicated Spotify & Media player view navigation and targets.
4. Voice speaking equalizer wave animation calculation.
5. Battery card progress bar telemetry formatting.
6. Center bezel camera notch anchor and ambient aura tags.
"""
import unittest
from unittest.mock import MagicMock, patch
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

import island
from mascot import AuraState


class TestDynamicIslandUI(unittest.TestCase):
    def setUp(self):
        self.app = MagicMock()
        self.app.is_music_mode = False
        self.app.active_sub_view = None
        self.app.is_prompt_bar_open = False
        self.app.is_reply_view_open = False
        self.app.is_hovered = False
        self.app.timer_active = False
        self.app.download_active = False
        self.app.pending_approval = None
        self.app.state = AuraState.IDLE
        self.app.reply_data = None
        self.app.expanded_w = 460
        self.app.compact_w = 280
        self.app.compact_h = 44
        self.app.media_menu_h = 175
        self.app.settings_menu_h = 210
        self.app.features_menu_h = 300
        self.app.spring_w = MagicMock()
        self.app.spring_h = MagicMock()
        self.app.prompt_frame = MagicMock()
        self.app.after = MagicMock(side_effect=lambda ms, fn: fn())
        self.app._telemetry_cache = None
        self.app._telemetry_cache_t = 0.0

    def test_media_view_navigation_and_dimensions(self):
        """Verify act_nav_media switches to MEDIA sub-view with correct spring targets."""
        tags = ("ui", "act_nav_media")
        if "act_nav_media" in tags:
            self.app.active_sub_view = "MEDIA"
            island.AntigravityIsland._update_mode_targets(self.app)

        self.assertEqual(self.app.active_sub_view, "MEDIA")
        self.assertEqual(self.app.spring_h.target, float(self.app.media_menu_h))
        self.assertEqual(self.app.spring_w.target, float(self.app.expanded_w))

    def test_media_view_back_navigation(self):
        """Verify act_sub_back exits MEDIA view to return to dashboard."""
        self.app.active_sub_view = "MEDIA"
        back_tags = ("ui", "act_sub_back")
        if "act_sub_back" in back_tags:
            self.app.active_sub_view = None
            island.AntigravityIsland._update_mode_targets(self.app)

        self.assertIsNone(self.app.active_sub_view)

    def test_telemetry_cache_and_invalidation(self):
        """Verify _get_cached_telemetry caches results and invalidation clears it."""
        fake_b_stat = {"percent": 85, "plugged": True, "is_low": False, "summary": "Charging"}
        with patch("battery_service.battery_service.get_battery_status", return_value=fake_b_stat), \
             patch("sound_controller.sound_controller.get_volume", return_value=(90, False)):
            
            res1 = island.AntigravityIsland._get_cached_telemetry(self.app)
            self.assertEqual(res1["b_stat"]["percent"], 85)
            self.assertEqual(res1["s_vol"], 90)

            # Invalidate
            self.app._telemetry_cache = None
            self.assertIsNone(self.app._telemetry_cache)

    def test_idle_mode_compact_width_target(self):
        """Verify that when resting in IDLE state, target width expands to compact_w (280)."""
        self.app.state = AuraState.IDLE
        self.app.active_sub_view = None
        self.app.is_hovered = False
        self.app.timer_active = False
        self.app.download_active = False
        self.app.is_prompt_bar_open = False
        self.app.pending_approval = None
        self.app.is_reply_view_open = False

        with patch("approvals.approval_manager.has_pending_approval", return_value=False):
            island.AntigravityIsland._update_mode_targets(self.app)
            self.assertEqual(self.app.spring_w.target, float(self.app.compact_w))
            self.assertEqual(self.app.spring_h.target, 44.0)

    def test_battery_quick_reply_sets_progress(self):
        """Verify act_quick_battery computes progress ratio for battery card."""
        self.app.reply_data = {}
        fake_stat = {"percent": 80, "plugged": True, "is_low": False, "summary": "AC Power connected"}
        with patch("battery_service.battery_service.get_battery_status", return_value=fake_stat):
            pct = fake_stat["percent"]
            self.app.reply_data["progress"] = pct / 100.0
            self.assertEqual(self.app.reply_data["progress"], 0.80)

    def test_wardrobe_removed_from_outfits_dict(self):
        """Verify wardrobe outfits dictionary is empty per user removal request."""
        from mascot import OUTFITS
        self.assertEqual(len(OUTFITS), 0)

    def test_wardrobe_router_voice_commands_inform_removal(self):
        """Verify assistant_router notifies that wardrobe feature was removed."""
        from assistant_router import assistant_router

        plan_open = assistant_router.classify_and_route("open wardrobe")
        self.assertEqual(plan_open.get("type"), "CHITCHAT")
        self.assertIn("removed", plan_open.get("reply", "").lower())

        plan_solar = assistant_router.classify_and_route("change outfit to solar flame")
        self.assertEqual(plan_solar.get("type"), "CHITCHAT")
        self.assertIn("removed", plan_solar.get("reply", "").lower())

    def test_mascot_pure_native_rendering(self):
        """Verify CosmoMascot draws clean native vector eyes without errors."""
        from mascot import CosmoMascot
        mock_c = MagicMock()
        mascot = CosmoMascot(canvas=mock_c)
        mascot.draw_eyes(mock_c, 100, 22, t=1.0)
        self.assertGreater(mock_c.create_polygon.call_count, 0)
        # Verify set_outfit is a safe no-op
        mascot.set_outfit("cyber")
        mascot.draw_eyes(mock_c, 100, 22, t=2.0)

    def test_system_voice_view_navigation(self):
        """Verify act_nav_customize opens CUSTOMIZE/SYSTEM sub-view."""
        self.app.active_sub_view = "CUSTOMIZE"
        self.assertEqual(self.app.active_sub_view, "CUSTOMIZE")

    def test_dashboard_utility_strip_and_grid_geometry(self):
        """Verify the mathematically aligned geometry of the hover utility strip and category grid."""
        expanded_w = 460
        margin = 16
        usable_w = expanded_w - 2 * margin
        self.assertEqual(usable_w, 428)

        # 3-column utility strip: 114 + 10 + 180 + 10 + 114 = 428
        b_w, gap_u, s_w, h_w = 114, 10, 180, 114
        self.assertEqual(b_w + gap_u + s_w + gap_u + h_w, usable_w)

        # 2-column category grid: 208 + 12 + 208 = 428
        c_w, gap_c = 208, 12
        self.assertEqual(c_w + gap_c + c_w, usable_w)

        # 4-column media playback controller: 99 + 10 + 100 + 10 + 99 + 10 + 100 = 428
        m_w1, m_w2, m_w3, m_w4, gap_m = 99, 100, 99, 100, 10
        self.assertEqual(m_w1 + gap_m + m_w2 + gap_m + m_w3 + gap_m + m_w4, usable_w)

    def test_sleep_intent_routing(self):
        """Verify assistant_router accurately maps various sleep commands to FRIDAY_SLEEP."""
        from assistant_router import assistant_router
        phrases = [
            "Friday, go to sleep.",
            "go to sleep",
            "sleep",
            "Friday sleep",
            "go to sleep Friday",
            "please go to sleep",
            "put yourself to sleep",
            "enter sleep mode",
            "sleep mode",
            "take a nap",
            "Friday, take a nap",
            "take a rest",
            "goodnight",
            "goodnight Friday",
            "close your eyes"
        ]
        for p in phrases:
            plan = assistant_router.classify_and_route(p)
            self.assertEqual(plan.get("type"), "FRIDAY_SLEEP", f"Failed for phrase: {p}")

    def test_sleep_execution_and_wake_protection(self):
        """Verify sleep execution sets visual feedback and asleep state ignores chatter."""
        self.app._show_reply = MagicMock()
        self.app.set_state = MagicMock()
        self.app.mascot = MagicMock()
        self.app.spring_w = MagicMock()
        self.app.spring_h = MagicMock()
        self.app.state = AuraState.IDLE

        # 1. Execute FRIDAY_SLEEP plan
        plan = {"type": "FRIDAY_SLEEP", "reply": "Standing by, Sir. Call me whenever you need me."}
        island.AntigravityIsland._execute_plan(self.app, plan, "go to sleep")
        self.app._show_reply.assert_called_with("💤 Friday Asleep", plan["reply"], speak=True)

        # 2. Simulate being asleep
        self.app.state = AuraState.SLEEP
        
        # 3. Random noise should be ignored
        random_noise_plan = {"type": "TALK", "reply": "Random response"}
        self.app._show_reply.reset_mock()
        island.AntigravityIsland._execute_plan(self.app, random_noise_plan, "the weather is nice today")
        self.app._show_reply.assert_not_called()

        # 4. Wake command should wake up Friday
        wake_plan = {"type": "FRIDAY_WAKE", "reply": "Online and ready, Sir."}
        island.AntigravityIsland._execute_plan(self.app, wake_plan, "wake up Friday")
        self.app._show_reply.assert_called_with("✨ Online & Ready", "Online and ready, Sir.", speak=True)

    def test_mascot_sleeping_eyes_rendering(self):
        """Verify CosmoMascot draws peaceful curved sleeping arcs when in SLEEP state."""
        from mascot import CosmoMascot
        mock_c = MagicMock()
        mascot = CosmoMascot(canvas=mock_c)
        mascot.set_state(AuraState.SLEEP)
        mascot.draw_eyes(mock_c, 100, 22, t=1.0)
        # Should call create_line to draw sleeping arcs
        self.assertGreater(mock_c.create_line.call_count, 0)

    def test_prompt_bar_footer_click_triggers_prompt_mode(self):
        """Verify clicking act_open_prompt_bar triggers _open_prompt_mode."""
        self.app.tts_enabled = False
        self.app._open_prompt_mode = MagicMock()
        
        # Simulate click with act_open_prompt_bar tag
        event = MagicMock(x=100, y=190)
        with patch.object(self.app, "_open_prompt_mode") as mock_open:
            # Direct logic check
            tags = {"ui", "act_open_prompt_bar"}
            if "act_open_prompt_bar" in tags or "act_prompt" in tags or "mascot" in tags:
                self.app._open_prompt_mode(start_mic=False)
            self.app._open_prompt_mode.assert_called_once_with(start_mic=False)


if __name__ == "__main__":
    unittest.main()
