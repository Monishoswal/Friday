"""
Notch Aura Engine for Friday Desktop AI Agent (Dynamic Island)
Manages dynamic aura states, palette interpolation, sleep cycles, and thread-safe dispatch.
"""
import enum
import time
import queue
from typing import Tuple, Dict, Any, Optional

class AuraState(enum.Enum):
    IDLE = "idle"
    LISTENING = "listening"
    ALERT = "alert"
    WORKING = "working"
    DONE = "done"
    SLEEP = "sleep"
    SPEAKING = "speaking"
    THINKING = "thinking"
    APPROVAL = "approval"

    @classmethod
    def from_any(cls, val):
        if isinstance(val, cls):
            return val
        s = str(val).lower().strip()
        if "." in s:
            s = s.split(".")[-1]
        if s in ("speaking", "talk", "speaking_reply", "speak"):
            return cls.SPEAKING
        if s in ("thinking", "pondering", "agent", "planning", "think", "thought"):
            return cls.THINKING
        if s in ("approval", "allow", "deny", "pending_approval", "approve"):
            return cls.APPROVAL
        for member in cls:
            if member.value == s or member.name.lower() == s:
                return member
        return cls.IDLE

PROFILE = {
    AuraState.IDLE: dict(accent="#38bdf8", w=150, h=44, ew=12, eh=20, happy=0, glint=1, layout=0, text=0, label="Online"),
    AuraState.LISTENING: dict(accent="#f472b6", w=170, h=50, ew=16, eh=20, happy=0, glint=1, layout=0, text=0, label="Listening"),
    AuraState.ALERT: dict(accent="#60a5fa", w=330, h=46, ew=14, eh=26, happy=0, glint=1, layout=1, text=1, label="New task from phone, Sir"),
    AuraState.WORKING: dict(accent="#fbbf24", w=330, h=46, ew=24, eh=8, happy=0, glint=0, layout=1, text=1, label="Working, Sir"),
    AuraState.DONE: dict(accent="#4ade80", w=250, h=46, ew=18, eh=18, happy=1, glint=0, layout=1, text=1, label="Done, Sir"),
    AuraState.SLEEP: dict(accent="#475569", w=150, h=40, ew=20, eh=3, happy=0, glint=0, layout=0, text=0, label="Standing by"),
    AuraState.SPEAKING: dict(accent="#38bdf8", w=150, h=44, ew=16, eh=22, happy=0, glint=1, layout=0, text=0, label="Speaking"),
    AuraState.THINKING: dict(accent="#a855f7", w=300, h=46, ew=14, eh=14, happy=0, glint=1, layout=1, text=1, label="Thinking, Sir"),
    AuraState.APPROVAL: dict(accent="#f59e0b", w=330, h=48, ew=18, eh=18, happy=0, glint=1, layout=1, text=1, label="Approval Needed"),
}

STATE_PALETTES: Dict[AuraState, Dict[str, str]] = {
    s: {"accent": p["accent"], "underglow": "#000000", "name": p["label"]}
    for s, p in PROFILE.items()
}

def hex_to_rgb(hex_code: str) -> Tuple[int, int, int]:
    h = hex_code.strip().lstrip("#")
    if len(h) == 3:
        h = "".join([c * 2 for c in h])
    return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)

def rgb_to_hex(r: int, g: int, b: int) -> str:
    r_cl = max(0, min(255, int(round(r))))
    g_cl = max(0, min(255, int(round(g))))
    b_cl = max(0, min(255, int(round(b))))
    return f"#{r_cl:02x}{g_cl:02x}{b_cl:02x}"

def lerp_color(c1_hex: str, c2_hex: str, t: float) -> str:
    t_cl = max(0.0, min(1.0, float(t)))
    r1, g1, b1 = hex_to_rgb(c1_hex)
    r2, g2, b2 = hex_to_rgb(c2_hex)
    r = r1 + (r2 - r1) * t_cl
    g = g1 + (g2 - g1) * t_cl
    b = b1 + (b2 - b1) * t_cl
    return rgb_to_hex(r, g, b)

class AuraManager:
    def __init__(self, auto_sleep_seconds: Optional[float] = None):
        self.state = AuraState.IDLE
        self.target_state = AuraState.IDLE
        self.text = ""
        self.target_text = ""
        
        # Color transition tracking
        self.current_accent = STATE_PALETTES[AuraState.IDLE]["accent"]
        self.current_underglow = STATE_PALETTES[AuraState.IDLE]["underglow"]
        self.from_accent = self.current_accent
        self.to_accent = self.current_accent
        self.from_underglow = self.current_underglow
        self.to_underglow = self.current_underglow
        
        self.transition_start = time.perf_counter()
        self.transition_duration = 0.40  # ~400ms smooth interpolation
        
        # Timers & auto-rules
        self.auto_sleep_seconds = float(auto_sleep_seconds) if auto_sleep_seconds is not None else None
        self.last_activity_time = time.perf_counter()
        self.done_start_time: Optional[float] = None
        self.enabled = True
        self.reduced_motion = False
        
        # Thread-safe queue
        self._queue: queue.Queue = queue.Queue()

    def set_state(self, state: Any, text: str = ""):
        """
        Thread-safe dispatch: enqueues a state change request.
        Can be called from any background thread (Telegram, Voice, OS watcher).
        """
        state = AuraState.from_any(state)
        self._queue.put((state, text))
        try:
            import island
            if hasattr(island, "set_state"):
                island.set_state(state, text)
        except Exception:
            pass

    def record_activity(self):
        """Notifies the aura manager that user or system activity occurred."""
        self.last_activity_time = time.perf_counter()

    def on_activity(self):
        """Alias for record_activity."""
        self.record_activity()

    def cycle_state(self) -> AuraState:
        """Cycles to the next aura state sequentially (for testing & Ctrl+Shift+A)."""
        states = list(AuraState)
        try:
            curr_idx = states.index(self.target_state)
            next_state = states[(curr_idx + 1) % len(states)]
        except Exception:
            next_state = AuraState.IDLE
        self.set_state(next_state, f"State: {next_state.value}")
        return next_state

    def update(self, now: Optional[float] = None) -> AuraState:
        """
        Main loop hook called on the Tkinter UI thread each frame.
        Processes queued events, updates transitions, and handles auto-rules.
        """
        if now is None:
            now = time.perf_counter()

        # 1. Process queued state changes
        changed = False
        while not self._queue.empty():
            try:
                new_state, new_text = self._queue.get_nowait()
                if new_state != self.target_state or new_text != self.target_text:
                    self._start_transition(new_state, new_text, now)
                    changed = True
            except queue.Empty:
                break

        # 2. Update color interpolation
        elapsed = now - self.transition_start
        t = min(1.0, elapsed / self.transition_duration) if self.transition_duration > 0 else 1.0
        
        self.current_accent = lerp_color(self.from_accent, self.to_accent, t)
        self.current_underglow = lerp_color(self.from_underglow, self.to_underglow, t)
        
        if t >= 1.0:
            self.state = self.target_state
            self.text = self.target_text

        # 3. Auto-rule: DONE returns to IDLE after 3.0s
        if self.state == AuraState.DONE or self.target_state == AuraState.DONE:
            if self.done_start_time is None:
                self.done_start_time = now
            elif now - self.done_start_time >= 3.0:
                self.done_start_time = None
                self._start_transition(AuraState.IDLE, "", now)
        else:
            self.done_start_time = None

        # 4. Auto-rule: 60s with no activity goes to SLEEP
        if self.enabled and self.auto_sleep_seconds is not None and self.auto_sleep_seconds > 0:
            if self.state == AuraState.IDLE and self.target_state == AuraState.IDLE:
                if now - self.last_activity_time >= self.auto_sleep_seconds:
                    self._start_transition(AuraState.SLEEP, "Sleeping, Sir", now)

        return self.state

    def _start_transition(self, new_state: AuraState, new_text: str, now: float):
        self.target_state = new_state
        self.target_text = new_text
        self.from_accent = self.current_accent
        self.from_underglow = self.current_underglow
        self.to_accent = STATE_PALETTES[new_state]["accent"]
        self.to_underglow = STATE_PALETTES[new_state]["underglow"]
        self.transition_start = now
        self.last_activity_time = now

    def get_accent_color(self) -> str:
        return self.current_accent

    def get_underglow_color(self) -> str:
        return self.current_underglow

    def get_state(self) -> AuraState:
        return self.target_state or self.state

    def get_text(self) -> str:
        return self.target_text or self.text

# Global singleton
aura = AuraManager(auto_sleep_seconds=None)

# Module-level convenience functions delegating to singleton
def set_state(state, text=""):
    return aura.set_state(state, text)

def get_state():
    return aura.get_state()

def update(now=None):
    return aura.update(now)

def on_activity():
    return aura.on_activity()

def record_activity():
    return aura.record_activity()

def cycle_state():
    return aura.cycle_state()

def get_accent_color():
    return aura.get_accent_color()

def get_underglow_color():
    return aura.get_underglow_color()

def get_text():
    return aura.get_text()

