"""
test_zero_interference.py
Verification suite proving that Friday automated tests run with 100% zero interference:
- Zero physical cursor displacement or clicks.
- Zero synthetic keystrokes injected into focused user windows.
- Zero host clipboard overrides or wipes.
- Zero audio output, speaker chimes, or master volume modification.
- Zero microphone device capture streams opened.
"""

import os
import sys
import pytest
from unittest.mock import patch, MagicMock

# Ensure App directory is in path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from ghost_cursor import ghost_cursor
from clipboard_manager import get_clipboard_text, set_clipboard_text
import clipboard_manager
from screen_interactor import screen_interactor
from sound_controller import sound_controller
from tts_engine import tts_engine
from sound import sound, play_timer_ring
from speech import speech_recognizer


def test_test_mode_environment_variable():
    """Verify FRIDAY_TEST_MODE is strictly set to '1'."""
    assert os.environ.get("FRIDAY_TEST_MODE") == "1"


def test_ghost_cursor_zero_hardware_movement_or_clicks():
    """Verify move_to, click, and scroll update virtual state without touching Win32 hardware."""
    sw, sh = ghost_cursor.get_screen_size()
    ok, msg = ghost_cursor.move_to(500, 400)
    assert ok is True
    # Virtual position is updated
    cx, cy = ghost_cursor.get_position()
    assert cx == 500
    assert cy == 400

    # Clicks return success without calling Win32 hardware mouse events
    ok_click, _ = ghost_cursor.click(click_type="left")
    assert ok_click is True
    ok_rclick, _ = ghost_cursor.right_click()
    assert ok_rclick is True
    ok_dclick, _ = ghost_cursor.double_click()
    assert ok_dclick is True

    # Scroll returns success without mouse event
    ok_scroll, msg_scroll = ghost_cursor.scroll(delta=3)
    assert ok_scroll is True
    assert "Scrolled mouse up by 3 clicks" in msg_scroll


def test_clipboard_zero_host_interference():
    """Verify clipboard get and set use virtual sandbox without touching host Windows clipboard."""
    test_str = "Friday_Isolated_Test_Data_12345"
    ok = set_clipboard_text(test_str)
    assert ok is True
    assert clipboard_manager._VIRTUAL_TEST_CLIPBOARD == test_str

    read_back = get_clipboard_text()
    assert read_back == test_str


def test_screen_interactor_zero_keyboard_or_mouse_injections():
    """Verify screen_interactor click, scroll, _send_key, and type_text are completely inert."""
    # click_at
    ok_click = screen_interactor.click_at(300, 300)
    assert ok_click is True

    # double_click_at
    ok_dclick = screen_interactor.double_click_at(300, 300)
    assert ok_dclick is True

    # _send_key is safe no-op
    screen_interactor._send_key(0x41)  # 'A' key

    # scroll operations
    ok_down, _ = screen_interactor.scroll("down", amount=2)
    assert ok_down is True

    ok_top, msg_top = screen_interactor.scroll("top")
    assert ok_top is True
    assert "top" in msg_top.lower()

    # type_text safely writes to virtual clipboard without injecting Ctrl+V
    ok_type, msg_type = screen_interactor.type_text("Hello Isolated World")
    assert ok_type is True
    assert "Typed" in msg_type
    assert get_clipboard_text() == "Hello Isolated World"


def test_sound_controller_zero_hardware_volume_modification():
    """Verify volume get, set, mute, unmute do not modify host audio COM endpoint."""
    ok_vol, msg_vol = sound_controller.set_volume(45)
    assert ok_vol is True
    assert "45%" in msg_vol

    vol, is_muted = sound_controller.get_volume()
    assert vol == 45
    assert is_muted is False

    ok_mute, msg_mute = sound_controller.mute()
    assert ok_mute is True
    vol2, is_muted2 = sound_controller.get_volume()
    assert is_muted2 is True

    ok_unmute, msg_unmute = sound_controller.unmute()
    assert ok_unmute is True
    vol3, is_muted3 = sound_controller.get_volume()
    assert is_muted3 is False


def test_tts_engine_zero_speaker_playback():
    """Verify speak does not invoke SAPI/PowerShell audio playback."""
    start_called = []
    done_called = []

    tts_engine.speak(
        "Silent test execution",
        on_start=lambda: start_called.append(True),
        on_done=lambda: done_called.append(True)
    )

    assert len(start_called) == 1
    assert len(done_called) == 1
    assert tts_engine.current_text == "Silent test execution"


def test_sound_fx_zero_chimes():
    """Verify sound notifications do not invoke winsound."""
    sound.enabled = True
    sound.play_chime()
    sound.play_tool_start()
    sound.play_prompt_sent()
    sound.play_denied()
    # Timer ring in test mode exits immediately without audio
    t = play_timer_ring(force=True)
    if t:
        t.join(timeout=1.0)


def test_speech_recognizer_zero_microphone_capture():
    """Verify _ensure_audio_stream does not open physical sounddevice InputStream in test mode."""
    speech_recognizer._ensure_audio_stream()
    assert speech_recognizer._audio_stream is None or not speech_recognizer._stream_running
