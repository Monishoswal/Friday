"""
Phase 5 Tests: Memory of Habits (SQLite habits.db, Tie-breaker ranking, Music context,
Proactive suggestions, Privacy /forget).
100% offline, zero network dependencies.
"""
import os
import sys
import time
import tempfile
import pytest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from memory_store import HabitMemoryStore


# ==========================================
# 1. Telemetry Recording & Ranking Tests
# ==========================================
def test_app_launch_recording_and_tie_break():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = os.path.join(tmp_dir, "test_habits.db")
        store = HabitMemoryStore(db_path=db_path)

        # Directly insert habit records for Monday at 14:00 (hour 14)
        with store._get_connection() as conn:
            for _ in range(5):
                conn.execute(
                    "INSERT INTO app_launches (app_name, timestamp, day_of_week, hour_of_day) VALUES (?, ?, ?, ?)",
                    ("visual studio code", time.time(), 0, 14)
                )
            for _ in range(1):
                conn.execute(
                    "INSERT INTO app_launches (app_name, timestamp, day_of_week, hour_of_day) VALUES (?, ?, ?, ?)",
                    ("calculator", time.time(), 0, 14)
                )

        # Tie break between candidates: VS Code should rank ahead of Calculator at hour 14
        ranked = store.rank_apps(["Calculator", "Visual Studio Code"], day_of_week=0, hour=14)
        assert ranked[0] == "Visual Studio Code"
        assert ranked[1] == "Calculator"


def test_music_query_habit_by_hour():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = os.path.join(tmp_dir, "test_habits.db")
        store = HabitMemoryStore(db_path=db_path)

        with store._get_connection() as conn:
            # Morning music at 8 AM (hour 8)
            conn.execute("INSERT INTO music_queries (query_text, timestamp, hour_of_day) VALUES (?, ?, ?)",
                         ("lofi morning beats", time.time(), 8))
            conn.execute("INSERT INTO music_queries (query_text, timestamp, hour_of_day) VALUES (?, ?, ?)",
                         ("lofi morning beats", time.time(), 8))

            # Night music at 23:00 (hour 23)
            conn.execute("INSERT INTO music_queries (query_text, timestamp, hour_of_day) VALUES (?, ?, ?)",
                         ("synthwave night drive", time.time(), 23))

        # Query morning
        m_morning = store.get_music_for_hour(hour=8)
        assert m_morning == "lofi morning beats"

        # Query night
        m_night = store.get_music_for_hour(hour=23)
        assert m_night == "synthwave night drive"


# ==========================================
# 2. Proactive Suggestions Tests
# ==========================================
def test_proactive_suggestions_cap_at_two():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = os.path.join(tmp_dir, "test_habits.db")
        store = HabitMemoryStore(db_path=db_path)

        # Insert 4 launches for VS Code today
        import datetime
        dt = datetime.datetime.now()
        with store._get_connection() as conn:
            for _ in range(4):
                conn.execute(
                    "INSERT INTO app_launches (app_name, timestamp, day_of_week, hour_of_day) VALUES (?, ?, ?, ?)",
                    ("slack", time.time(), dt.weekday(), dt.hour)
                )

        # 1st suggestion today
        sug1 = store.get_proactive_suggestion(idle_minutes=35)
        assert sug1 is not None
        assert "Slack" in sug1

        # 2nd suggestion today
        sug2 = store.get_proactive_suggestion(idle_minutes=45)
        assert sug2 is not None

        # 3rd suggestion today must be None (capped at 2/day!)
        sug3 = store.get_proactive_suggestion(idle_minutes=60)
        assert sug3 is None


# ==========================================
# 3. Privacy & Telemetry Wipe Tests
# ==========================================
def test_privacy_forget():
    with tempfile.TemporaryDirectory() as tmp_dir:
        db_path = os.path.join(tmp_dir, "test_habits.db")
        store = HabitMemoryStore(db_path=db_path)

        with store._get_connection() as conn:
            conn.execute("INSERT INTO app_launches (app_name, timestamp, day_of_week, hour_of_day) VALUES (?, ?, ?, ?)",
                         ("notepad", time.time(), 1, 10))
            conn.execute("INSERT INTO music_queries (query_text, timestamp, hour_of_day) VALUES (?, ?, ?)",
                         ("jazz", time.time(), 10))

        # Forget apps only
        res_app = store.forget("app")
        assert "cleared" in res_app.lower()

        s1 = store.get_summary()
        assert len(s1["top_apps"]) == 0
        assert len(s1["top_music"]) == 1

        # Forget all
        res_all = store.forget("all")
        assert "wiped clean" in res_all.lower()

        s2 = store.get_summary()
        assert len(s2["top_apps"]) == 0
        assert len(s2["top_music"]) == 0
