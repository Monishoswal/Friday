"""
Offline & Free Personal Assistant Utilities for Friday:
1. Safe AST-based Calculator (no eval/exec)
2. Offline Unit & Timezone Converter (+ optional free FX API)
3. Free Weather Lookup (wttr.in / Open-Meteo, no API key required)
"""
import ast
import datetime
import math
import operator
import re
from typing import Optional, Tuple
import requests

_SAFE_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}

_SAFE_FUNCS = {
    "sqrt": math.sqrt,
    "abs": abs,
    "round": round,
    "sin": lambda x: math.sin(math.radians(x)),
    "cos": lambda x: math.cos(math.radians(x)),
    "tan": lambda x: math.tan(math.radians(x)),
    "log": math.log10,
    "ln": math.log,
}

_SAFE_CONSTS = {"pi": math.pi, "e": math.e}


def _eval_ast(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id.lower() in _SAFE_CONSTS:
        return _SAFE_CONSTS[node.id.lower()]
    if isinstance(node, ast.UnaryOp) and type(node.op) in _SAFE_OPS:
        return _SAFE_OPS[type(node.op)](_eval_ast(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _SAFE_OPS:
        left = _eval_ast(node.left)
        right = _eval_ast(node.right)
        if isinstance(node.op, ast.Pow) and abs(right) > 1000:
            raise ValueError("Exponent too large")
        return _SAFE_OPS[type(node.op)](left, right)
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fn = _SAFE_FUNCS.get(node.func.id.lower())
        if fn and len(node.args) == 1 and not node.keywords:
            return float(fn(_eval_ast(node.args[0])))
    raise ValueError("Unsupported math expression")


def safe_calculate(expr: str) -> Optional[str]:
    """Safely evaluates a math expression using AST without eval()."""
    if not expr:
        return None
    clean = expr.strip().lower()
    clean = re.sub(r"^(?:what\s+is|calculate|compute|solve|eval)\s+", "", clean)
    clean = clean.replace("×", "*").replace("÷", "/").replace("^", "**")
    clean = re.sub(r"\bplus\b", "+", clean)
    clean = re.sub(r"\bminus\b", "-", clean)
    clean = re.sub(r"\b(?:times|multiplied\s+by)\b", "*", clean)
    clean = re.sub(r"\bdivided\s+by\b", "/", clean)
    clean = re.sub(r"(\d+(?:\.\d+)?)\s*%\s*of\s*(\d+(?:\.\d+)?)", r"(\1/100)*\2", clean)
    clean = clean.strip(" ?!.")
    if not re.search(r"[\d]", clean):
        return None
    try:
        tree = ast.parse(clean, mode="eval")
        val = _eval_ast(tree)
        if val.is_integer():
            return str(int(val))
        return f"{val:.4f}".rstrip("0").rstrip(".")
    except Exception:
        return None


_UNIT_FACTORS = {
    ("km", "miles"): 0.621371,
    ("miles", "km"): 1.60934,
    ("m", "ft"): 3.28084,
    ("ft", "m"): 0.3048,
    ("cm", "in"): 0.393701,
    ("in", "cm"): 2.54,
    ("kg", "lbs"): 2.20462,
    ("lbs", "kg"): 0.453592,
    ("gb", "mb"): 1024.0,
    ("mb", "gb"): 1 / 1024.0,
    ("tb", "gb"): 1024.0,
    ("gb", "tb"): 1 / 1024.0,
}

_UNIT_ALIASES = {
    "kilometer": "km", "kilometers": "km", "kms": "km", "km": "km",
    "mile": "miles", "miles": "miles", "mi": "miles",
    "meter": "m", "meters": "m", "m": "m",
    "foot": "ft", "feet": "ft", "ft": "ft",
    "cm": "cm", "inch": "in", "inches": "in",
    "kg": "kg", "kgs": "kg", "kilogram": "kg", "kilograms": "kg",
    "lb": "lbs", "lbs": "lbs", "pound": "lbs", "pounds": "lbs",
    "gb": "gb", "mb": "mb", "tb": "tb",
    "c": "c", "celsius": "c", "f": "f", "fahrenheit": "f",
    "usd": "usd", "dollar": "usd", "dollars": "usd",
    "inr": "inr", "rupee": "inr", "rupees": "inr", "rs": "inr",
    "eur": "eur", "euro": "eur", "euros": "eur",
    "gbp": "gbp", "pound_fx": "gbp",
}

_TZ_OFFSETS = {
    "utc": 0.0, "gmt": 0.0,
    "ist": 5.5, "est": -5.0, "edt": -4.0,
    "cst": -6.0, "pst": -8.0, "pdt": -7.0,
    "cet": 1.0, "jst": 9.0, "sgt": 8.0,
}


def convert_units_or_currency(text: str) -> Optional[str]:
    """Converts common units, temperatures, timezones, and currencies."""
    s = (text or "").strip().lower()
    # Timezone conversion: "12:30 pm est to ist" or "5 pm utc in ist"
    tz_m = re.search(
        r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\s*(utc|gmt|ist|est|edt|cst|pst|pdt|cet|jst|sgt)\s+(?:to|in)\s+(utc|gmt|ist|est|edt|cst|pst|pdt|cet|jst|sgt)\b",
        s,
    )
    if tz_m:
        hr = int(tz_m.group(1))
        mn = int(tz_m.group(2) or 0)
        ampm = tz_m.group(3)
        if ampm == "pm" and hr < 12:
            hr += 12
        elif ampm == "am" and hr == 12:
            hr = 0
        src_tz, dst_tz = tz_m.group(4), tz_m.group(5)
        diff_min = round((_TZ_OFFSETS[dst_tz] - _TZ_OFFSETS[src_tz]) * 60)
        base = datetime.datetime(2026, 1, 1, hr % 24, mn)
        res = base + datetime.timedelta(minutes=diff_min)
        return f"{res.strftime('%I:%M %p')} {dst_tz.upper()}"

    # Unit / Currency: "convert 50 usd to inr", "10 km in miles", "100 f to c"
    um = re.search(
        r"(?:convert\s+)?(-?\d+(?:\.\d+)?)\s*([a-zA-Z]+)\s+(?:to|in|into)\s+([a-zA-Z]+)\b",
        s,
    )
    if not um:
        return None
    val = float(um.group(1))
    u1 = _UNIT_ALIASES.get(um.group(2).lower())
    u2 = _UNIT_ALIASES.get(um.group(3).lower())
    if not u1 or not u2:
        return None

    if u1 == "c" and u2 == "f":
        return f"{val * 9 / 5 + 32:.2f} °F"
    if u1 == "f" and u2 == "c":
        return f"{(val - 32) * 5 / 9:.2f} °C"
    if (u1, u2) in _UNIT_FACTORS:
        out = val * _UNIT_FACTORS[(u1, u2)]
        return f"{out:.3f}".rstrip("0").rstrip(".") + f" {u2.upper()}"

    # Currency via free open.er-api.com (no API key) with offline fallback
    fx = {"usd": 1.0, "inr": 84.5, "eur": 0.92, "gbp": 0.79}
    if u1 in fx and u2 in fx:
        try:
            r = requests.get(f"https://open.er-api.com/v6/latest/{u1.upper()}", timeout=3.0)
            if r.status_code == 200:
                rate = r.json().get("rates", {}).get(u2.upper())
                if rate:
                    return f"{val * float(rate):.2f} {u2.upper()}"
        except Exception:
            pass
        out = val * (fx[u2] / fx[u1])
        return f"{out:.2f} {u2.upper()} (approx)"
    return None


def get_weather_summary(city: str = "") -> Tuple[bool, str]:
    """Fetches current weather via free wttr.in JSON API (no API key required)."""
    loc = (city or "").strip().replace(" ", "+")
    url = f"https://wttr.in/{loc}?format=j1"
    try:
        r = requests.get(url, headers={"User-Agent": "FridayAI/2.1"}, timeout=4.0)
        if r.status_code == 200:
            data = r.json()
            curr = data["current_condition"][0]
            area = data.get("nearest_area", [{}])[0]
            area_name = (area.get("areaName", [{}])[0].get("value") or city or "Your Location")
            temp_c = curr.get("temp_C", "?")
            feels = curr.get("FeelsLikeC", "?")
            desc = curr.get("weatherDesc", [{}])[0].get("value", "Clear")
            hum = curr.get("humidity", "?")
            return True, f"Weather in {area_name}: {temp_c}°C (feels like {feels}°C), {desc}, humidity {hum}%."
    except Exception:
        pass
    return False, "Could not fetch live weather right now, Sir."


def build_daily_digest(period: str = "morning", city: str = "") -> str:
    """
    Combines unread emails, today's calendar events, overdue/pending reminders,
    and current weather into one structured Morning or Evening Daily Digest.
    """
    label = "Evening" if str(period).lower().strip() == "evening" else "Morning"
    sections: List[str] = [f"Friday {label} Daily Digest:"]

    # 1. Weather
    ok_w, weather_msg = get_weather_summary(city)
    if ok_w:
        sections.append(f"• Weather: {weather_msg}")

    # 2. Today's Calendar
    try:
        from google_calendar import calendar_manager
        cal_text = calendar_manager.format_today_schedule(include_remote=False)
        sections.append(f"• Calendar: {cal_text.splitlines()[0]}")
        for line in cal_text.splitlines()[1:4]:
            sections.append(f"  {line}")
    except Exception:
        pass

    # 3. Reminders
    try:
        from reminders import reminder_manager
        active_rems = reminder_manager.list_active() if hasattr(reminder_manager, "list_active") else []
        if active_rems:
            sections.append(f"• Reminders: {len(active_rems)} pending")
            for r in active_rems[:3]:
                sections.append(f"  - {r.get('text', r.get('message', 'Reminder'))} ({r.get('due_str', '')})")
        else:
            sections.append("• Reminders: No pending reminders.")
    except Exception:
        pass

    # 4. Unread Important Emails
    try:
        from email_brief import fetch_email_brief
        ok_m, mail_summary = fetch_email_brief(limit=3, unread_only=True)
        if ok_m and mail_summary:
            first_line = mail_summary.splitlines()[0]
            sections.append(f"• Emails: {first_line}")
    except Exception:
        pass

    return "\n".join(sections)
