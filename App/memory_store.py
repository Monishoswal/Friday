"""
Memory of Habits Engine for Friday Desktop AI Agent
1. SQLite database (habits.db) in WAL mode
2. Habit learning: app launches, music queries, active hours, command frequency
3. Habit-aware ranking for app launcher and contextual music defaults
4. Proactive suggestions (max 2/day, shown only on HUD after 30+ min idle)
5. Privacy controls: /memory summary, /forget (Tier 1 confirmation), memory_enabled toggle
"""
import os
import time
import sqlite3
import datetime
import threading
from typing import List, Dict, Any, Optional, Tuple
from contextlib import contextmanager

from config import load_config, save_config

DEFAULT_DB_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), "habits.db"))

class HabitMemoryStore:
    def __init__(self, db_path: str = DEFAULT_DB_PATH):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._init_db()

    def _is_enabled(self) -> bool:
        cfg = load_config()
        return cfg.get("memory_enabled", True)

    @contextmanager
    def _get_connection(self):
        conn = sqlite3.connect(self.db_path, timeout=5.0)
        try:
            conn.execute("PRAGMA journal_mode=WAL;")
            conn.execute("PRAGMA synchronous=NORMAL;")
            yield conn
            conn.commit()
        finally:
            conn.close()

    def _init_db(self):
        with self._lock:
            try:
                with self._get_connection() as conn:
                    conn.executescript("""
                    CREATE TABLE IF NOT EXISTS app_launches (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        app_name TEXT,
                        timestamp REAL,
                        day_of_week INTEGER,
                        hour_of_day INTEGER
                    );
                    CREATE INDEX IF NOT EXISTS idx_app_launches ON app_launches(app_name, day_of_week, hour_of_day);

                    CREATE TABLE IF NOT EXISTS music_queries (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        query_text TEXT,
                        timestamp REAL,
                        hour_of_day INTEGER
                    );
                    CREATE INDEX IF NOT EXISTS idx_music_queries ON music_queries(hour_of_day);

                    CREATE TABLE IF NOT EXISTS active_hours (
                        day_of_week INTEGER,
                        hour_of_day INTEGER,
                        count INTEGER DEFAULT 0,
                        PRIMARY KEY (day_of_week, hour_of_day)
                    );

                    CREATE TABLE IF NOT EXISTS command_freq (
                        command TEXT PRIMARY KEY,
                        count INTEGER DEFAULT 0,
                        last_used REAL
                    );

                    CREATE TABLE IF NOT EXISTS suggestions_log (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        date_str TEXT,
                        timestamp REAL
                    );
                    """)
            except Exception as e:
                print(f"[Memory] Failed to initialize SQLite habits.db: {e}")

    def record_app_launch(self, app_name: str):
        """Records an app launch asynchronously."""
        if not self._is_enabled() or not app_name:
            return

        def _worker():
            with self._lock:
                try:
                    now = time.time()
                    dt = datetime.datetime.fromtimestamp(now)
                    dow = dt.weekday()
                    hour = dt.hour
                    with self._get_connection() as conn:
                        conn.execute(
                            "INSERT INTO app_launches (app_name, timestamp, day_of_week, hour_of_day) VALUES (?, ?, ?, ?)",
                            (app_name.lower().strip(), now, dow, hour)
                        )
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def record_music_query(self, query: str):
        """Records a music query asynchronously."""
        if not self._is_enabled() or not query:
            return

        def _worker():
            with self._lock:
                try:
                    now = time.time()
                    dt = datetime.datetime.fromtimestamp(now)
                    hour = dt.hour
                    with self._get_connection() as conn:
                        conn.execute(
                            "INSERT INTO music_queries (query_text, timestamp, hour_of_day) VALUES (?, ?, ?)",
                            (query.strip(), now, hour)
                        )
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def record_command(self, command: str):
        """Records command usage frequency asynchronously."""
        if not self._is_enabled() or not command:
            return

        def _worker():
            with self._lock:
                try:
                    now = time.time()
                    cmd = command.strip().lower()
                    with self._get_connection() as conn:
                        conn.execute("""
                        INSERT INTO command_freq (command, count, last_used)
                        VALUES (?, 1, ?)
                        ON CONFLICT(command) DO UPDATE SET count = count + 1, last_used = ?
                        """, (cmd, now, now))
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def record_activity(self):
        """Increments active_hours bucket for current day and hour."""
        if not self._is_enabled():
            return

        def _worker():
            with self._lock:
                try:
                    dt = datetime.datetime.now()
                    dow = dt.weekday()
                    hour = dt.hour
                    with self._get_connection() as conn:
                        conn.execute("""
                        INSERT INTO active_hours (day_of_week, hour_of_day, count)
                        VALUES (?, ?, 1)
                        ON CONFLICT(day_of_week, hour_of_day) DO UPDATE SET count = count + 1
                        """, (dow, hour))
                except Exception:
                    pass

        threading.Thread(target=_worker, daemon=True).start()

    def rank_apps(self, candidates: List[str], day_of_week: Optional[int] = None, hour: Optional[int] = None) -> List[str]:
        """
        Ranks candidate app names using frequency for the current day and hour window (+-1 hr).
        """
        if not self._is_enabled() or not candidates:
            return candidates

        dt = datetime.datetime.now()
        dow = day_of_week if day_of_week is not None else dt.weekday()
        hr = hour if hour is not None else dt.hour
        h_min = (hr - 1) % 24
        h_max = (hr + 1) % 24

        scores = {c: 0 for c in candidates}

        with self._lock:
            try:
                with self._get_connection() as conn:
                    cur = conn.cursor()
                    cur.execute("""
                    SELECT app_name, COUNT(*) as cnt FROM app_launches
                    WHERE day_of_week = ? AND (hour_of_day = ? OR hour_of_day = ? OR hour_of_day = ?)
                    GROUP BY app_name
                    """, (dow, hr, h_min, h_max))
                    for name, cnt in cur.fetchall():
                        for cand in candidates:
                            if cand.lower() == name:
                                scores[cand] += cnt * 2  # Strong weight for time match

                    # Global fallback frequency
                    cur.execute("SELECT app_name, COUNT(*) FROM app_launches GROUP BY app_name")
                    for name, cnt in cur.fetchall():
                        for cand in candidates:
                            if cand.lower() == name:
                                scores[cand] += cnt
            except Exception:
                pass

        # Sort descending by score, maintaining original candidate order on ties
        return sorted(candidates, key=lambda c: scores[c], reverse=True)

    def get_music_for_hour(self, hour: Optional[int] = None) -> Optional[str]:
        """
        Retrieves the top music query for this hour block (+-1 hr).
        """
        if not self._is_enabled():
            return None

        hr = hour if hour is not None else datetime.datetime.now().hour
        h_min = (hr - 1) % 24
        h_max = (hr + 1) % 24

        with self._lock:
            try:
                with self._get_connection() as conn:
                    cur = conn.cursor()
                    cur.execute("""
                    SELECT query_text, COUNT(*) as cnt FROM music_queries
                    WHERE hour_of_day = ? OR hour_of_day = ? OR hour_of_day = ?
                    GROUP BY query_text ORDER BY cnt DESC LIMIT 1
                    """, (hr, h_min, h_max))
                    row = cur.fetchone()
                    if row:
                        return row[0]
            except Exception:
                pass

        return None

    def get_proactive_suggestion(self, idle_minutes: float = 30.0) -> Optional[str]:
        """
        At most twice per day, when user resumes after 30+ min idle,
        suggests their usual app/routine for this time of day.
        """
        if not self._is_enabled():
            return None

        now = time.time()
        today_str = datetime.date.today().isoformat()

        with self._lock:
            try:
                with self._get_connection() as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT COUNT(*) FROM suggestions_log WHERE date_str = ?", (today_str,))
                    count = cur.fetchone()[0]
                    if count >= 2:
                        return None  # Max 2 suggestions per day

                    dt = datetime.datetime.now()
                    dow = dt.weekday()
                    hr = dt.hour
                    cur.execute("""
                    SELECT app_name, COUNT(*) as cnt FROM app_launches
                    WHERE day_of_week = ? AND hour_of_day = ?
                    GROUP BY app_name ORDER BY cnt DESC LIMIT 1
                    """, (dow, hr))
                    row = cur.fetchone()
                    if not row or row[1] < 3:
                        return None  # Requires at least 3 occurrences to form a habit

                    app_name = row[0].title()
                    conn.execute("INSERT INTO suggestions_log (date_str, timestamp) VALUES (?, ?)", (today_str, now))

                    # Friendly greeting based on hour
                    if hr < 12:
                        greeting = "Good morning, Sir."
                    elif hr < 17:
                        greeting = "Good afternoon, Sir."
                    else:
                        greeting = "Good evening, Sir."

                    return f"{greeting} Would you like me to launch {app_name}?"
            except Exception:
                pass

        return None

    def get_summary(self) -> Dict[str, Any]:
        """Returns summarized habit telemetry for /memory."""
        with self._lock:
            summary = {
                "top_apps": [],
                "top_music": [],
                "active_hours": [],
                "top_commands": []
            }
            try:
                with self._get_connection() as conn:
                    cur = conn.cursor()
                    cur.execute("SELECT app_name, COUNT(*) as cnt FROM app_launches GROUP BY app_name ORDER BY cnt DESC LIMIT 5")
                    summary["top_apps"] = cur.fetchall()

                    cur.execute("SELECT query_text, COUNT(*) as cnt FROM music_queries GROUP BY query_text ORDER BY cnt DESC LIMIT 5")
                    summary["top_music"] = cur.fetchall()

                    cur.execute("SELECT hour_of_day, SUM(count) as cnt FROM active_hours GROUP BY hour_of_day ORDER BY cnt DESC LIMIT 3")
                    summary["active_hours"] = cur.fetchall()

                    cur.execute("SELECT command, count FROM command_freq ORDER BY count DESC LIMIT 5")
                    summary["top_commands"] = cur.fetchall()
            except Exception:
                pass

        return summary

    def forget(self, category: str = "all") -> str:
        """Clears stored habits by category."""
        cat = category.strip().lower()
        with self._lock:
            try:
                with self._get_connection() as conn:
                    if cat in ("app", "apps"):
                        conn.execute("DELETE FROM app_launches;")
                        return "Application launch history cleared, Sir."
                    elif cat in ("music", "songs"):
                        conn.execute("DELETE FROM music_queries;")
                        return "Music habit history cleared, Sir."
                    elif cat in ("all", "everything"):
                        conn.execute("DELETE FROM app_launches;")
                        conn.execute("DELETE FROM music_queries;")
                        conn.execute("DELETE FROM active_hours;")
                        conn.execute("DELETE FROM command_freq;")
                        conn.execute("DELETE FROM suggestions_log;")
                        return "All habit and learning telemetry wiped clean, Sir."
                    else:
                        return f"Unknown category '{category}'. Choose app, music, or all, Sir."
            except Exception as e:
                return f"Error clearing memory: {e}"


memory_store = HabitMemoryStore()
