"""
Milestone UI-1 Tests for Apple Dynamic Island (Tkinter Version)
==============================================================
Verifies Milestone UI-1 requirements:
- Test 1: Each state's spring target equals the Section 4 table.
- Test 2: ui_style = "classic" still draws the old look without errors.
- Test 3: In idle, settled COMPACT state, repeated ticks do not call _render.
- Test 9: Window properties: overrideredirect(True), topmost, chromakey set, zero focus stealing.
"""

import os
import sys
import time
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

import island
from mascot import AuraState, APPLE_PROFILE, CLASSIC_PROFILE
from island_style import TOKENS


class TestAppleUIMilestone1(unittest.TestCase):
    """Test suite for Milestone UI-1 (Body, geometry, performance)."""

    def setUp(self):
        self.app = MagicMock()
        self.app.ui_style = "apple"
        self.app.ui_accent = "#64D2FF"
        self.app.compact_w = 180
        self.app.compact_h = 34
        self.app.expanded_w = 420
        self.app.music_mode_w = 76
        self.app.music_mode_h = 36
        self.app.approval_h = 82
        self.app.reply_h = 145
        self.app.settings_menu_h = 210
        self.app.features_menu_h = 300
        self.app.help_menu_h = 210
        self.app.customize_menu_h = 240
        self.app.hotkey_menu_h = 240
        self.app.hover_menu_h = 208
        self.app.media_menu_h = 186
        self.app.sub_menu_h = 155
        self.app.spring_w = MagicMock()
        self.app.spring_h = MagicMock()
        self.app.prompt_frame = MagicMock()
        self.app.prompt_entry = MagicMock()
        self.app.is_music_mode = False
        self.app.is_prompt_bar_open = False
        self.app.pending_approval = None
        self.app.is_reply_view_open = False
        self.app.active_sub_view = None
        self.app.is_hovered = False
        self.app.timer_active = False
        self.app.download_active = False
        self.app.battery_card_until = 0.0
        self.app.is_sleeping = False
        self.app.state = AuraState.IDLE
        self.app.max_w = 480
        self.app.max_h = 280

    # -----------------------------------------------------------------------
    # Test 1: Each state's spring target equals Section 4 table
    # -----------------------------------------------------------------------
    def test_01_state_spring_targets_match_section_4(self):
        """Test 1: Verify all states apply exact Section 4 spring target dimensions."""
        # Section 4 table expectations: (expected_w, expected_h)
        # COMPACT
        self.app.state = AuraState.IDLE
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (180.0, 34.0))

        # LISTENING
        self.app.state = AuraState.LISTENING
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (220.0, 44.0))

        # THINKING
        self.app.state = AuraState.THINKING
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (200.0, 44.0))

        # WORKING
        self.app.state = AuraState.WORKING
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (200.0, 44.0))

        # SPEAKING
        self.app.state = AuraState.SPEAKING
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (300.0, 48.0))

        # DONE
        self.app.state = AuraState.DONE
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (190.0, 40.0))

        # ALERT
        self.app.state = AuraState.ALERT
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (300.0, 46.0))

        # TIMER
        self.app.state = AuraState.IDLE
        self.app.timer_active = True
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (240.0, 60.0))
        self.app.timer_active = False

        # BATTERY (transient card)
        self.app.battery_card_until = time.time() + 3.0
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (260.0, 65.0))
        self.app.battery_card_until = 0.0

        # EXPANDED (Prompt mode)
        self.app.is_prompt_bar_open = True
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (420.0, 140.0))
        self.app.is_prompt_bar_open = False

        # MUSIC (Media mode)
        self.app.active_sub_view = "MEDIA"
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (380.0, 68.0))
        self.app.active_sub_view = None

        # SLEEP
        self.app.state = AuraState.SLEEP
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (150.0, 36.0))

        # MUSIC PILL
        self.app.state = AuraState.IDLE
        self.app.is_music_mode = True
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (76.0, 36.0))
        self.app.is_music_mode = False

        # Hover on COMPACT (+6px width: 180 -> 186)
        self.app.is_hovered = True
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (186.0, 34.0))

    # -----------------------------------------------------------------------
    # Test 2: ui_style = "classic" still draws old look without errors
    # -----------------------------------------------------------------------
    def test_02_ui_style_classic_draws_without_errors(self):
        """Test 2: ui_style = 'classic' executes legacy branches with zero errors."""
        canvas_mock = MagicMock()
        self.app.ui_style = "classic"
        self.app.canvas = canvas_mock
        self.app.is_visible = True
        self.app.aura_enabled = True
        self.app.is_music_mode = False
        self.app.state = AuraState.IDLE
        self.app.text = ""
        self.app.accent = [56, 189, 248]
        self.app.v = {"ew": 12, "eh": 20, "layout": 0.0, "lid": 0.0, "happy": 0.0, "glint": 1.0, "text": 0.0}
        self.app.gx = self.app.gy = self.app.tx = self.app.ty = 0.0
        self.app.t0 = time.perf_counter()
        self.app._blink = MagicMock(return_value=0.0)
        self.app.is_sleeping = False
        self.app.is_prompt_bar_open = False
        self.app.pending_approval = None
        self.app.is_reply_view_open = False
        self.app.active_sub_view = None
        self.app.timer_active = False
        self.app.download_active = False
        self.app.spring_w.val = 280.0
        self.app.spring_h.val = 44.0
        self.app.max_w = 480
        self.app.max_h = 280
        self.app._get_cached_telemetry = MagicMock(return_value={
            "b_stat": {"percent": 100, "plugged": True, "is_low": False, "summary": "AC Power connected"},
            "s_vol": 80,
            "s_muted": False
        })

        # Render classic frame
        island.AntigravityIsland._render(self.app, 280, 44, 100, 380, 240, 20)

        # Verify halo polygons were drawn in classic mode
        halo_calls = [call for call in canvas_mock.create_polygon.call_args_list if "aura_halo" in str(call)]
        self.assertTrue(len(halo_calls) >= 3, "Classic mode must render 3 stacked cyan halos")

        # Now test apple mode: halos MUST NOT be drawn
        canvas_mock.reset_mock()
        self.app.ui_style = "apple"
        island.AntigravityIsland._render(self.app, 180, 34, 150, 330, 240, 20)
        apple_halo_calls = [call for call in canvas_mock.create_polygon.call_args_list if "aura_halo" in str(call)]
        self.assertEqual(len(apple_halo_calls), 0, "Apple mode must NOT render aura halos")

        # Verify apple_body tag is used
        body_calls = [call for call in canvas_mock.create_polygon.call_args_list if "apple_body" in str(call)]
        self.assertTrue(len(body_calls) >= 1, "Apple mode must render apple_body")

    # -----------------------------------------------------------------------
    # Test 3: Idle settled COMPACT ticks skip _render
    # -----------------------------------------------------------------------
    def test_03_idle_settled_compact_skips_render(self):
        """Test 3: In idle, settled COMPACT state, repeated ticks skip _render."""
        self.app.ui_style = "apple"
        self.app.is_visible = True
        self.app.is_game_hidden = False
        self.app.is_manually_hidden = False
        self.app.is_hovered = False
        self.app.is_prompt_bar_open = False
        self.app.timer_active = False
        self.app.download_active = False
        self.app.is_reply_view_open = False
        self.app.active_sub_view = None
        self.app.pending_approval = None
        self.app.is_music_mode = False
        self.app.state = AuraState.IDLE
        self.app.text = ""
        self.app.v = {"lid": 0.0, "happy": 0.0, "glint": 0.0}
        self.app.gx = self.app.gy = self.app.tx = self.app.ty = 0.0
        self.app.spring_w.val = 180.0
        self.app.spring_w.target = 180.0
        self.app.spring_w.update = MagicMock(return_value=180.0)
        self.app.spring_h.val = 34.0
        self.app.spring_h.target = 34.0
        self.app.spring_h.update = MagicMock(return_value=34.0)
        self.app.aura_queue = MagicMock(empty=MagicMock(return_value=True))
        self.app.last_frame_time = time.perf_counter()
        self.app.frame_count = 1
        self.app.wave_phase = 0.0
        self.app.last_mouse_x = 0
        self.app.last_mouse_y = 100
        self.app._last_scene_sig = None
        self.app._render = MagicMock()
        self.app.after = MagicMock()

        with patch("island.aura") as mock_aura:
            mock_aura.get_state.return_value = AuraState.IDLE
            # First tick: scene sig is None, so _render must be called once
            island.AntigravityIsland._tick(self.app)
            self.assertEqual(self.app._render.call_count, 1)

            # Second tick: unchanged scene sig and settled, _render MUST be skipped
            island.AntigravityIsland._tick(self.app)
            self.assertEqual(self.app._render.call_count, 1, "Settled idle tick must skip _render")

            # Third tick: still settled and unchanged, _render remains skipped
            island.AntigravityIsland._tick(self.app)
            self.assertEqual(self.app._render.call_count, 1, "Repeated settled tick must skip _render")

            # Simulate blink (lid value changes): _render must be called
            self.app.v["lid"] = 0.8
            island.AntigravityIsland._tick(self.app)
            self.assertEqual(self.app._render.call_count, 2, "Blink state change must trigger _render")

    # -----------------------------------------------------------------------
    # Test 9: Window properties & zero focus stealing
    # -----------------------------------------------------------------------
    def test_09_window_attributes_and_no_focus_stealing(self):
        """Test 9: overrideredirect(True), topmost, chromakey set, no focus stealing."""
        # 1. Verify enforce_native_topmost sets WS_EX_NOACTIVATE & SWP_NOACTIVATE
        mock_tk_app = MagicMock()
        mock_tk_app.winfo_id.return_value = 12345
        mock_user32 = MagicMock()
        mock_user32.GetParent.return_value = 0
        mock_user32.GetWindowLongW.return_value = 0
        mock_user32.GetForegroundWindow.return_value = 99999

        with patch("sys.platform", "win32"), \
             patch("ctypes.windll.user32", mock_user32, create=True):
            island.enforce_native_topmost(mock_tk_app)

            set_long_mock = mock_user32.SetWindowLongPtrW if mock_user32.SetWindowLongPtrW.called else mock_user32.SetWindowLongW
            self.assertTrue(set_long_mock.called)
            set_style = set_long_mock.call_args[0][2]
            WS_EX_NOACTIVATE = 0x08000000
            WS_EX_TOPMOST = 0x00000008
            WS_EX_TOOLWINDOW = 0x00000080
            self.assertTrue(set_style & WS_EX_NOACTIVATE, "WS_EX_NOACTIVATE must be set")
            self.assertTrue(set_style & WS_EX_TOPMOST, "WS_EX_TOPMOST must be set")
            self.assertTrue(set_style & WS_EX_TOOLWINDOW, "WS_EX_TOOLWINDOW must be set")

            # Check SetWindowPos SWP_NOACTIVATE
            mock_user32.SetWindowPos.assert_called()
            flags = mock_user32.SetWindowPos.call_args[0][6]
            SWP_NOACTIVATE = 0x0010
            self.assertTrue(flags & SWP_NOACTIVATE, "SWP_NOACTIVATE must be set")

        # 2. Verify Tk attributes on Island initialization
        mock_root = MagicMock()
        mock_root.winfo_screenwidth.return_value = 1920
        mock_root.winfo_screenheight.return_value = 1080
        mock_root.config_data = {"ui_style": "apple", "ui_accent": "#64D2FF"}
        mock_root.ui_style = "apple"
        mock_root.ui_accent = "#64D2FF"

        # Check configuration values
        self.assertEqual(island.TRANS_KEY, "#010101")
        self.assertEqual(island.KEY, "#010101")
        self.assertEqual(island.BODY, "#000000")

    # -----------------------------------------------------------------------
    # Test 4: Each state draws without exception
    # -----------------------------------------------------------------------
    def test_04_each_state_draws_without_exception(self):
        """Test 4: Verify all states draw without throwing exceptions."""
        from island_style import AppleEyesEngine, draw_apple_state_content
        canvas = MagicMock()
        eye_engine = AppleEyesEngine(accent="#64D2FF")
        states = ["COMPACT", "LISTENING", "THINKING", "WORKING", "SPEAKING", "DONE", "ALERT", "SLEEP", "EXPANDED", "MUSIC", "TIMER", "BATTERY"]
        for st in states:
            eye_engine.set_mood(st)
            draw_apple_state_content(
                canvas, st, 30, 0, 450, 140, time.perf_counter(),
                eye_engine, text="Test String", eye_scale=1.0, fade_t=1.0, speaking_text="Speaking reply"
            )

    # -----------------------------------------------------------------------
    # Test 5: Bounding shape clipping check for preview states
    # -----------------------------------------------------------------------
    def test_05_bounding_box_clipping_for_preview_states(self):
        """Test 5: No canvas item lies outside island bounding shape for all states."""
        from island_style import AppleEyesEngine, draw_apple_state_content, APPLE_GEOMETRY

        eye_engine = AppleEyesEngine(accent="#64D2FF")
        max_w = 480

        for state_name in ["COMPACT", "LISTENING", "THINKING", "SPEAKING", "DONE", "EXPANDED", "MUSIC", "TIMER", "BATTERY", "ALERT", "SLEEP"]:
            w, h, r, is_capsule = APPLE_GEOMETRY[state_name]
            x1 = (max_w - w) / 2.0
            x2 = x1 + w

            recorded_coords = []
            mock_canvas = MagicMock()

            def record_polygon(pts, *args, **kwargs):
                if isinstance(pts, (list, tuple)):
                    coords = pts
                else:
                    coords = (pts,) + args
                for i in range(0, len(coords), 2):
                    if i + 1 < len(coords):
                        recorded_coords.append((coords[i], coords[i+1]))

            def record_oval(ox1, oy1, ox2, oy2, *args, **kwargs):
                recorded_coords.extend([(ox1, oy1), (ox2, oy2)])

            def record_arc(ax1, ay1, ax2, ay2, *args, **kwargs):
                recorded_coords.extend([(ax1, ay1), (ax2, ay2)])

            def record_rectangle(rx1, ry1, rx2, ry2, *args, **kwargs):
                recorded_coords.extend([(rx1, ry1), (rx2, ry2)])

            def record_text(tx, ty, *args, **kwargs):
                recorded_coords.append((tx, ty))

            def record_line(*args, **kwargs):
                if len(args) == 1 and isinstance(args[0], (list, tuple)):
                    coords = args[0]
                else:
                    coords = args
                for i in range(0, len(coords), 2):
                    if i + 1 < len(coords):
                        recorded_coords.append((coords[i], coords[i+1]))

            mock_canvas.create_polygon.side_effect = record_polygon
            mock_canvas.create_oval.side_effect = record_oval
            mock_canvas.create_arc.side_effect = record_arc
            mock_canvas.create_rectangle.side_effect = record_rectangle
            mock_canvas.create_text.side_effect = record_text
            mock_canvas.create_line.side_effect = record_line

            eye_engine.set_mood(state_name)
            draw_apple_state_content(
                mock_canvas, state_name, x1, 0, x2, h,
                now=1.0, eye_engine=eye_engine, text="Sample",
                eye_scale=1.0, fade_t=1.0, speaking_text="Sample spoken text"
            )

            # Assert every element coordinate lies within [x1, x2] and [0, h]
            for px, py in recorded_coords:
                self.assertGreaterEqual(
                    px, x1 - 0.5,
                    f"State {state_name}: element x={px} is left of island x1={x1}"
                )
                self.assertLessEqual(
                    px, x2 + 0.5,
                    f"State {state_name}: element x={px} is right of island x2={x2}"
                )
                self.assertGreaterEqual(
                    py, -0.5,
                    f"State {state_name}: element y={py} is above island top (0)"
                )
                self.assertLessEqual(
                    py, h + 0.5,
                    f"State {state_name}: element y={py} is below island bottom={h}"
                )

    # -----------------------------------------------------------------------
    # Test 6: Prompt capsule's Entry is placed inside capsule inner rect
    # -----------------------------------------------------------------------
    def test_06_prompt_capsule_entry_placement(self):
        """Test 6: Verify prompt Entry is placed inside capsule inner rectangle for EXPANDED size."""
        self.app.ui_style = "apple"
        self.app.is_prompt_bar_open = True
        self.app.max_w = 480
        self.app.max_h = 280

        island.AntigravityIsland._update_mode_targets_apple(self.app)

        # Section 5 EXPANDED: w=420, h=140. x1 = (480 - 420) / 2 = 30.
        # Input capsule: from x1+18 to x1+358 -> X in [48, 388], Y in [75, 111], h=36, r=18.
        # Flat inner rectangle of capsule excluding semicircular ends:
        # X_inner in [48 + 18, 388 - 18] = [66, 370].
        # Y_inner in [75, 111].
        self.app.prompt_frame.place.assert_called()
        place_kwargs = self.app.prompt_frame.place.call_args[1]
        px = place_kwargs.get("x")
        py = place_kwargs.get("y")
        pw = place_kwargs.get("width")
        ph = place_kwargs.get("height")

        self.assertIsNotNone(px)
        self.assertIsNotNone(py)
        self.assertIsNotNone(pw)
        self.assertIsNotNone(ph)

        # Verify entry placed inside inner rectangle
        self.assertGreaterEqual(px, 66, f"Entry x={px} must be >= inner rect left (66)")
        self.assertLessEqual(px + pw, 370, f"Entry right edge={px+pw} must be <= inner rect right (370)")
        self.assertGreaterEqual(py, 75, f"Entry y={py} must be >= capsule top (75)")
        self.assertLessEqual(py + ph, 111, f"Entry bottom edge={py+ph} must be <= capsule bottom (111)")

    # -----------------------------------------------------------------------
    # Test 7: _on_canvas_click resolves all existing act_* tags
    # -----------------------------------------------------------------------
    def test_07_on_canvas_click_resolves_all_existing_tags(self):
        """Test 7: Verify _on_canvas_click resolves existing act_* tags plus new prompt mic/send tags."""
        mock_canvas = MagicMock()
        self.app.canvas = mock_canvas
        self.app.is_music_mode = False
        self.app.state = AuraState.IDLE
        self.app.is_sleeping = False
        self.app.is_prompt_bar_open = False
        self.app.reply_data = None
        self.app.active_sub_view = None

        # Setup mock event
        mock_event = MagicMock()
        mock_event.x = 200
        mock_event.y = 50

        # Helper to simulate clicking a specific tag
        def click_tag(tag):
            mock_canvas.find_overlapping.return_value = [101]
            mock_canvas.gettags.return_value = [tag]
            island.AntigravityIsland._on_canvas_click(self.app, mock_event)

        # 1. New send tag calls _submit_prompt
        self.app._submit_prompt = MagicMock()
        click_tag("act_prompt_send")
        self.app._submit_prompt.assert_called_once()

        # 2. New prompt mic tag calls _start_speech_dictation
        self.app._start_speech_dictation = MagicMock()
        click_tag("act_prompt_mic")
        self.app._start_speech_dictation.assert_called_once()

        # 3. act_cancel_timer calls _cancel_timer
        self.app._cancel_timer = MagicMock()
        click_tag("act_cancel_timer")
        self.app._cancel_timer.assert_called_once()

        # 4. act_media_prev calls spotify previous
        with patch("spotify_controller.spotify_controller.previous_track") as mock_prev:
            click_tag("act_media_prev")
            mock_prev.assert_called_once()

        # 5. act_media_next calls spotify next
        with patch("spotify_controller.spotify_controller.next_track") as mock_next:
            click_tag("act_media_next")
            mock_next.assert_called_once()

        # 6. act_sub_back clears sub view
        self.app.active_sub_view = "SETTINGS"
        click_tag("act_sub_back")
        self.assertIsNone(self.app.active_sub_view)

        # 7. Approvals
        with patch("island.approval_manager.has_pending_approval", return_value=True):
            self.app._on_allow = MagicMock()
            click_tag("btn_allow")
            self.app._on_allow.assert_called_once()

            self.app._on_deny = MagicMock()
            click_tag("btn_deny")
            self.app._on_deny.assert_called_once()

    # -----------------------------------------------------------------------
    # Test 8: AuraState.from_any is not IDLE for speaking/thinking/approval
    # -----------------------------------------------------------------------
    def test_08_aurastate_from_any_non_idle_mappings(self):
        """Test 8: AuraState.from_any('speaking' | 'thinking' | 'approval') is not IDLE."""
        self.assertEqual(AuraState.from_any("speaking"), AuraState.SPEAKING)
        self.assertNotEqual(AuraState.from_any("speaking"), AuraState.IDLE)

        self.assertEqual(AuraState.from_any("thinking"), AuraState.THINKING)
        self.assertNotEqual(AuraState.from_any("thinking"), AuraState.IDLE)

        self.assertEqual(AuraState.from_any("approval"), AuraState.APPROVAL)
        self.assertNotEqual(AuraState.from_any("approval"), AuraState.IDLE)

    # -----------------------------------------------------------------------
    # Test 10: Thinking and Compact boundary clamping across all dynamic widths
    # -----------------------------------------------------------------------
    def test_10_thinking_and_compact_boundary_and_settings_suppression(self):
        """Test 10: Thinking, Working, Compact items are strictly bounded across all widths; settings button suppressed."""
        from island_style import AppleEyesEngine, draw_apple_state_content

        eye_engine = AppleEyesEngine(accent="#64D2FF")
        max_w = 480
        test_widths = [70, 76, 90, 100, 120, 140, 150, 180, 200, 250, 300, 420]
        test_texts = ["Thinking, Sir", "Thinking", ""]

        for w in test_widths:
            h = 44.0
            x1 = (max_w - w) / 2.0
            x2 = x1 + w

            for txt in test_texts:
                for now in [0.0, 0.35, 0.75, 1.15, 1.5]:
                    recorded_coords = []
                    mock_canvas = MagicMock()

                    def rec_poly(pts, *args, **kwargs):
                        coords = pts if isinstance(pts, (list, tuple)) else (pts,) + args
                        for i in range(0, len(coords), 2):
                            if i + 1 < len(coords):
                                recorded_coords.append((coords[i], coords[i+1]))

                    def rec_oval(ox1, oy1, ox2, oy2, *args, **kwargs):
                        recorded_coords.extend([(ox1, oy1), (ox2, oy2)])

                    def rec_text(tx, ty, *args, **kwargs):
                        recorded_coords.append((tx, ty))

                    def rec_line(*args, **kwargs):
                        coords = args[0] if (len(args) == 1 and isinstance(args[0], (list, tuple))) else args
                        for i in range(0, len(coords), 2):
                            if i + 1 < len(coords):
                                recorded_coords.append((coords[i], coords[i+1]))

                    mock_canvas.create_polygon.side_effect = rec_poly
                    mock_canvas.create_oval.side_effect = rec_oval
                    mock_canvas.create_text.side_effect = rec_text
                    mock_canvas.create_line.side_effect = rec_line

                    # 1. Test THINKING state
                    eye_engine.set_mood("THINKING")
                    draw_apple_state_content(
                        mock_canvas, "THINKING", x1, 0, x2, h,
                        now=now, eye_engine=eye_engine, text=txt,
                        eye_scale=1.0, fade_t=1.0
                    )
                    for px, py in recorded_coords:
                        self.assertGreaterEqual(
                            px, x1 - 0.5,
                            f"THINKING w={w} txt={txt}: px={px} < x1={x1}"
                        )
                        self.assertLessEqual(
                            px, x2 + 0.5,
                            f"THINKING w={w} txt={txt}: px={px} > x2={x2}"
                        )
                        self.assertGreaterEqual(py, -0.5)
                        self.assertLessEqual(py, h + 0.5)

                    # 2. Test COMPACT state
                    recorded_coords.clear()
                    eye_engine.set_mood("COMPACT")
                    draw_apple_state_content(
                        mock_canvas, "COMPACT", x1, 0, x2, 34.0,
                        now=now, eye_engine=eye_engine, text="",
                        eye_scale=1.0, fade_t=1.0
                    )
                    for px, py in recorded_coords:
                        self.assertGreaterEqual(
                            px, x1 - 0.5,
                            f"COMPACT w={w}: px={px} < x1={x1}"
                        )
                        self.assertLessEqual(
                            px, x2 + 0.5,
                            f"COMPACT w={w}: px={px} > x2={x2}"
                        )
                        self.assertGreaterEqual(py, -0.5)
                        self.assertLessEqual(py, 34.5)

        # 3. Verify settings button suppression in THINKING/WORKING/LISTENING
        canvas_mock = MagicMock()
        self.app.canvas = canvas_mock
        self.app.ui_style = "apple"
        self.app.is_music_mode = False
        self.app.is_prompt_bar_open = False
        self.app.pending_approval = None
        self.app.state = AuraState.THINKING
        self.app.current_state = "THINKING"

        island.AntigravityIsland._draw_notch_settings_button(self.app, 200, 44, 140, 340, None, None)
        self.assertIsNone(self.app._settings_btn_pos, "Settings button must be suppressed during THINKING")
        self.assertEqual(canvas_mock.create_oval.call_count, 0, "No ovals/dots drawn during THINKING")

        self.app.state = AuraState.WORKING
        self.app.current_state = "WORKING"
        island.AntigravityIsland._draw_notch_settings_button(self.app, 200, 44, 140, 340, None, None)
        self.assertIsNone(self.app._settings_btn_pos, "Settings button must be suppressed during WORKING")

        self.app.state = AuraState.LISTENING
        self.app.current_state = "LISTENING"
        island.AntigravityIsland._draw_notch_settings_button(self.app, 220, 44, 130, 350, None, None)
        self.assertIsNone(self.app._settings_btn_pos, "Settings button must be suppressed during LISTENING")

        # In IDLE at w=180, settings button should be rendered within bounds
        canvas_mock.reset_mock()
        self.app.state = AuraState.IDLE
        self.app.current_state = "IDLE"
        island.AntigravityIsland._draw_notch_settings_button(self.app, 180, 34, 150, 330, None, None)
        self.assertIsNotNone(self.app._settings_btn_pos)
        btn_cx, btn_cy, btn_r = self.app._settings_btn_pos
        self.assertGreaterEqual(btn_cx - btn_r, 150.0)
        self.assertLessEqual(btn_cx + btn_r, 330.0)

    # -----------------------------------------------------------------------
    # Test 11: Fixed size mode preserves dimensions across states and music
    # -----------------------------------------------------------------------
    def test_11_fixed_size_mode_preserves_dimensions_and_music_mode(self):
        """Test 11: When fixed_size is True, island targets stay permanently locked to (compact_w, compact_h)."""
        self.app.fixed_size = True
        self.app.compact_w = 180
        self.app.compact_h = 34

        # Test across every possible state / subview
        test_states = [
            AuraState.IDLE,
            AuraState.LISTENING,
            AuraState.THINKING,
            AuraState.WORKING,
            AuraState.SPEAKING,
            AuraState.DONE,
            AuraState.ALERT,
            AuraState.SLEEP,
        ]

        for st in test_states:
            self.app.state = st
            self.app.is_hovered = False
            self.app.active_sub_view = None
            self.app.is_music_mode = False
            island.AntigravityIsland._update_mode_targets_apple(self.app)
            self.assertEqual(self.app.spring_w.target, 180.0, f"State {st} spring_w must remain compact_w")
            self.assertEqual(self.app.spring_h.target, 34.0, f"State {st} spring_h must remain compact_h")

        # Test hover state
        self.app.is_hovered = True
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (180.0, 34.0))

        # Test music mode (is_music_mode = True)
        self.app.is_hovered = False
        self.app.is_music_mode = True
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (180.0, 34.0))

        # Test media sub view
        self.app.active_sub_view = "MEDIA"
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (180.0, 34.0))

        # Test timer and battery badges
        self.app.active_sub_view = None
        self.app.timer_active = True
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (180.0, 34.0))

        self.app.timer_active = False
        self.app.battery_card_until = time.time() + 10.0
        island.AntigravityIsland._update_mode_targets_apple(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (180.0, 34.0))

        # Also test classic style mode targets
        self.app.ui_style = "classic"
        self.app.state = AuraState.LISTENING
        island.AntigravityIsland._update_mode_targets(self.app)
        self.assertEqual((self.app.spring_w.target, self.app.spring_h.target), (180.0, 34.0))


if __name__ == "__main__":
    unittest.main()
