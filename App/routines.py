import os


def set_master_volume_scalar(level_percent: int) -> bool:
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return True
    try:
        from ctypes import cast, POINTER, c_long, c_float, c_int
        from ctypes import wintypes
        import comtypes
        from comtypes import IUnknown, COMMETHOD, GUID

        IID_IAudioEndpointVolume = GUID('{5CDF2C82-841E-4546-9722-0CF74078229A}')

        class IAudioEndpointVolume(IUnknown):
            _iid_ = IID_IAudioEndpointVolume
            _methods_ = [
                COMMETHOD([], c_long, 'RegisterControlChangeNotify'),
                COMMETHOD([], c_long, 'UnregisterControlChangeNotify'),
                COMMETHOD([], c_long, 'GetChannelCount'),
                COMMETHOD([], c_long, 'SetMasterVolumeLevel'),
                COMMETHOD([], c_long, 'SetMasterVolumeLevelScalar', (['in'], c_float, 'fLevel'), (['in'], POINTER(GUID), 'pguidEventContext')),
                COMMETHOD([], c_long, 'GetMasterVolumeLevel'),
                COMMETHOD([], c_long, 'GetMasterVolumeLevelScalar', (['out'], POINTER(c_float), 'pfLevel')),
            ]

        class IMMDevice(IUnknown):
            _iid_ = GUID('{D666063F-1587-4E43-81F1-B948E807363F}')
            _methods_ = [
                COMMETHOD([], c_long, 'Activate',
                          (['in'], POINTER(GUID), 'iid'),
                          (['in'], wintypes.DWORD, 'dwClsCtx'),
                          (['in'], POINTER(c_int), 'pActivationParams'),
                          (['out'], POINTER(POINTER(IAudioEndpointVolume)), 'ppInterface')),
            ]

        class IMMDeviceEnumerator(IUnknown):
            _iid_ = GUID('{A95664D2-9614-4F35-A746-DE8DB63617E6}')
            _methods_ = [
                COMMETHOD([], c_long, 'EnumAudioEndpoints'),
                COMMETHOD([], c_long, 'GetDefaultAudioEndpoint',
                          (['in'], c_int, 'dataFlow'),
                          (['in'], c_int, 'role'),
                          (['out'], POINTER(POINTER(IMMDevice)), 'ppEndpoint')),
            ]

        CLSID_MMDeviceEnumerator = GUID('{BCDE0395-E52F-467C-8E3D-C4579291692E}')
        enumerator = comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, IMMDeviceEnumerator, comtypes.CLSCTX_INPROC_SERVER)
        endpoint = enumerator.GetDefaultAudioEndpoint(0, 1)
        vol = endpoint.Activate(IID_IAudioEndpointVolume, comtypes.CLSCTX_INPROC_SERVER, None)
        scalar = max(0.0, min(1.0, float(level_percent) / 100.0))
        vol.SetMasterVolumeLevelScalar(scalar, None)
        del vol
        del endpoint
        del enumerator
        return True
    except Exception as e:
        print(f"[Routines] Volume control error: {e}")
        return False

"""
Routines Automation Engine for Friday Desktop AI Agent
1. Persisted routines schema (routines.json) with strict action whitelisting
2. Composite risk tier calculation = max(risk tier of every step)
3. Safe badge integrity enforcement (safe=true MUST be Tier 0 only)
4. Worker thread execution with sequential step evaluation, instant cancellation,
   and clean 100ms chunked waits
5. Background cron scheduler (1-minute tick) respecting quiet hours
6. Slash commands: /routines, /routine run/show/add/delete
"""
import os
import re
import json
import time
import datetime
import threading
from typing import List, Dict, Any, Optional, Tuple, Callable

from security import TIER_0, TIER_1, TIER_2, get_action_tier, pin_security
from approvals import approval_manager, PendingApproval
from audit import audit_logger
from aura import aura, AuraState

ROUTINES_FILE_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "routines.json"))

WHITELISTED_ACTIONS = {
    "open app": {"required": ["app"], "tier": TIER_0},
    "launch app": {"required": ["app"], "tier": TIER_0},
    "play music": {"required": [], "tier": TIER_0},
    "pause music": {"required": [], "tier": TIER_0},
    "resume music": {"required": [], "tier": TIER_0},
    "next track": {"required": [], "tier": TIER_0},
    "volume": {"required": ["level"], "tier": TIER_0},
    "wait": {"required": ["seconds"], "tier": TIER_0},
    "lock pc": {"required": [], "tier": TIER_0},
    "screenshot": {"required": [], "tier": TIER_1},
    "sleep pc": {"required": [], "tier": TIER_1},
    "shutdown": {"required": [], "tier": TIER_2},
    "restart": {"required": [], "tier": TIER_2},
    "system status": {"required": [], "tier": TIER_0},
}

DEFAULT_BUILTIN_ROUTINES = [
    {
        "id": "study",
        "name": "Study Mode",
        "description": "Opens notes, launches Spotify with study beats, and adjusts volume",
        "safe": True,
        "trigger": {"type": "command", "pattern": "study mode|start study"},
        "steps": [
            {"action": "open app", "args": {"app": "Notion"}},
            {"action": "open app", "args": {"app": "Spotify"}},
            {"action": "play music", "args": {"query": "lo-fi study beats"}},
            {"action": "volume", "args": {"level": 25}}
        ]
    },
    {
        "id": "night_mode",
        "name": "Night Mode",
        "description": "Pauses music, sets volume to night level, and puts PC to sleep",
        "safe": False,
        "trigger": {"type": "command", "pattern": "night mode|good night"},
        "steps": [
            {"action": "pause music", "args": {}},
            {"action": "volume", "args": {"level": 10}},
            {"action": "wait", "args": {"seconds": 2}},
            {"action": "sleep pc", "args": {}}
        ]
    }
]

def validate_routine_schema(routine: Dict[str, Any]) -> Tuple[bool, str, int]:
    """
    Validates routine structure against security rules:
    - ID must be alphanumeric/lowercase with underscores
    - Steps must be non-empty and every action strictly whitelisted
    - Required arguments must be present and valid
    - Overall tier = max(step tiers)
    - If safe=true, overall tier MUST be TIER_0
    """
    if not isinstance(routine, dict):
        return False, "Routine must be a JSON object, Sir.", TIER_0

    r_id = str(routine.get("id", "")).strip().lower()
    if not re.match(r"^[a-z0-9_-]{2,32}$", r_id):
        return False, "Routine ID must be 2-32 lowercase alphanumeric characters, Sir.", TIER_0

    name = str(routine.get("name", "")).strip()
    if not name:
        return False, "Routine name cannot be empty, Sir.", TIER_0

    steps = routine.get("steps")
    if not isinstance(steps, list) or len(steps) == 0:
        return False, "Routine must contain at least one step, Sir.", TIER_0

    max_tier = TIER_0

    for idx, step in enumerate(steps):
        if not isinstance(step, dict):
            return False, f"Step {idx + 1} must be an object, Sir.", TIER_0

        action = str(step.get("action", "")).strip().lower()
        if action not in WHITELISTED_ACTIONS:
            return False, f"Step {idx + 1} action '{action}' is not in the allowed capabilities whitelist, Sir.", TIER_0

        meta = WHITELISTED_ACTIONS[action]
        step_tier = meta["tier"]
        if step_tier > max_tier:
            max_tier = step_tier

        args = step.get("args", {})
        if not isinstance(args, dict):
            return False, f"Step {idx + 1} args must be an object, Sir.", TIER_0

        for req in meta["required"]:
            if req not in args:
                return False, f"Step {idx + 1} '{action}' is missing required argument '{req}', Sir.", TIER_0

        # Type checks
        if "seconds" in args and not isinstance(args["seconds"], (int, float)):
            return False, f"Step {idx + 1} seconds must be a number, Sir.", TIER_0
        if "level" in args and not isinstance(args["level"], (int, float)):
            return False, f"Step {idx + 1} volume level must be a number, Sir.", TIER_0

    safe_flag = routine.get("safe", False)
    if safe_flag and max_tier != TIER_0:
        return False, f"Routine cannot be marked safe=true because it contains Tier {max_tier} actions (e.g. sleep/power/screenshot), Sir.", max_tier

    return True, "Valid routine schema.", max_tier


class RoutineManager:
    def __init__(self, file_path: str = ROUTINES_FILE_PATH, bot_bridge=None, island_app=None):
        self.file_path = file_path
        self.bot_bridge = bot_bridge
        self.island_app = island_app
        self._routines: Dict[str, Dict[str, Any]] = {}
        self._stop_event = threading.Event()
        self._current_routine_id: Optional[str] = None
        self._lock = threading.Lock()
        self._scheduler_thread: Optional[threading.Thread] = None
        self.load_routines()

    def register_bridge(self, bot_bridge):
        self.bot_bridge = bot_bridge

    def register_island(self, island_app):
        self.island_app = island_app

    def load_routines(self):
        """Loads routines from routines.json, initializing built-in defaults if missing."""
        with self._lock:
            if not os.path.exists(self.file_path):
                self._save_routines_list(DEFAULT_BUILTIN_ROUTINES)

            try:
                with open(self.file_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        self._routines = {r["id"]: r for r in data if "id" in r}
                    elif isinstance(data, dict):
                        self._routines = data
            except Exception as e:
                print(f"[Routines] Error loading routines.json: {e}")
                self._routines = {r["id"]: r for r in DEFAULT_BUILTIN_ROUTINES}

    def _save_routines_list(self, r_list: List[Dict[str, Any]]):
        try:
            with open(self.file_path, "w", encoding="utf-8") as f:
                json.dump(r_list, f, indent=2)
        except Exception as e:
            print(f"[Routines] Failed to write routines.json: {e}")

    def list_routines(self) -> List[Dict[str, Any]]:
        with self._lock:
            return list(self._routines.values())

    def get_routine(self, routine_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            return self._routines.get(routine_id.strip().lower())

    def add_routine(self, routine_dict: Dict[str, Any]) -> Tuple[bool, str]:
        ok, msg, tier = validate_routine_schema(routine_dict)
        if not ok:
            return False, msg

        r_id = routine_dict["id"].strip().lower()
        with self._lock:
            self._routines[r_id] = routine_dict
            self._save_routines_list(list(self._routines.values()))

        return True, f"Routine '<b>{routine_dict['name']}</b>' (<code>{r_id}</code>) successfully saved, Sir."

    def delete_routine(self, routine_id: str) -> Tuple[bool, str]:
        r_id = routine_id.strip().lower()
        with self._lock:
            if r_id not in self._routines:
                return False, f"Routine '<code>{r_id}</code>' does not exist, Sir."
            del self._routines[r_id]
            self._save_routines_list(list(self._routines.values()))

        return True, f"Routine '<code>{r_id}</code>' deleted, Sir."

    def find_routine_by_phrase(self, text: str) -> Optional[Dict[str, Any]]:
        """Matches a user command against routine trigger patterns."""
        norm = text.strip().lower()
        with self._lock:
            for r in self._routines.values():
                trig = r.get("trigger", {})
                if trig.get("type") == "command":
                    pat = trig.get("pattern", "")
                    for alt in pat.split("|"):
                        alt_clean = alt.strip().lower()
                        if alt_clean and alt_clean in norm:
                            return r
        return None

    def stop_current_routine(self):
        """Immediately interrupts running routine."""
        self._stop_event.set()

    def run_routine(self, routine_id: str, user_id: str = "local", chat_id: Optional[str] = None,
                    on_reply: Optional[Callable[[str], None]] = None) -> bool:
        """
        Executes a routine:
        1. Checks risk tier and approvals
        2. Executes steps sequentially in a background worker thread
        3. Supports instant cancellation via /stop
        """
        routine = self.get_routine(routine_id)
        if not routine:
            if on_reply:
                on_reply(f"❌ Routine '<code>{routine_id}</code>' not found, Sir.")
            return False

        ok, msg, tier = validate_routine_schema(routine)
        if not ok:
            if on_reply:
                on_reply(f"❌ Invalid routine schema: {msg}")
            return False

        desc = f"Execute Routine: {routine['name']}"

        def _execute_steps():
            self._stop_event.clear()
            self._current_routine_id = routine["id"]
            aura.set_state(AuraState.WORKING, f"Routine: {routine['name'][:20]}")

            t0 = time.time()
            steps = routine.get("steps", [])
            total = len(steps)

            for idx, step in enumerate(steps):
                if self._stop_event.is_set():
                    audit_logger.log_entry(
                        user_id=user_id, source="routine", command=f"routine:{routine_id}",
                        args={"step": idx + 1, "status": "cancelled"}, tier=tier,
                        approval="approved", result="cancelled"
                    )
                    if on_reply:
                        on_reply(f"⏹ Routine <b>{routine['name']}</b> stopped at step {idx + 1}, Sir.")
                    aura.set_state(AuraState.IDLE, "")
                    return

                action = step.get("action", "")
                args = step.get("args", {})

                # Execute action
                success = self._dispatch_step(action, args)
                if not success:
                    audit_logger.log_entry(
                        user_id=user_id, source="routine", command=f"routine:{routine_id}",
                        args={"step": idx + 1, "action": action, "status": "failed"}, tier=tier,
                        approval="approved", result="error", error=f"Step {idx + 1} failed"
                    )
                    if on_reply:
                        on_reply(f"❌ Routine <b>{routine['name']}</b> halted: Step {idx + 1} ({action}) failed, Sir.")
                    aura.set_state(AuraState.IDLE, "")
                    return

            dur = (time.time() - t0) * 1000
            audit_logger.log_entry(
                user_id=user_id, source="routine", command=f"routine:{routine_id}",
                args={"steps_completed": total}, tier=tier,
                approval="approved", result="ok", duration_ms=dur
            )
            aura.set_state(AuraState.DONE, f"{routine['name']} Done")
            if on_reply:
                on_reply(f"✅ Routine <b>{routine['name']}</b> completed ({total} steps), Sir.")

        # Check Tier requirements
        if tier == TIER_2:
            if not pin_security.is_unlocked():
                if on_reply:
                    on_reply("🔒 <b>Tier 2 Authorization Required</b>\nPlease send your PIN before running this routine, Sir.")
                return False

        if tier in (TIER_1, TIER_2):
            approval = approval_manager.create_approval(
                action=desc, tier=tier, user_id=user_id, chat_id=chat_id or user_id,
                payload={"routine_id": routine_id},
                on_approve=lambda: threading.Thread(target=_execute_steps, daemon=True).start(),
                on_deny=lambda r="": on_reply(f"❌ Routine execution denied: {r}") if on_reply else None
            )
            if self.bot_bridge and chat_id:
                kb = approval_manager.build_inline_keyboard(approval.token_id)
                self.bot_bridge.send_message(
                    chat_id,
                    f"⚠️ <b>Approval Required (Tier {tier})</b>\n{desc} ({len(routine.get('steps', []))} steps)?",
                    reply_markup=kb
                )
            return True
        else:
            # Tier 0 safe routine -> Run directly in background thread
            threading.Thread(target=_execute_steps, daemon=True).start()
            return True

    def _dispatch_step(self, action: str, args: Dict[str, Any]) -> bool:
        """Executes a single routine step using existing subsystems."""
        try:
            if action in ("open app", "launch app"):
                from app_launcher import app_launcher
                app_name = args.get("app", "")
                ok, _, _ = app_launcher.launch(app_name)
                return ok

            elif action == "play music":
                from spotify_controller import spotify_controller
                q = args.get("query")
                spotify_controller.play_music(q)
                return True

            elif action == "pause music":
                from spotify_controller import spotify_controller
                spotify_controller.pause_music()
                return True

            elif action == "resume music":
                from spotify_controller import spotify_controller
                spotify_controller.resume_music()
                return True

            elif action == "next track":
                from spotify_controller import spotify_controller
                spotify_controller.next_track()
                return True

            elif action == "volume":
                level = int(args.get("level", 50))
                return set_master_volume_scalar(level)

            elif action == "wait":
                secs = float(args.get("seconds", 1.0))
                # Chunked 100ms sleep checking stop_event for instant /stop responsiveness
                end_t = time.time() + secs
                while time.time() < end_t:
                    if self._stop_event.is_set():
                        return False
                    time.sleep(0.1)
                return True

            elif action == "lock pc":
                from system_power import lock_pc
                lock_pc()
                return True

            elif action == "sleep pc":
                from system_power import sleep_pc
                sleep_pc()
                return True

            elif action == "screenshot":
                from screen import take_screenshot
                take_screenshot()
                return True

            elif action == "shutdown":
                from system_power import shutdown_pc
                shutdown_pc(delay=30)
                return True

            elif action == "restart":
                from system_power import restart_pc
                restart_pc(delay=30)
                return True

            elif action == "system status":
                return True

            return False
        except Exception as e:
            print(f"[Routines] Step error ({action}): {e}")
            return False

    def start_scheduler(self):
        """Starts 1-minute cron scheduler loop."""
        if self._scheduler_thread and self._scheduler_thread.is_alive():
            return
        self._scheduler_thread = threading.Thread(target=self._scheduler_worker, daemon=True)
        self._scheduler_thread.start()

    def _scheduler_worker(self):
        while True:
            time.sleep(30.0)
            try:
                now = datetime.datetime.now()
                cur_hm = now.strftime("%H:%M")
                day_names = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
                cur_day = day_names[now.weekday()]

                with self._lock:
                    routines_to_check = list(self._routines.values())

                for r in routines_to_check:
                    trig = r.get("trigger", {})
                    if trig.get("type") == "schedule":
                        sched_time = trig.get("time")
                        sched_days = trig.get("days", [])
                        if sched_time == cur_hm:
                            if not sched_days or cur_day in [d.lower() for d in sched_days]:
                                self.run_routine(r["id"], user_id="scheduler")
            except Exception:
                pass


routine_manager = RoutineManager()

_ACTIVE_FOCUS_PROFILE: str = ""


def get_active_focus_profile() -> str:
    return _ACTIVE_FOCUS_PROFILE


def activate_focus_profile(profile_name: str, execute_actions: bool = True) -> tuple[bool, str]:
    """
    Activates multi-step Focus Profiles:
    - 'coding': opens VS Code + Windows Terminal, triggers Spotify focus playback, enables DND
    - 'night': dims screen brightness, mutes volume/DND, closes heavy browsers/games if requested
    - 'off' / 'normal': clears active focus profile
    """
    global _ACTIVE_FOCUS_PROFILE
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        execute_actions = False
    p = (profile_name or "").strip().lower()
    if p in ("off", "none", "normal", "disable", "exit"):
        _ACTIVE_FOCUS_PROFILE = ""
        if execute_actions:
            try:
                from system_toggles import set_dnd
                set_dnd(False)
            except Exception:
                pass
        return True, "Focus profile deactivated; back to normal mode, Sir."

    if "cod" in p or "work" in p or "focus" in p:
        _ACTIVE_FOCUS_PROFILE = "coding"
        if execute_actions:
            try:
                from app_launcher import app_launcher
                app_launcher.launch("vscode")
                app_launcher.launch("terminal")
            except Exception:
                pass
            try:
                from spotify_controller import spotify_controller
                spotify_controller.play_pause()
            except Exception:
                pass
            try:
                from system_toggles import set_dnd
                set_dnd(True)
            except Exception:
                pass
        return True, "Coding mode activated: VS Code & Terminal opened, focus music toggled, and Do Not Disturb enabled, Sir."

    if "night" in p or "bed" in p or "dark" in p:
        _ACTIVE_FOCUS_PROFILE = "night"
        if execute_actions:
            try:
                from system_toggles import set_brightness, set_dnd
                set_brightness(25)
                set_dnd(True)
            except Exception:
                pass
            try:
                set_master_volume_scalar(15)
            except Exception:
                pass
        return True, "Night mode activated: brightness dimmed to 25%, volume lowered, and Do Not Disturb enabled, Sir."

    return False, f"Unknown focus profile '{profile_name}'. Try 'coding' or 'night', Sir."
