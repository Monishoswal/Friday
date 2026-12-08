import os
import sys
from unittest.mock import MagicMock, patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "App")
if APP not in sys.path:
    sys.path.insert(0, APP)

os.environ["FRIDAY_TEST_MODE"] = "1"


def test_dispatcher_wake_phrases_wake_friday():
    from dispatcher import CommandDispatcher

    for cmd in ("/wake", "/wake up", "/wakeup", "wake", "wake up", "wake up friday", "friday wake"):
        d = CommandDispatcher()
        app = MagicMock()
        app.is_manually_hidden = True
        app.is_game_hidden = True
        app.after = lambda _ms, fn: fn()
        d.island_app = app
        replies = []

        handled = d.dispatch_remote_command(
            user_id="6352973948",
            chat_id="6352973948",
            text=cmd,
            source="telegram",
            on_reply=replies.append,
        )
        assert handled is True, f"{cmd} should be handled"
        assert app.is_manually_hidden is False
        assert app.is_game_hidden is False
        app.wake_up.assert_called_once_with("Online and ready, Sir.")
        assert replies and "Awake & Online" in replies[-1]


def test_dispatcher_wake_on_off_toggles_wake_word():
    from dispatcher import CommandDispatcher

    d = CommandDispatcher()
    replies = []
    with patch("wake_word.wake_word") as mock_ww:
        assert d.dispatch_remote_command("6352973948", "6352973948", "/wake on", "telegram", replies.append) is True
        mock_ww.set_enabled.assert_called_with(True)
        assert d.dispatch_remote_command("6352973948", "6352973948", "/wake off", "telegram", replies.append) is True
        mock_ww.set_enabled.assert_called_with(False)


def test_sentinel_wake_launches_friday():
    import friday_sentinel

    s = friday_sentinel.FridaySentinel()
    s.send_message = MagicMock()
    with patch("friday_sentinel.launch_friday_desktop", return_value=True) as mock_launch, \
         patch("friday_sentinel.is_friday_running", return_value=True):
        assert s.handle_command("6352973948", "/wake") is True
        mock_launch.assert_called_once()
        assert s.handle_command("6352973948", "wake up") is True
