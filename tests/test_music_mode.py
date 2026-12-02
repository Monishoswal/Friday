"""
Tests for Friday's Music Mode:
Verifies that:
1. "music mode" is correctly recognized and routed by assistant_router.
2. In Music Mode, speech recognition is completely paused and incoming speech is ignored.
3. The Dynamic Island renders only the pause button in sleek mini-notch mode.
4. Clicking the pause button / notch exits Music Mode and returns Island to normal form.
5. Spotify media commands ("pause music", "resume music") remain unaffected.
"""
import unittest
from unittest.mock import MagicMock, patch
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

from assistant_router import assistant_router
from speech import speech_recognizer
import island
from tts_engine import tts_engine


class TestMusicMode(unittest.TestCase):
    def test_router_classifies_music_mode(self):
        """Verify natural language phrases route to FRIDAY_MUSIC_MODE."""
        phrases = [
            "music mode",
            "activate music mode",
            "turn on music mode",
            "switch to music mode",
            "enable music mode",
            "start music mode",
            "enter music mode",
            "friday music mode",
            "listening to music"
        ]
        for phrase in phrases:
            plan = assistant_router.classify_and_route(phrase)
            self.assertEqual(
                plan.get("type"), "FRIDAY_MUSIC_MODE",
                f"Phrase '{phrase}' failed to classify as FRIDAY_MUSIC_MODE"
            )

    def test_spotify_commands_unaffected(self):
        """Verify Spotify playback controls are NOT hijacked by Music Mode."""
        plan_pause = assistant_router.classify_and_route("pause music")
        self.assertEqual(plan_pause.get("type"), "SPOTIFY_CONTROL")

        plan_resume = assistant_router.classify_and_route("resume music")
        self.assertEqual(plan_resume.get("type"), "SPOTIFY_CONTROL")

    def test_speech_recognizer_pause_indefinite(self):
        """Verify speech_recognizer can pause indefinitely with duration_sec=None."""
        speech_recognizer.pause_listening(None)
        self.assertTrue(speech_recognizer.is_paused)

        speech_recognizer.resume_listening()
        self.assertFalse(speech_recognizer.is_paused)

    def test_enter_music_mode_state_and_dimensions(self):
        """Verify enter_music_mode sets flags, suppresses speech, and sizes notch for pause button."""
        mock_island = MagicMock()
        mock_island.is_music_mode = False
        mock_island.music_mode_w = 76.0
        mock_island.music_mode_h = 36.0
        mock_island.spring_w = MagicMock()
        mock_island.spring_h = MagicMock()
        mock_island.tts_enabled = False

        with patch.object(speech_recognizer, "pause_listening") as mock_pause:
            island.AntigravityIsland.enter_music_mode(mock_island, spoken_reply=None)

            self.assertTrue(mock_island.is_music_mode)
            self.assertFalse(mock_island.is_reply_view_open)
            self.assertEqual(mock_island.text, "")
            mock_pause.assert_called_with(None)
            self.assertEqual(mock_island.spring_w.target, 1.0)
            self.assertEqual(mock_island.spring_h.target, 1.0)

    def test_exit_music_mode_restores_normal_form(self):
        """Verify exit_music_mode resets flags, resumes listening, and restores normal dimensions."""
        mock_island = MagicMock()
        mock_island.is_music_mode = True
        mock_island.compact_w = 280.0
        mock_island.compact_h = 44.0
        mock_island.spring_w = MagicMock()
        mock_island.spring_h = MagicMock()
        mock_island.active_hearing_enabled = True
        mock_island.tts_enabled = False
        mock_island.mascot = MagicMock()

        with patch.object(speech_recognizer, "resume_listening") as mock_resume:
            island.AntigravityIsland.exit_music_mode(mock_island)

            self.assertFalse(mock_island.is_music_mode)
            mock_resume.assert_called_once()
            self.assertEqual(mock_island.spring_w.target, 280.0)
            self.assertEqual(mock_island.spring_h.target, 44.0)
            self.assertEqual(mock_island.current_state, "IDLE")

    def test_speech_ignored_during_music_mode(self):
        """Verify that any speech heard while is_music_mode is True is completely dropped."""
        mock_island = MagicMock()
        mock_island.is_music_mode = True
        mock_island.run_on_ui = MagicMock()

        island.AntigravityIsland._on_speech_heard(mock_island, "Hello Friday")
        # run_on_ui must not be called with the request
        mock_island.run_on_ui.assert_not_called()

    def test_auto_music_mode_opens_when_music_playing(self):
        """Verify _check_auto_music_mode automatically opens MEDIA view when music is playing."""
        mock_island = MagicMock()
        mock_island.is_sleeping = False
        mock_island.state = None
        mock_island.is_manually_hidden = False
        mock_island.is_game_hidden = False
        mock_island.is_prompt_bar_open = False
        mock_island.pending_approval = None
        mock_island.active_sub_view = None
        mock_island.is_hovered = False
        mock_island.timer_active = False
        mock_island.download_active = False
        mock_island.is_music_mode = False
        mock_island._user_dismissed_track = None
        mock_island._auto_opened_media = False
        mock_island.media_menu_h = 186
        mock_island.expanded_w = 460
        mock_island.tts_enabled = False

        with patch("spotify_controller.spotify_controller.get_current_track", return_value="The Weeknd - Blinding Lights"):
            island.AntigravityIsland._check_auto_music_mode(mock_island)

            self.assertEqual(mock_island.active_sub_view, "MEDIA")
            self.assertTrue(mock_island._auto_opened_media)
            self.assertEqual(mock_island.spring_h.target, 186.0)
            self.assertEqual(mock_island.spring_w.target, 460.0)

    def test_auto_music_mode_closes_when_music_stops(self):
        """Verify _check_auto_music_mode closes MEDIA view when music stops for >3.5s."""
        import time
        mock_island = MagicMock()
        mock_island.active_sub_view = "MEDIA"
        mock_island._auto_opened_media = True
        mock_island._media_stopped_t0 = time.perf_counter() - 4.0
        mock_island.is_sleeping = False
        mock_island.state = None

        with patch("spotify_controller.spotify_controller.get_current_track", return_value="Spotify Active"):
            island.AntigravityIsland._check_auto_music_mode(mock_island)

            self.assertIsNone(mock_island.active_sub_view)
            self.assertFalse(mock_island._auto_opened_media)
            self.assertIsNone(mock_island._media_stopped_t0)

    def test_auto_music_mode_respects_user_dismissal(self):
        """Verify that if user explicitly dismissed track, it will not re-open for the same song."""
        mock_island = MagicMock()
        mock_island.active_sub_view = None
        mock_island.is_sleeping = False
        mock_island.state = None
        mock_island._user_dismissed_track = "Queen - Bohemian Rhapsody"

        with patch("spotify_controller.spotify_controller.get_current_track", return_value="Queen - Bohemian Rhapsody"):
            island.AntigravityIsland._check_auto_music_mode(mock_island)

            # Must remain None because user explicitly dismissed this song
            self.assertIsNone(mock_island.active_sub_view)

    def test_open_music_player_mode_dimensions_and_controls(self):
        """Verify open_music_player_mode sets active_sub_view to MEDIA with expanded targets and pauses speech."""
        mock_island = MagicMock()
        mock_island.is_sleeping = False
        mock_island.state = None
        mock_island.is_prompt_bar_open = False
        mock_island.pending_approval = None
        mock_island.media_menu_h = 186
        mock_island.expanded_w = 460
        mock_island.tts_enabled = False

        with patch.object(speech_recognizer, "pause_listening") as mock_pause:
            island.AntigravityIsland.open_music_player_mode(mock_island)

            self.assertEqual(mock_island.active_sub_view, "MEDIA")
            self.assertFalse(mock_island.is_music_mode)
            self.assertEqual(mock_island.spring_h.target, 186.0)
            self.assertEqual(mock_island.spring_w.target, 460.0)
            mock_pause.assert_called_with(None)

    def test_hearing_to_music_phrases_route_to_music_mode(self):
        """Verify natural language variants of 'hearing to music' classify as FRIDAY_MUSIC_MODE."""
        phrases = [
            "hearing to music",
            "i am hearing to music",
            "im hearing to music",
            "i'm hearing to music",
            "hearing music",
            "listening to music",
            "listening to songs",
            "friday should not hear me when i hearing to music",
            "don't listen to me while music is playing",
            "stop hearing me when listening to music"
        ]
        for phrase in phrases:
            plan = assistant_router.classify_and_route(phrase)
            self.assertEqual(
                plan.get("type"), "FRIDAY_MUSIC_MODE",
                f"Phrase '{phrase}' failed to classify as FRIDAY_MUSIC_MODE"
            )

    def test_speech_ignored_during_media_card_and_active_music(self):
        """Verify that speech heard while viewing MEDIA card or while music is actively playing is completely ignored."""
        mock_island = MagicMock()
        mock_island.is_music_mode = False
        mock_island.active_sub_view = "MEDIA"
        mock_island.run_on_ui = MagicMock()

        # 1. Ignored while active_sub_view is MEDIA
        island.AntigravityIsland._on_speech_heard(mock_island, "Hello Friday")
        mock_island.run_on_ui.assert_not_called()

        # 2. Ignored when spotify_controller detects active music playing
        mock_island.active_sub_view = None
        with patch("spotify_controller.spotify_controller.is_music_playing", return_value=True):
            island.AntigravityIsland._on_speech_heard(mock_island, "What is the weather today?")
            mock_island.run_on_ui.assert_not_called()


if __name__ == "__main__":
    unittest.main()
