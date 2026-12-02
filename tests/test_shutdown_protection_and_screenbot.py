import os
import sys
import pytest

# Add App to sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from app_launcher import app_launcher, find_windows_for_app
from assistant_router import AssistantRouter
from window_automator import close_all_apps


def test_close_app_blocks_closing_friday():
    ok, name, msg = app_launcher.close_app("friday")
    assert ok is False
    assert "Hell" in msg

    ok, name, msg = app_launcher.close_app("friday dynamic island")
    assert ok is False
    assert "Hell" in msg


def test_close_all_apps_excludes_pid_and_handles():
    from unittest.mock import patch
    # Mock PostMessage so the test suite NEVER closes real user applications or IDEs
    with patch("win32gui.PostMessage", return_value=True):
        closed_count = close_all_apps(exclude_hwnd=999999)
        assert isinstance(closed_count, int)
        assert closed_count >= 0


def test_friday_shutdown_hell_command_routes_correctly():
    router = AssistantRouter()
    plan = router.classify_and_route("go to hell")
    assert plan["type"] == "FRIDAY_SHUTDOWN"

    plan = router.classify_and_route("go to hell friday")
    assert plan["type"] == "FRIDAY_SHUTDOWN"

    plan = router.classify_and_route("friday hell")
    assert plan["type"] == "FRIDAY_SHUTDOWN"

    plan = router.classify_and_route("to hell with you")
    assert plan["type"] == "FRIDAY_SHUTDOWN"


def test_screenbot_find_app_resolution():
    res = app_launcher.find_app("screenbot")
    assert res is not None
    assert "ScreenBot" in res[0] or "Antigravity" in res[0]
    assert res[1].endswith(".exe") or res[1].endswith(".lnk")

    res2 = app_launcher.find_app("screen bot")
    assert res2 is not None
    assert "ScreenBot" in res2[0] or "Antigravity" in res2[0]


def test_screenbot_launch_intents():
    router = AssistantRouter()
    
    plan1 = router.classify_and_route("open screenbot")
    assert plan1["type"] == "APP_LAUNCH"
    assert plan1.get("open_screenbot") is True
    assert "ScreenBot" in plan1["display_name"]

    plan2 = router.classify_and_route("open screen bot")
    assert plan2["type"] == "APP_LAUNCH"
    assert plan2.get("open_screenbot") is True

    plan3 = router.classify_and_route("access chats")
    assert plan3["type"] == "APP_LAUNCH"
    assert plan3.get("open_screenbot") is True

    plan4 = router.classify_and_route("open antigravity and access chats")
    assert plan4["type"] == "APP_LAUNCH"
    assert plan4.get("open_screenbot") is True

    plan5 = router.classify_and_route("open antigravity")
    assert plan5["type"] == "APP_LAUNCH"
    assert plan5.get("open_screenbot") is True


def test_screenbot_prompting_intents():
    router = AssistantRouter()
    
    plan = router.classify_and_route("write in screenbot: create a hello world app")
    assert plan["type"] == "ANTIGRAVITY_AGENT"
    assert plan["prompt"] == "create a hello world app"

    plan2 = router.classify_and_route("ask screenbot how to write binary search")
    assert plan2["type"] == "ANTIGRAVITY_AGENT"
    assert "binary search" in plan2["prompt"]
