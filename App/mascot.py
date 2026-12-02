"""
Antigravity Mascot - Cosmo (Aura Eyes Engine)
Ported from aura_island design:
- AuraState & PROFILE vector OLED eyes inside the pill
- Soft halo and core capsules with spec glint, eyelid closing, and happy cutout
- Organic calm gaze wander & blink animation
- Zero glow, zero ripples, zero cyber wink, no outfits tint on eyes
"""
import math
import time
import random
from enum import Enum

KEY = "#010101"
BODY = "#000000"
RIM = "#1a1f2b"
TEXT = "#e2e8f0"


class AuraState(Enum):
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


CLASSIC_PROFILE = {
    AuraState.IDLE: dict(accent="#38bdf8", w=150, h=44, ew=12, eh=20, happy=0, glint=0, layout=0, text=0, label="Online"),
    AuraState.LISTENING: dict(accent="#f472b6", w=170, h=50, ew=16, eh=20, happy=0, glint=0, layout=0, text=0, label="Listening"),
    AuraState.ALERT: dict(accent="#60a5fa", w=330, h=46, ew=14, eh=26, happy=0, glint=0, layout=1, text=1, label="New task from phone, Sir"),
    AuraState.WORKING: dict(accent="#fbbf24", w=330, h=46, ew=24, eh=8, happy=0, glint=0, layout=1, text=1, label="Working, Sir"),
    AuraState.DONE: dict(accent="#4ade80", w=250, h=46, ew=18, eh=18, happy=1, glint=0, layout=1, text=1, label="Done, Sir"),
    AuraState.SLEEP: dict(accent="#475569", w=150, h=40, ew=20, eh=3, happy=0, glint=0, layout=0, text=0, label="Standing by"),
    AuraState.SPEAKING: dict(accent="#38bdf8", w=150, h=44, ew=16, eh=22, happy=0, glint=0, layout=0, text=0, label="Speaking"),
    AuraState.THINKING: dict(accent="#a855f7", w=300, h=46, ew=14, eh=14, happy=0, glint=0, layout=1, text=1, label="Thinking, Sir"),
    AuraState.APPROVAL: dict(accent="#f59e0b", w=330, h=48, ew=18, eh=18, happy=0, glint=0, layout=1, text=1, label="Approval Needed"),
}

APPLE_PROFILE = {
    AuraState.IDLE: dict(accent="#64D2FF", w=180, h=34, ew=7, eh=13, happy=0, glint=0, layout=0, text=0, label="Online"),
    AuraState.LISTENING: dict(accent="#64D2FF", w=220, h=44, ew=7, eh=13, happy=0, glint=0, layout=0, text=0, label="Listening"),
    AuraState.ALERT: dict(accent="#60a5fa", w=300, h=46, ew=14, eh=26, happy=0, glint=0, layout=1, text=1, label="New task from phone, Sir"),
    AuraState.WORKING: dict(accent="#FFD60A", w=200, h=44, ew=7, eh=13, happy=0, glint=0, layout=1, text=1, label="Working, Sir"),
    AuraState.DONE: dict(accent="#30D158", w=190, h=40, ew=7, eh=13, happy=1, glint=0, layout=1, text=1, label="Done, Sir"),
    AuraState.SLEEP: dict(accent="#475569", w=150, h=36, ew=20, eh=3, happy=0, glint=0, layout=0, text=0, label="Standing by"),
    AuraState.SPEAKING: dict(accent="#64D2FF", w=300, h=48, ew=7, eh=13, happy=0, glint=0, layout=0, text=0, label="Speaking"),
    AuraState.THINKING: dict(accent="#FFD60A", w=200, h=44, ew=7, eh=13, happy=0, glint=0, layout=1, text=1, label="Thinking, Sir"),
    AuraState.APPROVAL: dict(accent="#FF9F0A", w=420, h=48, ew=18, eh=18, happy=0, glint=0, layout=1, text=1, label="Approval Needed"),
}

PROFILE = CLASSIC_PROFILE

def get_profile(style="classic"):
    return APPLE_PROFILE if style == "apple" else CLASSIC_PROFILE


def rgb(h):
    return [int(h[i:i + 2], 16) for i in (1, 3, 5)]


def hexc(c):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(v))) for v in c)


def mix(a, b, t):
    t = max(0.0, min(1.0, t))
    return [a[i] + (b[i] - a[i]) * t for i in range(3)]


def squircle_path(x1, y1, x2, y2, r):
    pts = []
    for deg in range(180, 270, 5):
        rad = math.radians(deg)
        pts.extend([x1 + r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    for deg in range(270, 360, 5):
        rad = math.radians(deg)
        pts.extend([x2 - r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    for deg in range(0, 90, 5):
        rad = math.radians(deg)
        pts.extend([x2 - r + r * math.cos(rad), y2 - r + r * math.sin(rad)])
    for deg in range(90, 180, 5):
        rad = math.radians(deg)
        pts.extend([x1 + r + r * math.cos(rad), y2 - r + r * math.sin(rad)])
    return pts


def capsule(cx, cy, w, h, pad=0.0):
    w, h = max(w, 2.0) + pad * 2, max(h, 2.0) + pad * 2
    return squircle_path(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, min(w, h) / 2)


class Spring:
    def __init__(self, x, k=210.0, d=20.5, m=1.0):
        self.x = float(x)
        self.v = 0.0
        self.target = float(x)
        self.k = float(k)
        self.d = float(d)
        self.m = float(m)

    def step(self, dt):
        n = max(1, int(dt / 0.004))
        h = dt / n
        for _ in range(n):
            a = (-self.k * (self.x - self.target) - self.d * self.v) / self.m
            self.v += a * h
            self.x += self.v * h

    @property
    def val(self):
        return self.x

    @val.setter
    def val(self, value):
        self.x = float(value)

    def update(self, dt=0.016):
        self.step(dt)
        return self.x


# Wardrobe and outfits removed per user request: pure native Cosmo Mascot
OUTFITS = {}


class CosmoMascot:
    def __init__(self, canvas=None, x=24, y=22, size=28, outfit_key="default"):
        self.canvas = canvas
        self.x = float(x)
        self.y = float(y)
        self.size = size
        self.state = AuraState.IDLE
        self.mood = "idle"
        self.frame = 0

        self.outfit_key = "default"
        self.subagent_count = 0

        p = PROFILE[AuraState.IDLE]
        self.accent = rgb(p["accent"])
        self.listening_eye_progress = 0.0
        self.v = dict(ew=p["ew"], eh=p["eh"], happy=0.0, glint=1.0, layout=0.0, text=0.0, lid=0.0)
        self.gx = self.gy = 0.0
        self.tx = self.ty = 0.0
        self.wander_t = 0.0
        self.t0 = time.perf_counter()
        self.blink_next = self.t0 + 3.0
        self.blink_t0 = None

    def set_subagents(self, count):
        self.subagent_count = count

    def set_outfit(self, outfit_key):
        pass

    def get_outfit(self):
        return {"name": "Default", "icon": "🤖", "antenna": "#38bdf8", "accent": "#38bdf8"}

    def set_state(self, new_state):
        self.state = AuraState.from_any(new_state)

    def set_mood(self, mood):
        self.state = AuraState.from_any(mood)
        self.mood = self.state.value

    def set_mouse_pos(self, mx, my):
        # Calm forward gaze, cursor tracking disabled
        pass

    def set_accent_tint(self, color):
        if color:
            try:
                self.accent = rgb(color)
            except Exception:
                pass

    def update_aura(self, now, dt, aura_state=None):
        if aura_state is not None:
            self.state = AuraState.from_any(aura_state)
        p = PROFILE.get(self.state, PROFILE[AuraState.IDLE])
        ks = 1 - math.exp(-dt * 10)

        # Voice Listening Eye Shading & Transition (Outfit Base Color <-> Pink over 3.8s)
        is_listening = (self.state is AuraState.LISTENING)
        target_progress = 1.0 if is_listening else 0.0
        TRANSITION_DURATION = 3.8  # ~3.8 seconds slow fade and shade

        if not hasattr(self, "listening_eye_progress"):
            self.listening_eye_progress = 0.0

        if target_progress > self.listening_eye_progress:
            self.listening_eye_progress = min(1.0, self.listening_eye_progress + dt / TRANSITION_DURATION)
        elif target_progress < self.listening_eye_progress:
            self.listening_eye_progress = max(0.0, self.listening_eye_progress - dt / TRANSITION_DURATION)

        t = self.listening_eye_progress
        smooth_t = t * t * (3.0 - 2.0 * t)  # Hermite cubic ease

        base_color = rgb(p["accent"])
        COLOR_PINK = rgb("#f472b6")

        if self.state in (AuraState.IDLE, AuraState.LISTENING):
            self.accent = mix(base_color, COLOR_PINK, smooth_t)
        else:
            kc = 1 - math.exp(-dt * 7)
            self.accent = mix(self.accent, rgb(p["accent"]), kc)
        for key in ("ew", "eh", "happy", "glint", "layout"):
            self.v[key] += (p[key] - self.v[key]) * ks
        self.v["text"] += (p["text"] - self.v["text"]) * (1 - math.exp(-dt * (9 if p["text"] else 14)))
        base_lid = 1.0 if self.state is AuraState.SLEEP else 0.0
        self.v["lid"] += (base_lid - self.v["lid"]) * ks

        if now > self.wander_t:
            self.tx = random.uniform(-1, 1) * 3.0
            self.ty = random.uniform(-1, 1) * 1.5
            self.wander_t = now + random.uniform(2.0, 3.8)
        if self.state is AuraState.SLEEP:
            self.tx = self.ty = 0.0
        g = 1 - math.exp(-dt * 9)
        self.gx += (self.tx - self.gx) * g
        self.gy += (self.ty - self.gy) * g
        if self.blink_t0 is None and now >= self.blink_next and self.state is not AuraState.SLEEP:
            self.blink_t0 = now

    def _blink(self, now):
        if self.blink_t0 is None:
            return 0.0
        p = (now - self.blink_t0) / 0.18
        if p >= 1:
            self.blink_t0 = None
            self.blink_next = now + random.uniform(3.2, 5.2)
            return 0.0
        return 0.5 - 0.5 * math.cos(2 * math.pi * p)

    def draw_eyes(self, canvas=None, ecx=None, cy=None, t=0.0, tags="mascot"):
        c = canvas or self.canvas
        if c is None:
            return
        if ecx is None:
            ecx = float(self.x)
        if cy is None:
            cy = float(self.y)

        v = self.v
        st = self.state
        pulse = 1 + 0.08 * math.sin(t * 6) if st is AuraState.LISTENING else 1.0
        ew, eh = v["ew"] * pulse, v["eh"] * pulse
        gx = self.gx + (5 * math.sin(t * 4.2) if st is AuraState.WORKING else 0)
        gy = self.gy
        lid = max(v["lid"], self._blink(time.perf_counter()))
        acc = self.accent
        core, halo = hexc(acc), hexc(mix(acc, rgb(BODY), 0.8))

        # Sleeping Mascot Eyes: gentle closed curved eyelids (⌒  ⌒)
        if st is AuraState.SLEEP:
            for s in (-1, 1):
                ex = ecx + s * 13.0
                ey = cy
                arc_pts = [
                    ex - 7.0, ey + 2.0,
                    ex - 3.5, ey - 2.5,
                    ex, ey - 3.5,
                    ex + 3.5, ey - 2.5,
                    ex + 7.0, ey + 2.0
                ]
                c.create_line(arc_pts, smooth=True, fill="#64748b", width=2.0, capstyle="round", tags=tags)
            return

        # Main OLED Vector Eyes (Pure, Sleek Native Styling)
        for s in (-1, 1):
            ex = ecx + s * (ew / 2 + 5) + gx
            ey = cy + gy
            c.create_polygon(capsule(ex, ey, ew, eh, 2.6), fill=halo, outline="", tags=tags)
            c.create_polygon(capsule(ex, ey, ew, eh), fill=core, outline="", tags=tags)
            if v["glint"] > 0.05:
                # Twin Anime Highlights ("Kirakira" Glints)
                r1 = max(1.1, min(2.0, ew * 0.18))
                gxp1, gyp1 = ex - ew * 0.16, ey - eh * 0.24
                c.create_oval(gxp1 - r1, gyp1 - r1, gxp1 + r1, gyp1 + r1,
                              fill=hexc(mix(acc, [255, 255, 255], v["glint"] * 0.95)), outline="", tags=tags)
                r2 = max(0.6, min(1.1, ew * 0.10))
                gxp2, gyp2 = ex + ew * 0.16, ey + eh * 0.18
                c.create_oval(gxp2 - r2, gyp2 - r2, gxp2 + r2, gyp2 + r2,
                              fill=hexc(mix(acc, [255, 255, 255], v["glint"] * 0.85)), outline="", tags=tags)
            if lid > 0.01:
                c.create_rectangle(ex - ew / 2 - 4, ey - eh / 2 - 4, ex + ew / 2 + 4,
                                   ey - eh / 2 - 4 + lid * (eh + 8), fill=BODY, outline=BODY, tags=tags)
            if v["happy"] > 0.02:
                top = ey + eh / 2 - v["happy"] * eh * 0.62
                bottom = ey + eh / 2 + 6  # stop just below the eye, never past the pill
                c.create_oval(ex - ew * 0.9, top, ex + ew * 0.9, bottom, fill=BODY, outline=BODY, tags=tags)
            # Soft Kawaii Blushing Cheek
            by = ey + eh / 2 + 2.2
            bw = ew * 0.55
            c.create_oval(ex - bw/2, by - 0.8, ex + bw/2, by + 0.8, fill="#FB7185", outline="", tags=tags)

    def draw(self):
        self.frame += 1
        now = time.perf_counter()
        dt = 0.016
        self.update_aura(now, dt)
        self.draw_eyes(self.canvas, self.x, self.y, now - self.t0)
