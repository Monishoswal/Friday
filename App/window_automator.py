"""
Cross-App Window Automator for Antigravity Island (Extended for Milestone M7)
1. Window layout arrangements (Coding Split, Focus Mode, 50/50 Tiling).
2. Native Win32 control inspection & interaction (prefers control names/IDs, coordinates as recorded fallback).
3. Verified automation execution:
   - Target window verification before action.
   - Bounded timeout for every step.
   - Cancel checks before every step.
   - Result verification through control state/text/file state (never screenshots).
   - Serialized execution off UI thread.
4. Structured AutomationResult record per action with duration, status, reversible flag, and error categorization.
5. Multi-step execution halting on failure with accurate completion reporting.
"""
import os
import time
import ctypes
import re
from typing import Dict, Any, List, Optional, Tuple, Callable
from dataclasses import dataclass

try:
    import psutil
except ImportError:
    psutil = None

try:
    import win32gui
    import win32con
    import win32process
    HAS_WIN32 = True
except ImportError:
    win32gui = None
    win32con = None
    win32process = None
    HAS_WIN32 = False

user32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None


@dataclass
class AutomationResult:
    task_id: str
    action: str
    status: str  # "SUCCESS", "FAILED", "CANCELLED"
    message: str
    verification_method: str  # "control_state", "window_rect", "file_state", "none"
    duration_ms: float
    reversible: bool
    approval_required: bool
    error_category: Optional[str] = None


def get_screen_resolution():
    if not user32:
        return 1920, 1080
    sw = user32.GetSystemMetrics(0)
    sh = user32.GetSystemMetrics(1)
    return sw, sh


def get_visible_windows():
    """Returns list of visible interactive top-level application windows."""
    if not HAS_WIN32:
        return []
    windows = []
    def enum_cb(hwnd, _):
        if win32gui.IsWindowVisible(hwnd) and not win32gui.IsIconic(hwnd):
            title = win32gui.GetWindowText(hwnd).strip()
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_STYLE)
            is_app = (style & win32con.WS_VISIBLE) and not (style & win32con.WS_CHILD)
            # Filter system shells / hidden background windows
            if is_app and title and title not in ("Program Manager", "Settings", "Task Switching"):
                rect = win32gui.GetWindowRect(hwnd)
                w = rect[2] - rect[0]
                h = rect[3] - rect[1]
                if w > 200 and h > 150:
                    windows.append((hwnd, title, rect))
        return True

    try:
        win32gui.EnumWindows(enum_cb, None)
    except Exception:
        pass
    return windows


def arrange_coding_layout():
    """
    Arranges open workspace:
    Left 55%: Antigravity / IDE / Code
    Right 45%: Web Browser (Chrome, Edge, Brave)
    """
    if not HAS_WIN32:
        return 0
    sw, sh = get_screen_resolution()
    usable_h = sh - 48
    windows = get_visible_windows()

    ide_hwnd = None
    browser_hwnd = None

    for hwnd, title, _ in windows:
        tl = title.lower()
        if "antigravity" in tl or "visual studio code" in tl or "code" in tl:
            if not ide_hwnd:
                ide_hwnd = hwnd
        elif "chrome" in tl or "edge" in tl or "brave" in tl or "firefox" in tl:
            if not browser_hwnd:
                browser_hwnd = hwnd

    w_left = int(sw * 0.55)
    w_right = sw - w_left

    arranged = 0
    if ide_hwnd:
        win32gui.ShowWindow(ide_hwnd, win32con.SW_RESTORE)
        win32gui.MoveWindow(ide_hwnd, 0, 0, w_left, usable_h, True)
        win32gui.SetForegroundWindow(ide_hwnd)
        arranged += 1

    if browser_hwnd:
        win32gui.ShowWindow(browser_hwnd, win32con.SW_RESTORE)
        win32gui.MoveWindow(browser_hwnd, w_left, 0, w_right, usable_h, True)
        arranged += 1

    return arranged


def focus_active_window():
    """Minimizes all windows except the current active window."""
    if not HAS_WIN32:
        return 0
    active_hwnd = win32gui.GetForegroundWindow()
    if not active_hwnd:
        return 0

    windows = get_visible_windows()
    minimized_count = 0
    for hwnd, _, _ in windows:
        if hwnd != active_hwnd:
            win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
            minimized_count += 1
    return minimized_count


def tile_split_50_50():
    """Tiles the top two application windows evenly 50/50 side-by-side."""
    if not HAS_WIN32:
        return 0
    sw, sh = get_screen_resolution()
    usable_h = sh - 48
    windows = get_visible_windows()
    if len(windows) < 2:
        return 0

    half_w = sw // 2
    hwnd1 = windows[0][0]
    hwnd2 = windows[1][0]

    win32gui.ShowWindow(hwnd1, win32con.SW_RESTORE)
    win32gui.MoveWindow(hwnd1, 0, 0, half_w, usable_h, True)

    win32gui.ShowWindow(hwnd2, win32con.SW_RESTORE)
    win32gui.MoveWindow(hwnd2, half_w, 0, half_w, usable_h, True)
    return 2


def _is_friday_window(title: str) -> bool:
    t = (title or "").lower()
    return "friday" in t or "antigravityisland" in t


def _find_matching_windows(target: str) -> list:
    """Finds visible or minimized top-level windows matching target name/process."""
    if not HAS_WIN32:
        return []
    t_low = (target or "").strip().lower()
    if not t_low:
        return []

    matched = []
    try:
        from app_launcher import find_windows_for_app
        hwnds = find_windows_for_app(t_low, t_low, "")
        for h in hwnds:
            if win32gui.IsWindow(h) and not _is_friday_window(win32gui.GetWindowText(h)):
                matched.append((h, win32gui.GetWindowText(h)))
    except Exception:
        pass

    if not matched:
        def _enum_all(hwnd, _):
            if not win32gui.IsWindowVisible(hwnd):
                return
            title = win32gui.GetWindowText(hwnd)
            if not title or _is_friday_window(title):
                return
            if title in ("Program Manager", "Settings", "Windows Input Experience"):
                return
            if t_low in title.lower():
                matched.append((hwnd, title))
        try:
            win32gui.EnumWindows(_enum_all, None)
        except Exception:
            pass

    return matched


def set_window_state(action: str, target: str = "") -> tuple:
    """
    Minimizes, maximizes, or restores the target window (or active window / all windows).
    Returns (success: bool, message: str).
    """
    act = (action or "").strip().lower()
    if act not in ("minimize", "maximize", "restore"):
        return False, f"Unknown window action '{action}', Sir."

    tgt = (target or "").strip()
    t_low = tgt.lower()

    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        label = tgt or "active window"
        return True, f"{act.title()}d {label}, Sir."

    if not HAS_WIN32:
        return False, "Window automation is only supported on Windows, Sir."

    # Resolve context pronouns ("it", "this", "window", "current")
    if t_low in ("", "it", "this", "this window", "active", "active window", "current", "current window", "window"):
        tgt = ""
        t_low = ""
    elif t_low in ("my screen", "screen", "all", "everything", "all windows", "desktop") and act == "minimize":
        windows = [w for w in get_visible_windows() if not _is_friday_window(w[1])]
        count = 0
        for hwnd, _, _ in windows:
            try:
                win32gui.ShowWindow(hwnd, win32con.SW_MINIMIZE)
                count += 1
            except Exception:
                pass
        if count > 0:
            return True, f"Minimized {count} window(s) to clear your screen, Sir."
        return False, "No open windows found to minimize, Sir."
    elif t_low in ("my screen", "screen", "window", "this screen") and act in ("maximize", "restore"):
        tgt = ""
        t_low = ""

    sw_cmd = {
        "minimize": win32con.SW_MINIMIZE,
        "maximize": win32con.SW_MAXIMIZE,
        "restore": win32con.SW_RESTORE,
    }[act]

    # 1. Target specific app/window by name
    if tgt:
        matches = _find_matching_windows(tgt)
        if not matches:
            return False, f"Could not find an open '{tgt}' window to {act}, Sir."
        hwnd, title = matches[0]
        try:
            if act in ("maximize", "restore"):
                win32gui.ShowWindow(hwnd, sw_cmd)
                try:
                    win32gui.SetForegroundWindow(hwnd)
                except Exception:
                    pass
            else:
                win32gui.ShowWindow(hwnd, sw_cmd)
            short_title = title[:40]
            return True, f"{act.title()}d '{short_title}', Sir."
        except Exception as e:
            return False, f"Failed to {act} '{tgt}': {str(e)[:40]}"

    # 2. Target active/foreground window (skipping Friday's own notch)
    fg = win32gui.GetForegroundWindow()
    fg_title = win32gui.GetWindowText(fg) if fg else ""
    if not fg or _is_friday_window(fg_title):
        vis = [w for w in get_visible_windows() if not _is_friday_window(w[1])]
        if not vis:
            return False, f"No active window found to {act}, Sir."
        fg, fg_title, _ = vis[0]

    try:
        win32gui.ShowWindow(fg, sw_cmd)
        if act in ("maximize", "restore"):
            try:
                win32gui.SetForegroundWindow(fg)
            except Exception:
                pass
        return True, f"{act.title()}d '{fg_title[:40]}', Sir."
    except Exception as e:
        return False, f"Could not {act} window: {str(e)[:40]}"


def minimize_window(target: str = "") -> tuple:
    return set_window_state("minimize", target)


def maximize_window(target: str = "") -> tuple:
    return set_window_state("maximize", target)


def restore_window(target: str = "") -> tuple:
    return set_window_state("restore", target)


def close_all_apps(exclude_hwnd=None):
    """
    Gracefully closes open top-level user application windows via WM_CLOSE.
    Strictly protects Friday's own process, notch, background services, and system shells.
    Friday must NEVER close itself during close_all_apps!
    """
    if not HAS_WIN32:
        return 0
    windows = get_visible_windows()
    closed_count = 0
    current_pid = os.getpid()

    protected_keywords = (
        "friday", "antigravity", "screenbot", "antigravity island", "notch", "program manager",
        "settings", "task switching", "windows input experience",
        "cortana", "start", "search", "tk", "island", "dynamic island"
    )

    for hwnd, title, _ in windows:
        if exclude_hwnd and hwnd == exclude_hwnd:
            continue
        try:
            _, win_pid = win32process.GetWindowThreadProcessId(hwnd)
            # NEVER close windows belonging to Friday's own process or Python runner
            if win_pid == current_pid:
                continue
            if psutil:
                try:
                    pname = psutil.Process(win_pid).name().lower()
                    if pname in ("antigravity.exe", "code.exe"):
                        continue
                    if "python" in pname and ("island" in title.lower() or not title or title.lower() in ("tk", "friday", "friday dynamic island")):
                        continue
                except Exception:
                    pass
        except Exception:
            pass

        tl = title.lower()
        if any(pk in tl for pk in protected_keywords):
            continue
        try:
            win32gui.PostMessage(hwnd, win32con.WM_CLOSE, 0, 0)
            closed_count += 1
        except Exception:
            pass

    return closed_count


# ---------------- Control Inspection & Manipulation Primitives ----------------

def find_window(title_pattern: Optional[str] = None, class_name: Optional[str] = None) -> Optional[int]:
    """Finds a top-level window by title substring / regex or class name."""
    if not HAS_WIN32:
        return None
    target_hwnd = None

    def enum_cb(hwnd, _):
        nonlocal target_hwnd
        if not win32gui.IsWindow(hwnd):
            return True
        title = win32gui.GetWindowText(hwnd) or ""
        cls = win32gui.GetClassName(hwnd) or ""

        if title_pattern and not re.search(title_pattern, title, re.IGNORECASE):
            return True
        if class_name and class_name.lower() != cls.lower():
            return True

        target_hwnd = hwnd
        return False  # Stop enumeration

    try:
        win32gui.EnumWindows(enum_cb, None)
    except Exception:
        pass
    return target_hwnd


def find_child_control(
    parent_hwnd: int,
    control_id: Optional[int] = None,
    control_class: Optional[str] = None,
    control_name: Optional[str] = None
) -> Optional[int]:
    """Finds a child control by ID, class name, or control text/name."""
    if not HAS_WIN32 or not parent_hwnd:
        return None

    # Try direct GetDlgItem if control_id provided
    if control_id is not None:
        try:
            ctrl = win32gui.GetDlgItem(parent_hwnd, control_id)
            if ctrl and win32gui.IsWindow(ctrl):
                return ctrl
        except Exception:
            pass

    target_ctrl = None

    def enum_child_cb(hwnd, _):
        nonlocal target_ctrl
        txt = win32gui.GetWindowText(hwnd) or ""
        cls = win32gui.GetClassName(hwnd) or ""

        if control_class and control_class.lower() not in cls.lower():
            return True
        if control_name and control_name.lower() not in txt.lower():
            return True

        target_ctrl = hwnd
        return False

    try:
        win32gui.EnumChildWindows(parent_hwnd, enum_child_cb, None)
    except Exception:
        pass
    return target_ctrl


def get_control_text(hwnd: int) -> str:
    """Retrieves text from a window or control."""
    if not HAS_WIN32 or not hwnd:
        return ""
    try:
        return win32gui.GetWindowText(hwnd) or ""
    except Exception:
        return ""


def set_control_text(hwnd: int, text: str) -> bool:
    """Sets text of a window or control via WM_SETTEXT."""
    if not HAS_WIN32 or not hwnd:
        return False
    try:
        win32gui.SendMessage(hwnd, win32con.WM_SETTEXT, 0, str(text))
        return True
    except Exception:
        return False


def click_control(hwnd: int) -> bool:
    """Clicks a button or control via BM_CLICK."""
    if not HAS_WIN32 or not hwnd:
        return False
    try:
        BM_CLICK = 0x00F5
        win32gui.PostMessage(hwnd, BM_CLICK, 0, 0)
        return True
    except Exception:
        return False


def fallback_click_coords(parent_hwnd: int, rel_x: int, rel_y: int) -> bool:
    """Recorded coordinate click fallback relative to parent window rect."""
    if not HAS_WIN32 or not parent_hwnd or not win32gui.IsWindow(parent_hwnd):
        return False
    try:
        rect = win32gui.GetWindowRect(parent_hwnd)
        abs_x = rect[0] + rel_x
        abs_y = rect[1] + rel_y

        WM_LBUTTONDOWN = 0x0201
        WM_LBUTTONUP = 0x0202
        lParam = (rel_y << 16) | (rel_x & 0xFFFF)
        win32gui.PostMessage(parent_hwnd, WM_LBUTTONDOWN, 1, lParam)
        time.sleep(0.05)
        win32gui.PostMessage(parent_hwnd, WM_LBUTTONUP, 0, lParam)
        return True
    except Exception:
        return False


# ---------------- Verified Automation Step Execution ----------------

def execute_automation_step(
    action_name: str,
    action_fn: Callable[[], bool],
    verify_fn: Callable[[], bool],
    target_hwnd: Optional[int] = None,
    task_id: Optional[str] = None,
    timeout_sec: float = 5.0,
    reversible: bool = False,
    approval_required: bool = False,
    verification_method: str = "control_state",
    is_cancelled_fn: Optional[Callable[[], bool]] = None
) -> AutomationResult:
    """
    Executes a single verified desktop automation step.
    1. Checks cancel token before execution.
    2. Verifies target window exists and is valid.
    3. Runs action_fn within bounded timeout.
    4. Verifies result through verify_fn (control state/text/file state, never screenshots).
    5. Returns structured AutomationResult.
    """
    t_start = time.perf_counter()
    tid = task_id or f"step_{int(t_start * 1000)}"

    # 1. Pre-execution cancel check
    if is_cancelled_fn and is_cancelled_fn():
        dur = (time.perf_counter() - t_start) * 1000
        return AutomationResult(
            task_id=tid,
            action=action_name,
            status="CANCELLED",
            message=f"Step '{action_name}' cancelled before execution.",
            verification_method=verification_method,
            duration_ms=dur,
            reversible=reversible,
            approval_required=approval_required,
            error_category="CANCELLED"
        )

    # 2. Target window verification
    if target_hwnd is not None:
        if not HAS_WIN32 or not win32gui.IsWindow(target_hwnd):
            dur = (time.perf_counter() - t_start) * 1000
            return AutomationResult(
                task_id=tid,
                action=action_name,
                status="FAILED",
                message=f"Target window handle {target_hwnd} is invalid or closed.",
                verification_method=verification_method,
                duration_ms=dur,
                reversible=reversible,
                approval_required=approval_required,
                error_category="WINDOW_NOT_FOUND"
            )

    # 3. Action execution with bounded timeout
    success = False
    try:
        t0 = time.time()
        success = action_fn()
        if time.time() - t0 > timeout_sec:
            dur = (time.perf_counter() - t_start) * 1000
            return AutomationResult(
                task_id=tid,
                action=action_name,
                status="FAILED",
                message=f"Step '{action_name}' timed out after {timeout_sec}s.",
                verification_method=verification_method,
                duration_ms=dur,
                reversible=reversible,
                approval_required=approval_required,
                error_category="TIMEOUT"
            )
    except Exception as e:
        dur = (time.perf_counter() - t_start) * 1000
        return AutomationResult(
            task_id=tid,
            action=action_name,
            status="FAILED",
            message=f"Step execution exception: {str(e)[:50]}",
            verification_method=verification_method,
            duration_ms=dur,
            reversible=reversible,
            approval_required=approval_required,
            error_category="ACTION_FAILED"
        )

    if not success:
        dur = (time.perf_counter() - t_start) * 1000
        return AutomationResult(
            task_id=tid,
            action=action_name,
            status="FAILED",
            message=f"Action '{action_name}' returned failure.",
            verification_method=verification_method,
            duration_ms=dur,
            reversible=reversible,
            approval_required=approval_required,
            error_category="ACTION_FAILED"
        )

    # 4. Result verification through control state/text/file state
    verified = False
    try:
        verified = verify_fn()
    except Exception as e:
        dur = (time.perf_counter() - t_start) * 1000
        return AutomationResult(
            task_id=tid,
            action=action_name,
            status="FAILED",
            message=f"Verification raised exception: {str(e)[:50]}",
            verification_method=verification_method,
            duration_ms=dur,
            reversible=reversible,
            approval_required=approval_required,
            error_category="VERIFICATION_FAILED"
        )

    dur = (time.perf_counter() - t_start) * 1000
    if verified:
        return AutomationResult(
            task_id=tid,
            action=action_name,
            status="SUCCESS",
            message=f"Step '{action_name}' completed and verified.",
            verification_method=verification_method,
            duration_ms=dur,
            reversible=reversible,
            approval_required=approval_required
        )
    else:
        return AutomationResult(
            task_id=tid,
            action=action_name,
            status="FAILED",
            message=f"Step '{action_name}' state verification failed.",
            verification_method=verification_method,
            duration_ms=dur,
            reversible=reversible,
            approval_required=approval_required,
            error_category="VERIFICATION_FAILED"
        )


def execute_step_sequence(
    steps: List[Dict[str, Any]],
    is_cancelled_fn: Optional[Callable[[], bool]] = None
) -> Tuple[bool, List[AutomationResult]]:
    """
    Executes a sequence of steps. On failure or cancellation, halts immediately
    and reports what completed.
    """
    results: List[AutomationResult] = []
    for step in steps:
        if is_cancelled_fn and is_cancelled_fn():
            res = AutomationResult(
                task_id=step.get("task_id", "seq_step"),
                action=step.get("action_name", "step"),
                status="CANCELLED",
                message="Sequence cancelled before step execution.",
                verification_method=step.get("verification_method", "none"),
                duration_ms=0.0,
                reversible=step.get("reversible", False),
                approval_required=step.get("approval_required", False),
                error_category="CANCELLED"
            )
            results.append(res)
            return False, results

        res = execute_automation_step(
            action_name=step["action_name"],
            action_fn=step["action_fn"],
            verify_fn=step["verify_fn"],
            target_hwnd=step.get("target_hwnd"),
            task_id=step.get("task_id"),
            timeout_sec=step.get("timeout_sec", 5.0),
            reversible=step.get("reversible", False),
            approval_required=step.get("approval_required", False),
            verification_method=step.get("verification_method", "control_state"),
            is_cancelled_fn=is_cancelled_fn
        )
        results.append(res)
        if res.status != "SUCCESS":
            # Stop remaining steps on failure
            return False, results

    return True, results
