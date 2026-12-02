import os
import sys
import unittest
from unittest.mock import MagicMock, patch

# Ensure scratch path is in sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from sound import SoundFX, sound, play_timer_ring


class TestTimerRing(unittest.TestCase):
    def test_timer_ring_runs_in_background_thread(self):
        """Verify play_timer_ring dispatches asynchronously and returns a thread."""
        with patch("sound.HAS_WINSOUND", True), \
             patch("sound.winsound.PlaySound") as mock_ps:
            t = sound.play_timer_ring(force=True)
            self.assertIsNotNone(t)
            t.join(timeout=2.0)
            mock_ps.assert_called_once()

    def test_timer_ring_rings_even_when_sound_disabled(self):
        """Verify timer ring is not blocked by sound.enabled being False."""
        s = SoundFX(enabled=False, timer_ring_enabled=True)
        with patch("sound.HAS_WINSOUND", True), \
             patch("sound.winsound.PlaySound") as mock_ps:
            t = s.play_timer_ring(force=True)
            self.assertIsNotNone(t)
            t.join(timeout=2.0)
            mock_ps.assert_called_once()

    def test_timer_ring_fallback_to_beep_on_playsound_error(self):
        """Verify fallback to winsound.Beep if PlaySound fails."""
        with patch("sound.HAS_WINSOUND", True), \
             patch("sound.winsound.PlaySound", side_effect=RuntimeError("Audio device busy")), \
             patch("sound.winsound.Beep") as mock_beep:
            t = sound.play_timer_ring(force=True)
            self.assertIsNotNone(t)
            t.join(timeout=2.0)
            self.assertTrue(mock_beep.called)

    def test_island_on_timer_done_calls_play_timer_ring(self):
        """Verify island._on_timer_done triggers sound.play_timer_ring."""
        import island
        app = MagicMock()
        # Bind the actual method to mock app
        app._show_reply = MagicMock()
        app.after = MagicMock(side_effect=lambda ms, fn: fn())
        
        with patch("island.sound.play_timer_ring") as mock_ring, \
             patch("island.telegram_bridge.notify_timer_complete") as mock_tg:
            island.AntigravityIsland._on_timer_done(app)
            mock_ring.assert_called_once_with(force=True)
            mock_tg.assert_called_once()
            self.assertEqual(app.status_title, "🔔 Timer Finished!")

    def test_telegram_notify_timer_complete(self):
        """Verify telegram_bridge.notify_timer_complete does not crash."""
        from telegram_bridge import telegram_bridge
        orig_user = telegram_bridge.allowed_user_id
        try:
            with patch.object(telegram_bridge, "send_message") as mock_send:
                telegram_bridge.enabled = True
                telegram_bridge.bot_token = "dummy_token"
                telegram_bridge.allowed_user_id = "12345678"
                telegram_bridge.notify_timer_complete("25m")
                # Should have queued or called send_message
                import time
                time.sleep(0.1)
                mock_send.assert_called_once()
        finally:
            telegram_bridge.allowed_user_id = orig_user


if __name__ == "__main__":
    unittest.main()
