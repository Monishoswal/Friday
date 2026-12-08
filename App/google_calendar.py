"""
Google Calendar & Schedule Integration for Friday AI (App/google_calendar.py)
Supports:
- Google Calendar private iCal (.ics) feed URL (google_calendar_ics_url in config.json)
- Google Calendar REST API v3 OAuth token (google_calendar_token in config.json)
- Local Friday calendar store (App/calendar_events.json) for instant voice/Telegram create & reschedule
- 10-minute upcoming meeting alerts for Dynamic Island pill
"""
from __future__ import annotations

import datetime
import json
import os
import re
import threading
import uuid
from typing import Any, Dict, List, Optional, Tuple

import requests

APP_DIR = os.path.dirname(os.path.abspath(__file__))
CALENDAR_STORE_PATH = os.path.join(APP_DIR, "calendar_events.json")


def _parse_ics_datetime(val: str) -> Optional[datetime.datetime]:
    """Parses ICS DTSTART/DTEND values like 20261209T160000Z or 20261209T160000 or 20261209."""
    s = (val or "").strip()
    if not s:
        return None
    is_utc = s.endswith("Z")
    s = s.rstrip("Z")
    for fmt in ("%Y%m%dT%H%M%S", "%Y%m%d"):
        try:
            dt = datetime.datetime.strptime(s, fmt)
            if is_utc:
                dt = dt.replace(tzinfo=datetime.timezone.utc).astimezone().replace(tzinfo=None)
            return dt
        except ValueError:
            continue
    return None


def _parse_ics_events(ics_text: str) -> List[Dict[str, Any]]:
    """Lightweight RFC 5545 VEVENT parser for Google Calendar private ICS feeds."""
    unfolded = re.sub(r"\r?\n[ \t]", "", ics_text or "")
    events: List[Dict[str, Any]] = []
    in_event = False
    cur: Dict[str, str] = {}
    for line in unfolded.splitlines():
        line = line.strip()
        if line == "BEGIN:VEVENT":
            in_event = True
            cur = {}
        elif line == "END:VEVENT" and in_event:
            in_event = False
            start_dt = _parse_ics_datetime(cur.get("DTSTART", ""))
            end_dt = _parse_ics_datetime(cur.get("DTEND", "")) or (
                start_dt + datetime.timedelta(minutes=30) if start_dt else None
            )
            if start_dt:
                events.append({
                    "id": cur.get("UID") or str(uuid.uuid4())[:8],
                    "title": cur.get("SUMMARY", "Untitled Event").replace("\\,", ",").replace("\\n", " "),
                    "start": start_dt.isoformat(timespec="minutes"),
                    "end": end_dt.isoformat(timespec="minutes") if end_dt else start_dt.isoformat(timespec="minutes"),
                    "location": cur.get("LOCATION", "").replace("\\,", ","),
                    "source": "google_ics",
                })
        elif in_event and ":" in line:
            k, v = line.split(":", 1)
            k_base = k.split(";", 1)[0].upper()
            cur[k_base] = v
    return events


def parse_natural_time(time_text: str, base_date: Optional[datetime.date] = None) -> Optional[datetime.datetime]:
    """Parses natural time strings such as '4 PM', '4:30 pm', '16:00', 'tomorrow 10am'."""
    t = (time_text or "").strip().lower()
    if not t:
        return None
    today = base_date or datetime.datetime.now().date()
    target_date = today
    if "tomorrow" in t:
        target_date = today + datetime.timedelta(days=1)
        t = t.replace("tomorrow", "").strip()
    elif "today" in t:
        t = t.replace("today", "").strip()

    m = re.search(r"\b(\d{1,2})(?::(\d{2}))?\s*(am|pm)?\b", t)
    if not m:
        return None
    hour = int(m.group(1))
    minute = int(m.group(2) or 0)
    ampm = m.group(3)
    if ampm == "pm" and hour < 12:
        hour += 12
    elif ampm == "am" and hour == 12:
        hour = 0
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        return None
    return datetime.datetime(target_date.year, target_date.month, target_date.day, hour, minute)


class GoogleCalendarManager:
    """Unified Calendar manager with local persistence, Google ICS feed, and OAuth v3 API support."""

    def __init__(self, store_path: str = CALENDAR_STORE_PATH):
        self.store_path = store_path
        self._lock = threading.Lock()
        self._alerted_ids: set[str] = set()

    def _load_local(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.store_path):
            return []
        try:
            with open(self.store_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save_local(self, events: List[Dict[str, Any]]) -> None:
        with open(self.store_path, "w", encoding="utf-8") as f:
            json.dump(events, f, indent=2)

    def _fetch_remote_events(self) -> List[Dict[str, Any]]:
        events: List[Dict[str, Any]] = []
        try:
            from config import load_config
            cfg = load_config()
        except Exception:
            cfg = {}

        ics_url = str(cfg.get("google_calendar_ics_url", "") or os.environ.get("GOOGLE_CALENDAR_ICS_URL", "")).strip()
        if ics_url.startswith(("http://", "https://")):
            try:
                r = requests.get(ics_url, timeout=6.0)
                if r.status_code == 200:
                    events.extend(_parse_ics_events(r.text))
            except Exception:
                pass

        token = str(cfg.get("google_calendar_token", "") or os.environ.get("GOOGLE_CALENDAR_TOKEN", "")).strip()
        if token:
            try:
                now_utc = datetime.datetime.now(datetime.timezone.utc)
                t_min = (now_utc - datetime.timedelta(hours=12)).isoformat()
                t_max = (now_utc + datetime.timedelta(days=7)).isoformat()
                r = requests.get(
                    "https://www.googleapis.com/calendar/v3/calendars/primary/events",
                    headers={"Authorization": f"Bearer {token}"},
                    params={"timeMin": t_min, "timeMax": t_max, "singleEvents": "true", "orderBy": "startTime"},
                    timeout=6.0,
                )
                if r.status_code == 200:
                    for item in r.json().get("items", []):
                        st = item.get("start", {}).get("dateTime") or item.get("start", {}).get("date")
                        en = item.get("end", {}).get("dateTime") or item.get("end", {}).get("date")
                        if st:
                            events.append({
                                "id": item.get("id", str(uuid.uuid4())[:8]),
                                "title": item.get("summary", "Untitled Event"),
                                "start": st[:16],
                                "end": (en or st)[:16],
                                "location": item.get("location", ""),
                                "source": "google_api",
                            })
            except Exception:
                pass

        return events

    def list_events(self, include_remote: bool = True) -> List[Dict[str, Any]]:
        with self._lock:
            merged = list(self._load_local())
        if include_remote:
            seen = {(e.get("title", ""), e.get("start", "")) for e in merged}
            for ev in self._fetch_remote_events():
                key = (ev.get("title", ""), ev.get("start", ""))
                if key not in seen:
                    merged.append(ev)
                    seen.add(key)
        merged.sort(key=lambda e: e.get("start", ""))
        return merged

    def get_today_schedule(self, now: Optional[datetime.datetime] = None, include_remote: bool = True) -> List[Dict[str, Any]]:
        cur = now or datetime.datetime.now()
        today_prefix = cur.strftime("%Y-%m-%d")
        return [ev for ev in self.list_events(include_remote=include_remote) if str(ev.get("start", "")).startswith(today_prefix)]

    def format_today_schedule(self, now: Optional[datetime.datetime] = None, include_remote: bool = True) -> str:
        events = self.get_today_schedule(now=now, include_remote=include_remote)
        if not events:
            return "You have no meetings or events scheduled for today, Sir."
        lines = [f"Today's schedule ({len(events)} event{'s' if len(events) != 1 else ''}):"]
        for ev in events:
            st = str(ev.get("start", ""))[11:16] or "All day"
            en = str(ev.get("end", ""))[11:16]
            span = f"{st}-{en}" if en else st
            loc = f" @ {ev['location']}" if ev.get("location") else ""
            lines.append(f"- {span}: {ev.get('title', 'Event')}{loc}")
        return "\n".join(lines)

    def is_free_at(self, time_text: str, now: Optional[datetime.datetime] = None, include_remote: bool = True) -> Tuple[bool, str]:
        cur = now or datetime.datetime.now()
        target = parse_natural_time(time_text, base_date=cur.date())
        if target is None:
            return False, f"Could not understand time '{time_text}', Sir."
        for ev in self.list_events(include_remote=include_remote):
            try:
                st = datetime.datetime.fromisoformat(str(ev["start"])[:16])
                en = datetime.datetime.fromisoformat(str(ev["end"])[:16])
            except Exception:
                continue
            if st <= target < en:
                return False, f"You are busy at {target.strftime('%I:%M %p').lstrip('0')} with '{ev['title']}' ({st.strftime('%I:%M %p').lstrip('0')} - {en.strftime('%I:%M %p').lstrip('0')}), Sir."
        return True, f"Yes, you are free at {target.strftime('%I:%M %p').lstrip('0')} on {target.strftime('%b %d')}, Sir."

    def create_event(self, title: str, start_dt: datetime.datetime, duration_min: int = 30, location: str = "") -> Tuple[bool, str, Dict[str, Any]]:
        clean_title = (title or "").strip() or "Meeting"
        end_dt = start_dt + datetime.timedelta(minutes=max(5, int(duration_min)))
        ev = {
            "id": str(uuid.uuid4())[:8],
            "title": clean_title,
            "start": start_dt.isoformat(timespec="minutes"),
            "end": end_dt.isoformat(timespec="minutes"),
            "location": (location or "").strip(),
            "source": "local",
        }
        with self._lock:
            events = self._load_local()
            events.append(ev)
            self._save_local(events)
        return True, f"Scheduled '{clean_title}' for {start_dt.strftime('%b %d at %I:%M %p').lstrip('0')}, Sir.", ev

    def reschedule_event(self, query: str, new_start_dt: datetime.datetime) -> Tuple[bool, str]:
        q = (query or "").strip().lower()
        with self._lock:
            events = self._load_local()
            for ev in events:
                if q in str(ev.get("title", "")).lower():
                    try:
                        old_st = datetime.datetime.fromisoformat(str(ev["start"])[:16])
                        old_en = datetime.datetime.fromisoformat(str(ev["end"])[:16])
                        dur = max(datetime.timedelta(minutes=15), old_en - old_st)
                    except Exception:
                        dur = datetime.timedelta(minutes=30)
                    ev["start"] = new_start_dt.isoformat(timespec="minutes")
                    ev["end"] = (new_start_dt + dur).isoformat(timespec="minutes")
                    self._save_local(events)
                    return True, f"Rescheduled '{ev['title']}' to {new_start_dt.strftime('%b %d at %I:%M %p').lstrip('0')}, Sir."
        return False, f"No matching event found for '{query}', Sir."

    def get_upcoming_alerts(self, within_minutes: int = 10, now: Optional[datetime.datetime] = None, include_remote: bool = True) -> List[Dict[str, Any]]:
        cur = now or datetime.datetime.now()
        due: List[Dict[str, Any]] = []
        for ev in self.get_today_schedule(now=cur, include_remote=include_remote):
            eid = str(ev.get("id", ev.get("title", "")))
            if eid in self._alerted_ids:
                continue
            try:
                st = datetime.datetime.fromisoformat(str(ev["start"])[:16])
            except Exception:
                continue
            delta_min = (st - cur).total_seconds() / 60.0
            if 0.0 <= delta_min <= float(within_minutes):
                self._alerted_ids.add(eid)
                due.append({**ev, "minutes_until": max(0, int(round(delta_min)))})
        return due


calendar_manager = GoogleCalendarManager()
