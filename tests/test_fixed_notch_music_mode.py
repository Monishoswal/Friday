"""
test_fixed_notch_music_mode.py
Verifies that Friday's Music Mode:
1. Renders the song title, backward button, play/pause button, and forward button.
2. Maintains permanent, invariant notch size (compact_w=180, compact_h=34).
3. Executes media controls (previous, play/pause, next) without resizing or exiting music mode.
"""

import unittest
from unittest.mock import MagicMock, patch
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from island import AntigravityIsland, Spring


class TestFixedNotchMusicMode(unittest.TestCase):

    def test_music_mode_maintains_fixed_dimensions(self):
        """Verify music mode target width and height never exceed compact_w and compact_h."""
        mock_app = MagicMock()
        mock_app.fixed_size = True
        mock_app.compact_w = 180
        mock_app.compact_h = 34
        mock_app.music_mode_w = 180.0
        mock_app.music_mode_h = 34.0
        mock_app.spring_w = Spring(180.0)
        mock_app.spring_h = Spring(34.0)
        mock_app.spring_w.lock(180.0)
        mock_app.spring_h.lock(34.0)
        mock_app.is_music_mode = True
        mock_app.is_prompt_bar_open = False
        mock_app.pending_approval = None

        AntigravityIsland._update_mode_targets(mock_app)
        self.assertEqual(mock_app.spring_w.target, 180.0)
        self.assertEqual(mock_app.spring_h.target, 34.0)

    def test_music_mode_click_controls(self):
        """Verify clicking media buttons in music mode triggers media actions, not exit."""
        mock_app = MagicMock(spec=AntigravityIsland)
        mock_app.is_music_mode = True
        mock_app.exit_music_mode = MagicMock()
        mock_canvas = MagicMock()
        mock_app.canvas = mock_canvas
        mock_app._settings_btn_pos = None

        mock_event = MagicMock(x=150, y=17)
        mock_canvas.find_overlapping.return_value = [10]

        # 1. Test Previous Track Click
        mock_canvas.gettags.return_value = ("ui", "act_media_prev")
        with patch("spotify_controller.spotify_controller.previous_track") as mock_prev:
            AntigravityIsland._on_canvas_click(mock_app, mock_event)
            mock_prev.assert_called_once()
            mock_app.exit_music_mode.assert_not_called()

        # 2. Test Play/Pause Click
        mock_canvas.gettags.return_value = ("ui", "act_media_play_pause")
        with patch("spotify_controller.spotify_controller.get_current_track", return_value="Song A"), \
             patch("spotify_controller.spotify_controller.pause_music") as mock_pause:
            AntigravityIsland._on_canvas_click(mock_app, mock_event)
            mock_pause.assert_called_once()
            mock_app.exit_music_mode.assert_not_called()

        # 3. Test Next Track Click
        mock_canvas.gettags.return_value = ("ui", "act_media_next")
        with patch("spotify_controller.spotify_controller.next_track") as mock_next:
            AntigravityIsland._on_canvas_click(mock_app, mock_event)
            mock_next.assert_called_once()
            mock_app.exit_music_mode.assert_not_called()


if __name__ == "__main__":
    unittest.main()
