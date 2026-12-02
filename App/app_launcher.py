import json
import time
import os
import sys
import subprocess
import re
import shutil
import urllib.parse
import winreg
import threading
from typing import Tuple, Optional, List

if sys.platform == "win32":
    import ctypes
    from ctypes import wintypes
    try:
        import psutil
    except ImportError:
        psutil = None
    user32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None
    kernel32 = ctypes.windll.kernel32 if hasattr(ctypes, "windll") else None
    WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM) if user32 else None
else:
    user32 = None
    kernel32 = None
    psutil = None
    WNDENUMPROC = None

# Conversational English stop words, pronouns, questions, and fillers that must NEVER trigger app launches
COMMON_STOP_WORDS = {
    # Pronouns & Articles
    "it", "he", "she", "they", "we", "i", "you", "me", "him", "her", "us", "them",
    "my", "your", "his", "their", "our", "mine", "yours", "its",
    "a", "an", "the", "this", "that", "these", "those",
    # Question words
    "what", "when", "where", "which", "who", "whom", "whose", "why", "how",
    # Auxiliary & common verbs
    "is", "am", "are", "was", "were", "be", "been", "being",
    "do", "does", "did", "done", "dun",
    "have", "has", "had", "having",
    "can", "could", "would", "should", "will", "shall", "may", "might", "must",
    "go", "goes", "went", "gone", "run", "running", "ran",
    "open", "opening", "opened", "launch", "start", "starting",
    "get", "got", "getting", "put", "make", "take", "see", "saw", "know", "think",
    "tell", "say", "said", "speak", "talk", "ask", "help",
    # Prepositions & Conjunctions
    "so", "to", "for", "on", "in", "at", "by", "from", "with", "about", "into", "over",
    "after", "than", "then", "up", "out", "off", "down", "under", "again", "further",
    "and", "but", "or", "because", "as", "until", "while", "of", "if",
    # Common conversational adverbs & fillers
    "now", "just", "like", "too", "very", "also", "all", "any", "some", "other",
    "only", "own", "same", "here", "there", "no", "not", "yes", "yeah", "yep", "nope",
    "ok", "okay", "please", "sure", "well", "hello", "hi", "hey",
    # Generic nouns & phrases
    "thing", "things", "something", "anything", "nothing", "everything",
    "stuff", "time", "day", "way", "weather", "work", "files", "file", "desktop",
    "program", "window", "windows", "app", "application", "browser", "test",
    "eyes", "sleep", "away", "screen", "side", "back"
}

# Standard system apps and common paths
STATIC_APP_MAP = {
    # Web services & Common Aliases
    "youtube": "https://www.youtube.com",
    "yt": "https://www.youtube.com",
    "google": "https://www.google.com",
    "gmail": "https://mail.google.com",
    "mail": "https://mail.google.com",
    "github": "https://www.github.com",
    "reddit": "https://www.reddit.com",
    "twitter": "https://www.x.com",
    "netflix": "https://www.netflix.com",
    "chatgpt": "https://chatgpt.com",
    "whatsapp": "whatsapp:",
    "whats app": "whatsapp:",
    "what's app": "whatsapp:",
    "what app": "whatsapp:",
    "whatsapp web": "https://web.whatsapp.com",
    "maps": "https://maps.google.com",
    "google maps": "https://maps.google.com",
    "amazon": "https://www.amazon.com",
    "twitch": "https://www.twitch.tv",
    "instagram": "https://www.instagram.com",
    "facebook": "https://www.facebook.com",
    "linkedin": "https://www.linkedin.com",
    "wikipedia": "https://www.wikipedia.org",

    # Web Browsers (Phonetic & Typo Resilient)
    "chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "chrom": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "crome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "google chrome": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "google chrom": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "browser": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "chrome browser": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "chrom browser": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "internet": r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "edge": "msedge.exe",
    "msedge": "msedge.exe",
    "microsoft edge": "msedge.exe",
    "firefox": "firefox.exe",
    "brave": "brave.exe",

    # Developer Tools
    "vscode": "code.exe",
    "vs code": "code.exe",
    "code": "code.exe",
    "visual studio code": "code.exe",
    "antigravity": "antigravity",
    "screenbot": "antigravity",
    "screen bot": "antigravity",
    "antigravity screenbot": "antigravity",
    "antigravity chat": "antigravity",
    "screenbot chat": "antigravity",
    "git bash": "git-bash.exe",

    # Windows Built-in Utilities
    "calculator": "calc.exe",
    "calc": "calc.exe",
    "notepad": "notepad.exe",
    "notes": "notepad.exe",
    "terminal": "wt.exe",
    "windows terminal": "wt.exe",
    "powershell": "powershell.exe",
    "cmd": "cmd.exe",
    "command prompt": "cmd.exe",
    "explorer": "explorer.exe",
    "file explorer": "explorer.exe",
    "downloads": "explorer.exe shell:Downloads",
    "documents": "explorer.exe shell:Personal",
    "pictures": "explorer.exe shell:My Pictures",
    "recycle bin": "explorer.exe shell:RecycleBinFolder",
    "settings": "ms-settings:",
    "control panel": "control.exe",
    "task manager": "taskmgr.exe",
    "taskmgr": "taskmgr.exe",
    "spotify": "spotify:",
    "discord": "discord:",
    "steam": "steam:",
    "paint": "mspaint.exe",
    "mspaint": "mspaint.exe",
    "snipping tool": "snippingtool.exe",
    "snip": "snippingtool.exe",
    "camera": "microsoft.windows.camera:",
    "clock": "ms-clock:",
    "alarm": "ms-clock:",
    "alarms": "ms-clock:",
    "store": "ms-windows-store:",
    "windows store": "ms-windows-store:",
    "photos": "ms-photos:",
    "vlc": "vlc.exe",
    "media player": "vlc.exe",

    # Office Suite
    "word": "winword.exe",
    "excel": "excel.exe",
    "powerpoint": "powerpnt.exe",
    "onenote": "onenote.exe",
}

KNOWN_APP_PROCS = {
    "whatsapp": ["whatsapp.exe", "whatsapp.root.exe", "applicationframehost.exe"],
    "whats app": ["whatsapp.exe", "whatsapp.root.exe", "applicationframehost.exe"],
    "spotify": ["spotify.exe"],
    "chrome": ["chrome.exe"],
    "chrom": ["chrome.exe"],
    "google chrome": ["chrome.exe"],
    "browser": ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe"],
    "edge": ["msedge.exe"],
    "msedge": ["msedge.exe"],
    "microsoft edge": ["msedge.exe"],
    "code": ["code.exe"],
    "vscode": ["code.exe"],
    "vs code": ["code.exe"],
    "visual studio code": ["code.exe"],
    "notepad": ["notepad.exe"],
    "notes": ["notepad.exe"],
    "calculator": ["calculatorapp.exe", "calculator.exe", "applicationframehost.exe"],
    "calc": ["calculatorapp.exe", "calculator.exe", "applicationframehost.exe"],
    "terminal": ["windowsterminal.exe", "wt.exe"],
    "windows terminal": ["windowsterminal.exe", "wt.exe"],
    "powershell": ["powershell.exe", "pwsh.exe", "windowsterminal.exe"],
    "cmd": ["cmd.exe", "windowsterminal.exe"],
    "paint": ["mspaint.exe", "paintapp.exe"],
    "mspaint": ["mspaint.exe", "paintapp.exe"],
    "snipping tool": ["snippingtool.exe", "screenclippinghost.exe"],
    "snip": ["snippingtool.exe", "screenclippinghost.exe"],
    "camera": ["windowscamera.exe", "applicationframehost.exe"],
    "word": ["winword.exe"],
    "excel": ["excel.exe"],
    "powerpoint": ["powerpnt.exe"],
    "onenote": ["onenote.exe"],
    "antigravity": ["antigravity.exe"],
    "screenbot": ["antigravity.exe"],
    "screen bot": ["antigravity.exe"],
    "discord": ["discord.exe"],
    "steam": ["steam.exe"],
    "vlc": ["vlc.exe"],
    "task manager": ["taskmgr.exe"],
    "taskmgr": ["taskmgr.exe"],
    "explorer": ["explorer.exe"],
    "file explorer": ["explorer.exe"],
    "downloads": ["explorer.exe"],
    "documents": ["explorer.exe"],
    "pictures": ["explorer.exe"],
    "settings": ["systemsettings.exe", "applicationframehost.exe"],
}

def bring_window_to_foreground(hwnd: int, maximize: bool = True) -> bool:
    """
    Restores (if minimized), maximizes to full screen, brings to the top of the Z-order,
    and forces foreground keyboard focus to the target window using native Win32.
    """
    if not user32 or not hwnd or not user32.IsWindow(hwnd):
        return False

    try:
        SW_MAXIMIZE = 3
        SW_RESTORE = 9
        SW_SHOW = 5
        if user32.IsIconic(hwnd):
            user32.ShowWindow(hwnd, SW_RESTORE)
        if maximize:
            user32.ShowWindow(hwnd, SW_MAXIMIZE)
        else:
            user32.ShowWindow(hwnd, SW_SHOW)

        fore_hwnd = user32.GetForegroundWindow()
        fore_pid = wintypes.DWORD()
        fore_thread = user32.GetWindowThreadProcessId(fore_hwnd, ctypes.byref(fore_pid)) if fore_hwnd else 0
        curr_thread = kernel32.GetCurrentThreadId() if kernel32 else 0

        attached = False
        if fore_thread and curr_thread and fore_thread != curr_thread:
            try:
                user32.AttachThreadInput(curr_thread, fore_thread, True)
                attached = True
            except Exception:
                pass

        try:
            user32.AllowSetForegroundWindow(-1)  # ASFW_ANY = -1
        except Exception:
            pass

        HWND_TOP = 0
        SWP_NOMOVE = 0x0002
        SWP_NOSIZE = 0x0001
        SWP_SHOWWINDOW = 0x0040
        user32.SetWindowPos(hwnd, HWND_TOP, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_SHOWWINDOW)

        user32.BringWindowToTop(hwnd)
        user32.SetForegroundWindow(hwnd)

        # Alt key bypass for Windows ForegroundLockTimeout
        if user32.GetForegroundWindow() != hwnd:
            VK_MENU = 0x12
            KEYEVENTF_EXTENDEDKEY = 0x0001
            KEYEVENTF_KEYUP = 0x0002
            user32.keybd_event(VK_MENU, 0, KEYEVENTF_EXTENDEDKEY, 0)
            user32.SetForegroundWindow(hwnd)
            user32.keybd_event(VK_MENU, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)

        if attached:
            try:
                user32.AttachThreadInput(curr_thread, fore_thread, False)
            except Exception:
                pass

        return True
    except Exception:
        return False

def find_windows_for_app(query: str, display_name: str = "", target: str = "") -> List[int]:
    """Finds top-level window handles matching the app query, display name, or target process."""
    if not user32 or not WNDENUMPROC:
        return []

    q_low = (query or "").lower().strip()
    d_low = (display_name or "").lower().strip()
    target_low = (target or "").lower().strip()

    candidate_procs = set()
    for k, procs in KNOWN_APP_PROCS.items():
        if k in q_low or k in d_low:
            candidate_procs.update(procs)

    if target_low.endswith(".exe"):
        candidate_procs.add(os.path.basename(target_low))

    # Strip generic action verbs from query keywords
    clean_k = re.sub(r"^(?:open|launch|start|run|bring up|show|switch to)\s+", "", q_low).strip()
    keywords = [k for k in [display_name, clean_k, q_low] if len(k) >= 3]

    try:
        hwinsta = user32.OpenWindowStationW("winsta0", False, 0x0000037F)
        if hwinsta:
            user32.SetProcessWindowStation(hwinsta)
    except Exception:
        pass

    hdesk = None
    try:
        hdesk = user32.OpenDesktopW("default", 0, False, 0x01FF)
    except Exception:
        pass

    matched = []
    def enum_cb(hwnd, lparam):
        try:
            if not user32.IsWindow(hwnd):
                return True
            is_vis = user32.IsWindowVisible(hwnd)
            is_iconic = user32.IsIconic(hwnd)
            if not is_vis and not is_iconic:
                return True

            tbuf = ctypes.create_unicode_buffer(512)
            user32.GetWindowTextW(hwnd, tbuf, 512)
            title = tbuf.value.strip()

            cbuf = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cbuf, 256)
            cls = cbuf.value.strip()

            # Ignore windows with empty titles or shell system classes
            if not title or title == "Program Manager" or cls == "Shell_TrayWnd":
                return True

            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
            pname = ""
            if psutil:
                try:
                    pname = psutil.Process(pid.value).name().lower()
                except Exception:
                    pass

            t_low = title.lower()

            # Ignore Friday Dynamic Island and Friday Settings windows
            if "island" in t_low or "friday settings" in t_low or "clicktodo" in pname or cls == "IslandWindow":
                return True

            # If the user is NOT launching Windows Settings, NEVER match Settings window or systemsettings.exe
            if "settings" not in q_low and "settings" not in d_low:
                if t_low == "settings" or "systemsettings" in pname:
                    return True

            score = 0
            if pname and pname in candidate_procs:
                # Generic Windows UWP frame host requires an explicit title keyword match
                if pname == "applicationframehost.exe":
                    score += 20
                else:
                    score += 50

            for kw in keywords:
                if kw in t_low:
                    score += 40
                    break

            if score >= 40:
                matched.append((score, hwnd))
        except Exception:
            pass
        return True

    cb = WNDENUMPROC(enum_cb)
    try:
        if hdesk:
            user32.EnumDesktopWindows(hdesk, cb, 0)
        else:
            user32.EnumWindows(cb, 0)
    except Exception:
        pass

    matched.sort(key=lambda x: x[0], reverse=True)
    return [m[1] for m in matched]

def focus_app(query: str, display_name: str = "", target: str = "") -> bool:
    """Finds existing open window for the app and brings it directly to the front."""
    hwnds = find_windows_for_app(query, display_name, target)
    if hwnds:
        for h in hwnds:
            bring_window_to_foreground(h)
        return True
    return False

def watch_and_focus(query: str, display_name: str = "", target: str = "", timeout_sec: float = 3.5):
    """
    Monitors in a background thread for the newly launched window to appear
    and immediately pulls it to the front and focuses it.
    """
    def _watcher():
        start_t = time.time()
        while time.time() - start_t < timeout_sec:
            hwnds = find_windows_for_app(query, display_name, target)
            if hwnds:
                for h in hwnds:
                    bring_window_to_foreground(h)
                break
            time.sleep(0.08)

    threading.Thread(target=_watcher, daemon=True, name=f"FocusWatcher-{display_name}").start()

try:
    from cache_manager import cache_manager
    APP_CACHE_FILE = cache_manager.get_indexes_file("app_index.json")
except Exception:
    APP_CACHE_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "app_index.json")

class AppLauncher:
    def __init__(self):
        self._app_paths = {}
        self.refresh_index()

    def refresh_index(self, force=False):
        """Scans Windows Registry App Paths, WindowsApps, and Start Menu shortcuts (cached to JSON)."""
        if not force and os.path.exists(APP_CACHE_FILE):
            try:
                if time.time() - os.path.getmtime(APP_CACHE_FILE) < 86400:
                    with open(APP_CACHE_FILE, "r", encoding="utf-8") as f:
                        self._app_paths = json.load(f)
                    for k, v in STATIC_APP_MAP.items():
                        if k not in self._app_paths:
                            self._app_paths[k] = v
                    return
            except Exception:
                pass

        apps = dict(STATIC_APP_MAP)

        # 1. Query Windows Registry App Paths (HKLM and HKCU)
        for hive in [winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER]:
            try:
                with winreg.OpenKey(hive, r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths") as key:
                    count = winreg.QueryInfoKey(key)[0]
                    for i in range(count):
                        try:
                            sub_name = winreg.EnumKey(key, i)
                            with winreg.OpenKey(key, sub_name) as sub:
                                path_val, _ = winreg.QueryValueEx(sub, "")
                                if path_val and os.path.exists(path_val):
                                    clean_name = os.path.splitext(sub_name)[0].lower()
                                    apps[clean_name] = path_val
                                    apps[sub_name.lower()] = path_val
                        except Exception:
                            pass
            except Exception:
                pass

        # 2. Check standard Google Chrome installation paths
        chrome_candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
        ]
        for c in chrome_candidates:
            if os.path.exists(c):
                apps["chrome"] = c
                apps["google chrome"] = c
                apps["browser"] = c
                break

        # 3. Check Microsoft Edge installation paths
        edge_candidates = [
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
        for e in edge_candidates:
            if os.path.exists(e):
                apps["edge"] = e
                apps["msedge"] = e
                apps["microsoft edge"] = e
                break

        # 4. Check VS Code
        vscode_candidates = [
            os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Programs\Microsoft VS Code\Code.exe"),
            r"C:\Program Files\Microsoft VS Code\Code.exe",
        ]
        for v in vscode_candidates:
            if os.path.exists(v):
                apps["code"] = v
                apps["vscode"] = v
                apps["vs code"] = v
                break

        # 4b. Check Antigravity / ScreenBot
        ag_candidates = [
            os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Programs\Antigravity\Antigravity.exe"),
            r"C:\Program Files\Antigravity\Antigravity.exe",
        ]
        for ag in ag_candidates:
            if os.path.exists(ag):
                apps["antigravity"] = ag
                apps["screenbot"] = ag
                apps["screen bot"] = ag
                apps["antigravity screenbot"] = ag
                apps["antigravity chat"] = ag
                apps["screenbot chat"] = ag
                break

        # 5. Check WindowsApps folder (%LOCALAPPDATA%\Microsoft\WindowsApps)
        win_apps_dir = os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Microsoft\WindowsApps")
        if os.path.exists(win_apps_dir):
            try:
                for fname in os.listdir(win_apps_dir):
                    if fname.lower().endswith(".exe"):
                        app_k = os.path.splitext(fname)[0].lower()
                        if app_k not in COMMON_STOP_WORDS and len(app_k) >= 2:
                            apps[app_k] = os.path.join(win_apps_dir, fname)
            except Exception:
                pass

        # 6. Scan Windows Start Menu shortcuts (.lnk files)
        search_dirs = [
            os.path.join(os.environ.get("PROGRAMDATA", r"C:\ProgramData"), r"Microsoft\Windows\Start Menu\Programs"),
            os.path.join(os.environ.get("APPDATA") or os.path.expanduser(r"~\AppData\Roaming"), r"Microsoft\Windows\Start Menu\Programs"),
        ]
        for base_dir in search_dirs:
            if not os.path.exists(base_dir):
                continue
            for root, _, files in os.walk(base_dir):
                for f in files:
                    if f.lower().endswith(".lnk"):
                        app_name = os.path.splitext(f)[0]
                        clean_name = re.sub(r"[^\w\s]", "", app_name).lower().strip()
                        full_lnk = os.path.join(root, f)
                        if clean_name not in COMMON_STOP_WORDS and len(clean_name) >= 2:
                            apps[clean_name] = full_lnk
                        if app_name.lower() not in COMMON_STOP_WORDS and len(app_name.lower()) >= 2:
                            apps[app_name.lower()] = full_lnk

        # 7. Scan Windows Packaged/Store Apps (UWP/MSIX) from HKCU AppModel Repository
        try:
            app_model_base = r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository\Packages"
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, app_model_base) as key:
                pkg_count = winreg.QueryInfoKey(key)[0]
                for i in range(pkg_count):
                    pkg_name = winreg.EnumKey(key, i)
                    try:
                        with winreg.OpenKey(key, f"{pkg_name}\\App"):
                            parts = pkg_name.split("_")
                            if len(parts) >= 5:
                                family = f"{parts[0]}_{parts[-1]}"
                                aumid = f"shell:AppsFolder\\{family}!App"
                            else:
                                aumid = f"shell:AppsFolder\\{pkg_name}!App"

                            display = ""
                            try:
                                with winreg.OpenKey(key, pkg_name) as pkey:
                                    display, _ = winreg.QueryValueEx(pkey, "DisplayName")
                            except Exception:
                                pass

                            if display and not display.startswith("@{"):
                                clean_d = display.lower().strip()
                                if clean_d not in COMMON_STOP_WORDS and len(clean_d) >= 2:
                                    apps[clean_d] = aumid

                            simple_name = parts[0].split(".")[-1].lower()
                            if simple_name and simple_name not in COMMON_STOP_WORDS and len(simple_name) >= 2:
                                if simple_name not in apps:
                                    apps[simple_name] = aumid
                    except Exception:
                        pass
        except Exception:
            pass

        self._app_paths = apps
        try:
            with open(APP_CACHE_FILE, "w", encoding="utf-8") as f:
                json.dump(apps, f, indent=2)
        except Exception:
            pass

    def clean_query(self, query: str) -> Tuple[str, str]:
        """Strips verbs, polite phrases, articles, and application suffixes."""
        q = (query or "").strip().lower()
        # Normalize WhatsApp phonetic/spacing variations before stripping suffixes
        q = re.sub(r"\b(?:whats\s*app|what's\s*app|what\s+app)\b", "whatsapp", q)
        # Strip polite prefixes
        q = re.sub(r"^(?:please\s+|can you\s+|could you\s+|would you\s+|i want you to\s+|i need you to\s+|help me\s+)+", "", q).strip()
        # Strip verbs
        q = re.sub(r"^(?:open|launch|start|run|show|bring up|pull up|fire up|go to|switch to)\s+", "", q).strip()
        # Strip articles and possessives: 'a', 'an', 'the', 'my', 'our'
        q = re.sub(r"^(?:a|an|the|my|our)\s+", "", q).strip()
        # Strip application suffixes (never stripping when query is 'whatsapp')
        if q != "whatsapp":
            q = re.sub(r"\s+(?:app|application|program|software|tool|window|browser)$", "", q).strip()
        q_clean = re.sub(r"[^\w\s]", "", q).strip()
        return q, q_clean

    def find_app(self, query: str) -> Optional[Tuple[str, str]]:
        q, q_clean = self.clean_query(query)

        # 0. Reject empty or common conversational stop words / pronouns
        if not q_clean or q_clean in COMMON_STOP_WORDS or q in COMMON_STOP_WORDS:
            return None

        # 0b. ScreenBot & Antigravity direct alias resolution
        if q_clean in ("screenbot", "screen bot", "antigravity screenbot", "antigravity chat", "screenbot chat") or q in ("screenbot", "screen bot", "antigravity screenbot", "antigravity chat", "screenbot chat"):
            ag_target = self._app_paths.get("antigravity") or self._app_paths.get("screenbot")
            if not ag_target or not os.path.exists(ag_target):
                ag_exe = os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Programs\Antigravity\Antigravity.exe")
                if os.path.exists(ag_exe):
                    ag_target = ag_exe
            if ag_target:
                return "Antigravity (ScreenBot)", ag_target

        # 1. Exact match in index (guarded against stop words)
        if q in self._app_paths and q not in COMMON_STOP_WORDS:
            return q.title(), self._app_paths[q]
        if q_clean in self._app_paths and q_clean not in COMMON_STOP_WORDS:
            return q_clean.title(), self._app_paths[q_clean]

        # 2. Known domain / URL (must be valid domain format without whitespace)
        if " " not in q and re.match(r"^(?:https?://)?[a-zA-Z0-9-]+(\.[a-zA-Z0-9-]+)+(?:/.*)?$", q):
            url = q if q.startswith("http") else f"https://{q}"
            return q.title(), url

        # 3. Whole word / starts-with match (only for query >= 4 chars not in stop words)
        if len(q_clean) >= 4:
            for name, path in self._app_paths.items():
                if name.startswith(q_clean + " "):
                    display = os.path.splitext(os.path.basename(path))[0].title()
                    return display, path

        # 4. Strict RapidFuzz matching across indexed app names (score >= 85)
        # ONLY for queries >= 4 chars using strict string ratio (NEVER WRatio with partial matching!)
        if len(q_clean) >= 4:
            try:
                from rapidfuzz import process, fuzz
                names = [k for k in self._app_paths.keys() if k not in COMMON_STOP_WORDS and len(k) >= 3]
                match_res = process.extractOne(q_clean, names, scorer=fuzz.ratio, score_cutoff=85)
                if match_res:
                    matched_key = match_res[0]
                    matched_path = self._app_paths[matched_key]
                    display = os.path.splitext(os.path.basename(matched_path))[0].title()
                    return display, matched_path
            except Exception:
                pass

        # 5. Whole word boundary match with habit-aware tie-breaking (only for queries >= 5 chars)
        if len(q_clean) >= 5:
            sub_matches = []
            for name, path in self._app_paths.items():
                if name not in COMMON_STOP_WORDS and (f" {q_clean} " in f" {name} " or name.startswith(f"{q_clean} ")):
                    display = os.path.splitext(os.path.basename(path))[0].title()
                    sub_matches.append((display, path))

            if len(sub_matches) == 1:
                return sub_matches[0]
            elif len(sub_matches) > 1:
                try:
                    from memory_store import memory_store
                    ranked_names = memory_store.rank_apps([m[0] for m in sub_matches])
                    for r_name in ranked_names:
                        for m_disp, m_path in sub_matches:
                            if m_disp == r_name:
                                return m_disp, m_path
                except Exception:
                    pass
                return sub_matches[0]

        # 6. Check Windows System32 utilities
        if len(q_clean) >= 3 and q_clean not in COMMON_STOP_WORDS:
            candidate_exe = f"{q_clean}.exe"
            KNOWN_UTILITIES = {
                "calc.exe", "notepad.exe", "cmd.exe", "powershell.exe", "wt.exe",
                "mspaint.exe", "taskmgr.exe", "regedit.exe", "dxdiag.exe",
                "charmap.exe", "cleanmgr.exe", "snippingtool.exe", "magnify.exe",
                "control.exe", "code.exe"
            }
            if candidate_exe in KNOWN_UTILITIES:
                which_path = shutil.which(candidate_exe)
                if which_path:
                    return q_clean.title(), which_path
                sys32_path = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", candidate_exe)
                if os.path.exists(sys32_path):
                    return q_clean.title(), sys32_path

        return None

    def launch(self, query: str) -> Tuple[bool, str, str]:
        q, q_clean = self.clean_query(query)
        clean_key = (q_clean or query).strip().lower()
        if clean_key in ("friday", "friday dynamic island", "island", "notch"):
            try:
                import island
                if hasattr(island, "_island_instance") and island._island_instance:
                    island._island_instance.show()
                    island._island_instance.raise_()
                    island._island_instance.activateWindow()
            except Exception:
                pass
            return True, "Friday", "Friday Dynamic Island summoned to the front, Sir."

        match = self.find_app(query)
        if not match:
            # Strictly NEVER fall back to opening Google Chrome or Google search for desktop apps!
            display_name = q_clean.title() if q_clean else query.strip().title()
            return False, display_name, f"Could not find '{display_name}' on your desktop, Sir."

        display_name, target = match

        try:
            from memory_store import memory_store
            memory_store.record_app_launch(display_name)
        except Exception:
            pass

        try:
            from context_tracker import context_tracker
            context_tracker.record_app_launch(query, display_name, target)
        except Exception:
            pass

        # 1. If window already exists, bring it directly to the front right away
        existing_hwnds = find_windows_for_app(query, display_name, target)
        if existing_hwnds:
            for h in existing_hwnds:
                bring_window_to_foreground(h)

        # 2. Launch or activate target application / protocol / URL
        try:
            if target.lower().startswith("shell:") or target.startswith("http://") or target.startswith("https://") or (":" in target and "\\" not in target):
                os.startfile(target)
            elif os.path.exists(target):
                if target.lower().endswith(".exe"):
                    subprocess.Popen([target])
                else:
                    os.startfile(target)
            else:
                # If target is an alias (e.g. 'antigravity'), check indexed app paths
                resolved = self._app_paths.get(target.lower())
                if resolved and os.path.exists(resolved):
                    if resolved.lower().endswith(".exe"):
                        subprocess.Popen([resolved])
                    else:
                        os.startfile(resolved)
                else:
                    # Command like 'calc.exe' or 'wt.exe'
                    try:
                        subprocess.Popen([target])
                    except Exception:
                        try:
                            os.startfile(target)
                        except Exception:
                            subprocess.Popen([target])
        except Exception as e:
            try:
                os.startfile(target)
            except Exception as e2:
                return False, display_name, f"Failed to open {display_name}: {str(e2)[:40]}"

        # 3. Always run watch_and_focus to guarantee the window is unminimized, top-most, and in front!
        watch_and_focus(query, display_name, target)

        return True, display_name, f"Opening {display_name} for you, Sir."

    def close_app(self, query: str) -> Tuple[bool, str, str]:
        try:
            from context_tracker import context_tracker
            resolved = context_tracker.resolve_app_reference(query)
            if resolved and resolved.lower() not in ("it", "the app", "that", "this app"):
                query = resolved
        except Exception:
            pass

        q, q_clean = self.clean_query(query)
        clean_key = q_clean.lower()
        if clean_key in ("friday", "friday dynamic island", "island", "notch"):
            return False, "Friday", "Friday can only be shut down with the 'Hell' command, Sir."

        persona_words = ("flirt", "flirting", "savage", "roast", "roasting", "nerd", "nerdy", "intelligent", "persona", "mode")
        if any(w in clean_key for w in persona_words):
            return False, (q_clean.title() if q_clean else query.strip().title()), f"'{query}' is a persona mode or conversational setting, not an application, Sir."

        match = self.find_app(query)
        target_name = match[0] if match else (q_clean.title() if q_clean else query.strip().title())
        proc_names = {
            "whatsapp": ["WhatsApp.Root.exe", "WhatsApp.exe"],
            "whats app": ["WhatsApp.Root.exe", "WhatsApp.exe"],
            "chrome": ["chrome.exe"],
            "chrom": ["chrome.exe"],
            "google chrome": ["chrome.exe"],
            "browser": ["chrome.exe", "msedge.exe", "firefox.exe", "brave.exe"],
            "edge": ["msedge.exe"],
            "msedge": ["msedge.exe"],
            "microsoft edge": ["msedge.exe"],
            "notepad": ["notepad.exe"],
            "calculator": ["CalculatorApp.exe", "calc.exe"],
            "calc": ["CalculatorApp.exe", "calc.exe"],
            "camera": ["WindowsCamera.exe"],
            "windows camera": ["WindowsCamera.exe"],
            "settings": ["SystemSettings.exe"],
            "photos": ["Microsoft.Photos.exe", "Photos.exe"],
            "store": ["WinStore.App.exe"],
            "microsoft store": ["WinStore.App.exe"],
            "spotify": ["Spotify.exe"],
            "code": ["Code.exe"],
            "vscode": ["Code.exe"],
            "vs code": ["Code.exe"],
            "word": ["WINWORD.EXE"],
            "excel": ["EXCEL.EXE"],
            "powerpoint": ["POWERPNT.EXE"],
            "paint": ["mspaint.exe"],
            "discord": ["Discord.exe"],
            "vlc": ["vlc.exe"],
            "brave": ["brave.exe"],
            "firefox": ["firefox.exe"],
            "telegram": ["Telegram.exe"],
        }

        exes = list(proc_names.get(clean_key, []))
        for known_key, known_procs in KNOWN_APP_PROCS.items():
            if known_key == clean_key or (len(clean_key) >= 4 and clean_key in known_key):
                for kp in known_procs:
                    if kp.lower() != "applicationframehost.exe" and kp not in exes:
                        exes.append(kp)
        if match and len(match) >= 2 and isinstance(match[1], str) and match[1].lower().endswith(".exe"):
            exe_name = os.path.basename(match[1])
            if exe_name not in exes:
                exes.append(exe_name)
        if not exes and clean_key:
            exes.append(f"{clean_key}.exe")

        closed_any = False
        try:
            create_flags = 0x08000000 if os.name == "nt" else 0
            for exe in exes:
                res = subprocess.run(
                    ["taskkill", "/IM", exe, "/F"],
                    capture_output=True,
                    check=False,
                    creationflags=create_flags
                )
                if res.returncode == 0:
                    closed_any = True

            # Also close matching visible windows (handles UWP apps hosted by ApplicationFrameHost.exe)
            if user32 and os.environ.get("FRIDAY_TEST_MODE") != "1":
                WM_CLOSE = 0x0010
                matched_hwnds = find_windows_for_app(query, target_name, "")
                for hwnd in matched_hwnds:
                    try:
                        user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
                        closed_any = True
                    except Exception:
                        pass

            if closed_any:
                return True, target_name, f"Closed {target_name}, Sir."
            return False, target_name, f"Could not find any running {target_name} window or process to close, Sir."
        except Exception as e:
            return False, target_name, f"Could not close {target_name}: {str(e)[:30]}"

    def close_all_apps(self, exclude_hwnd=None) -> Tuple[bool, int, str]:
        """Gracefully closes all open interactive user application windows."""
        try:
            from window_automator import close_all_apps as win_close_all
            count = win_close_all(exclude_hwnd=exclude_hwnd)
            if count > 0:
                return True, count, f"Closed {count} open application window(s) for you, Sir."
            return True, 0, "No open application windows were found to close, Sir."
        except Exception as e:
            return False, 0, f"Error closing windows: {str(e)[:35]}"

    def bring_to_front(self, hwnd: int) -> bool:
        return bring_window_to_foreground(hwnd)

    def find_windows(self, query: str, display_name: str = "", target: str = "") -> List[int]:
        return find_windows_for_app(query, display_name, target)

    def focus_app(self, query: str, display_name: str = "", target: str = "") -> bool:
        return focus_app(query, display_name, target)

    def watch_and_focus(self, query: str, display_name: str = "", target: str = "", timeout_sec: float = 3.5):
        return watch_and_focus(query, display_name, target, timeout_sec=timeout_sec)

app_launcher = AppLauncher()
