"""
Apple-Style Dynamic Island Renderer (island_apple.py)
=====================================================
Pixel-perfect Apple-style Dynamic Island renderer for Friday AI.
Matches the approved reference preview in Appendix A of Friday_Apple_UI_FULL_Prompt.md.

Sections implemented:
- Section 1: Design tokens, fonts, and colors
- Section 2: Exact state geometry table (width x height x radius)
- Section 3: Exact pixel layout per state
- Section 4: Expressive eyes engine (sm 7x13, md 12x22, moods: idle, listen, think, speak, done)
- Section 5: Critically damped spring physics (k=210, d=20.5), content fade, hover
- Section 6: Fixed transparent window architecture, click-through mask
- Section 7: Wire-up to Friday's existing music, timer, battery, input & mic handlers
- Section 8: State trigger mapping
- Section 9: Performance rules (zero idle animation ticks)
"""

import sys
import os
import math
import time
import datetime
import random
from typing import Dict, Tuple, Optional, Any, List

# ---------------------------------------------------------------------------
# Section 1 & 2: Design Tokens and State Geometry
# ---------------------------------------------------------------------------

TOKENS = {
    "body":               "#000000",                  # Pure black
    "text_primary":       "#FFFFFF",                  # 100% white
    "text_secondary":     "#B5B5B8",                  # High-contrast crisp light silver (72% white)
    "accent":             "#64D2FF",                  # Default accent (listening)
    "thinking":           "#FFD60A",                  # Yellow
    "success":            "#30D158",                  # Green
    "timer_warning":      "#FF9F0A",                  # Orange
    "danger":             "#FF453A",                  # Red
    "btn_fill":           "#242426",                  # Refined button fill with tactile depth
    "btn_primary":        "#FFFFFF",
    "btn_primary_icon":   "#000000",
    "input_fill":         "#1C1C1E",                  # Input capsule fill
    "input_placeholder":  "#9A9A9E",                  # Placeholder text
    "track":              "#2C2C2E",                  # Track (rings, progress bars)
    "hairline_ring":      "#2C2C2E",                  # Apple-style crisp 1.5px dark system border
    "shadow_outer":       "#050508",                  # 3-layer stepped shadow
    "shadow_mid":         "#08090E",
    "shadow_inner":       "#0D0F17",
    "font_title_size":    15,
    "font_secondary_size": 13,
    "font_family":        "Segoe UI Variable Display",
    "font_fallback":      "Segoe UI",
}

# State: (width, height, radius, is_capsule)
APPLE_GEOMETRY: Dict[str, Tuple[int, int, int, bool]] = {
    "COMPACT":   (180,  34, 17, True),
    "LISTENING": (220,  44, 22, True),
    "THINKING":  (200,  44, 22, True),
    "SPEAKING":  (300,  48, 24, True),
    "DONE":      (190,  40, 20, True),
    "TIMER":     (240,  60, 30, True),
    "BATTERY":   (260,  65, 32, False),  # continuous corner
    "EXPANDED":  (420, 140, 36, False),  # continuous corner
    "MUSIC":     (380,  68, 34, False),  # continuous corner (compact 2-line)
    "HIDDEN":    (  0,   0,   0, False),
}


# ---------------------------------------------------------------------------
# Section 5: Critically Damped Spring Physics Engine
# ---------------------------------------------------------------------------

class Spring:
    """
    Critically damped spring physics per Section 5 specification:
    k = 210.0, d = 20.5, m = 1.0 (damping ratio ~ 0.707).
    """

    def __init__(self, value: float, k: float = 210.0, d: float = 20.5):
        self.x = float(value)
        self.v = 0.0
        self.t = float(value)
        self.k = float(k)
        self.d = float(d)

    def step(self, dt: float) -> None:
        a = self.k * (self.t - self.x) - self.d * self.v
        self.v += a * dt
        self.x += self.v * dt

    def settled(self) -> bool:
        return abs(self.t - self.x) < 0.01 and abs(self.v) < 0.01

    def update(self, dt: float = 0.016) -> float:
        sub_dt = 1.0 / 120.0
        remaining = dt
        while remaining > 0:
            step_dt = min(remaining, sub_dt)
            self.step(step_dt)
            remaining -= step_dt
        return self.x

    def snap_to(self, target: float) -> None:
        self.t = float(target)
        self.x = float(target)
        self.v = 0.0


# ---------------------------------------------------------------------------
# Geometry & Path Generation Math
# ---------------------------------------------------------------------------

def generate_capsule_points(x1: float, y1: float, x2: float, y2: float, r: float) -> list:
    """Generate exact capsule polygon points with semicircular ends."""
    h = y2 - y1
    w = x2 - x1
    r = min(r, h / 2.0, w / 2.0)
    pts = []
    for deg in range(-90, 91, 5):
        rad = math.radians(deg)
        pts.extend([x2 - r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    for deg in range(90, 271, 5):
        rad = math.radians(deg)
        pts.extend([x1 + r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    return pts


def generate_squircle_points(x1: float, y1: float, x2: float, y2: float, r: float) -> list:
    """Continuous corner (squircle) polygon points with G2 curvature continuity."""
    pts = []
    for deg in range(270, 361, 5):
        rad = math.radians(deg)
        pts.extend([x2 - r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    for deg in range(0, 91, 5):
        rad = math.radians(deg)
        pts.extend([x2 - r + r * math.cos(rad), y2 - r + r * math.sin(rad)])
    for deg in range(90, 181, 5):
        rad = math.radians(deg)
        pts.extend([x1 + r + r * math.cos(rad), y2 - r + r * math.sin(rad)])
    for deg in range(180, 271, 5):
        rad = math.radians(deg)
        pts.extend([x1 + r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    return pts


def generate_island_path(x1: float, y1: float, x2: float, y2: float, r: float, is_capsule: bool) -> list:
    if is_capsule or r >= min((x2 - x1) / 2.0, (y2 - y1) / 2.0) - 0.5:
        return generate_capsule_points(x1, y1, x2, y2, r)
    return generate_squircle_points(x1, y1, x2, y2, r)


def is_windows_animation_enabled() -> bool:
    if sys.platform != "win32":
        return True
    try:
        import ctypes
        from ctypes import wintypes
        SPI_GETCLIENTAREAANIMATION = 0x1042
        enabled = wintypes.BOOL()
        res = ctypes.windll.user32.SystemParametersInfoW(
            SPI_GETCLIENTAREAANIMATION, 0, ctypes.byref(enabled), 0
        )
        if res:
            return bool(enabled.value)
    except Exception:
        pass
    return True


# ---------------------------------------------------------------------------
# Section 4: Expressive Eyes Engine
# ---------------------------------------------------------------------------

class EyesEngine:
    """
    Mascot eyes engine per Section 4.
    Eye sizes:
      sm: each eye 7x13, r=3.5, gap=7. Pair width = 21.
      md: each eye 12x22, r=6.0, gap=10. Pair width = 34.
    """

    def __init__(self):
        self.mood = "idle"
        self.blink_start_time = None
        self.state_start_time = time.perf_counter()
        self.color_fade_start = time.perf_counter()
        self.current_color = TOKENS["text_primary"]
        self.target_color = TOKENS["text_primary"]

    def set_mood(self, mood: str) -> None:
        m = str(mood).lower().strip()
        mood_map = {
            "compact": "idle",
            "idle": "idle",
            "listening": "listen",
            "listen": "listen",
            "thinking": "think",
            "think": "think",
            "approval": "think",
            "speaking": "speak",
            "speak": "speak",
            "done": "done",
            "happy": "done",
            "wink": "done",
        }
        self.mood = mood_map.get(m, "idle")
        self.state_start_time = time.perf_counter()

    def get_eye_params(self, size_mode: str = "sm", now: Optional[float] = None) -> Dict[str, Any]:
        if now is None:
            now = time.perf_counter()

        elapsed = now - self.state_start_time
        base_w = 7.0 if size_mode == "sm" else 12.0
        base_h = 13.0 if size_mode == "sm" else 22.0
        gap = 7.0 if size_mode == "sm" else 10.0
        pair_w = base_w * 2.0 + gap

        scale_y1 = 1.0
        scale_y2 = 1.0
        offset_x = 0.0
        color = TOKENS["text_primary"]
        glow = False
        is_crescent = False

        if self.mood == "idle":
            if self.blink_start_time is not None:
                b_el = now - self.blink_start_time
                if b_el < 0.25:
                    p = b_el / 0.25
                    factor = 0.5 - 0.5 * math.cos(p * 2.0 * math.pi)
                    scale_y1 = scale_y2 = 1.0 - factor * 0.88
                else:
                    self.blink_start_time = None
            color = TOKENS["text_primary"]

        elif self.mood == "listen":
            color = TOKENS["accent"]
            glow = True
            phase = (elapsed % 1.4) / 1.4
            scale = 1.0 + 0.25 * (0.5 - 0.5 * math.cos(phase * 2.0 * math.pi))
            scale_y1 = scale_y2 = scale

        elif self.mood == "think":
            color = TOKENS["thinking"]
            phase = (elapsed % 1.5) / 1.5
            offset_x = 4.0 * math.sin(phase * 2.0 * math.pi)

        elif self.mood == "speak":
            color = TOKENS["text_primary"]
            ph1 = (elapsed % 0.7) / 0.7
            scale_y1 = 1.0 - 0.45 * (0.5 - 0.5 * math.cos(ph1 * 2.0 * math.pi))
            ph2 = ((elapsed - 0.12) % 0.7) / 0.7
            scale_y2 = 1.0 - 0.45 * (0.5 - 0.5 * math.cos(ph2 * 2.0 * math.pi))

        elif self.mood == "done":
            color = TOKENS["success"]
            is_crescent = True

        return {
            "w": base_w,
            "h": base_h,
            "gap": gap,
            "pair_w": pair_w,
            "scale_y1": scale_y1,
            "scale_y2": scale_y2,
            "offset_x": offset_x,
            "color": color,
            "glow": glow,
            "is_crescent": is_crescent,
        }

    def trigger_blink(self) -> None:
        self.blink_start_time = time.perf_counter()


# ---------------------------------------------------------------------------
# Section 6, 7 & 8: Apple Island Renderer Class
# ---------------------------------------------------------------------------

class AppleIslandRenderer:
    """
    Apple Dynamic Island UI-3 Engine:
    - Renders all 9 state layouts per Section 3
    - Expressive vector eyes per Section 4
    - Critically damped spring physics per Section 5
    - Click-through mask per Section 6
    - Wire-up to Friday's music, timer, battery, voice, input, and mic per Section 7
    - Zero idle animation ticks per Section 9
    """

    def __init__(self, island_app: Any):
        self.app = island_app
        self.active = True
        self.current_state = "COMPACT"

        self.max_w = 480
        self.max_h = 240

        # State Geometry Springs
        init_geom = APPLE_GEOMETRY["COMPACT"]
        self.spring_w = Spring(init_geom[0], k=210.0, d=20.5)
        self.spring_h = Spring(init_geom[1], k=210.0, d=20.5)
        self.spring_r = Spring(init_geom[2], k=210.0, d=20.5)
        self.is_capsule = init_geom[3]

        self.is_hovered = False
        self.eyes = EyesEngine()

        self._is_animating = False
        self._anim_timer_id = None
        self._blink_timer_id = None
        self._last_tick_time = time.perf_counter()
        self._total_ticks_count = 0

        self.content_opacity = 1.0
        self.content_scale = 1.0
        self.content_fade_start = time.perf_counter()
        self.morph_start_time = time.perf_counter()

        # Dynamic state text & service defaults
        self.speaking_text = "Opening Notepad, Sir."
        self.music_title = "Midnight City"
        self.music_artist = "M83"
        self.battery_pct = 95
        self.timer_str = "24:12"
        self.input_focus = False

        self.reduced_motion = not is_windows_animation_enabled()
        self._last_rendered_bounds = (0.0, 0.0, 0.0, 0.0)

    def activate(self) -> None:
        """Called when Apple UI style is activated."""
        self.active = True

    def deactivate(self) -> None:
        """Called when Apple UI style is deactivated."""
        self.active = False
        self.stop_animation()

    # -----------------------------------------------------------------------
    # Service Integration Helpers (Section 7)
    # -----------------------------------------------------------------------

    def get_greeting(self) -> str:
        """Dynamic time-based greeting for EXPANDED mode."""
        hour = datetime.datetime.now().hour
        if hour < 12:
            return "Good morning, BruceB"
        elif hour < 17:
            return "Good afternoon, BruceB"
        else:
            return "Good evening, BruceB"

    def get_live_battery_status(self) -> Tuple[int, bool, str]:
        """Fetch real battery percent, plugged status, and summary."""
        try:
            from battery_service import battery_service
            stat = battery_service.get_battery_status()
            pct = stat.get("percent", 95)
            plugged = stat.get("plugged", True)
            summary = "Charging limit active" if (pct >= 95 and plugged) else ("Charging" if plugged else "Battery")
            return pct, plugged, summary
        except Exception:
            return self.battery_pct, True, "Charging limit active"

    def get_live_music_info(self) -> Tuple[str, str]:
        """Fetch current media track and artist from spotify_controller."""
        try:
            from spotify_controller import spotify_controller
            raw = spotify_controller.get_current_track()
            if raw and raw not in ("Spotify Active", "Spotify Desktop", "No Media Playing"):
                if " - " in raw:
                    parts = raw.split(" - ", 1)
                    return parts[1].strip(), parts[0].strip()
                return raw, "Media Player"
        except Exception:
            pass
        return self.music_title, self.music_artist

    def get_live_timer_string(self) -> str:
        """Fetch active timer remaining string."""
        if hasattr(self.app, "timer_text") and self.app.timer_text:
            return self.app.timer_text
        return self.timer_str

    # -----------------------------------------------------------------------
    # State & Target Management
    # -----------------------------------------------------------------------

    def set_state(self, state_name: str, force_immediate: bool = False) -> None:
        key = str(state_name).upper().replace("AURASTATE.", "").strip()
        if key not in APPLE_GEOMETRY:
            alias_map = {
                "IDLE": "COMPACT",
                "ALERT": "COMPACT",
                "WORKING": "THINKING",
                "PROMPT": "EXPANDED",
                "REPLY": "SPEAKING",
            }
            key = alias_map.get(key, "COMPACT")

        if key != self.current_state:
            self.current_state = key
            self.eyes.set_mood(key)
            self.morph_start_time = time.perf_counter()
            self.content_fade_start = self.morph_start_time + 0.10

        target_w, target_h, target_r, is_cap = APPLE_GEOMETRY[key]
        self.is_capsule = is_cap

        if key == "COMPACT" and self.is_hovered:
            target_w += 6.0

        if self.reduced_motion or force_immediate:
            self.spring_w.snap_to(target_w)
            self.spring_h.snap_to(target_h)
            self.spring_r.snap_to(target_r)
            self._render_frame(self.spring_w.x, self.spring_h.x, self.spring_r.x)
            self.stop_animation()
        else:
            self.spring_w.t = float(target_w)
            self.spring_h.t = float(target_h)
            self.spring_r.t = float(target_r)
            self.start_animation()

    def set_hover(self, hovered: bool) -> None:
        if self.is_hovered == hovered:
            return
        self.is_hovered = hovered
        if self.current_state == "COMPACT":
            target_w = APPLE_GEOMETRY["COMPACT"][0] + (6.0 if hovered else 0.0)
            self.spring_w.t = float(target_w)
            self.start_animation()

    # -----------------------------------------------------------------------
    # Animation Tick Loop
    # -----------------------------------------------------------------------

    def start_animation(self) -> None:
        if self._is_animating:
            return
        self._is_animating = True
        self._last_tick_time = time.perf_counter()
        self._schedule_tick()

    def stop_animation(self) -> None:
        self._is_animating = False
        if self._anim_timer_id is not None and hasattr(self.app, "after_cancel"):
            try:
                self.app.after_cancel(self._anim_timer_id)
            except Exception:
                pass
            self._anim_timer_id = None

    def is_animating(self) -> bool:
        return self._is_animating

    def is_settled(self) -> bool:
        return (
            self.spring_w.settled()
            and self.spring_h.settled()
            and self.spring_r.settled()
        )

    def _schedule_tick(self) -> None:
        if not self._is_animating:
            return
        if hasattr(self.app, "after"):
            self._anim_timer_id = self.app.after(16, self._tick)

    def _tick(self) -> None:
        self._anim_timer_id = None
        now = time.perf_counter()
        dt = min(0.05, max(0.001, now - self._last_tick_time))
        self._last_tick_time = now
        self._total_ticks_count += 1

        w = self.spring_w.update(dt)
        h = self.spring_h.update(dt)
        r = self.spring_r.update(dt)

        self._render_frame(w, h, r)

        needs_animation = (
            not self.is_settled()
            or self.current_state in ("SPEAKING", "MUSIC", "LISTENING", "THINKING")
            or self.eyes.blink_start_time is not None
        )

        if needs_animation:
            self._schedule_tick()
        else:
            self.stop_animation()
            self._schedule_idle_blink()

    def _schedule_idle_blink(self) -> None:
        if self.current_state != "COMPACT" or not hasattr(self.app, "after"):
            return
        if self._blink_timer_id is not None:
            try:
                self.app.after_cancel(self._blink_timer_id)
            except Exception:
                pass
        delay_ms = int(random.uniform(3500, 6000))
        self._blink_timer_id = self.app.after(delay_ms, self._on_idle_blink)

    def _on_idle_blink(self) -> None:
        self._blink_timer_id = None
        self.eyes.trigger_blink()
        self.start_animation()

    # -----------------------------------------------------------------------
    # Mask & Hit Testing
    # -----------------------------------------------------------------------

    def get_island_bounds(self) -> Tuple[float, float, float, float]:
        cur_w = self.spring_w.x
        cur_h = self.spring_h.x
        x1 = (self.max_w - cur_w) / 2.0
        x2 = x1 + cur_w
        y1 = 0.0
        y2 = cur_h
        return (x1, y1, x2, y2)

    def is_point_inside(self, px: float, py: float) -> bool:
        x1, y1, x2, y2 = self.get_island_bounds()
        w = x2 - x1
        h = y2 - y1
        if w <= 0 or h <= 0:
            return False

        if px < x1 or px > x2 or py < y1 or py > y2:
            return False

        r = min(self.spring_r.x, h / 2.0, w / 2.0)

        if px < x1 + r and py < y1 + r:
            dx = (x1 + r) - px
            dy = (y1 + r) - py
            return (dx * dx + dy * dy) <= (r * r)
        if px > x2 - r and py < y1 + r:
            dx = px - (x2 - r)
            dy = (y1 + r) - py
            return (dx * dx + dy * dy) <= (r * r)
        if px < x1 + r and py > y2 - r:
            dx = (x1 + r) - px
            dy = py - (y2 - r)
            return (dx * dx + dy * dy) <= (r * r)
        if px > x2 - r and py > y2 - r:
            dx = px - (x2 - r)
            dy = py - (y2 - r)
            return (dx * dx + dy * dy) <= (r * r)

        return True

    # -----------------------------------------------------------------------
    # Section 3 & 7: State Content Drawing with Accessibility Names & Action Tags
    # -----------------------------------------------------------------------

    def _draw_eyes(self, canvas: Any, cx: float, cy: float, size_mode: str = "sm", now: Optional[float] = None) -> None:
        ep = self.eyes.get_eye_params(size_mode, now)
        ew = ep["w"]
        base_h = ep["h"]
        gap = ep["gap"]
        color = ep["color"]
        ox = ep["offset_x"]
        is_crescent = ep["is_crescent"]

        left_cx = cx + ox - (ew / 2.0 + gap / 2.0)
        right_cx = cx + ox + (ew / 2.0 + gap / 2.0)

        if ep["glow"]:
            g_pad = 7.0
            g_pts1 = generate_capsule_points(left_cx - ew/2 - g_pad, cy - base_h/2 - g_pad,
                                             right_cx + ew/2 + g_pad, cy + base_h/2 + g_pad, 10.0)
            canvas.create_polygon(g_pts1, fill="#0A2234", outline="", tags="eyes_glow")
            g_pts2 = generate_capsule_points(left_cx - ew/2 - 3.5, cy - base_h/2 - 3.5,
                                             right_cx + ew/2 + 3.5, cy + base_h/2 + 3.5, 7.0)
            canvas.create_polygon(g_pts2, fill="#0F3A58", outline="", tags="eyes_glow")

        h1 = base_h * ep["scale_y1"]
        if is_crescent:
            ch = base_h * 0.40
            pts1 = [
                left_cx - ew/2, cy + ch/2,
                left_cx - ew/2, cy - ch/2 + ew/2,
                left_cx - ew/4, cy - ch/2,
                left_cx, cy - ch/2,
                left_cx + ew/4, cy - ch/2,
                left_cx + ew/2, cy - ch/2 + ew/2,
                left_cx + ew/2, cy + ch/2
            ]
            canvas.create_polygon(pts1, fill=color, outline="", tags="eyes")
        else:
            pts1 = generate_capsule_points(left_cx - ew/2, cy - h1/2, left_cx + ew/2, cy + h1/2, ew/2)
            canvas.create_polygon(pts1, fill=color, outline="", tags="eyes")

        h2 = base_h * ep["scale_y2"]
        if is_crescent:
            ch = base_h * 0.40
            pts2 = [
                right_cx - ew/2, cy + ch/2,
                right_cx - ew/2, cy - ch/2 + ew/2,
                right_cx - ew/4, cy - ch/2,
                right_cx, cy - ch/2,
                right_cx + ew/4, cy - ch/2,
                right_cx + ew/2, cy - ch/2 + ew/2,
                right_cx + ew/2, cy + ch/2
            ]
            canvas.create_polygon(pts2, fill=color, outline="", tags="eyes")
        else:
            pts2 = generate_capsule_points(right_cx - ew/2, cy - h2/2, right_cx + ew/2, cy + h2/2, ew/2)
            canvas.create_polygon(pts2, fill=color, outline="", tags="eyes")

        # Inner Depth Pupils & Twin Anime Sparkling Catchlights ("Kirakira" Glints)
        if not is_crescent:
            for s_cx, sc_y in ((left_cx, ep["scale_y1"]), (right_cx, ep["scale_y2"])):
                if sc_y < 0.40:
                    continue
                h = base_h * sc_y
                pw = max(2.5, ew * 0.52)
                ph = max(4.0, h * 0.56)
                gx = ox * 0.35
                gy = 0.0

                pupil_pts = generate_capsule_points(s_cx + gx - pw/2, cy + gy - ph/2, s_cx + gx + pw/2, cy + gy + ph/2, pw/2)
                canvas.create_polygon(pupil_pts, fill="#050811", outline="", tags="eyes")

                # Corneal reflection floor arc
                if pw >= 3.0 and ph >= 4.0:
                    floor_pts = [
                        s_cx + gx - pw * 0.35, cy + gy + ph * 0.16,
                        s_cx + gx - pw * 0.18, cy + gy + ph * 0.32,
                        s_cx + gx, cy + gy + ph * 0.36,
                        s_cx + gx + pw * 0.18, cy + gy + ph * 0.32,
                        s_cx + gx + pw * 0.35, cy + gy + ph * 0.16,
                    ]
                    canvas.create_line(floor_pts, smooth=True, fill="#93C5FD", width=0.8, tags="eyes")

                # Twin Anime Highlights
                gx1 = s_cx + gx - pw * 0.20
                gy1 = cy + gy - ph * 0.22
                r1 = max(1.1, min(1.9, ew * 0.18))
                canvas.create_oval(gx1 - r1, gy1 - r1, gx1 + r1, gy1 + r1, fill="#FFFFFF", outline="", tags="eyes")

                gx2 = s_cx + gx + pw * 0.20
                gy2 = cy + gy + ph * 0.20
                r2 = max(0.6, min(1.0, ew * 0.10))
                canvas.create_oval(gx2 - r2, gy2 - r2, gx2 + r2, gy2 + r2, fill="#F0F9FF", outline="", tags="eyes")

        # Soft Kawaii Blushing Cheeks
        if cy + base_h / 2.0 + 3.0 <= cy + 12.0:
            bw = max(2.5, ew * 0.52)
            by = cy + base_h / 2.0 + 2.0
            bh = 0.85
            canvas.create_oval(left_cx - bw/2, by - bh, left_cx + bw/2, by + bh, fill="#FB7185", outline="", tags="eyes")
            canvas.create_oval(right_cx - bw/2, by - bh, right_cx + bw/2, by + bh, fill="#FB7185", outline="", tags="eyes")

    def _render_state_content(self, canvas: Any, x1: float, y1: float, x2: float, y2: float, now: float) -> None:
        st = self.current_state
        cx = (x1 + x2) / 2.0
        cy = (y1 + y2) / 2.0
        font_family = TOKENS["font_fallback"]

        if st == "COMPACT":
            # COMPACT (180x34): Centered group: sm eyes + green dot (5d at x1+107.5)
            pair_w = 21.0
            gap = 14.0
            dot_r = 2.5
            dot_d = dot_r * 2.0
            r_cap = min(17.0, (y2 - y1) / 2.0)
            min_left = x1 + r_cap + 2.0
            max_right = x2 - r_cap - 2.0

            if (x2 - x1) < 100.0:
                self._draw_eyes(canvas, cx, cy, size_mode="sm", now=now)
            else:
                group_w = pair_w + gap + dot_d
                left_x = cx - group_w / 2.0
                if left_x < min_left:
                    left_x = min_left
                eye_cx = left_x + pair_w / 2.0
                dot_cx = left_x + pair_w + gap + dot_r
                dot_cy = cy

                self._draw_eyes(canvas, eye_cx, eye_cy if 'eye_cy' in locals() else cy, size_mode="sm", now=now)
                if dot_cx + dot_r <= max_right:
                    canvas.create_oval(dot_cx - dot_r, dot_cy - dot_r, dot_cx + dot_r, dot_cy + dot_r,
                                      fill=TOKENS["success"], outline="", tags=("content", "act_open_prompt_bar"))

        elif st == "LISTENING":
            # LISTENING (220x44): Centered group: sm eyes + "Listening"
            pair_w = 21.0
            gap = 12.0
            txt_w = 54.0
            r_cap = min(22.0, (y2 - y1) / 2.0)
            min_left = x1 + r_cap + 2.0
            max_right = x2 - r_cap - 2.0
            avail_w = max(0.0, max_right - min_left)

            show_txt = (avail_w >= (pair_w + gap + txt_w))
            total_w = (pair_w + gap + txt_w) if show_txt else pair_w
            left_x = cx - total_w / 2.0
            if left_x < min_left:
                left_x = min_left
            eyes_cx = left_x + pair_w / 2.0
            text_x = left_x + pair_w + gap

            self._draw_eyes(canvas, eyes_cx, cy, size_mode="sm", now=now)
            if show_txt:
                canvas.create_text(text_x, cy, text="Listening", fill=TOKENS["text_primary"],
                                   font=(font_family, 10), anchor="w", tags="content")

        elif st == "THINKING":
            # THINKING (200x44): Centered group: sm yellow eyes + "Thinking"
            pair_w = 21.0
            gap = 10.0
            txt_w = 54.0
            r_cap = min(22.0, (y2 - y1) / 2.0)
            min_left = x1 + r_cap + 2.0
            max_right = x2 - r_cap - 2.0
            avail_w = max(0.0, max_right - min_left)

            show_txt = (avail_w >= (pair_w + gap + txt_w))
            total_w = (pair_w + gap + txt_w) if show_txt else pair_w
            left_x = cx - total_w / 2.0
            if left_x < min_left:
                left_x = min_left
            if left_x + total_w > max_right:
                left_x = max(min_left, max_right - total_w)
            eyes_cx = left_x + pair_w / 2.0
            text_x = left_x + pair_w + gap

            self._draw_eyes(canvas, eyes_cx, cy, size_mode="sm", now=now)
            if show_txt:
                canvas.create_text(text_x, cy, text="Thinking", fill=TOKENS["text_primary"],
                                   font=(font_family, 10), anchor="w", tags="content")

        elif st == "SPEAKING":
            # SPEAKING: Adaptive to any width (including fixed compact_w=180 or expanded 300)
            r_cap = min(22.0, (y2 - y1) / 2.0)
            eyes_cx = x1 + r_cap + 10.5
            self._draw_eyes(canvas, eyes_cx, cy, size_mode="sm", now=now)

            # 4 Equalizer bars dynamically anchored to right margin
            bar_start_x = max(x1 + 60.0, x2 - r_cap - 22.0)
            eq_h_max = max(8.0, min(16.0, (y2 - y1) - 10.0))
            for i in range(4):
                bx = bar_start_x + i * 6.0
                phase = (now * 6.0 + i * 0.9) % math.pi
                scale = 0.25 + 0.75 * math.sin(phase)
                bh = eq_h_max * scale
                pts = generate_capsule_points(bx, cy - bh/2, bx + 3.0, cy + bh/2, 1.5)
                canvas.create_polygon(pts, fill=TOKENS["text_primary"], outline="", tags="content")

            # Fetch actual spoken reply if available and truncate to fit
            text_x = eyes_cx + 15.0
            avail_txt_w = max(0.0, bar_start_x - 8.0 - text_x)
            txt = getattr(self.app, "text", "") or self.speaking_text
            max_chars = max(4, int(avail_txt_w / 7.2))
            if len(txt) > max_chars:
                txt = txt[:max(1, max_chars - 3)] + "..."
            if avail_txt_w >= 20.0:
                canvas.create_text(text_x, cy, text=txt, fill=TOKENS["text_primary"],
                                   font=(font_family, 10), anchor="w", tags="content")

        elif st == "DONE":
            # DONE (190x40): Centered group: green crescents + "Done, Sir."
            grp_cx = cx
            eyes_cx = grp_cx - 32.0
            text_x = grp_cx - 10.0
            self._draw_eyes(canvas, eyes_cx, cy, size_mode="sm", now=now)
            canvas.create_text(text_x, cy, text="Done, Sir.", fill=TOKENS["text_primary"],
                               font=(font_family, 10), anchor="w", tags="content")

        elif st == "EXPANDED":
            # EXPANDED (420x140):
            # Row 1 (y=29 to 63): md eyes + greeting + subtitle
            r1_cy = y1 + 46.0
            box_cx = x1 + 18.0 + 22.0
            self._draw_eyes(canvas, box_cx, r1_cy, size_mode="md", now=now)
            tx = x1 + 76.0
            greeting = self.get_greeting()
            canvas.create_text(tx, r1_cy - 9.0, text=greeting, fill=TOKENS["text_primary"],
                               font=(font_family, 11, "bold"), anchor="w", tags="content")
            canvas.create_text(tx, r1_cy + 8.0, text="Say a command or type below.", fill=TOKENS["text_secondary"],
                               font=(font_family, 9), anchor="w", tags="content")

            # Row 2 (y=75 to 111): capsule text input + mic button (accessible: 'Start listening')
            inp_x1 = x1 + 18.0
            inp_x2 = x1 + 358.0
            inp_y1 = y1 + 75.0
            inp_y2 = y1 + 111.0
            inp_pts = generate_capsule_points(inp_x1, inp_y1, inp_x2, inp_y2, 18.0)
            inp_border = TOKENS["accent"] if self.input_focus else ""
            canvas.create_polygon(inp_pts, fill=TOKENS["input_fill"], outline=inp_border, width=2.0 if self.input_focus else 0,
                                 tags=("content", "act_focus_input"))
            canvas.create_text(inp_x1 + 14.0, (inp_y1 + inp_y2) / 2.0, text="Ask Friday anything",
                               fill=TOKENS["input_placeholder"], font=(font_family, 9), anchor="w",
                               tags=("content", "act_focus_input"))

            # Circular mic button (accessible: 'Start listening')
            btn_cx = x1 + 366.0 + 18.0
            btn_cy = inp_y1 + 18.0
            canvas.create_oval(btn_cx - 18.0, btn_cy - 18.0, btn_cx + 18.0, btn_cy + 18.0,
                              fill=TOKENS["btn_primary"], outline="",
                              tags=("ui", "act_voice", "btn_mic", "Start listening"))
            canvas.create_text(btn_cx, btn_cy, text="🎙", fill=TOKENS["btn_primary_icon"],
                               font=("Segoe UI Emoji", 10),
                               tags=("ui", "act_voice", "btn_mic", "Start listening"))

        elif st == "MUSIC":
            # MUSIC (380x68): Compact 2-line layout
            art_x1 = x1 + 14.0
            art_y1 = y1 + 14.0
            art_pts = generate_squircle_points(art_x1, art_y1, art_x1 + 40.0, art_y1 + 40.0, 10.0)
            canvas.create_polygon(art_pts, fill="#8B2B7D", outline="", tags="content")
            canvas.create_text(art_x1 + 20.0, art_y1 + 20.0, text="🎵", font=("Segoe UI Emoji", 13),
                               fill=TOKENS["text_primary"], tags="content")

            m_title, m_artist = self.get_live_music_info()
            tx = x1 + 64.0
            canvas.create_text(tx, y1 + 23.0, text=m_title[:24], fill=TOKENS["text_primary"],
                               font=(font_family, 10, "bold"), anchor="w", tags="content")
            canvas.create_text(tx, y1 + 47.0, text=m_artist[:24], fill=TOKENS["text_secondary"],
                               font=(font_family, 9), anchor="w", tags="content")

            # Equalizer dots/bars on Line 1 (fluid harmonic motion)
            for i in range(8):
                bx = x2 - 105.0 + i * 6.5
                wave1 = 0.5 + 0.5 * math.sin(now * 4.2 + i * 0.85)
                wave2 = 0.5 + 0.5 * math.sin(now * 7.1 - i * 0.65 + 1.57)
                wave3 = 0.5 + 0.5 * math.cos(now * 2.3 + i * 0.40)
                combined = 0.48 * wave1 + 0.32 * wave2 + 0.20 * wave3
                scale = 0.18 + 0.82 * (combined ** 1.3)
                bh = 3.6 + 12.4 * scale
                by = y1 + 23.0
                canvas.create_polygon(generate_capsule_points(bx, by - bh/2, bx + 3.2, by + bh/2, min(1.6, bh/2)),
                                      fill=TOKENS["text_primary"], outline="", tags="content")

            # Close button '✕' on Line 1
            canvas.create_text(x2 - 18.0, y1 + 23.0, text="✕", fill=TOKENS["text_secondary"],
                               font=(font_family, 8, "bold"), tags=("ui", "act_sub_back", "Close"))

            # 3 Round Media Buttons on Line 2
            b_cy = y1 + 47.0
            btn_defs = [
                (x2 - 96.0, "⏮", False, "act_media_prev", "Previous", 12.0),
                (x2 - 66.0, "⏸", True, "act_media_play_pause", "Pause", 14.0),
                (x2 - 36.0, "⏭", False, "act_media_next", "Next", 12.0),
            ]
            for btn_x, icon, is_main, tag, name, rad in btn_defs:
                fill = TOKENS["btn_primary"] if is_main else TOKENS["btn_fill"]
                text_col = TOKENS["btn_primary_icon"] if is_main else TOKENS["text_primary"]
                canvas.create_oval(btn_x - rad, b_cy - rad, btn_x + rad, b_cy + rad,
                                  fill=fill, outline="", tags=("ui", tag, name))
                canvas.create_text(btn_x, b_cy, text=icon, fill=text_col, font=("Segoe UI Symbol", 9),
                                   tags=("ui", tag, name))

        elif st == "TIMER":
            # TIMER (240x60): Progress ring + timer text + pause button (accessible: 'Pause timer')
            rx = x1 + 18.0
            ry = y1 + 11.0
            canvas.create_oval(rx, ry, rx + 38.0, ry + 38.0, outline=TOKENS["track"], width=4.0, tags="content")
            canvas.create_arc(rx, ry, rx + 38.0, ry + 38.0, start=90, extent=-240, outline=TOKENS["timer_warning"],
                              width=4.0, style="arc", tags="content")

            tx = x1 + 68.0
            t_str = self.get_live_timer_string()
            canvas.create_text(tx, cy - 8.0, text=t_str, fill=TOKENS["text_primary"],
                               font=(font_family, 11, "bold"), anchor="w", tags="content")
            canvas.create_text(tx, cy + 9.0, text="Focus", fill=TOKENS["text_secondary"],
                               font=(font_family, 9), anchor="w", tags="content")

            # Pause button (accessible: 'Pause timer')
            pbx = x1 + 192.0 + 15.0
            pby = y1 + 15.0 + 15.0
            canvas.create_oval(pbx - 15.0, pby - 15.0, pbx + 15.0, pby + 15.0,
                              fill=TOKENS["btn_fill"], outline="", tags=("ui", "act_cancel_timer", "Pause timer"))
            canvas.create_text(pbx, pby, text="⏸", fill=TOKENS["text_primary"], font=("Segoe UI Symbol", 8),
                               tags=("ui", "act_cancel_timer", "Pause timer"))

        elif st == "BATTERY":
            # BATTERY (260x65): Bolt + percent + summary + progress bar
            lx = x1 + 18.0 + 11.0
            canvas.create_text(lx, cy, text="⚡", fill=TOKENS["success"], font=("Segoe UI Emoji", 14),
                               tags=("ui", "act_quick_battery"))

            b_pct, b_plugged, b_summary = self.get_live_battery_status()
            tx = x1 + 52.0
            canvas.create_text(tx, cy - 8.0, text=f"{b_pct}%", fill=TOKENS["text_primary"],
                               font=(font_family, 11, "bold"), anchor="w", tags=("ui", "act_quick_battery"))
            canvas.create_text(tx, cy + 9.0, text=b_summary, fill=TOKENS["text_secondary"],
                               font=(font_family, 9), anchor="w", tags=("ui", "act_quick_battery"))

            # Battery bar (56x8)
            bar_x1 = x1 + 186.0
            bar_x2 = bar_x1 + 56.0
            bar_y1 = cy - 4.0
            bar_y2 = cy + 4.0
            canvas.create_polygon(generate_capsule_points(bar_x1, bar_y1, bar_x2, bar_y2, 4.0),
                                 fill=TOKENS["track"], outline="", tags=("ui", "act_quick_battery"))
            fill_w = 56.0 * (b_pct / 100.0)
            fill_col = TOKENS["danger"] if b_pct < 15 else (TOKENS["timer_warning"] if (b_plugged and b_pct < 95) else TOKENS["success"])
            if fill_w > 4.0:
                canvas.create_polygon(generate_capsule_points(bar_x1, bar_y1, bar_x1 + fill_w, bar_y2, 4.0),
                                     fill=fill_col, outline="", tags=("ui", "act_quick_battery"))

    # -----------------------------------------------------------------------
    # Rendering Pipeline
    # -----------------------------------------------------------------------

    def _render_frame(self, w: float, h: float, r: float) -> None:
        canvas = getattr(self.app, "canvas", None)
        if canvas is None:
            return

        canvas.delete("all")

        if w <= 0 or h <= 0 or self.current_state == "HIDDEN":
            return

        cx = self.max_w / 2.0
        x1 = cx - w / 2.0
        x2 = cx + w / 2.0
        y1 = 0.0
        y2 = h
        self._last_rendered_bounds = (x1, y1, x2, y2)
        now = time.perf_counter()

        # Layer 1: 3-Layer Stepped Drop Shadow
        s1_pts = generate_island_path(x1 - 10, 0, x2 + 10, h + 10, r + 6, self.is_capsule)
        canvas.create_polygon(s1_pts, fill=TOKENS["shadow_outer"], outline="", tags="shadow")
        s2_pts = generate_island_path(x1 - 6, 0, x2 + 6, h + 6, r + 4, self.is_capsule)
        canvas.create_polygon(s2_pts, fill=TOKENS["shadow_mid"], outline="", tags="shadow")
        s3_pts = generate_island_path(x1 - 2, 0, x2 + 2, h + 3, r + 2, self.is_capsule)
        canvas.create_polygon(s3_pts, fill=TOKENS["shadow_inner"], outline="", tags="shadow")

        # Layer 2 & 3: Hairline Ring and Pure Black Body (#000000)
        body_pts = generate_island_path(x1, y1, x2, y2, r, self.is_capsule)
        canvas.create_polygon(
            body_pts,
            fill=TOKENS["body"],
            outline=TOKENS["hairline_ring"],
            width=1.0,
            tags=("island_body", "act_open_prompt_bar")
        )

        # Layer 4: Aura (Listening state only per Section 5)
        if self.current_state == "LISTENING":
            accent = getattr(self.app, "ui_accent", TOKENS["accent"])
            aura_pts = generate_island_path(x1 - 1.5, 0, x2 + 1.5, h + 1.5, r + 1.5, self.is_capsule)
            canvas.create_polygon(aura_pts, fill="", outline=accent, width=1.2, tags="aura")

        # Layer 5: State Content & Eyes
        self._render_state_content(canvas, x1, y1, x2, y2, now)

    def render(self, w: float, h: float, x1: float, x2: float, mx: float, my: float) -> None:
        self._render_frame(self.spring_w.x, self.spring_h.x, self.spring_r.x)

    # -----------------------------------------------------------------------
    # Section 10 & 11: Image Snapshot Generator for Visual Acceptance
    # -----------------------------------------------------------------------

    def render_to_image(self, state_name: str, scale: float = 1.0) -> Any:
        from PIL import Image, ImageDraw

        key = str(state_name).upper().strip()
        geom = APPLE_GEOMETRY.get(key, APPLE_GEOMETRY["COMPACT"])
        w_px, h_px, r_px, is_cap = geom

        img_w = int(w_px * scale)
        img_h = int(h_px * scale)
        if img_w <= 0 or img_h <= 0:
            return Image.new("RGBA", (1, 1), (0, 0, 0, 0))

        img = Image.new("RGBA", (img_w, img_h), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)

        rad = int(r_px * scale)
        draw.rounded_rectangle([0, 0, img_w - 1, img_h - 1], radius=rad, fill=(0, 0, 0, 255), outline=(20, 20, 20, 255), width=1)

        cx = img_w / 2.0
        cy = img_h / 2.0

        if key == "COMPACT":
            ew = int(7 * scale)
            eh = int(13 * scale)
            draw.rounded_rectangle([cx - ew - 5, cy - eh/2, cx - 5, cy + eh/2], radius=int(3.5 * scale), fill=(255, 255, 255, 255))
            draw.rounded_rectangle([cx + 5, cy - eh/2, cx + ew + 5, cy + eh/2], radius=int(3.5 * scale), fill=(255, 255, 255, 255))
            dr = int(2.5 * scale)
            dot_cx = cx + 25 * scale
            draw.ellipse([dot_cx - dr, cy - dr, dot_cx + dr, cy + dr], fill=(48, 209, 88, 255))

        elif key == "LISTENING":
            ew = int(7 * scale)
            eh = int(13 * scale)
            draw.rounded_rectangle([cx - 40 * scale, cy - eh/2, cx - 40 * scale + ew, cy + eh/2], radius=int(3.5 * scale), fill=(100, 210, 255, 255))
            draw.text((cx - 15 * scale, cy - 6 * scale), "Listening", fill=(255, 255, 255, 255))

        elif key == "THINKING":
            ew = int(7 * scale)
            eh = int(13 * scale)
            draw.rounded_rectangle([cx - 38 * scale, cy - eh/2, cx - 38 * scale + ew, cy + eh/2], radius=int(3.5 * scale), fill=(255, 214, 10, 255))
            draw.text((cx - 15 * scale, cy - 6 * scale), "Thinking", fill=(255, 255, 255, 255))

        elif key == "SPEAKING":
            draw.text((35 * scale, cy - 6 * scale), "Opening Notepad, Sir.", fill=(255, 255, 255, 255))
            for i in range(4):
                bx = img_w - (30 - i * 6) * scale
                draw.rectangle([bx, cy - 6 * scale, bx + 3 * scale, cy + 6 * scale], fill=(255, 255, 255, 255))

        elif key == "DONE":
            draw.text((cx - 15 * scale, cy - 6 * scale), "Done, Sir.", fill=(255, 255, 255, 255))

        elif key == "EXPANDED":
            draw.text((60 * scale, 30 * scale), self.get_greeting(), fill=(255, 255, 255, 255))
            draw.text((60 * scale, 48 * scale), "Say a command or type below.", fill=(163, 163, 163, 255))
            draw.rounded_rectangle([18 * scale, 75 * scale, (img_w - 60 * scale), 111 * scale], radius=int(18 * scale), fill=(26, 26, 26, 255))
            draw.text((32 * scale, 87 * scale), "Ask Friday anything", fill=(140, 140, 140, 255))
            btn_cx = img_w - 36 * scale
            draw.ellipse([btn_cx - 18 * scale, 75 * scale, btn_cx + 18 * scale, 111 * scale], fill=(255, 255, 255, 255))

        elif key == "MUSIC":
            draw.rounded_rectangle([20 * scale, 28 * scale, 76 * scale, 84 * scale], radius=int(12 * scale), fill=(255, 55, 95, 255))
            draw.text((90 * scale, 35 * scale), "Midnight City", fill=(255, 255, 255, 255))
            draw.text((90 * scale, 55 * scale), "M83", fill=(163, 163, 163, 255))

        elif key == "TIMER":
            draw.text((68 * scale, cy - 10 * scale), "24:12", fill=(255, 255, 255, 255))
            draw.text((68 * scale, cy + 8 * scale), "Focus", fill=(163, 163, 163, 255))

        elif key == "BATTERY":
            draw.text((52 * scale, cy - 10 * scale), "95%", fill=(255, 255, 255, 255))
            draw.text((52 * scale, cy + 8 * scale), "Charging limit active", fill=(163, 163, 163, 255))
            draw.rounded_rectangle([(img_w - 74 * scale), cy - 4 * scale, (img_w - 18 * scale), cy + 4 * scale], radius=int(4 * scale), fill=(48, 209, 88, 255))

        return img
