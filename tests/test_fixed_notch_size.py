"""
test_fixed_notch_size.py
Comprehensive verification test suite ensuring Friday's notch maintains a permanent,
invariant physical size across all states, animations, subviews, events, and interactions.
"""

import unittest
from unittest.mock import MagicMock, patch
import os
import sys

# Ensure App directory is in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from mascot import AuraState
import island
from island import Spring


class TestFixedNotchSize(unittest.TestCase):
    """Verifies that Friday's Dynamic Island notch maintains permanent physical dimensions."""

    def test_spring_lock_mechanism(self):
        """Verifies Spring.lock prevents any target or value alteration."""
        s = Spring(180.0)
        self.assertEqual(s.target, 180.0)
        self.assertEqual(s.val, 180.0)
        self.assertFalse(s.locked)

        # Normal assignment works when unlocked
        s.target = 420.0
        self.assertEqual(s.target, 420.0)

        # Lock spring
        s.lock(180.0)
        self.assertTrue(s.locked)
        self.assertEqual(s.target, 180.0)
        self.assertEqual(s.val, 180.0)

        # Attempt to change target while locked
        s.target = 460.0
        self.assertEqual(s.target, 180.0, "Locked spring target must not change on assignment")

        s.val = 500.0
        self.assertEqual(s.val, 180.0, "Locked spring val must not change on assignment")

        # Step and update must remain locked at target
        for _ in range(10):
            res = s.update(0.016)
            self.assertEqual(res, 180.0)
            self.assertEqual(s.val, 180.0)

    def test_update_mode_targets_apple_fixed_size(self):
        """Verifies _update_mode_targets_apple never modifies dimensions when fixed_size is True."""
        mock_app = MagicMock()
        mock_app.fixed_size = True
        mock_app.ui_style = "apple"
        mock_app.compact_w = 180
        mock_app.compact_h = 34
        mock_app.expanded_w = 420
        mock_app.spring_w = Spring(180.0)
        mock_app.spring_h = Spring(34.0)
        mock_app.spring_w.lock(180.0)
        mock_app.spring_h.lock(34.0)

        states_to_test = [
            AuraState.IDLE,
            AuraState.LISTENING,
            AuraState.THINKING,
            AuraState.WORKING,
            AuraState.SPEAKING,
            AuraState.DONE,
            AuraState.ALERT,
            AuraState.SLEEP,
        ]

        for st in states_to_test:
            mock_app.state = st
            mock_app.is_hovered = False
            mock_app.active_sub_view = None
            mock_app.is_music_mode = False
            island.AntigravityIsland._update_mode_targets_apple(mock_app)
            self.assertEqual(mock_app.spring_w.target, 180.0, f"Width target must remain 180 in state {st}")
            self.assertEqual(mock_app.spring_h.target, 34.0, f"Height target must remain 34 in state {st}")

        # Hover state
        mock_app.is_hovered = True
        island.AntigravityIsland._update_mode_targets_apple(mock_app)
        self.assertEqual((mock_app.spring_w.target, mock_app.spring_h.target), (180.0, 34.0))

        # Prompt bar
        mock_app.is_hovered = False
        mock_app.is_prompt_bar_open = True
        island.AntigravityIsland._update_mode_targets_apple(mock_app)
        self.assertEqual((mock_app.spring_w.target, mock_app.spring_h.target), (180.0, 34.0))

        # Media player / music mode
        mock_app.is_prompt_bar_open = False
        mock_app.is_music_mode = True
        island.AntigravityIsland._update_mode_targets_apple(mock_app)
        self.assertEqual((mock_app.spring_w.target, mock_app.spring_h.target), (180.0, 34.0))

        # Subviews: Settings, Features, Help, Customize, Hotkeys, Timer
        for sub in ["SETTINGS", "FEATURES", "HELP", "CUSTOMIZE", "HOTKEYS", "TIMER", "MEDIA"]:
            mock_app.is_music_mode = False
            mock_app.active_sub_view = sub
            island.AntigravityIsland._update_mode_targets_apple(mock_app)
            self.assertEqual((mock_app.spring_w.target, mock_app.spring_h.target), (180.0, 34.0))

    def test_update_mode_targets_classic_fixed_size(self):
        """Verifies _update_mode_targets classic never modifies dimensions when fixed_size is True."""
        mock_app = MagicMock()
        mock_app.fixed_size = True
        mock_app.ui_style = "classic"
        mock_app.compact_w = 280
        mock_app.compact_h = 44
        mock_app.expanded_w = 460
        mock_app.spring_w = Spring(280.0)
        mock_app.spring_h = Spring(44.0)
        mock_app.spring_w.lock(280.0)
        mock_app.spring_h.lock(44.0)

        for sub in ["SETTINGS", "FEATURES", "HELP", "CUSTOMIZE", "HOTKEYS", "TIMER", "MEDIA"]:
            mock_app.active_sub_view = sub
            island.AntigravityIsland._update_mode_targets(mock_app)
            self.assertEqual((mock_app.spring_w.target, mock_app.spring_h.target), (280.0, 44.0))

        # Hover
        mock_app.active_sub_view = None
        mock_app.is_hovered = True
        island.AntigravityIsland._update_mode_targets(mock_app)
        self.assertEqual((mock_app.spring_w.target, mock_app.spring_h.target), (280.0, 44.0))

    def test_open_prompt_mode_does_not_expand_when_fixed(self):
        """Verifies opening prompt mode switches directly to speech dictation without resizing."""
        mock_app = MagicMock()
        mock_app.fixed_size = True
        mock_app.compact_w = 180
        mock_app.compact_h = 34
        mock_app.spring_w = Spring(180.0)
        mock_app.spring_h = Spring(34.0)
        mock_app.spring_w.lock(180.0)
        mock_app.spring_h.lock(34.0)

        island.AntigravityIsland._open_prompt_mode(mock_app)
        mock_app._start_speech_dictation.assert_called_once()
        self.assertEqual((mock_app.spring_w.target, mock_app.spring_h.target), (180.0, 34.0))


if __name__ == "__main__":
    unittest.main()
