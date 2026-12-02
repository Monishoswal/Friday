"""
Tests for Speech Visual Suppression in Friday's Dynamic Island:
Verifies that whenever Friday is speaking, text displays and reply cards
are completely suppressed, keeping the Island in compact mascot mode.
"""
import unittest
from unittest.mock import MagicMock, patch
import sys
import os

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

from mascot import AuraState as MascotAuraState, PROFILE as MASCOT_PROFILE
from aura import AuraState as AuraAuraState, PROFILE as AURA_PROFILE
import island
from tts_engine import tts_engine


class TestSpeechVisualSuppression(unittest.TestCase):
    def test_speaking_profile_suppresses_text_and_layout(self):
        """Verify AuraState.SPEAKING has zero text display and zero layout offset."""
        m_p = MASCOT_PROFILE[MascotAuraState.SPEAKING]
        self.assertEqual(m_p["text"], 0, "Mascot SPEAKING profile must have text=0")
        self.assertEqual(m_p["layout"], 0, "Mascot SPEAKING profile must have layout=0")
        self.assertEqual(m_p["w"], 150, "Mascot SPEAKING profile must have compact w=150")

        a_p = AURA_PROFILE[AuraAuraState.SPEAKING]
        self.assertEqual(a_p["text"], 0, "Aura SPEAKING profile must have text=0")
        self.assertEqual(a_p["layout"], 0, "Aura SPEAKING profile must have layout=0")
        self.assertEqual(a_p["w"], 150, "Aura SPEAKING profile must have compact w=150")

    def test_show_reply_when_speaking_stays_compact_voice_only(self):
        """Verify _show_reply when speak=True and tts enabled stays in compact mode with zero written text."""
        mock_island = MagicMock()
        mock_island.tts_enabled = True
        mock_island.compact_h = 36.0
        mock_island.compact_w = 280.0
        mock_island.expanded_w = 380.0
        mock_island.reply_h = 140.0
        mock_island.spring_h = MagicMock()
        mock_island.spring_w = MagicMock()
        mock_island.active_hearing_enabled = False
        mock_island.is_reply_view_open = False
        mock_island.text = ""
        mock_island.status_detail = ""
        mock_island.run_on_ui = lambda fn: fn()
        mock_island.after = MagicMock()

        with patch.object(tts_engine, "speak_async") as mock_speak:
            island.AntigravityIsland._show_reply(
                mock_island,
                title="Friday Time",
                message="The current time is 10:58 PM, Sir.",
                speak=True
            )

            # When speaking: zero written text popups, remains in compact mascot mode
            self.assertFalse(mock_island.is_reply_view_open)
            self.assertEqual(mock_island.spring_h.target, 36.0)
            self.assertEqual(mock_island.spring_w.target, 280.0)
            self.assertEqual(mock_island.status_detail, "")
            mock_speak.assert_called_once()
            mock_island.set_state.assert_called_with(MascotAuraState.SPEAKING, "")

    def test_show_reply_when_not_speaking_opens_silent_card(self):
        """Verify _show_reply when speak=False (or tts disabled) shows silent visual card."""
        mock_island = MagicMock()
        mock_island.tts_enabled = True
        mock_island.compact_h = 36.0
        mock_island.expanded_w = 380.0
        mock_island.reply_h = 140.0
        mock_island.spring_h = MagicMock()
        mock_island.spring_w = MagicMock()
        mock_island.is_reply_view_open = False
        mock_island.after = MagicMock()

        island.AntigravityIsland._show_reply(
            mock_island,
            title="Clipboard Copied",
            message="Text copied to clipboard.",
            speak=False
        )

        # Silent visual card opens normally
        self.assertTrue(mock_island.is_reply_view_open)
        self.assertIn("Text copied", mock_island.status_detail)


if __name__ == "__main__":
    unittest.main()
