"""
Friday Island — Apple Style Design Tokens & Drawing Helpers
===========================================================
Pixel-perfect Apple-style Dynamic Island tokens and helper functions.
Implements Section 3 Design Tokens, Fonts, and Drawing Stubs for Tkinter.
"""

import math
import time
import random
from typing import Tuple, Dict, Any, Optional

# ---------------------------------------------------------------------------
# Section 3: Design Tokens (Solid colors for Tkinter)
# ---------------------------------------------------------------------------

TOKENS = {
    # Geometry & background (Apple macOS / iOS Smoked Obsidian Glassmorphism)
    "body": "#0B0D14",                # Deep smoked obsidian glass
    "glass_inner": "#131724",         # Subtle frosted inner glass layer
    "glass_specular": "#5B667D",      # Top 1px glass specular sheen
    "hairline": "#2D3342",            # Crisp frosted glass border
    "shadow": "#040508",              # Soft ambient outer shadow
    "body_rim": "#3F475C",            # Elevated active rim

    # Typography
    "text_primary": "#F8FAFC",        # Crisp snow white
    "text_secondary": "#A8B2C4",      # Frosted silver secondary text
    "placeholder": "#8B95A8",         # Subtle muted slate placeholder

    # Controls & Inputs
    "btn_fill": "#1D2230",            # Frosted glass button fill
    "btn_border": "#3B4254",          # Crisp 1px frosted button outline
    "btn_primary": "#FFFFFF",         # Primary button pure white
    "btn_primary_icon": "#0B0D14",    # Dark icon on primary button
    "input_fill": "#161A26",          # Smoked glass input capsule fill
    "input_border": "#32394A",        # Crisp capsule outline when unfocused
    "track": "#262C3A",               # Track (rings, progress bars)

    # State Accents
    "accent_default": "#64D2FF",      # Default cyan listening accent
    "accent_ring_default": "#285466", # 40% blend of #64D2FF against dark glass
    "thinking": "#FFD60A",            # Vibrant yellow
    "success": "#30D158",             # Battery / Done Apple green
    "timer_warning": "#FF9F0A",       # Timer / warning Apple orange
    "danger": "#FF453A",              # Apple red
}

# State Geometry: (target_width, target_height, corner_radius, is_capsule)
APPLE_GEOMETRY = {
    "COMPACT":   (180,  34, 17, True),
    "LISTENING": (220,  44, 22, True),
    "THINKING":  (200,  44, 22, True),
    "SPEAKING":  (300,  48, 24, True),
    "DONE":      (190,  40, 20, True),
    "TIMER":     (240,  60, 30, True),
    "BATTERY":   (260,  65, 32, False),  # continuous corner
    "EXPANDED":  (420, 140, 36, False),  # continuous corner
    "MUSIC":     (380,  68, 34, False),  # continuous corner (compact 2-line)
    "ALERT":     (300,  46, 23, True),
    "APPROVAL":  (420, 180, 32, False),
    "SLEEP":     (150,  36, 18, True),
}

# ---------------------------------------------------------------------------
# Color Math & Blending (Tkinter emulated alpha)
# ---------------------------------------------------------------------------

def hex_to_rgb(hex_str: str) -> Tuple[int, int, int]:
    s = hex_str.lstrip("#")
    if len(s) == 3:
        s = "".join(c * 2 for c in s)
    return int(s[0:2], 16), int(s[2:4], 16), int(s[4:6], 16)


def rgb_to_hex(r: int, g: int, b: int) -> str:
    return f"#{max(0, min(255, int(r))):02x}{max(0, min(255, int(g))):02x}{max(0, min(255, int(b))):02x}"


def blend_color(c1_hex: str, c2_hex: str, t: float) -> str:
    """Blend c1 toward c2 by factor t in [0.0, 1.0]."""
    t = max(0.0, min(1.0, float(t)))
    r1, g1, b1 = hex_to_rgb(c1_hex)
    r2, g2, b2 = hex_to_rgb(c2_hex)
    r = r1 + (r2 - r1) * t
    g = g1 + (g2 - g1) * t
    b = b1 + (b2 - b1) * t
    return rgb_to_hex(r, g, b)


def compute_accent_ring(accent_hex: str, blend: float = 0.40) -> str:
    """Pre-blend accent color against pure black for 40% aura ring."""
    return blend_color(accent_hex, "#000000", 1.0 - blend)


# ---------------------------------------------------------------------------
# Font Resolution & Cache
# ---------------------------------------------------------------------------

_FONT_CACHE: Dict[str, Tuple[str, int, str]] = {}
_AVAILABLE_FAMILIES = None

def get_font(role: str = "secondary") -> Tuple[str, int, str]:
    """
    Returns cached font descriptor using negative pixel sizes per Section 3:
    - title: Segoe UI Semibold (-15)
    - secondary: Segoe UI Variable Display / Segoe UI (-13)
    - input: (-13)
    """
    global _AVAILABLE_FAMILIES
    if not _FONT_CACHE:
        try:
            import tkinter.font as tkfont
            _AVAILABLE_FAMILIES = set(tkfont.families())
        except Exception:
            _AVAILABLE_FAMILIES = set()

        has_var = "Segoe UI Variable Display" in _AVAILABLE_FAMILIES
        has_semi = "Segoe UI Semibold" in _AVAILABLE_FAMILIES

        title_fam = "Segoe UI Semibold" if has_semi else "Segoe UI"
        sec_fam = "Segoe UI Variable Display" if has_var else "Segoe UI"

        _FONT_CACHE["title"] = (title_fam, -15, "bold")
        _FONT_CACHE["secondary"] = (title_fam if has_semi else sec_fam, -13, "bold")
        _FONT_CACHE["body"] = (sec_fam, -13, "normal")
        _FONT_CACHE["input"] = (title_fam if has_semi else sec_fam, -13, "bold")
        _FONT_CACHE["mono"] = ("Consolas", -15, "normal")
        _FONT_CACHE["timer"] = ("Segoe UI", -22, "bold")
        _FONT_CACHE["battery"] = ("Segoe UI", -18, "bold")

    return _FONT_CACHE.get(role, _FONT_CACHE.get("secondary", ("Segoe UI", -13, "bold")))


# ---------------------------------------------------------------------------
# Polygon Path Math (3-degree steps for smooth anti-aliased pill edges)
# ---------------------------------------------------------------------------

def get_capsule_points(x1: float, y1: float, x2: float, y2: float, r: float, step_deg: int = 3) -> list:
    """Generate smooth capsule polygon points with semicircular ends (step_deg=3)."""
    h = y2 - y1
    w = x2 - x1
    r = min(r, h / 2.0, w / 2.0)
    pts = []
    # Right cap
    for deg in range(-90, 91, step_deg):
        rad = math.radians(deg)
        pts.extend([x2 - r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    # Left cap
    for deg in range(90, 271, step_deg):
        rad = math.radians(deg)
        pts.extend([x1 + r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    return pts


def get_squircle_points(x1: float, y1: float, x2: float, y2: float, r: float, step_deg: int = 3) -> list:
    """Generate smooth continuous corner (squircle) points."""
    h = y2 - y1
    w = x2 - x1
    r = min(r, h / 2.0, w / 2.0)
    pts = []
    # Top-right
    for deg in range(270, 361, step_deg):
        rad = math.radians(deg)
        pts.extend([x2 - r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    # Bottom-right
    for deg in range(0, 91, step_deg):
        rad = math.radians(deg)
        pts.extend([x2 - r + r * math.cos(rad), y2 - r + r * math.sin(rad)])
    # Bottom-left
    for deg in range(90, 181, step_deg):
        rad = math.radians(deg)
        pts.extend([x1 + r + r * math.cos(rad), y2 - r + r * math.sin(rad)])
    # Top-left
    for deg in range(180, 271, step_deg):
        rad = math.radians(deg)
        pts.extend([x1 + r + r * math.cos(rad), y1 + r + r * math.sin(rad)])
    return pts


_SHAPE_CACHE: Dict[Tuple, list] = {}

def get_island_shape_points(x1: float, y1: float, x2: float, y2: float, r: float, is_capsule: bool = True) -> list:
    """Dispatches to capsule or squircle based on state shape with fast geometry cache."""
    key = (round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1), round(r, 1), is_capsule)
    pts = _SHAPE_CACHE.get(key)
    if pts is not None:
        return pts
    if is_capsule:
        pts = get_capsule_points(x1, y1, x2, y2, r, step_deg=3)
    else:
        pts = get_squircle_points(x1, y1, x2, y2, r, step_deg=3)
    if len(_SHAPE_CACHE) > 256:
        _SHAPE_CACHE.clear()
    _SHAPE_CACHE[key] = pts
    return pts


# ---------------------------------------------------------------------------
# Drawing Helper Skeleton (to be extended in UI-1, UI-2, UI-3)
# ---------------------------------------------------------------------------

def get_state_geometry(state: Any, is_prompt_open: bool = False, is_media: bool = False,
                       is_hover: bool = False, is_sub_view: bool = False,
                       is_approval: bool = False, is_reply: bool = False,
                       is_timer: bool = False, is_battery: bool = False,
                       is_sleep: bool = False, is_music_pill: bool = False,
                       is_speaking: bool = False) -> Tuple[int, int, int, bool]:
    """
    Returns (width, height, radius, is_capsule) matching Section 4 State Geometry.
    """
    if is_music_pill:
        return (76, 36, 18, True)
    if is_prompt_open:
        return (420, 140, 36, False)
    if is_battery:
        return (260, 65, 32, False)
    if is_media:
        return (380, 68, 34, False)
    if is_approval:
        return (420, 180, 32, False)
    if is_reply or is_hover or is_sub_view:
        return (420, 180, 32, False)
    if is_timer:
        return (240, 60, 30, True)
    if is_sleep:
        return (150, 36, 18, True)
    if is_speaking:
        return (300, 48, 24, True)

    st_name = getattr(state, "name", str(state)).upper()
    if "LISTENING" in st_name:
        return (220, 44, 22, True)
    if "THINKING" in st_name or "WORKING" in st_name:
        return (200, 44, 22, True)
    if "SPEAKING" in st_name:
        return (300, 48, 24, True)
    if "DONE" in st_name:
        return (190, 40, 20, True)
    if "ALERT" in st_name:
        return (300, 46, 23, True)
    if "SLEEP" in st_name:
        return (150, 36, 18, True)
    return (180, 34, 17, True)


def draw_apple_body(canvas: Any, x1: float, y1: float, x2: float, y2: float, r: float, is_capsule: bool = True):
    """Draws a razor-sharp dark glass pill body with a crisp 1.2px frosted border."""
    pts = get_island_shape_points(x1, y1, x2, y2, r, is_capsule)
    canvas.create_polygon(pts, fill=TOKENS["body"], outline=TOKENS["hairline"], width=1.2, tags=("pill", "apple_body"))


def draw_listening_aura_rings(canvas: Any, x1: float, y1: float, x2: float, y2: float, r: float, accent: str, now: Optional[float] = None):
    """Draws two phase-offset expanding water-ripple rings hugging the pill."""
    t_now = now if now is not None else time.perf_counter()
    for i in range(2):
        phase = (t_now * 1.15 + i * 0.5) % 1.0
        pad = 0.6 + phase * 3.8
        ring_col = blend_color(accent, TOKENS["body"], min(0.92, 0.15 + phase * 0.80))
        pts = get_island_shape_points(x1 - pad, y1, x2 + pad, y2 + pad, r + pad, is_capsule=True)
        canvas.create_polygon(pts, fill="", outline=ring_col, width=1.1, tags="aura_ring_outer" if i == 0 else "aura_ring_inner")


_WATER_MASK_CACHE: Dict[Tuple[int, int, int], Any] = {}
_WATER_EMPTY_ALPHA_CACHE: Dict[Tuple[int, int], Any] = {}
_WATER_PHOTO_CACHE: Dict[Tuple[int, int, int], Any] = {}


def _siriwave_attenuation(x: float, k_att: float = 4.0) -> float:
    """SiriWave iOS9Curve global attenuation function: (K / (K + x^2))^K."""
    return (k_att / (k_att + x * x)) ** k_att


def draw_liquid_wave_accent(canvas: Any, x1: float, y1: float, x2: float, y2: float, r: float, accent: str, now: float, amp: float = 1.8, speed: float = 5.0):
    """
    Renders a silky-smooth, 2x supersampled, alpha-blended multi-layer liquid water wave
    (SiriWave iOS9Curve interference formula) inside the pill using Pillow + ImageTk.
    Reuses cached capsule masks, alpha buffers, and PhotoImage objects per (tk, w, h)
    to eliminate per-frame GDI bitmap allocation lag.
    """
    w = int(round(x2 - x1))
    h = int(round(y2 - y1))
    if w < 60 or h < 20:
        return

    # 3 overlapping liquid water layers: (width_scale, phase_offset, amp_scale, speed_mul, RGBA)
    layers = [
        (0.48, 1.0, 0.78, 0.85, (14, 165, 233, 90)),   # Deep ocean cyan
        (0.68, 3.4, 1.00, 1.15, (56, 189, 248, 125)),  # Fluent aqua body
        (0.36, -2.4, 0.55, 1.45, (224, 242, 254, 160)), # Seafoam specular crest
    ]

    try:
        from PIL import Image, ImageDraw, ImageTk
        if hasattr(canvas, "tk") and canvas.tk is not None:
            ss = 2
            iw, ih = w * ss, h * ss
            img = Image.new("RGBA", (iw, ih), (0, 0, 0, 0))
            draw = ImageDraw.Draw(img, "RGBA")
            water_base_y = ih - int(3.0 * ss)
            max_rise = max(6.0, ih * 0.34) * max(0.6, min(1.8, amp / 1.8))

            steps = 28
            for w_scale, p_off, a_scale, s_mul, rgba in layers:
                poly = []
                phase = (now * speed * 0.55 * s_mul) % (2.0 * math.pi)
                for i in range(steps + 1):
                    frac = i / float(steps)
                    t = -2.0 + 4.0 * frac
                    x_arg = (t / w_scale) - p_off
                    att = _siriwave_attenuation(x_arg, 4.0)
                    wave = abs(a_scale * math.sin(x_arg - phase) * att)
                    edge_fade = math.sin(frac * math.pi) ** 1.4
                    py = water_base_y - wave * max_rise * edge_fade
                    poly.append((frac * iw, py))
                poly.append((iw, ih))
                poly.append((0, ih))
                draw.polygon(poly, fill=rgba)

            rad = int(min(r * ss, ih // 2))
            mkey = (iw, ih, rad)
            mask = _WATER_MASK_CACHE.get(mkey)
            if mask is None:
                mask = Image.new("L", (iw, ih), 0)
                ImageDraw.Draw(mask).rounded_rectangle([1, 1, iw - 2, ih - 2], radius=rad, fill=255)
                if len(_WATER_MASK_CACHE) > 24:
                    _WATER_MASK_CACHE.clear()
                _WATER_MASK_CACHE[mkey] = mask

            akey = (iw, ih)
            empty_a = _WATER_EMPTY_ALPHA_CACHE.get(akey)
            if empty_a is None:
                empty_a = Image.new("L", (iw, ih), 0)
                if len(_WATER_EMPTY_ALPHA_CACHE) > 24:
                    _WATER_EMPTY_ALPHA_CACHE.clear()
                _WATER_EMPTY_ALPHA_CACHE[akey] = empty_a

            img.putalpha(Image.composite(img.getchannel("A"), empty_a, mask))

            out_img = img.resize((w, h), Image.Resampling.BILINEAR)
            pkey = (id(canvas.tk), w, h)
            tk_img = _WATER_PHOTO_CACHE.get(pkey)
            if tk_img is None:
                tk_img = ImageTk.PhotoImage(out_img)
                if len(_WATER_PHOTO_CACHE) > 24:
                    _WATER_PHOTO_CACHE.clear()
                _WATER_PHOTO_CACHE[pkey] = tk_img
            else:
                try:
                    tk_img.paste(out_img)
                except Exception:
                    tk_img = ImageTk.PhotoImage(out_img)
                    _WATER_PHOTO_CACHE[pkey] = tk_img

            canvas._liquid_wave_img = tk_img
            canvas.create_image(x1, y1, image=tk_img, anchor="nw", tags=("liquid_wave", "content"))
            return
    except Exception:
        pass

    # Fallback for headless / MagicMock tests: smooth filled water polygon
    pad_x = max(14.0, r * 0.85)
    start_x = x1 + pad_x
    end_x = x2 - pad_x
    if end_x <= start_x + 12.0:
        return
    base_y = y2 - 2.0
    pts = []
    steps = 20
    for i in range(steps + 1):
        frac = i / float(steps)
        px = start_x + (end_x - start_x) * frac
        t = -2.0 + 4.0 * frac
        att = _siriwave_attenuation(t / 0.6, 4.0)
        py = base_y - abs(math.sin(t * 1.8 - now * speed * 0.5) * att) * amp * 3.0 * math.sin(frac * math.pi)
        pts.extend([px, py])
    pts.extend([end_x, y2, start_x, y2])
    wave_col = blend_color(accent, TOKENS["body"], 0.45)
    canvas.create_polygon(pts, smooth=True, splinesteps=36, fill=wave_col, outline="", tags="liquid_wave")


# ---------------------------------------------------------------------------
# Section 6: Vector Eyes Engine
# ---------------------------------------------------------------------------

class AppleEyesEngine:
    """
    Anki Cozmo / Vector-Inspired Procedural Eye Engine (Section 6)
    Implements procedural robot eye mechanics:
    - Smooth exponential parameter interpolation across all mood transitions
    - Area-preserving squash & stretch (width widens when height squashes)
    - Anticipation + fast close + overshoot settle blinks & double-flutters
    - Organic micro-saccades, tilted/drooped expressive lids, happy crescents,
      and sleepy breathing arcs.
    """
    def __init__(self, accent: str = "#64D2FF", style: str = "cyber"):
        self.mood = "idle"
        self.accent = accent
        self.style = style
        self.blink_start_time = None
        now = time.perf_counter()
        self.next_blink_time = now + 3.2
        self.state_start_time = now
        self.wander_x = 0.0
        self.wander_y = 0.0
        self.wander_target_x = 0.0
        self.wander_target_y = 0.0
        self.wander_next = now + 2.5
        self.is_flutter_blink = False
        # Smooth Cozmo-style interpolated state parameters
        self._last_param_t = now
        self._cur_sx1 = 1.0
        self._cur_sx2 = 1.0
        self._cur_sy1 = 1.0
        self._cur_sy2 = 1.0
        self._cur_ox = 0.0
        self._cur_oy = 0.0
        self._cur_lid_top1 = 0.0
        self._cur_lid_top2 = 0.0
        self._cur_lid_bot1 = 0.0
        self._cur_lid_bot2 = 0.0
        self._cur_tilt1 = 0.0
        self._cur_tilt2 = 0.0
        self._cur_color = accent or "#64D2FF"

    def set_mood(self, mood: str) -> None:
        m = str(mood).lower().strip()
        if "." in m:
            m = m.split(".")[-1]
        mood_map = {
            "compact": "idle",
            "idle": "idle",
            "listening": "listen",
            "listen": "listen",
            "thinking": "think",
            "working": "think",
            "think": "think",
            "approval": "approval",
            "speaking": "speak",
            "speak": "speak",
            "done": "done",
            "happy": "done",
            "wink": "wink",
            "alert": "alert",
            "sleep": "sleep",
        }
        new_mood = mood_map.get(m, "idle")
        if new_mood != self.mood:
            self.mood = new_mood
            self.state_start_time = time.perf_counter()

    def trigger_blink(self) -> None:
        self.blink_start_time = time.perf_counter()
        self.is_flutter_blink = (random.random() < 0.25)

    @staticmethod
    def _cozmo_blink_curve(p: float) -> Tuple[float, float]:
        """
        Cozmo procedural blink with anticipation, fast snap shut, and gentle overshoot.
        Returns (scale_y, scale_x).
        """
        if p < 0.12:
            # Slight anticipation widen/tall
            t = p / 0.12
            sy = 1.0 + 0.06 * math.sin(t * math.pi)
        elif p < 0.45:
            # Fast snap shut
            t = (p - 0.12) / 0.33
            sy = 1.0 - 0.92 * (0.5 - 0.5 * math.cos(t * math.pi))
        elif p < 0.80:
            # Elastic open with slight overshoot
            t = (p - 0.45) / 0.35
            sy = 0.08 + 0.99 * (0.5 - 0.5 * math.cos(t * math.pi))
        else:
            # Settle back from 1.07 -> 1.0
            t = (p - 0.80) / 0.20
            sy = 1.07 - 0.07 * t
        sx = 1.0 + (1.0 - sy) * 0.24
        return max(0.06, sy), max(0.90, min(1.26, sx))

    def get_eye_params(self, size_mode: str = "sm", now: Optional[float] = None, eye_scale: float = 1.0) -> Dict[str, Any]:
        if now is None:
            now = time.perf_counter()

        dt = max(0.001, min(0.08, now - self._last_param_t))
        self._last_param_t = now
        elapsed = max(0.0, now - self.state_start_time)

        base_w = (8.5 if size_mode == "sm" else 13.0) * eye_scale
        base_h = (15.0 if size_mode == "sm" else 22.0) * eye_scale
        gap = (7.0 if size_mode == "sm" else 10.0) * eye_scale
        pair_w = base_w * 2.0 + gap

        t_sx1 = 1.0
        t_sx2 = 1.0
        t_sy1 = 1.0
        t_sy2 = 1.0
        t_ox = 0.0
        t_oy = 0.0
        t_lid_top1 = 0.0
        t_lid_top2 = 0.0
        t_lid_bot1 = 0.0
        t_lid_bot2 = 0.0
        t_tilt1 = 0.0
        t_tilt2 = 0.0

        color = TOKENS["text_primary"]
        glow = False
        is_crescent = False
        is_wink = False
        is_sleep = False
        pupil_scale = 1.0
        sparkle = False
        blush = True
        st_name = getattr(self, "style", "cyber")

        if self.mood == "idle":
            # Continuous organic figure-8 eye float + smooth Cozmo saccades + subtle living breath
            if now >= self.wander_next:
                self.wander_target_x = random.uniform(-2.0, 2.0)
                self.wander_target_y = random.uniform(-0.8, 0.8)
                self.wander_next = now + random.uniform(2.0, 4.0)
            self.wander_x += (self.wander_target_x - self.wander_x) * min(1.0, dt * 4.5)
            self.wander_y += (self.wander_target_y - self.wander_y) * min(1.0, dt * 4.5)
            float_x = 0.85 * math.sin(now * 0.85)
            float_y = 0.45 * math.sin(now * 1.35)
            breath = 0.03 * math.sin(now * 2.1)
            t_ox = self.wander_x + float_x
            t_oy = self.wander_y + float_y
            t_sy1 = t_sy2 = 1.0 + breath
            t_sx1 = t_sx2 = 1.0 - breath * 0.4

            # Periodic Cozmo anticipation/overshoot blink + occasional double-flutter
            if self.blink_start_time is None and now >= self.next_blink_time:
                self.blink_start_time = now
                self.next_blink_time = now + random.uniform(2.8, 5.2)
                self.is_flutter_blink = (random.random() < 0.25)

            if self.blink_start_time is not None:
                b_el = now - self.blink_start_time
                dur = 0.34 if self.is_flutter_blink else 0.22
                if b_el < dur:
                    p = b_el / dur
                    if self.is_flutter_blink:
                        sub_p = (p * 2.0) % 1.0
                        t_sy1, t_sx1 = self._cozmo_blink_curve(sub_p)
                        t_sy2, t_sx2 = t_sy1, t_sx1
                    else:
                        t_sy1, t_sx1 = self._cozmo_blink_curve(p)
                        t_sy2, t_sx2 = t_sy1, t_sx1
                else:
                    self.blink_start_time = None

            if st_name == "cyber":
                color = self.accent
                glow = True
            elif st_name == "anime":
                color = "#60A5FA"
                glow = True
                sparkle = True
            else:
                color = TOKENS["text_primary"]
                glow = (st_name == "glow")

        elif self.mood == "listen":
            # Curious attentive Cozmo stretch: tall alert eyes with gentle breathing pulse
            color = self.accent
            glow = True
            phase = (elapsed % 1.5) / 1.5
            pulse = 0.5 - 0.5 * math.cos(phase * 2.0 * math.pi)
            t_sy1 = t_sy2 = 1.12 + 0.08 * pulse
            t_sx1 = t_sx2 = 1.03 - 0.02 * pulse
            t_oy = -0.5 * pulse
            pupil_scale = 1.15
            sparkle = True

        elif self.mood == "think":
            # Classic Cozmo pondering: asymmetric squint + brow tilt + scanning gaze
            color = TOKENS["thinking"]
            glow = True
            phase = (elapsed % 1.6) / 1.6
            t_ox = 3.0 * math.sin(phase * 2.0 * math.pi)
            t_oy = -1.2 + 0.4 * math.cos(phase * 2.0 * math.pi)
            t_sy1 = 0.78
            t_sy2 = 0.62
            t_sx1 = 1.06
            t_sx2 = 1.10
            t_lid_top1 = 0.14
            t_lid_top2 = 0.26
            t_tilt1 = 0.10
            t_tilt2 = -0.14
            pupil_scale = 0.95
            blush = (st_name == "anime")

        elif self.mood == "speak":
            # Expressive Cozmo vocal cadence: rhythmic squash-stretch + subtle cheek raise
            color = self.accent if st_name == "cyber" else TOKENS["text_primary"]
            glow = True
            ph1 = (elapsed % 0.62) / 0.62
            ph2 = ((elapsed - 0.10) % 0.62) / 0.62
            s1 = 1.0 - 0.28 * (0.5 - 0.5 * math.cos(ph1 * 2.0 * math.pi))
            s2 = 1.0 - 0.28 * (0.5 - 0.5 * math.cos(ph2 * 2.0 * math.pi))
            t_sy1, t_sy2 = s1, s2
            t_sx1 = 1.0 + (1.0 - s1) * 0.22
            t_sx2 = 1.0 + (1.0 - s2) * 0.22
            t_lid_bot1 = max(0.0, (1.0 - s1) * 0.20)
            t_lid_bot2 = max(0.0, (1.0 - s2) * 0.20)

        elif self.mood == "done":
            # Cheerful Cozmo happy upward crescent arcs
            color = TOKENS["success"]
            glow = True
            is_crescent = True
            sparkle = True

        elif self.mood == "wink":
            color = self.accent
            glow = True
            is_wink = True
            t_sy2 = 1.08
            t_sx2 = 1.02
            sparkle = True

        elif self.mood == "approval":
            color = TOKENS["timer_warning"]
            glow = True
            phase = (elapsed % 1.5) / 1.5
            t_ox = 2.0 * math.sin(phase * 2.0 * math.pi)
            t_sy1 = t_sy2 = 0.92
            t_lid_top1 = t_lid_top2 = 0.10

        elif self.mood == "alert":
            # Startled wide Cozmo stretch
            color = "#60A5FA"
            glow = True
            t_sy1 = t_sy2 = 1.20
            t_sx1 = t_sx2 = 0.94
            pupil_scale = 1.10
            sparkle = True

        elif self.mood == "sleep":
            color = "#64748B"
            is_sleep = True
            blush = False
            t_sy1 = t_sy2 = 0.22
            t_sx1 = t_sx2 = 1.12

        # Smooth exponential interpolation between states (silky flowing morph, fast during blinks)
        interp_rate = 28.0 if self.blink_start_time is not None else 9.5
        k = 1.0 - math.exp(-dt * interp_rate)
        color_k = 1.0 - math.exp(-dt * 8.0)
        try:
            self._cur_color = blend_color(getattr(self, "_cur_color", color), color, color_k)
        except Exception:
            self._cur_color = color
        self._cur_sx1 += (t_sx1 - self._cur_sx1) * k
        self._cur_sx2 += (t_sx2 - self._cur_sx2) * k
        self._cur_sy1 += (t_sy1 - self._cur_sy1) * k
        self._cur_sy2 += (t_sy2 - self._cur_sy2) * k
        self._cur_ox += (t_ox - self._cur_ox) * k
        self._cur_oy += (t_oy - self._cur_oy) * k
        self._cur_lid_top1 += (t_lid_top1 - self._cur_lid_top1) * k
        self._cur_lid_top2 += (t_lid_top2 - self._cur_lid_top2) * k
        self._cur_lid_bot1 += (t_lid_bot1 - self._cur_lid_bot1) * k
        self._cur_lid_bot2 += (t_lid_bot2 - self._cur_lid_bot2) * k
        self._cur_tilt1 += (t_tilt1 - self._cur_tilt1) * k
        self._cur_tilt2 += (t_tilt2 - self._cur_tilt2) * k

        return {
            "w": base_w,
            "h": base_h,
            "gap": gap,
            "pair_w": pair_w,
            "scale_x1": self._cur_sx1,
            "scale_x2": self._cur_sx2,
            "scale_y1": self._cur_sy1,
            "scale_y2": self._cur_sy2,
            "offset_x": self._cur_ox,
            "offset_y": self._cur_oy,
            "lid_top1": self._cur_lid_top1,
            "lid_top2": self._cur_lid_top2,
            "lid_bot1": self._cur_lid_bot1,
            "lid_bot2": self._cur_lid_bot2,
            "tilt1": self._cur_tilt1,
            "tilt2": self._cur_tilt2,
            "color": getattr(self, "_cur_color", color),
            "glow": glow,
            "is_crescent": is_crescent,
            "is_wink": is_wink,
            "is_sleep": is_sleep,
            "pupil_scale": pupil_scale,
            "sparkle": sparkle,
            "blush": blush,
        }

    def draw_eyes(self, canvas: Any, cx: float, cy: float, size_mode: str = "sm", now: Optional[float] = None, eye_scale: float = 1.0, tags: Any = "eyes", fade_color_fn: Any = None, clamp_bounds: Optional[Tuple[float, float]] = None) -> None:
        if now is None:
            now = time.perf_counter()
        ep = self.get_eye_params(size_mode, now, eye_scale)
        ew = ep["w"]
        base_h = ep["h"]
        gap = ep["gap"]
        color = ep["color"]
        if fade_color_fn is not None:
            color = fade_color_fn(color)
        ox = ep["offset_x"]
        oy = ep.get("offset_y", 0.0)
        is_crescent = ep["is_crescent"]
        is_wink = ep.get("is_wink", False)
        is_sleep = ep["is_sleep"]

        left_cx = cx + ox - (ew / 2.0 + gap / 2.0)
        right_cx = cx + ox + (ew / 2.0 + gap / 2.0)

        # Boundary clamping to prevent eyes from escaping the island body
        if clamp_bounds is not None:
            min_x, max_x = clamp_bounds
            halo_pad = 1.4 if ep["glow"] else 0.5
            avail = max_x - min_x
            pair_span = (right_cx + ew / 2.0 + halo_pad) - (left_cx - ew / 2.0 - halo_pad)
            if pair_span > avail and avail > 4.0:
                scale_fit = max(0.5, avail / pair_span)
                ew *= scale_fit
                halo_pad *= scale_fit
                mid = (left_cx + right_cx) / 2.0
                left_cx = mid - (ew / 2.0 + (gap * scale_fit) / 2.0)
                right_cx = mid + (ew / 2.0 + (gap * scale_fit) / 2.0)

            if (left_cx - ew / 2.0 - halo_pad) < min_x:
                shift = min_x - (left_cx - ew / 2.0 - halo_pad)
                left_cx += shift
                right_cx += shift
            if (right_cx + ew / 2.0 + halo_pad) > max_x:
                shift = (right_cx + ew / 2.0 + halo_pad) - max_x
                left_cx -= shift
                right_cx -= shift

        if is_sleep:
            breathe_y = 0.45 * math.sin(now * 1.8)
            for s_cx in (left_cx, right_cx):
                arc_pts = [
                    s_cx - ew * 0.52, cy + 1.6 + breathe_y,
                    s_cx - ew * 0.26, cy - 2.3 + breathe_y,
                    s_cx, cy - 3.2 + breathe_y,
                    s_cx + ew * 0.26, cy - 2.3 + breathe_y,
                    s_cx + ew * 0.52, cy + 1.6 + breathe_y
                ]
                canvas.create_line(arc_pts, smooth=True, fill=color, width=2.0, capstyle="round", tags=tags)
            return

        # Cozmo / Vector Procedural Eyes: squash-stretch rounded capsules, tilted lids, and happy crescents
        eye_modes = [
            (left_cx, ep["scale_x1"], ep["scale_y1"], ep["lid_top1"], ep["lid_bot1"], ep["tilt1"], is_crescent or is_wink),
            (right_cx, ep["scale_x2"], ep["scale_y2"], ep["lid_top2"], ep["lid_bot2"], ep["tilt2"], is_crescent),
        ]

        for s_cx, sc_x, sc_y, lid_t, lid_b, tilt, is_cres in eye_modes:
            w_e = ew * sc_x
            h = max(2.2, base_h * sc_y)
            if is_cres:
                ch = base_h * 0.42
                pts = [
                    s_cx - w_e / 2, cy + ch * 0.4,
                    s_cx - w_e / 3, cy - ch * 0.4,
                    s_cx, cy - ch * 0.55,
                    s_cx + w_e / 3, cy - ch * 0.4,
                    s_cx + w_e / 2, cy + ch * 0.4,
                    s_cx + w_e / 3, cy - ch * 0.15,
                    s_cx, cy - ch * 0.28,
                    s_cx - w_e / 3, cy - ch * 0.15,
                ]
                canvas.create_polygon(pts, fill=color, outline="", tags=tags)
            else:
                top_y = cy + oy - h / 2.0 + h * lid_t
                bot_y = cy + oy + h / 2.0 - h * lid_b
                if bot_y - top_y < 2.0:
                    mid_y = (top_y + bot_y) / 2.0
                    top_y = mid_y - 1.0
                    bot_y = mid_y + 1.0
                if abs(tilt) > 0.01:
                    # Expressive Cozmo tilted upper lid polygon
                    tilt_px = h * tilt * 0.5
                    rad_e = min(w_e * 0.42, (bot_y - top_y) * 0.42)
                    pts = [
                        s_cx - w_e / 2 + rad_e, top_y + tilt_px,
                        s_cx + w_e / 2 - rad_e, top_y - tilt_px,
                        s_cx + w_e / 2, top_y - tilt_px + rad_e,
                        s_cx + w_e / 2, bot_y - rad_e,
                        s_cx + w_e / 2 - rad_e, bot_y,
                        s_cx - w_e / 2 + rad_e, bot_y,
                        s_cx - w_e / 2, bot_y - rad_e,
                        s_cx - w_e / 2, top_y + tilt_px + rad_e,
                    ]
                    canvas.create_polygon(pts, smooth=True, fill=color, outline="", tags=tags)
                else:
                    pts = get_capsule_points(s_cx - w_e / 2, top_y, s_cx + w_e / 2, bot_y, w_e / 2)
                    canvas.create_polygon(pts, fill=color, outline="", tags=tags)

                # Single crisp minimal glint dot when eye is open
                if sc_y >= 0.45 and w_e >= 5.0:
                    gx1 = s_cx - w_e * 0.16
                    gy1 = (top_y + bot_y) / 2.0 - (bot_y - top_y) * 0.22
                    r1 = max(0.8, min(1.4, w_e * 0.14))
                    canvas.create_oval(gx1 - r1, gy1 - r1, gx1 + r1, gy1 + r1, fill="#FFFFFF", outline="", tags=tags)


# ---------------------------------------------------------------------------
# Section 5: State Content Drawing (COMPACT, LISTENING, THINKING, SPEAKING, DONE, ALERT, SLEEP)
# ---------------------------------------------------------------------------

def draw_apple_state_content(canvas: Any, state_name: str, x1: float, y1: float, x2: float, y2: float,
                            now: float, eye_engine: AppleEyesEngine, text: str = "",
                            eye_scale: float = 1.0, fade_t: float = 1.0, speaking_text: str = ""):
    """Draws pixel-perfect Apple state content per Section 5."""
    try:
        eye_scale = float(eye_scale)
    except Exception:
        eye_scale = 1.0
    w = x2 - x1
    h = y2 - y1
    cx = (x1 + x2) / 2.0
    cy = (y1 + y2) / 2.0

    def fade_col(c: str) -> str:
        if fade_t >= 1.0:
            return c
        return blend_color(c, "#000000", 1.0 - fade_t)

    st = str(state_name).upper().strip()
    if "." in st:
        st = st.split(".")[-1]

    sec_font = get_font("secondary")

    if st in ("COMPACT", "IDLE"):
        # COMPACT 180x34: Centered group, gap 14: sm eye pair (w=21), then green dot (d=5.2)
        pair_w = 21.0 * eye_scale
        gap = 14.0
        dot_r = 2.6
        dot_d = dot_r * 2.0
        r_cap = min(17.0, h / 2.0)
        min_left = x1 + r_cap + 2.0
        max_right = x2 - r_cap - 2.0

        if w < 100.0:
            eye_cx = cx
            eye_engine.draw_eyes(canvas, eye_cx, cy, size_mode="sm", now=now,
                                 eye_scale=eye_scale, tags=("content", "eyes"), fade_color_fn=fade_col,
                                 clamp_bounds=(min_left, max_right))
        else:
            group_w = pair_w + gap + dot_d
            left_x = cx - group_w / 2.0
            if left_x < min_left:
                left_x = min_left
            eye_cx = left_x + pair_w / 2.0
            dot_cx = left_x + pair_w + gap + dot_r
            dot_cy = cy

            eye_engine.draw_eyes(canvas, eye_cx, cy, size_mode="sm", now=now,
                                 eye_scale=eye_scale, tags=("content", "eyes"), fade_color_fn=fade_col,
                                 clamp_bounds=(min_left, max_right))
            if dot_cx + dot_r <= max_right:
                pulse_r = dot_r * (1.0 + 0.14 * math.sin(now * 2.6))
                canvas.create_oval(dot_cx - pulse_r, dot_cy - pulse_r, dot_cx + pulse_r, dot_cy + pulse_r,
                                   fill=fade_col(TOKENS["success"]), outline="",
                                   tags=("content", "act_open_prompt_bar"))

    elif st == "LISTENING":
        # LISTENING 220x44: Centered group, gap 12: sm eyes + "Listening" (12.5px white)
        pair_w = 21.0 * eye_scale
        gap = 12.0
        txt_w = 54.0
        r_cap = min(22.0, h / 2.0)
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

        eye_engine.draw_eyes(canvas, eyes_cx, cy, size_mode="sm", now=now,
                             eye_scale=eye_scale, tags=("content", "eyes"), fade_color_fn=fade_col,
                             clamp_bounds=(min_left, max_right))
        if show_txt:
            canvas.create_text(text_x, cy, text="Listening", fill=fade_col(TOKENS["text_primary"]),
                               font=sec_font, anchor="w", tags="content")
        draw_liquid_wave_accent(canvas, x1, y1, x2, y2, r_cap, TOKENS["accent_default"], now, amp=1.8, speed=5.0)

    elif st in ("THINKING", "WORKING"):
        # THINKING 200x44: Centered group, gap 10: sm yellow eyes sweeping + "Thinking"
        pair_w = 21.0 * eye_scale
        gap = 10.0
        r_cap = min(22.0, h / 2.0)
        min_left = x1 + r_cap + 2.0
        max_right = x2 - r_cap - 2.0
        avail_w = max(0.0, max_right - min_left)

        req_txt = "Thinking, Sir" if ("Sir" in text) else "Thinking"
        txt_w = 76.0 if ("Sir" in req_txt) else 54.0

        if avail_w < (pair_w + 4.0):
            txt = ""
            total_w = pair_w
        elif avail_w < (pair_w + gap + txt_w):
            if "Sir" in req_txt and avail_w >= (pair_w + gap + 54.0):
                txt = "Thinking"
                txt_w = 54.0
                total_w = pair_w + gap + txt_w
            else:
                txt = ""
                total_w = pair_w
        else:
            txt = req_txt
            total_w = pair_w + gap + txt_w

        left_x = cx - total_w / 2.0
        if left_x < min_left:
            left_x = min_left
        if left_x + total_w > max_right:
            left_x = max(min_left, max_right - total_w)

        eyes_cx = left_x + pair_w / 2.0
        text_x = left_x + pair_w + gap

        eye_engine.draw_eyes(canvas, eyes_cx, cy, size_mode="sm", now=now,
                             eye_scale=eye_scale, tags=("content", "eyes"), fade_color_fn=fade_col,
                             clamp_bounds=(min_left, max_right))
        if txt:
            canvas.create_text(text_x, cy, text=txt, fill=fade_col(TOKENS["text_primary"]),
                               font=sec_font, anchor="w", tags="content")

    elif st == "DONE":
        # DONE 190x40: Centered group: green crescents + "Done, Sir."
        pair_w = 21.0 * eye_scale
        gap = 12.0
        txt_w = 56.0
        r_cap = min(20.0, h / 2.0)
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

        eye_engine.draw_eyes(canvas, eyes_cx, cy, size_mode="sm", now=now,
                             eye_scale=eye_scale, tags=("content", "eyes"), fade_color_fn=fade_col,
                             clamp_bounds=(min_left, max_right))
        if show_txt:
            canvas.create_text(text_x, cy, text="Done, Sir.", fill=fade_col(TOKENS["text_primary"]),
                               font=sec_font, anchor="w", tags="content")

    elif st == "SPEAKING":
        # SPEAKING: Real fluent liquid water wave + clean speaking text
        r_cap = min(22.0, h / 2.0)
        eyes_cx = x1 + r_cap + 10.5
        eye_engine.draw_eyes(canvas, eyes_cx, cy, size_mode="sm", now=now,
                             eye_scale=eye_scale, tags=("content", "eyes"), fade_color_fn=fade_col,
                             clamp_bounds=(x1 + r_cap, x2 - r_cap))

        draw_liquid_wave_accent(canvas, x1, y1, x2, y2, r_cap, TOKENS["accent_default"], now, amp=2.3, speed=6.2)

        text_x = eyes_cx + 15.0
        avail_txt_w = max(0.0, x2 - r_cap - 6.0 - text_x)
        txt = speaking_text or text or "Speaking..."
        max_chars = max(4, int(avail_txt_w / 7.2))
        if len(txt) > max_chars:
            txt = txt[:max(1, max_chars - 3)] + "..."
        if avail_txt_w >= 20.0:
            canvas.create_text(text_x, cy, text=txt, fill=fade_col(TOKENS["text_primary"]),
                               font=sec_font, anchor="w", tags="content")

    elif st == "ALERT":
        r_cap = min(22.0, h / 2.0)
        eyes_cx = x1 + r_cap + 10.5
        eye_engine.draw_eyes(canvas, eyes_cx, cy, size_mode="sm", now=now,
                             eye_scale=eye_scale, tags=("content", "eyes"), fade_color_fn=fade_col,
                             clamp_bounds=(x1 + r_cap, x2 - r_cap))
        text_x = eyes_cx + 15.0
        avail_txt_w = max(0.0, x2 - r_cap - 6.0 - text_x)
        txt = text or "New task from phone, Sir"
        max_chars = max(4, int(avail_txt_w / 7.2))
        if len(txt) > max_chars:
            txt = txt[:max(1, max_chars - 3)] + "..."
        if avail_txt_w >= 20.0:
            canvas.create_text(text_x, cy, text=txt, fill=fade_col(TOKENS["text_primary"]),
                               font=sec_font, anchor="w", tags="content")

    elif st == "SLEEP":
        # SLEEP 150x36: Closed eyelids (⌒ ⌒) with gentle floating z animation
        eye_engine.draw_eyes(canvas, cx - 6.0, cy, size_mode="sm", now=now,
                             eye_scale=eye_scale, tags=("content", "eyes"), fade_color_fn=fade_col)
        drift = (now * 1.4) % 1.0
        zy = cy - 1.0 - drift * 6.0
        z_col = blend_color("#94A3B8", TOKENS["body"], drift * 0.7)
        canvas.create_text(cx + 22, zy, text="z", fill=fade_col(z_col),
                           font=("Segoe UI", 8, "bold"), tags="content")

    elif st == "EXPANDED":
        draw_apple_prompt_card(canvas, x1, y1, x2, y2, now, eye_engine,
                               fade_t=fade_t, eye_scale=eye_scale)

    elif st == "MUSIC":
        draw_apple_music_card(canvas, x1, y1, x2, y2, now, fade_t=fade_t)

    elif st == "TIMER":
        draw_apple_timer_card(canvas, x1, y1, x2, y2, fade_t=fade_t)

    elif st == "BATTERY":
        draw_apple_battery_card(canvas, x1, y1, x2, y2, fade_t=fade_t)


# ---------------------------------------------------------------------------
# Section 5: Rich Cards & Prompt Input Implementation (Milestone UI-3)
# ---------------------------------------------------------------------------

def draw_apple_prompt_card(canvas: Any, x1: float, y1: float, x2: float, y2: float,
                           now: float, eye_engine: AppleEyesEngine,
                           greeting: str = "", has_text: bool = False,
                           has_focus: bool = False, accent: str = "#64D2FF",
                           fade_t: float = 1.0, eye_scale: float = 1.0) -> None:
    """
    EXPANDED Prompt Bar (420 x 140, r=36 continuous corner).
    Row 1 (y 29 to 63): 44-wide box at x=18 holding md eyes centered (eyes begin at x=23).
                        Text at x=76: Title (15px semibold) & secondary line (12.5px #A3A3A3).
    Row 2 (y 75 to 111): Input capsule from x=18 to x=358 (h=36, r=18, fill #1A1A1A).
                         Focus ring: 2px outline in accent when entry has focus.
                         Mic button: circle 36x36 at x=366, fill #FFFFFF, black mic icon (16px).
                         Send button: dynamic arrow-up circle only while entry has text.
    """
    def fade_col(c: str) -> str:
        if fade_t >= 1.0:
            return c
        return blend_color(c, "#000000", 1.0 - fade_t)

    if not greeting:
        hour = time.localtime().tm_hour
        if hour < 12:
            greeting = "Good morning, BruceB"
        elif hour < 17:
            greeting = "Good afternoon, BruceB"
        else:
            greeting = "Good evening, BruceB"

    # Row 1: y 29 to 63 (center y = 46)
    # Box at x1 + 18, width 44. md eyes (pair_w=34) begin at x1 + 23 -> center at x1 + 40
    eye_engine.draw_eyes(canvas, cx=x1 + 40.0, cy=46.0, size_mode="md", now=now,
                         eye_scale=eye_scale, tags=("content", "eyes"), fade_color_fn=fade_col)

    title_font = get_font("title")
    sec_font = get_font("secondary")
    canvas.create_text(x1 + 76.0, 40.0, text=greeting, fill=fade_col(TOKENS["text_primary"]),
                       font=title_font, anchor="w", tags="content")
    canvas.create_text(x1 + 76.0, 56.0, text="Say a command or type below.",
                       fill=fade_col(TOKENS["text_secondary"]), font=sec_font, anchor="w", tags="content")

    # Row 2: y 75 to 111 (height 36, r=18)
    # Input capsule from x1 + 18 to x1 + 358
    capsule_pts = get_capsule_points(x1 + 18.0, 75.0, x1 + 358.0, 111.0, 18.0)
    capsule_outline = fade_col(accent) if has_focus else fade_col(TOKENS["input_border"])
    canvas.create_polygon(capsule_pts, fill=fade_col(TOKENS["input_fill"]),
                          outline=capsule_outline, width=2.4 if has_focus else 1.2,
                          tags=("content", "prompt_capsule"))

    # Circle button 36x36 at x1 + 366 to x1 + 402, y 75 to 111 (center bx = x1 + 384, by = 93)
    bx = x1 + 384.0
    by = 93.0
    btn_fill = fade_col(TOKENS["btn_primary"])
    canvas.create_oval(x1 + 366.0, 75.0, x1 + 402.0, 111.0, fill=btn_fill, outline="",
                       tags=("content", "prompt_action_btn", "ui"))

    if has_text:
        # Arrow-up send circle
        icon_col = fade_col(TOKENS["btn_primary_icon"])
        canvas.create_line(bx, by + 6.0, bx, by - 6.0, fill=icon_col, width=2.4,
                           capstyle="round", tags=("content", "act_prompt_send", "ui"))
        canvas.create_line(bx - 5.0, by - 1.0, bx, by - 6.0, fill=icon_col, width=2.4,
                           capstyle="round", tags=("content", "act_prompt_send", "ui"))
        canvas.create_line(bx + 5.0, by - 1.0, bx, by - 6.0, fill=icon_col, width=2.4,
                           capstyle="round", tags=("content", "act_prompt_send", "ui"))
    else:
        # Black vector microphone icon (16px)
        icon_col = fade_col(TOKENS["btn_primary_icon"])
        # Mic head capsule
        head_pts = get_capsule_points(bx - 3.2, by - 8.0, bx + 3.2, by + 2.0, 3.2)
        canvas.create_polygon(head_pts, fill=icon_col, outline="",
                              tags=("content", "act_voice", "act_prompt_mic", "ui"))
        # Mic cradle arc
        canvas.create_arc(bx - 6.0, by - 7.0, bx + 6.0, by + 5.0, start=180, extent=180,
                          style="arc", outline=icon_col, width=2.2,
                          tags=("content", "act_voice", "act_prompt_mic", "ui"))
        # Mic stem & base
        canvas.create_line(bx, by + 5.0, bx, by + 9.0, fill=icon_col, width=2.2,
                           capstyle="round", tags=("content", "act_voice", "act_prompt_mic", "ui"))
        canvas.create_line(bx - 4.0, by + 9.0, bx + 4.0, by + 9.0, fill=icon_col, width=2.2,
                           capstyle="round", tags=("content", "act_voice", "act_prompt_mic", "ui"))


def draw_apple_music_card(canvas: Any, x1: float, y1: float, x2: float, y2: float,
                          now: float, track_title: str = "Midnight City",
                          artist: str = "M83", is_playing: bool = True,
                          fade_t: float = 1.0) -> None:
    """
    MUSIC Card - Compact 2-Line Apple Layout (380 x 68, r=34 continuous corner).
    Height reduced from 160 to 68 to prevent obstructing screen content.
    Line 1: 40x40 Album art (left, spanning lines 1 & 2) + Track Title (w) + Equalizer wave (right) + Close '✕'.
    Line 2: Artist (w) + Playback Controls [⏮️, ⏯️, ⏭️] (right).
    """
    def fade_col(c: str) -> str:
        if fade_t >= 1.0:
            return c
        return blend_color(c, "#000000", 1.0 - fade_t)

    title_font = get_font("title")
    sec_font = get_font("secondary")

    # Album art squircle 40x40 at x1 + 14 to x1 + 54, y 14 to 54, r=10 (centered across both lines)
    art_pts = get_squircle_points(x1 + 14.0, 14.0, x1 + 54.0, 54.0, 10.0)
    canvas.create_polygon(art_pts, fill=fade_col("#5E5CE6"), outline=fade_col("#7A78FF"), width=1.2, tags=("content", "album_art"))
    # Music glyph inside album art
    canvas.create_text(x1 + 34.0, 34.0, text="🎵", font=("Segoe UI Emoji", 13),
                       fill=fade_col(TOKENS["text_primary"]), tags="content")

    # Typography at x1 + 64 (fits generous text before right side controls)
    t_clean = track_title[:24] + "..." if len(track_title) > 24 else track_title
    a_clean = artist[:24] + "..." if len(artist) > 24 else artist

    # Line 1: Track title at y = 23.0
    canvas.create_text(x1 + 64.0, 23.0, text=t_clean, fill=fade_col(TOKENS["text_primary"]),
                       font=title_font, anchor="w", tags="content")

    # Line 2: Artist at y = 47.0
    canvas.create_text(x1 + 64.0, 47.0, text=a_clean, fill=fade_col(TOKENS["text_secondary"]),
                       font=sec_font, anchor="w", tags="content")

    # Line 1 (Right): Dancing Equalizer dots/bars (8 fluid harmonic bars) at y = 23.0 + Close button
    for i in range(8):
        bx = x2 - 105.0 + i * 6.5
        if is_playing:
            wave1 = 0.5 + 0.5 * math.sin(now * 4.2 + i * 0.85)
            wave2 = 0.5 + 0.5 * math.sin(now * 7.1 - i * 0.65 + 1.57)
            wave3 = 0.5 + 0.5 * math.cos(now * 2.3 + i * 0.40)
            combined = 0.48 * wave1 + 0.32 * wave2 + 0.20 * wave3
            scale = 0.18 + 0.82 * (combined ** 1.3)
        else:
            scale = 0.18
        bh = 3.6 + 12.4 * scale
        r_bar = min(1.6, bh / 2.0)
        bar_pts = get_capsule_points(bx, 23.0 - bh / 2.0, bx + 3.2, 23.0 + bh / 2.0, r_bar)
        canvas.create_polygon(bar_pts, fill=fade_col(TOKENS["text_primary"]), outline="", tags="content")

    # Close button '✕' at top right (x2 - 18, 23.0)
    canvas.create_text(x2 - 18.0, 23.0, text="✕", fill=fade_col(TOKENS["text_secondary"]),
                       font=("Segoe UI", 8, "bold"), tags=("content", "act_sub_back", "ui"))

    # Line 2 (Right): Interactive media control buttons (prev, play/pause, next) at y = 47.0
    # 1. Previous Track (circle 24x24 at x2 - 96.0, y = 47.0)
    p_bx = x2 - 96.0
    p_by = 47.0
    canvas.create_oval(p_bx - 12.0, p_by - 12.0, p_bx + 12.0, p_by + 12.0,
                       fill=fade_col(TOKENS["btn_fill"]), outline=fade_col(TOKENS["btn_border"]), width=1.2,
                       tags=("content", "act_media_prev", "ui"))
    canvas.create_line(p_bx - 3.5, p_by - 4.5, p_bx - 3.5, p_by + 4.5,
                       fill=fade_col(TOKENS["text_primary"]), width=2.0, capstyle="round",
                       tags=("content", "act_media_prev", "ui"))
    canvas.create_polygon([p_bx + 3.5, p_by - 4.5, p_bx - 3.0, p_by, p_bx + 3.5, p_by + 4.5],
                          fill=fade_col(TOKENS["text_primary"]), outline="",
                          tags=("content", "act_media_prev", "ui"))

    # 2. Play / Pause Track (primary white circle 28x28 at x2 - 66.0, y = 47.0)
    pp_bx = x2 - 66.0
    pp_by = 47.0
    canvas.create_oval(pp_bx - 14.0, pp_by - 14.0, pp_bx + 14.0, pp_by + 14.0,
                       fill=fade_col(TOKENS["btn_primary"]), outline="",
                       tags=("content", "act_media_play_pause", "ui"))
    if is_playing:
        canvas.create_rectangle(pp_bx - 3.5, pp_by - 4.5, pp_bx - 1.2, pp_by + 4.5,
                                fill=fade_col(TOKENS["btn_primary_icon"]), outline="",
                                tags=("content", "act_media_play_pause", "ui"))
        canvas.create_rectangle(pp_bx + 1.2, pp_by - 4.5, pp_bx + 3.5, pp_by + 4.5,
                                fill=fade_col(TOKENS["btn_primary_icon"]), outline="",
                                tags=("content", "act_media_play_pause", "ui"))
    else:
        canvas.create_polygon([pp_bx - 3.0, pp_by - 4.5, pp_bx + 4.5, pp_by, pp_bx - 3.0, pp_by + 4.5],
                              fill=fade_col(TOKENS["btn_primary_icon"]), outline="",
                              tags=("content", "act_media_play_pause", "ui"))

    # 3. Next Track (circle 24x24 at x2 - 36.0, y = 47.0)
    n_bx = x2 - 36.0
    n_by = 47.0
    canvas.create_oval(n_bx - 12.0, n_by - 12.0, n_bx + 12.0, n_by + 12.0,
                       fill=fade_col(TOKENS["btn_fill"]), outline=fade_col(TOKENS["btn_border"]), width=1.2,
                       tags=("content", "act_media_next", "ui"))
    canvas.create_line(n_bx + 3.5, n_by - 4.5, n_bx + 3.5, n_by + 4.5,
                       fill=fade_col(TOKENS["text_primary"]), width=2.0, capstyle="round",
                       tags=("content", "act_media_next", "ui"))
    canvas.create_polygon([n_bx - 3.5, n_by - 4.5, n_bx + 3.0, n_by, n_bx - 3.5, n_by + 4.5],
                          fill=fade_col(TOKENS["text_primary"]), outline="",
                          tags=("content", "act_media_next", "ui"))


def draw_apple_timer_card(canvas: Any, x1: float, y1: float, x2: float, y2: float,
                          time_text: str = "24:12", timer_progress: float = 0.40,
                          fade_t: float = 1.0) -> None:
    """
    TIMER Card (240 x 60, r=30 capsule).
    Left padding 18, vertically centered. Ring 38x38 at (18, 11): track #292929, progress stroke 4 #FF9F0A.
    Text at x=68: mm:ss (15px semibold) & 'Focus' (12.5px).
    Right: pause circle 30x30 at (192, 15), fill #1F1F1F, 13px icon.
    """
    def fade_col(c: str) -> str:
        if fade_t >= 1.0:
            return c
        return blend_color(c, "#000000", 1.0 - fade_t)

    title_font = get_font("title")
    sec_font = get_font("secondary")

    # Progress ring 38x38 at (18, 11) to (56, 49)
    rx1 = x1 + 18.0 + 2.0
    ry1 = 11.0 + 2.0
    rx2 = x1 + 56.0 - 2.0
    ry2 = 49.0 - 2.0
    # Track circle
    canvas.create_oval(rx1, ry1, rx2, ry2, outline=fade_col(TOKENS["track"]),
                       width=4.5, fill="", tags="content")
    # Progress arc (clockwise from 12 o'clock = 90 deg)
    p = max(0.01, min(1.0, float(timer_progress)))
    extent = -360.0 * (1.0 - p)
    canvas.create_arc(rx1, ry1, rx2, ry2, start=90, extent=extent, style="arc",
                      outline=fade_col(TOKENS["timer_warning"]), width=4.5, tags="content")

    # Typography at x1 + 68
    canvas.create_text(x1 + 68.0, 23.0, text=time_text, fill=fade_col(TOKENS["text_primary"]),
                       font=title_font, anchor="w", tags="content")
    canvas.create_text(x1 + 68.0, 41.0, text="Focus", fill=fade_col(TOKENS["text_secondary"]),
                       font=sec_font, anchor="w", tags="content")

    # Pause button circle 30x30 at (192, 15) to (222, 45)
    canvas.create_oval(x1 + 192.0, 15.0, x1 + 222.0, 45.0, fill=fade_col(TOKENS["btn_fill"]),
                       outline=fade_col(TOKENS["btn_border"]), width=1.2,
                       tags=("content", "act_cancel_timer", "act_tcancel", "ui"))
    # Pause bars icon (13px)
    bx = x1 + 207.0
    by = 30.0
    canvas.create_rectangle(bx - 3.5, by - 6.0, bx - 1.0, by + 6.0,
                            fill=fade_col(TOKENS["text_primary"]), outline="",
                            tags=("content", "act_cancel_timer", "act_tcancel", "ui"))
    canvas.create_rectangle(bx + 1.0, by - 6.0, bx + 3.5, by + 6.0,
                            fill=fade_col(TOKENS["text_primary"]), outline="",
                            tags=("content", "act_cancel_timer", "act_tcancel", "ui"))


def draw_apple_battery_card(canvas: Any, x1: float, y1: float, x2: float, y2: float,
                            pct: int = 95, is_plugged: bool = True, is_low: bool = False,
                            fade_t: float = 1.0) -> None:
    """
    BATTERY Card (260 x 65, r=32 continuous corner).
    Left padding 18: Bolt polygon 22x22 at (18, 21.5), #30D158.
    Text at x=52: percent (15px semibold) & 'Charging limit active' (12.5px #A3A3A3).
    Right: bar 56x8 (r=4) at x=186, track #292929, fill #30D158 / #FF9F0A / #FF453A.
    """
    def fade_col(c: str) -> str:
        if fade_t >= 1.0:
            return c
        return blend_color(c, "#000000", 1.0 - fade_t)

    title_font = get_font("title")
    sec_font = get_font("secondary")

    # Bolt color
    if pct <= 15:
        bar_col = TOKENS["danger"]
    elif is_plugged and pct < 95:
        bar_col = TOKENS["timer_warning"]
    else:
        bar_col = TOKENS["success"]

    # 1. Bolt vector polygon (22x22 at x1+18, 21.5)
    bx = x1 + 18.0
    by = 21.5
    # SVG M13 2 4 14h6l-1 8 9-12h-6z scaled:
    bolt_pts = [
        bx + 12.0, by + 1.0,
        bx + 3.0,  by + 13.0,
        bx + 9.0,  by + 13.0,
        bx + 8.0,  by + 21.0,
        bx + 17.0, by + 9.0,
        bx + 11.0, by + 9.0,
    ]
    canvas.create_polygon(bolt_pts, fill=fade_col(bar_col), outline="", tags="content")

    # 2. Typography at x1 + 52
    if is_plugged and pct >= 95:
        sub_txt = "Charging limit active"
    elif is_plugged:
        sub_txt = "Charging"
    elif is_low:
        sub_txt = "Low battery"
    else:
        sub_txt = "Battery active"

    canvas.create_text(x1 + 52.0, 25.0, text=f"{pct}%", fill=fade_col(TOKENS["text_primary"]),
                       font=title_font, anchor="w", tags="content")
    canvas.create_text(x1 + 52.0, 44.0, text=sub_txt, fill=fade_col(TOKENS["text_secondary"]),
                       font=sec_font, anchor="w", tags="content")

    # 3. Battery bar 56x8 (r=4) at x1 + 186 to x1 + 242, y 28.5 to 36.5
    track_pts = get_capsule_points(x1 + 186.0, 28.5, x1 + 242.0, 36.5, 4.0)
    canvas.create_polygon(track_pts, fill=fade_col(TOKENS["track"]), outline=fade_col("#3A3A3D"), width=1.0, tags="content")

    fill_pct = max(0.08, min(1.0, pct / 100.0))
    fill_w = 56.0 * fill_pct
    fill_pts = get_capsule_points(x1 + 186.0, 28.5, x1 + 186.0 + fill_w, 36.5, 4.0)
    canvas.create_polygon(fill_pts, fill=fade_col(bar_col), outline="", tags="content")


def draw_apple_approval_card(canvas: Any, x1: float, y1: float, x2: float, y2: float,
                             tool_title: str = "Action Approval Required",
                             detail: str = "Allow Friday to execute command?",
                             fade_t: float = 1.0) -> None:
    """APPROVAL Card restyled with Section 3 tokens."""
    def fade_col(c: str) -> str:
        if fade_t >= 1.0:
            return c
        return blend_color(c, "#000000", 1.0 - fade_t)

    title_font = get_font("title")
    sec_font = get_font("secondary")

    canvas.create_text(x1 + 20.0, 22.0, text=tool_title, fill=fade_col(TOKENS["text_primary"]),
                       font=title_font, anchor="w", tags="ui")
    canvas.create_text(x1 + 20.0, 40.0, text=detail[:45], fill=fade_col(TOKENS["text_secondary"]),
                       font=sec_font, anchor="w", tags="ui")

    btn_w = int((420.0 - 52.0) / 2.0)
    # Allow Button
    ax1 = x1 + 18.0
    ax2 = ax1 + btn_w
    a_pts = get_capsule_points(ax1, 48.0, ax2, 74.0, 6.0)
    canvas.create_polygon(a_pts, fill=fade_col(TOKENS["btn_fill"]),
                          outline=fade_col(TOKENS["success"]), width=1.2, tags=("ui", "btn_allow"))
    canvas.create_text((ax1 + ax2) / 2.0, 61.0, text="✓ Allow Action",
                       fill=fade_col(TOKENS["success"]), font=title_font, tags=("ui", "btn_allow"))

    # Deny Button
    dx1 = ax2 + 16.0
    dx2 = dx1 + btn_w
    d_pts = get_capsule_points(dx1, 48.0, dx2, 74.0, 6.0)
    canvas.create_polygon(d_pts, fill=fade_col(TOKENS["btn_fill"]),
                          outline=fade_col(TOKENS["danger"]), width=1.2, tags=("ui", "btn_deny"))
    canvas.create_text((dx1 + dx2) / 2.0, 61.0, text="✕ Deny Action",
                       fill=fade_col(TOKENS["danger"]), font=title_font, tags=("ui", "btn_deny"))


def draw_contextual_pill_badge(
    canvas: Any,
    x2: float,
    cy: float,
    now: float,
    spotify_playing: bool = False,
    timer_progress: Optional[float] = None,
    focus_profile: str = "",
    fade_color_fn: Any = None,
) -> None:
    """
    Draws subtle contextual Dynamic Island micro-indicators on the right pill edge:
    - Animated 4-bar equalizer when Spotify/music is active
    - Circular countdown arc when a focus timer is running
    - Focus shield badge when Coding/Night focus profile is active
    """
    def _col(c: str) -> str:
        return fade_color_fn(c) if fade_color_fn else c

    rx = x2 - 20.0
    if spotify_playing:
        for i in range(4):
            bx = rx - 10.0 + i * 3.5
            bh = 4.0 + 7.0 * (0.5 + 0.5 * math.sin(now * 6.5 + i * 1.4))
            canvas.create_rectangle(
                bx, cy - bh / 2.0, bx + 2.0, cy + bh / 2.0,
                fill=_col("#1DB954"), outline="", tags=("content", "ctx_eq"),
            )
        rx -= 16.0

    if timer_progress is not None:
        r = 6.0
        canvas.create_oval(rx - r, cy - r, rx + r, cy + r, outline=_col("#334155"), width=1.5, tags=("content", "ctx_timer"))
        extent = -360.0 * max(0.05, min(1.0, float(timer_progress)))
        canvas.create_arc(
            rx - r, cy - r, rx + r, cy + r,
            start=90, extent=extent, style="arc",
            outline=_col(TOKENS["timer_warning"]), width=2.0, tags=("content", "ctx_timer"),
        )
        rx -= 16.0

    if focus_profile:
        col = "#64D2FF" if focus_profile == "coding" else "#A78BFA"
        pts = [rx, cy - 6.0, rx + 5.0, cy - 3.0, rx + 4.0, cy + 3.5, rx, cy + 6.5, rx - 4.0, cy + 3.5, rx - 5.0, cy - 3.0]
        canvas.create_polygon(pts, fill=_col(col), outline="", tags=("content", "ctx_shield"))
