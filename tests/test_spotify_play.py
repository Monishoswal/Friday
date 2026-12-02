import pytest
from unittest.mock import patch, MagicMock
from spotify_controller import SpotifyController, VK_MEDIA_PLAY_PAUSE, VK_RETURN, VK_SPACE

def test_play_music_general_sends_single_media_key():
    controller = SpotifyController()
    with patch.object(controller, "is_running", return_value=True), \
         patch.object(controller, "focus_spotify", return_value=True), \
         patch.object(controller, "send_media_key") as mock_media, \
         patch("spotify_controller.time.sleep"), \
         patch("os.startfile"), \
         patch("ctypes.windll.user32.keybd_event") as mock_kb:
        
        controller.play_music(None)
        # Give worker thread a moment to execute
        import time
        time.sleep(0.05)
        
        # Verify media play key was sent exactly once
        assert mock_media.call_count == 1
        mock_media.assert_called_with(VK_MEDIA_PLAY_PAUSE)
        
        # Verify Spacebar was NEVER sent (to prevent immediate toggle pause)
        for call_args in mock_kb.call_args_list:
            assert call_args[0][0] != VK_SPACE, "VK_SPACE must not be sent after media play key!"

def test_play_music_search_sends_enter_without_extra_media_toggle():
    controller = SpotifyController()
    with patch.object(controller, "is_running", return_value=True), \
         patch.object(controller, "send_media_key") as mock_media, \
         patch.object(controller, "focus_spotify", return_value=True), \
         patch("spotify_controller.time.sleep"), \
         patch("os.startfile"), \
         patch("ctypes.windll.user32.keybd_event") as mock_kb:
        
        controller.play_music("lofi hip hop")
        import time
        time.sleep(0.05)
        
        # Verify Enter was pressed to select the track
        enter_calls = [c for c in mock_kb.call_args_list if c[0][0] == VK_RETURN]
        assert len(enter_calls) >= 1
        
        # Verify backup media play/pause toggle was NOT sent after Enter
        assert mock_media.call_count == 0, "VK_MEDIA_PLAY_PAUSE must not be sent after Enter!"


def test_find_spotify_window_ignores_chrome_and_finds_spotify():
    """Verify find_spotify_window strictly checks process name and ignores chrome.exe."""
    controller = SpotifyController()
    
    # Simulate window enumeration where Chrome has Chrome_WidgetWin class and '-' in title
    with patch("spotify_controller.user32") as mock_u32, patch("spotify_controller.psutil") as mock_psutil:
        mock_u32.IsWindowVisible.return_value = True
        
        # When called on hwnd 101 (Chrome), process name is chrome.exe
        # When called on hwnd 202 (Spotify), process name is spotify.exe
        proc_map = {101: "chrome.exe", 202: "spotify.exe"}
        def mock_proc(pid):
            m = MagicMock()
            m.name.return_value = proc_map.get(pid, "unknown.exe")
            return m
        mock_psutil.Process.side_effect = mock_proc

        def fake_enum_windows(cb, _):
            # 1. Chrome window
            def side_chrome(hwnd, ref):
                ref._obj.value = 101
            mock_u32.GetWindowThreadProcessId.side_effect = side_chrome
            def side_cls(hwnd, buf, size):
                buf.value = "Chrome_WidgetWin_1"
            mock_u32.GetClassNameW.side_effect = side_cls
            res1 = cb(101, 0)
            assert bool(res1) is True, "Must NOT stop enumeration on Chrome window!"

            # 2. Spotify window
            def side_spot(hwnd, ref):
                ref._obj.value = 202
            mock_u32.GetWindowThreadProcessId.side_effect = side_spot
            res2 = cb(202, 0)
            assert bool(res2) is False, "Must match Spotify window and stop enumeration!"

        mock_u32.EnumWindows.side_effect = fake_enum_windows
        hwnd = controller.find_spotify_window()
        assert hwnd == 202, f"Expected Spotify hwnd 202, got {hwnd}"

