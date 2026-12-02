"""
Spotify & Media Controller for Friday
Provides desktop automation for Spotify playback:
1. Launching and resuming Spotify playback ("open spotify and play music", "play music")
2. Searching & playing specific songs/artists/genres ("play lofi on spotify", "play the weeknd on spotify")
3. Media playback controls (play/pause, next track, previous track) via hardware virtual keys
"""
import os
import time
import urllib.parse
import threading
import ctypes
import psutil
from typing import Optional

user32 = ctypes.windll.user32

# Windows Virtual Key Codes for Hardware Media Control
VK_MEDIA_NEXT_TRACK = 0xB0  # 176
VK_MEDIA_PREV_TRACK = 0xB1  # 177
VK_MEDIA_STOP = 0xB2        # 178
VK_MEDIA_PLAY_PAUSE = 0xB3   # 179
VK_RETURN = 0x0D            # 13
VK_SPACE = 0x20             # 32

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002

class SpotifyController:
    def __init__(self):
        self._spotify_exe = self._locate_spotify_exe()
        self._cached_track: Optional[str] = None
        self._cached_track_t: float = 0.0
        self._cached_is_running: Optional[bool] = None
        self._cached_is_running_t: float = 0.0

    def _locate_spotify_exe(self) -> Optional[str]:
        """Locates the Spotify executable on Windows."""
        import glob
        candidates = [
            os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\WindowsApps\Spotify.exe"),
            os.path.join(os.environ.get("APPDATA", ""), r"Spotify\Spotify.exe"),
        ]
        winapps_base = os.path.join(os.environ.get("PROGRAMFILES", r"C:\Program Files"), "WindowsApps")
        if os.path.exists(winapps_base):
            for match in glob.glob(os.path.join(winapps_base, "SpotifyAB.SpotifyMusic_*")):
                candidates.append(os.path.join(match, "Spotify.exe"))

        for c in candidates:
            if os.path.exists(c):
                return c
        return None

    def is_running(self) -> bool:
        """Checks if Spotify process is currently active with 2s cache."""
        now = time.perf_counter()
        if self._cached_is_running is not None and (now - self._cached_is_running_t < 2.0):
            return self._cached_is_running

        res = False
        for p in psutil.process_iter(["name"]):
            try:
                if p.info["name"] and p.info["name"].lower() == "spotify.exe":
                    res = True
                    break
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                pass
        self._cached_is_running = res
        self._cached_is_running_t = now
        return res

    def send_media_key(self, vk: int):
        """Sends a global hardware media key event recognized by Windows audio."""
        user32.keybd_event(vk, 0, KEYEVENTF_EXTENDEDKEY, 0)
        time.sleep(0.04)
        user32.keybd_event(vk, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)

    def find_spotify_window(self) -> Optional[int]:
        """Finds top-level Spotify window handle by strictly verifying process name."""
        found_hwnd = None
        def enum_cb(hwnd, _):
            nonlocal found_hwnd
            if user32.IsWindowVisible(hwnd):
                from ctypes import wintypes
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                if pid.value:
                    try:
                        pname = psutil.Process(pid.value).name().lower()
                        # Strictly verify process is Spotify (NEVER match Chrome or other apps!)
                        if "spotify" in pname:
                            cbuf = ctypes.create_unicode_buffer(256)
                            user32.GetClassNameW(hwnd, cbuf, 256)
                            if "Chrome_WidgetWin" in cbuf.value:
                                found_hwnd = hwnd
                                return False
                    except Exception:
                        pass
            return True

        from ctypes import wintypes
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
        user32.EnumWindows.restype = wintypes.BOOL
        cb_inst = WNDENUMPROC(enum_cb)
        user32.EnumWindows(cb_inst, 0)
        return found_hwnd

    def focus_spotify(self) -> bool:
        """Brings Spotify window to the foreground in full screen."""
        hwnd = self.find_spotify_window()
        if hwnd:
            try:
                from app_launcher import bring_window_to_foreground
                return bring_window_to_foreground(hwnd, maximize=True)
            except Exception:
                try:
                    user32.ShowWindow(hwnd, 3)  # SW_MAXIMIZE
                    user32.BringWindowToTop(hwnd)
                    user32.SetForegroundWindow(hwnd)
                    return True
                except Exception:
                    pass
        return False

    def play_music(self, query: Optional[str] = None):
        """
        Launches Spotify (if needed) and starts playback:
        1. If query is provided (e.g. 'lofi', 'the weeknd'), navigates to that search in Spotify and triggers play.
        2. If query is None ('open spotify and play music'), unpauses current track or starts default chill session.
        """
        already_running = self.is_running()

        if query and query.strip():
            clean_q = query.strip()
            try:
                from memory_store import memory_store
                memory_store.record_music_query(clean_q)
            except Exception:
                pass
            # Launch search directly into Spotify app via URI
            search_uri = f"spotify:search:{urllib.parse.quote(clean_q)}"
            try:
                os.startfile(search_uri)
            except Exception:
                if self._spotify_exe:
                    os.startfile(self._spotify_exe)

            try:
                from app_launcher import watch_and_focus
                watch_and_focus("spotify", "Spotify", target="Spotify.exe")
            except Exception:
                pass

            def _delayed_play_search():
                # Allow Spotify to navigate and load search results
                wait_time = 1.2 if already_running else 2.6
                time.sleep(wait_time)
                # Focus Spotify and press Enter ONCE to start top search result
                self.focus_spotify()
                time.sleep(0.2)
                user32.keybd_event(VK_RETURN, 0, 0, 0)
                time.sleep(0.05)
                user32.keybd_event(VK_RETURN, 0, KEYEVENTF_KEYUP, 0)

            threading.Thread(target=_delayed_play_search, daemon=True).start()

        else:
            # Check for habit-based music query for this hour block
            try:
                from memory_store import memory_store
                habit_q = memory_store.get_music_for_hour()
                if habit_q and not already_running:
                    self.play_music(habit_q)
                    return
            except Exception:
                pass

            # General playback: open spotify and play
            try:
                os.startfile("spotify:")
            except Exception:
                if self._spotify_exe:
                    os.startfile(self._spotify_exe)

            try:
                from app_launcher import watch_and_focus
                watch_and_focus("spotify", "Spotify", target="Spotify.exe")
            except Exception:
                pass

            def _delayed_resume():
                wait_time = 0.3 if already_running else 2.0
                time.sleep(wait_time)
                self.focus_spotify()
                time.sleep(0.1)
                # Send global hardware media play key EXACTLY ONCE to start/resume playback cleanly
                self.send_media_key(VK_MEDIA_PLAY_PAUSE)

            threading.Thread(target=_delayed_resume, daemon=True).start()

    def pause_music(self):
        """Pauses music playback."""
        self.send_media_key(VK_MEDIA_PLAY_PAUSE)

    def resume_music(self):
        """Resumes music playback."""
        self.send_media_key(VK_MEDIA_PLAY_PAUSE)

    def next_track(self):
        """Skips to the next track."""
        self.send_media_key(VK_MEDIA_NEXT_TRACK)

    def previous_track(self):
        """Goes to the previous track."""
        self.send_media_key(VK_MEDIA_PREV_TRACK)

    def _check_browser_media(self) -> Optional[str]:
        """Detects if YouTube Music, YouTube, or VLC is actively playing media."""
        detected = None
        def enum_cb(hwnd, _):
            nonlocal detected
            if detected:
                return False
            if not user32.IsWindowVisible(hwnd):
                return True
            tbuf = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, tbuf, 512)
            title = tbuf.value.strip()
            if not title:
                return True
            lower_title = title.lower()
            if "youtube" not in lower_title and "vlc media player" not in lower_title:
                return True

            from ctypes import wintypes
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            if not pid.value:
                return True
            try:
                pname = psutil.Process(pid.value).name().lower()
            except Exception:
                return True

            if any(b in pname for b in ["chrome", "msedge", "firefox", "brave", "opera", "vlc"]):
                import re
                yt_match = re.search(r"^(?:\(\d+\)\s*)?(.*?)\s*[-–—]\s*(?:YouTube Music|YouTube)(?:\s*[-–—]\s*.*)?$", title, re.IGNORECASE)
                if yt_match:
                    detected = yt_match.group(1).strip()
                    return False
                if " - vlc media player" in lower_title:
                    detected = title.rsplit(" - ", 1)[0].strip()
                    return False
            return True

        from ctypes import wintypes
        WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
        user32.EnumWindows.restype = wintypes.BOOL
        cb_inst = WNDENUMPROC(enum_cb)
        user32.EnumWindows(cb_inst, 0)
        return detected

    def get_current_track(self) -> Optional[str]:
        """Queries the active Spotify window title or browser media fallback to detect the currently playing track."""
        now = time.perf_counter()
        if self._cached_track is not None and (now - self._cached_track_t < 1.2):
            return self._cached_track

        res = None
        if self.is_running():
            hwnd = self.find_spotify_window()
            res = "Spotify Active"
            if hwnd:
                try:
                    buf = ctypes.create_unicode_buffer(512)
                    user32.GetWindowTextW(hwnd, buf, 512)
                    val = buf.value.strip()
                    if val and val.lower() not in ("spotify", "spotify free", "spotify premium", "spotifylauncher", "default ime"):
                        res = val
                except Exception:
                    pass

        # If Spotify is not actively playing a specific song, check for playing browser/VLC media
        if not res or res == "Spotify Active":
            try:
                browser_track = self._check_browser_media()
                if browser_track:
                    res = browser_track
            except Exception:
                pass

        self._cached_track = res
        self._cached_track_t = now
        return res

    def is_music_playing(self) -> bool:
        """Checks if music or audio track is actively playing on Spotify or supported media apps."""
        try:
            track = self.get_current_track()
            if track and track.strip():
                placeholders = ("spotify active", "spotify desktop", "spotify", "spotify free", "spotify premium", "default ime", "spotifylauncher")
                if track.strip().lower() not in placeholders:
                    return True
        except Exception:
            pass
        return False

spotify_controller = SpotifyController()
