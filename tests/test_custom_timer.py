import os
import sys
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import pytest
import time
from timer import parse_duration, format_duration, FocusTimer
from assistant_router import AssistantRouter


class TestTimerDurationParsing:
    def test_minute_parsing(self):
        assert parse_duration("25m") == 1500
        assert parse_duration("15min") == 900
        assert parse_duration("15 mins") == 900
        assert parse_duration("5 minutes") == 300
        assert parse_duration("1 minute") == 60

    def test_second_parsing(self):
        assert parse_duration("30s") == 30
        assert parse_duration("45 seconds") == 45
        assert parse_duration("90 sec") == 90

    def test_hour_parsing(self):
        assert parse_duration("1h") == 3600
        assert parse_duration("2 hours") == 7200
        assert parse_duration("1.5h") == 5400
        assert parse_duration("1h 30m") == 5400
        assert parse_duration("1 hour 15 minutes") == 4500

    def test_clock_format(self):
        assert parse_duration("10:30") == 630
        assert parse_duration("01:15:00") == 4500

    def test_bare_number_defaults_to_minutes(self):
        assert parse_duration("20") == 1200
        assert parse_duration("45") == 2700

    def test_prefixed_strings(self):
        assert parse_duration("timer 25m") == 1500
        assert parse_duration("set a timer for 10 minutes") == 600
        assert parse_duration("start timer for 1h 30m") == 5400
        assert parse_duration("custom timer for 45m") == 2700

    def test_invalid_strings(self):
        assert parse_duration("") is None
        assert parse_duration("hello world") is None
        assert parse_duration("timer") is None


class TestTimerDurationFormatting:
    def test_format_duration(self):
        assert format_duration(1500) == "25m"
        assert format_duration(5400) == "1h 30m"
        assert format_duration(45) == "45s"
        assert format_duration(90) == "1m 30s"
        assert format_duration(3600) == "1h"
        assert format_duration(0) == "0s"


class TestFocusTimerEngine:
    def test_timer_countdown_and_display(self):
        t = FocusTimer()
        t.start(total_seconds=90)
        assert t.is_running is True
        assert t.get_display_text() == "01:30"
        assert 0.0 <= t.get_progress() <= 1.0
        t.cancel()
        assert t.is_running is False
        assert t.remaining_seconds == 0

    def test_timer_hour_display(self):
        t = FocusTimer()
        t.start(total_seconds=3665)
        assert t.get_display_text() == "01:01:05"
        t.cancel()

    def test_timer_pause_toggle(self):
        t = FocusTimer()
        t.start(total_seconds=60)
        assert t.is_paused is False
        t.toggle_pause()
        assert t.is_paused is True
        t.toggle_pause()
        assert t.is_paused is False
        t.cancel()

    def test_timer_add_seconds(self):
        t = FocusTimer()
        t.start(total_seconds=60)
        t.add_seconds(300)  # +5 minutes
        assert t.total_seconds == 360
        assert t.remaining_seconds == 360
        t.cancel()

    def test_timer_completion_callback(self):
        completed = []
        t = FocusTimer()
        t.start(total_seconds=1, on_complete=lambda: completed.append(True))
        time.sleep(1.5)
        assert len(completed) == 1
        assert t.is_running is False


class TestAssistantRouterTimerIntents:
    @pytest.fixture
    def router(self):
        return AssistantRouter()

    def test_standard_timer_intent(self, router):
        plan = router.classify_and_route("timer 25m")
        assert plan["type"] == "TIMER"
        assert plan["total_seconds"] == 1500
        assert plan["duration_str"] == "25m"
        assert "25m" in plan["title"]

    def test_custom_timer_natural_language(self, router):
        plan = router.classify_and_route("set a timer for 10 minutes")
        assert plan["type"] == "TIMER"
        assert plan["total_seconds"] == 600
        assert plan["duration_str"] == "10m"

        plan2 = router.classify_and_route("custom timer for 45m")
        assert plan2["type"] == "TIMER"
        assert plan2["total_seconds"] == 2700
        assert plan2["duration_str"] == "45m"

        plan3 = router.classify_and_route("start timer for 1 hour 30m")
        assert plan3["type"] == "TIMER"
        assert plan3["total_seconds"] == 5400
        assert plan3["duration_str"] == "1h 30m"

        plan4 = router.classify_and_route("timer 45 seconds")
        assert plan4["type"] == "TIMER"
        assert plan4["total_seconds"] == 45
        assert plan4["duration_str"] == "45s"

    def test_slash_timer_commands(self, router):
        plan = router.classify_and_route("/45m")
        assert plan["type"] == "TIMER"
        assert plan["total_seconds"] == 2700

        plan2 = router.classify_and_route("/timer 15m")
        assert plan2["type"] == "TIMER"
        assert plan2["total_seconds"] == 900

    def test_custom_timer_prompt_intent(self, router):
        plan = router.classify_and_route("timer")
        assert plan["type"] == "CUSTOM_TIMER_PROMPT"

        plan2 = router.classify_and_route("custom timer")
        assert plan2["type"] == "CUSTOM_TIMER_PROMPT"

    def test_cancel_timer_intent(self, router):
        plan = router.classify_and_route("stop timer")
        assert plan["type"] == "CANCEL_TIMER"

        plan2 = router.classify_and_route("/timer cancel")
        assert plan2["type"] == "CANCEL_TIMER"

    def test_short_label(self, router):
        plan = router.classify_and_route("timer 45m")
        assert router.get_short_label(plan) == "Timer: 45m"
