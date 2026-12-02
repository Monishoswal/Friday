import os
import sys
import pytest

# Ensure App directory is in sys.path
BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from assistant_router import AssistantRouter
from screen_interactor import screen_interactor


def test_phrase_matcher_single_and_multiword():
    mock_words = [
        {"text": "Submit", "x": 100, "y": 200, "w": 60, "h": 20},
        {"text": "Cancel", "x": 180, "y": 200, "w": 50, "h": 20},
        {"text": "Open", "x": 300, "y": 400, "w": 40, "h": 15},
        {"text": "File", "x": 345, "y": 400, "w": 35, "h": 15},
    ]

    # Single word
    coords = screen_interactor.find_phrase_coordinates("Submit", mock_words)
    assert coords == (130, 210)

    # Multi-word phrase
    coords_phrase = screen_interactor.find_phrase_coordinates("Open File", mock_words)
    assert coords_phrase is not None
    cx, cy = coords_phrase
    assert 300 <= cx <= 380
    assert 400 <= cy <= 415

    # Case insensitive
    coords_ci = screen_interactor.find_phrase_coordinates("cancel", mock_words)
    assert coords_ci == (205, 210)

    # Missing target
    assert screen_interactor.find_phrase_coordinates("Delete", mock_words) is None


def test_screen_router_vision_intents():
    router = AssistantRouter()

    plan1 = router.classify_and_route("what's on my screen")
    assert plan1["type"] == "SCREEN_VISION"

    plan2 = router.classify_and_route("look at my screen")
    assert plan2["type"] == "SCREEN_VISION"

    plan3 = router.classify_and_route("explain my screen")
    assert plan3["type"] == "SCREEN_VISION"

    plan4 = router.classify_and_route("diagnose this error")
    assert plan4["type"] == "SCREEN_VISION"


def test_screen_router_read_intents():
    router = AssistantRouter()

    plan1 = router.classify_and_route("read my screen")
    assert plan1["type"] == "SCREEN_READ"

    plan2 = router.classify_and_route("read this out to me")
    assert plan2["type"] == "SCREEN_READ"


def test_screen_router_scroll_intents():
    router = AssistantRouter()

    plan1 = router.classify_and_route("scroll down")
    assert plan1["type"] == "SCREEN_SCROLL"
    assert plan1["direction"] == "down"

    plan2 = router.classify_and_route("scroll up a bit")
    assert plan2["type"] == "SCREEN_SCROLL"
    assert plan2["direction"] == "up"

    plan3 = router.classify_and_route("page down")
    assert plan3["type"] == "SCREEN_SCROLL"
    assert plan3["direction"] == "down"
    assert plan3["unit"] == "page"

    # Natural PDF reading and edge scroll intents
    plan4 = router.classify_and_route("To the next page.")
    assert plan4["type"] == "SCREEN_SCROLL"
    assert plan4["direction"] == "down"
    assert plan4["unit"] == "page"

    plan5 = router.classify_and_route("scroll down to pages")
    assert plan5["type"] == "SCREEN_SCROLL"
    assert plan5["direction"] == "down"
    assert plan5["unit"] == "page"

    plan6 = router.classify_and_route("scroll down 2 pages")
    assert plan6["type"] == "SCREEN_SCROLL"
    assert plan6["direction"] == "down"
    assert plan6["unit"] == "page"
    assert plan6["count"] == 2

    plan7 = router.classify_and_route("previous page")
    assert plan7["type"] == "SCREEN_SCROLL"
    assert plan7["direction"] == "up"
    assert plan7["unit"] == "page"

    plan8 = router.classify_and_route("scroll down in edge")
    assert plan8["type"] == "SCREEN_SCROLL"
    assert plan8["direction"] == "down"
    assert plan8["target_app"] == "edge"

    plan9 = router.classify_and_route("scroll to top")
    assert plan9["type"] == "SCREEN_SCROLL"
    assert plan9["direction"] == "top"


def test_screen_router_click_intents():
    router = AssistantRouter()

    plan1 = router.classify_and_route("click Submit")
    assert plan1["type"] == "SCREEN_CLICK"
    assert plan1["target"].lower() == "submit"

    plan2 = router.classify_and_route("click on the Patch Notes button")
    assert plan2["type"] == "SCREEN_CLICK"
    assert "patch notes" in plan2["target"].lower()


def test_screen_scroll_execution():
    ok, msg = screen_interactor.scroll("down", amount=1)
    assert ok is True
    assert "scrolled" in msg.lower()

    # Page down execution
    ok_page, msg_page = screen_interactor.scroll("down", unit="page", count=1)
    assert ok_page is True
    assert "page" in msg_page.lower()

    # Boundary execution
    ok_top, msg_top = screen_interactor.scroll("top")
    assert ok_top is True
    assert "top" in msg_top.lower()


def test_activate_window_enforces_fullscreen():
    """Verify _activate_window maximizes window to full screen rather than un-maximizing to split screen."""
    from unittest.mock import patch
    with patch("screen_interactor.user32") as mock_user32, \
         patch("app_launcher.bring_window_to_foreground", side_effect=Exception("fallback")):
        mock_user32.IsIconic.return_value = 0
        screen_interactor._activate_window(12345)
        calls = [c[0] for c in mock_user32.ShowWindow.call_args_list]
        assert (12345, 3) in calls
        assert (12345, 9) not in calls

        # Minimized window restores and then maximizes
        mock_user32.reset_mock()
        mock_user32.IsIconic.return_value = 1
        screen_interactor._activate_window(12345)
        calls = [c[0] for c in mock_user32.ShowWindow.call_args_list]
        assert (12345, 9) in calls
        assert (12345, 3) in calls

