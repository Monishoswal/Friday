"""
Tests for Window Foreground & Focus Enforcement when opening applications.
Validates:
1. Invalid/None HWND handling in bring_window_to_foreground.
2. Un-minimizing (SW_RESTORE) and foreground activation for iconic windows.
3. find_windows_for_app process and title matching.
4. focus_app and watch_and_focus background polling and front-bring enforcement.
5. app_launcher.launch integration ensuring apps are brought to front.
"""
import pytest
from unittest.mock import MagicMock, patch
import app_launcher
from app_launcher import (
    bring_window_to_foreground,
    find_windows_for_app,
    focus_app,
    watch_and_focus,
    app_launcher as launcher_instance
)


def test_bring_window_to_foreground_invalid_hwnd():
    """Verify bring_window_to_foreground safely returns False for 0 or None."""
    assert bring_window_to_foreground(0) is False
    assert bring_window_to_foreground(None) is False


def test_bring_window_to_foreground_restore_iconic():
    """Verify bring_window_to_foreground un-minimizes iconic windows and maximizes to full screen."""
    with patch("app_launcher.user32") as mock_user32:
        mock_user32.IsWindow.return_value = True
        mock_user32.IsIconic.return_value = True
        mock_user32.GetForegroundWindow.return_value = 12345
        mock_user32.GetWindowThreadProcessId.return_value = 100

        res = bring_window_to_foreground(12345)
        assert res is True
        # Restores iconic window (SW_RESTORE=9) and maximizes to full screen (SW_MAXIMIZE=3)
        mock_user32.ShowWindow.assert_any_call(12345, 9)
        mock_user32.ShowWindow.assert_called_with(12345, 3)
        mock_user32.BringWindowToTop.assert_called_with(12345)
        mock_user32.SetForegroundWindow.assert_called_with(12345)


def test_bring_window_to_foreground_visible_window():
    """Verify bring_window_to_foreground maximizes visible windows to full screen by default."""
    with patch("app_launcher.user32") as mock_user32:
        mock_user32.IsWindow.return_value = True
        mock_user32.IsIconic.return_value = False
        mock_user32.GetForegroundWindow.return_value = 99999
        mock_user32.GetWindowThreadProcessId.return_value = 200

        res = bring_window_to_foreground(99999)
        assert res is True
        # Full screen maximize (SW_MAXIMIZE = 3)
        mock_user32.ShowWindow.assert_called_with(99999, 3)
        mock_user32.BringWindowToTop.assert_called_with(99999)
        mock_user32.SetForegroundWindow.assert_called_with(99999)

        # Fallback when maximize=False uses SW_SHOW = 5
        res_no_max = bring_window_to_foreground(99999, maximize=False)
        assert res_no_max is True
        mock_user32.ShowWindow.assert_called_with(99999, 5)


def test_find_windows_for_app_candidates():
    """Verify known app aliases resolve to candidate processes."""
    # Test queries match candidate processes
    from app_launcher import KNOWN_APP_PROCS
    assert "whatsapp.exe" in KNOWN_APP_PROCS["whatsapp"]
    assert "chrome.exe" in KNOWN_APP_PROCS["chrome"]
    assert "spotify.exe" in KNOWN_APP_PROCS["spotify"]
    assert "code.exe" in KNOWN_APP_PROCS["code"]
    assert "notepad.exe" in KNOWN_APP_PROCS["notepad"]
    assert "calculatorapp.exe" in KNOWN_APP_PROCS["calculator"]


def test_focus_app_calls_bring_to_front():
    """Verify focus_app calls bring_window_to_foreground when a window is matched."""
    with patch("app_launcher.find_windows_for_app", return_value=[77777]):
        with patch("app_launcher.bring_window_to_foreground") as mock_bring:
            res = focus_app("chrome", "Google Chrome")
            assert res is True
            mock_bring.assert_called_once_with(77777)


def test_app_launcher_launch_triggers_front_bring():
    """Verify app_launcher.launch checks existing windows and triggers watch_and_focus."""
    with patch.object(launcher_instance, "find_app", return_value=("Notepad", "notepad.exe")):
        with patch("app_launcher.find_windows_for_app", return_value=[55555]):
            with patch("app_launcher.bring_window_to_foreground") as mock_bring:
                with patch("app_launcher.watch_and_focus") as mock_watch:
                    with patch("os.path.exists", return_value=True):
                        with patch("subprocess.Popen") as mock_popen:
                            ok, name, msg = launcher_instance.launch("notepad")
                            assert ok is True
                            assert name == "Notepad"
                            # Existing window brought to front immediately
                            mock_bring.assert_called_once_with(55555)
                            # New launch executed
                            mock_popen.assert_called_once()
                            # Watch and focus triggered
                            mock_watch.assert_called_once_with("notepad", "Notepad", "notepad.exe")


def test_find_windows_for_app_excludes_settings_for_other_apps():
    """Verify find_windows_for_app never matches Windows Settings or empty system frames when querying other apps."""
    windows_data = {
        101: {"title": "Settings", "cls": "ApplicationFrameWindow", "pname": "applicationframehost.exe"},
        102: {"title": "", "cls": "ApplicationFrameWindow", "pname": "applicationframehost.exe"},
        103: {"title": "Calculator", "cls": "ApplicationFrameWindow", "pname": "applicationframehost.exe"},
        104: {"title": "Friday Dynamic Island", "cls": "IslandWindow", "pname": "python.exe"},
        105: {"title": "Friday Settings", "cls": "TkTopLevel", "pname": "python.exe"},
    }

    def fake_enum_windows(callback, lparam):
        for hwnd in windows_data.keys():
            callback(hwnd, lparam)
        return True

    def fake_get_window_text(hwnd, buf, max_len):
        info = windows_data.get(hwnd, {})
        buf.value = info.get("title", "")
        return len(buf.value)

    def fake_get_class_name(hwnd, buf, max_len):
        info = windows_data.get(hwnd, {})
        buf.value = info.get("cls", "")
        return len(buf.value)

    with patch("app_launcher.user32.EnumWindows", side_effect=fake_enum_windows), \
         patch("app_launcher.user32.EnumDesktopWindows", side_effect=lambda h, cb, lp: fake_enum_windows(cb, lp)), \
         patch("app_launcher.user32.IsWindow", return_value=True), \
         patch("app_launcher.user32.IsWindowVisible", return_value=True), \
         patch("app_launcher.user32.GetWindowTextW", side_effect=fake_get_window_text), \
         patch("app_launcher.user32.GetClassNameW", side_effect=fake_get_class_name), \
         patch("app_launcher.user32.GetWindowThreadProcessId", return_value=1), \
         patch("app_launcher.psutil.Process") as mock_psutil_proc:

        def get_proc(pid):
            # Map pid back from hwnd by lookup
            m = MagicMock()
            m.name.side_effect = lambda: windows_data.get(pid, {}).get("pname", "")
            return m

        # Since GetWindowThreadProcessId writes to byref(pid), let's mock it to set pid.value = hwnd
        def fake_get_pid(hwnd, pid_ref):
            pid_ref._obj.value = hwnd
            return 1
        with patch("app_launcher.user32.GetWindowThreadProcessId", side_effect=fake_get_pid):
            mock_psutil_proc.side_effect = lambda p: get_proc(p)

            # 1. Querying Calculator must match Calculator (103) only, NOT Settings (101), empty (102), or Friday (104, 105)
            calc_matched = find_windows_for_app("calculator", "Calculator", "calc.exe")
            assert 101 not in calc_matched
            assert 102 not in calc_matched
            assert 104 not in calc_matched
            assert 105 not in calc_matched
            assert 103 in calc_matched

            # 2. Querying WhatsApp when only Settings is open must match nothing
            wa_matched = find_windows_for_app("whatsapp", "WhatsApp", "whatsapp.exe")
            assert 101 not in wa_matched
            assert 102 not in wa_matched
            assert 103 not in wa_matched
            assert wa_matched == []

            # 3. Explicitly querying Settings must match Settings (101)
            settings_matched = find_windows_for_app("settings", "Settings", "ms-settings:")
            assert 101 in settings_matched
            assert 102 not in settings_matched
            assert 103 not in settings_matched

