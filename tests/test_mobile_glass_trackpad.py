"""
test_mobile_glass_trackpad.py
Unit tests verifying Friday's Mobile Glass Trackpad (WebSocket-powered, 0ms latency, MacBook gestures).
"""

import unittest
from unittest.mock import MagicMock, patch
import os
import sys
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from ghost_cursor import ghost_cursor
from live_screen_server import LiveScreenServer, INDEX_HTML, get_local_ip


class TestMobileGlassTrackpad(unittest.TestCase):

    def setUp(self):
        os.environ["FRIDAY_TEST_MODE"] = "1"

    def test_ghost_cursor_instant_movement(self):
        """Verify move_relative_instant displaces cursor without sleeping or lag."""
        ghost_cursor._simulated_x = 500
        ghost_cursor._simulated_y = 500
        tx, ty = ghost_cursor.move_relative_instant(25, -15, move_hardware=False)
        self.assertEqual(tx, 525)
        self.assertEqual(ty, 485)

    def test_ghost_cursor_mouse_drag_state(self):
        """Verify mouse_down and mouse_up execute cleanly for drag operations."""
        ok_down = ghost_cursor.mouse_down("left")
        self.assertTrue(ok_down)
        ok_up = ghost_cursor.mouse_up("left")
        self.assertTrue(ok_up)

    def test_trackpad_html_contains_gestures_and_canvas(self):
        """Verify HTML document contains the full-screen touch canvas and MacBook gestures."""
        self.assertIn("trackpad-surface", INDEX_HTML)
        self.assertIn("FRIDAY", INDEX_HTML)
        self.assertIn("toggleFullscreen", INDEX_HTML)
        self.assertIn("cycleZoom", INDEX_HTML)
        self.assertIn("applyZoom", INDEX_HTML)
        self.assertIn("toggleDragLock", INDEX_HTML)
        self.assertIn("doCursorClick", INDEX_HTML)
        self.assertIn("ws://", INDEX_HTML)
        self.assertIn("act: 'move'", INDEX_HTML)
        self.assertIn("act: 'click'", INDEX_HTML)
        self.assertIn("act: 'drag_start'", INDEX_HTML)
        self.assertIn("act: 'drag_end'", INDEX_HTML)
        self.assertIn("act: 'scroll'", INDEX_HTML)
        self.assertIn("attachTouchSurface(screenContainer, true)", INDEX_HTML)
        self.assertIn("getScreenNormalizedCoords", INDEX_HTML)
        self.assertIn("click_coord", INDEX_HTML)
        self.assertIn("mode=screen", INDEX_HTML)

    def test_live_screen_server_lifecycle(self):
        """Verify LiveScreenServer initializes, provides correct URLs, and starts/stops."""
        srv = LiveScreenServer(port=8791, ws_port=8792)
        url = srv.get_url()
        screen_url = srv.get_screen_url()
        self.assertTrue(url.endswith("/trackpad"))
        self.assertTrue(screen_url.endswith("/trackpad?mode=screen"))
        self.assertIn(":8791", url)

        # In test mode, start and stop should be non-blocking
        srv.start()
        self.assertTrue(srv.is_running)
        srv.stop()
        self.assertFalse(srv.is_running)

    def test_websocket_message_handling(self):
        """Verify LiveScreenServer handles move, click, drag, scroll, and ping commands."""
        srv = LiveScreenServer(port=8791, ws_port=8792)

        # Mock websocket client
        mock_ws = MagicMock()
        mock_ws.__iter__.return_value = [
            json.dumps({"act": "move", "dx": 10, "dy": -5}),
            json.dumps({"act": "click", "btn": "left"}),
            json.dumps({"act": "click_coord", "nx": 0.5, "ny": 0.5}),
            json.dumps({"act": "double_click_coord", "nx": 0.25, "ny": 0.25}),
            json.dumps({"act": "drag_start"}),
            json.dumps({"act": "drag_end"}),
            json.dumps({"act": "scroll", "dy": -3, "raw_units": True}),
            json.dumps({"act": "ping", "t": 12345}),
        ]

        with patch.object(ghost_cursor, "move_relative_instant", return_value=(510, 495)) as mock_move, \
             patch.object(ghost_cursor, "get_screen_size", return_value=(1920, 1080)), \
             patch.object(ghost_cursor, "get_position", return_value=(500, 500)), \
             patch.object(ghost_cursor, "click") as mock_click, \
             patch.object(ghost_cursor, "mouse_down") as mock_down, \
             patch.object(ghost_cursor, "mouse_up") as mock_up, \
             patch.object(ghost_cursor, "scroll") as mock_scroll:

            srv._handle_ws_client(mock_ws)

            mock_move.assert_called_with(10.0, -5.0)
            mock_click.assert_any_call(click_type="left")
            mock_click.assert_any_call(x=960, y=540, click_type="left", smooth=False)
            mock_click.assert_any_call(x=480, y=270, click_type="double", smooth=False)
            mock_down.assert_called_once()
            mock_up.assert_called_once()
            mock_scroll.assert_called_with(-3, raw_units=True)
            self.assertTrue(mock_ws.send.called)
            sent_data = json.loads(mock_ws.send.call_args[0][0])
            self.assertTrue(sent_data.get("pong"))
            self.assertEqual(sent_data.get("t"), 12345)


if __name__ == "__main__":
    unittest.main()
