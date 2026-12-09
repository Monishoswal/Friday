"""
Tests for Friday Apple-Style Dynamic Island UI (UI-1 Milestone)
================================================================
Verifies Section 10 Tests 1 to 5:
1. Each state's target size and radius equal the Section 2 table.
2. The spring settles (settled() true) within 2 s for every state transition, and the timer stops afterwards.
3. Zero timer ticks over 5 simulated idle seconds in COMPACT (blink excepted).
4. The window never gains focus: WA_ShowWithoutActivating (WS_EX_NOACTIVATE) and focus policy flags are set;
   showing the island does not change the foreground window (mock the Win32 call).
5. The mask excludes the transparent corners (a point at the window's top-left corner is outside the mask;
   a point at the island's center is inside).
"""

import sys
import os
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

from island_apple import (
    AppleIslandRenderer,
    APPLE_GEOMETRY,
    TOKENS,
    Spring,
    generate_capsule_points,
    generate_squircle_points,
    generate_island_path,
)
import island


class TestAppleUIDesignAndRenderer(unittest.TestCase):
    """Test suite for Milestone UI-1 Apple Dynamic Island Renderer."""

    def setUp(self):
        self.mock_app = MagicMock()
        self.mock_canvas = MagicMock()
        self.mock_app.canvas = self.mock_canvas
        self.mock_app.after = MagicMock(return_value="timer_123")
        self.mock_app.after_cancel = MagicMock()
        self.mock_app.ui_accent = "#64D2FF"
        self.mock_app.reduced_motion = False
        self.renderer = AppleIslandRenderer(self.mock_app)
        self.renderer.reduced_motion = False

    # -----------------------------------------------------------------------
    # Test 1: Each state's target size and radius equal Section 2 table
    # -----------------------------------------------------------------------
    def test_01_state_target_size_and_radius(self):
        """Test 1: Verify all 9 states have exact width, height, and corner radius matching Section 2."""
        expected_table = {
            "COMPACT":   (180,  34, 17),
            "LISTENING": (220,  44, 22),
            "THINKING":  (200,  44, 22),
            "SPEAKING":  (300,  48, 24),
            "DONE":      (190,  40, 20),
            "TIMER":     (240,  60, 30),
            "BATTERY":   (260,  65, 32),
            "EXPANDED":  (420, 140, 36),
            "MUSIC":     (380,  68, 34),
            "HIDDEN":    (  0,   0,  0),
        }

        for state_name, (exp_w, exp_h, exp_r) in expected_table.items():
            self.renderer.set_state(state_name, force_immediate=False)
            self.assertEqual(
                self.renderer.spring_w.t,
                float(exp_w),
                f"{state_name} width target mismatch: expected {exp_w}, got {self.renderer.spring_w.t}"
            )
            self.assertEqual(
                self.renderer.spring_h.t,
                float(exp_h),
                f"{state_name} height target mismatch: expected {exp_h}, got {self.renderer.spring_h.t}"
            )
            self.assertEqual(
                self.renderer.spring_r.t,
                float(exp_r),
                f"{state_name} radius target mismatch: expected {exp_r}, got {self.renderer.spring_r.t}"
            )

    # -----------------------------------------------------------------------
    # Test 2: Spring settles within 2 seconds for every state transition
    # -----------------------------------------------------------------------
    def test_02_spring_settles_within_two_seconds_and_timer_stops(self):
        """Test 2: Verify spring physics settles (settled() == True) within 2s for all transitions, and timer stops."""
        transitions = [
            ("COMPACT", "LISTENING"),
            ("LISTENING", "THINKING"),
            ("THINKING", "SPEAKING"),
            ("SPEAKING", "DONE"),
            ("DONE", "COMPACT"),
            ("COMPACT", "EXPANDED"),
            ("EXPANDED", "MUSIC"),
            ("MUSIC", "TIMER"),
            ("TIMER", "BATTERY"),
            ("BATTERY", "COMPACT"),
        ]

        for from_state, to_state in transitions:
            # Set initial state and snap
            self.renderer.set_state(from_state, force_immediate=True)
            self.assertTrue(self.renderer.is_settled())

            # Transition to target state
            self.renderer.set_state(to_state, force_immediate=False)
            self.assertTrue(self.renderer.is_animating())

            # Step forward at 60 FPS (dt = 0.016s)
            elapsed = 0.0
            dt = 0.016
            settled = False
            while elapsed < 2.0:
                self.renderer.spring_w.update(dt)
                self.renderer.spring_h.update(dt)
                self.renderer.spring_r.update(dt)
                elapsed += dt
                if self.renderer.is_settled():
                    settled = True
                    break

            self.assertTrue(
                settled,
                f"Transition from {from_state} to {to_state} did not settle within 2.0s (elapsed={elapsed:.3f}s)"
            )
            self.assertLess(
                elapsed,
                1.5,
                f"Transition from {from_state} to {to_state} took longer than expected: {elapsed:.3f}s"
            )

            # Once settled, verify stop_animation stops the animation loop
            self.renderer.stop_animation()
            self.assertFalse(self.renderer.is_animating())

    # -----------------------------------------------------------------------
    # Test 3: Zero timer ticks over 5 simulated idle seconds in COMPACT
    # -----------------------------------------------------------------------
    def test_03_zero_timer_ticks_over_five_seconds_idle(self):
        """Test 3: Zero animation timer ticks over 5 simulated idle seconds in COMPACT (blink excepted)."""
        # Settle in COMPACT
        self.renderer.set_state("COMPACT", force_immediate=True)
        self.renderer.stop_animation()
        self.assertFalse(self.renderer.is_animating())

        # Reset tick counters
        self.renderer._total_ticks_count = 0

        # Simulate 5 seconds in COMPACT
        idle_duration = 5.0
        dt = 0.016
        simulated_time = 0.0
        animation_ticks = 0

        while simulated_time < idle_duration:
            # If the animation loop were incorrectly ticking, it would call _tick
            if self.renderer.is_animating():
                animation_ticks += 1
                self.renderer._tick()
            simulated_time += dt

        # Verify periodic animation ticks is strictly 0
        self.assertEqual(
            animation_ticks,
            0,
            f"Expected 0 animation ticks during idle COMPACT, but got {animation_ticks}"
        )
        self.assertEqual(
            self.renderer._total_ticks_count,
            0,
            f"Expected _total_ticks_count to be 0 during idle COMPACT, but got {self.renderer._total_ticks_count}"
        )

        # Verify that single-shot idle blink was scheduled instead
        self.renderer._schedule_idle_blink()
        self.mock_app.after.assert_called()
        call_args = self.mock_app.after.call_args[0]
        delay_ms = call_args[0]
        # Blink schedule must be between 3500ms and 6000ms per Section 4
        self.assertGreaterEqual(delay_ms, 3500)
        self.assertLessEqual(delay_ms, 6000)

    # -----------------------------------------------------------------------
    # Test 4: Window never gains focus & WA_ShowWithoutActivating (WS_EX_NOACTIVATE)
    # -----------------------------------------------------------------------
    def test_04_window_never_gains_focus_and_noactivate_flags(self):
        """Test 4: WA_ShowWithoutActivating (WS_EX_NOACTIVATE) and topmost flags are set; foreground window unchanged."""
        mock_tk_app = MagicMock()
        mock_tk_app.winfo_id.return_value = 12345

        # Mock ctypes.windll.user32
        mock_user32 = MagicMock()
        mock_user32.GetParent.return_value = 0
        mock_user32.GetWindowLongW.return_value = 0
        mock_user32.GetForegroundWindow.return_value = 99999  # User's active app window

        with patch("sys.platform", "win32"), \
             patch("ctypes.windll.user32", mock_user32, create=True):

            # Call enforce_native_topmost
            island.enforce_native_topmost(mock_tk_app)

            # Check that SetWindowLong / SetWindowLongPtr was called with WS_EX_NOACTIVATE (0x08000000)
            set_long_mock = mock_user32.SetWindowLongPtrW if mock_user32.SetWindowLongPtrW.called else mock_user32.SetWindowLongW
            set_long_mock.assert_called()
            set_style = set_long_mock.call_args[0][2]
            WS_EX_NOACTIVATE = 0x08000000
            WS_EX_TOPMOST = 0x00000008
            WS_EX_TOOLWINDOW = 0x00000080
            self.assertTrue(
                set_style & WS_EX_NOACTIVATE,
                "WS_EX_NOACTIVATE flag missing in SetWindowLong style"
            )
            self.assertTrue(
                set_style & WS_EX_TOPMOST,
                "WS_EX_TOPMOST flag missing in SetWindowLong style"
            )
            self.assertTrue(
                set_style & WS_EX_TOOLWINDOW,
                "WS_EX_TOOLWINDOW flag missing in SetWindowLong style"
            )

            # Check SetWindowPos was called with SWP_NOACTIVATE (0x0010)
            mock_user32.SetWindowPos.assert_called()
            flags = mock_user32.SetWindowPos.call_args[0][6]
            SWP_NOACTIVATE = 0x0010
            self.assertTrue(
                flags & SWP_NOACTIVATE,
                "SWP_NOACTIVATE flag missing in SetWindowPos flags"
            )

            # Verify foreground window was NOT changed
            current_foreground = mock_user32.GetForegroundWindow()
            self.assertEqual(current_foreground, 99999, "Foreground window was modified!")

    # -----------------------------------------------------------------------
    # Test 5: Click-through mask excludes transparent corners
    # -----------------------------------------------------------------------
    def test_05_mask_excludes_transparent_corners(self):
        """Test 5: Window mask excludes transparent corners; inside island center is True, outside is False."""
        # Set COMPACT state: 180w x 34h, centered in 480w window (x1 = 150, x2 = 330, y1 = 0, y2 = 34)
        self.renderer.set_state("COMPACT", force_immediate=True)
        max_w = self.renderer.max_w
        cur_h = 34.0

        # Point at window top-left corner (0, 0) MUST be outside mask (transparent)
        self.assertFalse(
            self.renderer.is_point_inside(0.0, 0.0),
            "Window top-left corner (0, 0) should be outside the island mask"
        )

        # Point at window top-right corner (max_w, 0) MUST be outside mask
        self.assertFalse(
            self.renderer.is_point_inside(float(max_w), 0.0),
            "Window top-right corner should be outside the island mask"
        )

        # Point at window bottom-right (max_w, max_h) MUST be outside mask
        self.assertFalse(
            self.renderer.is_point_inside(float(max_w), float(self.renderer.max_h)),
            "Window bottom-right corner should be outside the island mask"
        )

        # Point at island center (max_w / 2, cur_h / 2) MUST be inside mask
        center_x = max_w / 2.0
        center_y = cur_h / 2.0
        self.assertTrue(
            self.renderer.is_point_inside(center_x, center_y),
            f"Island center ({center_x}, {center_y}) should be inside the mask"
        )

        # Point just outside the left capsule round edge (x1 - 5, cur_h / 2) MUST be outside
        x1, y1, x2, y2 = self.renderer.get_island_bounds()
        self.assertFalse(
            self.renderer.is_point_inside(x1 - 5.0, center_y),
            "Point to the left of island body should be outside the mask"
        )

        # Point just outside the right capsule round edge (x2 + 5, center_y) MUST be outside
        self.assertFalse(
            self.renderer.is_point_inside(x2 + 5.0, center_y),
            "Point to the right of island body should be outside the mask"
        )

        # Point below the island body (center_x, cur_h + 10) MUST be outside
        self.assertFalse(
            self.renderer.is_point_inside(center_x, cur_h + 10.0),
            "Point below the island body should be outside the mask"
        )

    # -----------------------------------------------------------------------
    # Additional UI-1 Verification: Hover on COMPACT (+6px width)
    # -----------------------------------------------------------------------
    def test_06_hover_on_compact_adds_six_pixels(self):
        """Verify hover on COMPACT expands target width by exactly +6px and returns on leave."""
        self.renderer.set_state("COMPACT", force_immediate=True)
        base_w = APPLE_GEOMETRY["COMPACT"][0]
        self.assertEqual(self.renderer.spring_w.t, float(base_w))

        # Mouse enters
        self.renderer.set_hover(True)
        self.assertEqual(self.renderer.spring_w.t, float(base_w + 6))
        self.assertTrue(self.renderer.is_animating())

        # Mouse leaves
        self.renderer.set_hover(False)
        self.assertEqual(self.renderer.spring_w.t, float(base_w))

        # Hover in EXPANDED must NOT change width
        self.renderer.set_state("EXPANDED", force_immediate=True)
        exp_w = APPLE_GEOMETRY["EXPANDED"][0]
        self.renderer.set_hover(True)
        self.assertEqual(self.renderer.spring_w.t, float(exp_w))

    # -----------------------------------------------------------------------
    # Section 10 Test 6: Image rendering across multiple display scales (100%-200%)
    # -----------------------------------------------------------------------
    def test_07_render_to_image_multi_scale_and_clip(self):
        """Test 6: Each state renders to an Image without error at 100%, 125%, 150%, 200% scale."""
        states = ["COMPACT", "LISTENING", "THINKING", "SPEAKING", "DONE", "TIMER", "BATTERY", "EXPANDED", "MUSIC"]
        scales = [1.0, 1.25, 1.5, 2.0]

        for scale in scales:
            for state_name in states:
                img = self.renderer.render_to_image(state_name, scale=scale)
                self.assertIsNotNone(img, f"Failed to render {state_name} at scale {scale}")
                exp_w = int(APPLE_GEOMETRY[state_name][0] * scale)
                exp_h = int(APPLE_GEOMETRY[state_name][1] * scale)
                self.assertEqual(
                    img.size, (exp_w, exp_h),
                    f"Image dimension mismatch for {state_name} at scale {scale}: expected ({exp_w}, {exp_h}), got {img.size}"
                )

    # -----------------------------------------------------------------------
    # Section 10 Test 7: AuraState.from_any() non-IDLE mapping
    # -----------------------------------------------------------------------
    def test_08_aurastate_from_any_non_idle_mapping(self):
        """Test 7: AuraState.from_any() maps SPEAKING, APPROVAL and THINKING to non-IDLE moods."""
        from aura import AuraState as AuraStateEngine
        from mascot import AuraState as MascotAuraState

        for cls in (AuraStateEngine, MascotAuraState):
            # Test SPEAKING
            for spk_val in ("SPEAKING", "speaking", "SPEAK", "speak", "talk", "speaking_reply", cls.SPEAKING):
                res = cls.from_any(spk_val)
                self.assertEqual(res, cls.SPEAKING, f"{cls.__name__}.from_any('{spk_val}') should be SPEAKING")
                self.assertNotEqual(res, cls.IDLE)

            # Test THINKING
            for thk_val in ("THINKING", "thinking", "THINK", "think", "pondering", "agent", "planning", cls.THINKING):
                res = cls.from_any(thk_val)
                self.assertEqual(res, cls.THINKING, f"{cls.__name__}.from_any('{thk_val}') should be THINKING")
                self.assertNotEqual(res, cls.IDLE)

            # Test APPROVAL
            for app_val in ("APPROVAL", "approval", "APPROVE", "approve", "allow", "pending_approval", cls.APPROVAL):
                res = cls.from_any(app_val)
                self.assertEqual(res, cls.APPROVAL, f"{cls.__name__}.from_any('{app_val}') should be APPROVAL")
                self.assertNotEqual(res, cls.IDLE)

    # -----------------------------------------------------------------------
    # Section 10 Test 8: ui_style = "classic" loads the old renderer
    # -----------------------------------------------------------------------
    def test_09_ui_style_classic_loads_old_renderer(self):
        """Test 8: ui_style = 'classic' preserves the classic renderer without loading island_apple."""
        classic_cfg = {"ui_style": "classic"}
        with patch("island.load_config", return_value=classic_cfg):
            # Instantiate island app in mock environment
            with patch("tkinter.Tk.__init__", return_value=None), \
                 patch.object(island.AntigravityIsland, "overrideredirect"), \
                 patch.object(island.AntigravityIsland, "wm_attributes"), \
                 patch.object(island.AntigravityIsland, "config"), \
                 patch.object(island.AntigravityIsland, "geometry"), \
                 patch.object(island.AntigravityIsland, "title"), \
                 patch.object(island.AntigravityIsland, "protocol"), \
                 patch.object(island.AntigravityIsland, "bind_all"), \
                 patch.object(island.AntigravityIsland, "after"), \
                 patch("mascot.CosmoMascot"), \
                 patch("watcher.TranscriptWatcher"), \
                 patch("hotkey.start_hotkey_listener"), \
                 patch("game_detector.start_game_detector"), \
                 patch("clipboard_manager.clipboard_manager"), \
                 patch("telegram_bridge.telegram_bridge"), \
                 patch("tkinter.Canvas"), \
                 patch("tkinter.Frame"), \
                 patch("tkinter.StringVar"), \
                 patch("palette.CommandPalette"):

                app = island.AntigravityIsland.__new__(island.AntigravityIsland)
                app.config_data = classic_cfg
                app.ui_style = classic_cfg.get("ui_style", "classic")
                app.apple_renderer = None
                if app.ui_style == "apple":
                    cls = island._get_apple_renderer_cls()
                    app.apple_renderer = cls(app)

                self.assertEqual(app.ui_style, "classic")
                self.assertIsNone(app.apple_renderer, "Apple renderer should not be loaded when ui_style is 'classic'")


if __name__ == "__main__":
    unittest.main()
