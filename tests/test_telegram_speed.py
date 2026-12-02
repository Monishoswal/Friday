import os
import sys
import time
import threading
import unittest
from unittest.mock import MagicMock

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App"))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from telegram_bridge import TelegramBridge
from groq_client import GroqClient


class TestTelegramSpeedOptimizations(unittest.TestCase):
    def test_telegram_bridge_thread_local_sessions(self):
        bridge = TelegramBridge()
        s_main_1 = bridge._get_session()
        s_main_2 = bridge._get_session()
        self.assertIs(s_main_1, s_main_2)

        other_sessions = []

        def _worker():
            other_sessions.append(bridge._get_session())

        t = threading.Thread(target=_worker)
        t.start()
        t.join(timeout=2.0)

        self.assertEqual(len(other_sessions), 1)
        self.assertIsNot(s_main_1, other_sessions[0])
        bridge.stop()

    def test_poll_loop_dispatches_updates_concurrently(self):
        bridge = TelegramBridge()
        bridge.bot_token = "123:test"
        bridge.is_running = True
        bridge._stop_event.clear()

        started = []
        release_event = threading.Event()
        done_event = threading.Event()

        def slow_handle(msg):
            started.append(msg["message_id"])
            if len(started) == 2:
                done_event.set()
            release_event.wait(timeout=1.5)

        bridge._handle_message = slow_handle

        call_count = {"n": 0}

        def fake_get(*args, **kwargs):
            call_count["n"] += 1
            resp = MagicMock()
            resp.status_code = 200
            if call_count["n"] == 1:
                resp.json.return_value = {
                    "ok": True,
                    "result": [
                        {"update_id": 1, "message": {"message_id": 101, "text": "hi"}},
                        {"update_id": 2, "message": {"message_id": 102, "text": "hi2"}},
                    ],
                }
            else:
                bridge.is_running = False
                bridge._stop_event.set()
                resp.json.return_value = {"ok": True, "result": []}
            return resp

        bridge._poll_session.get = fake_get

        t0 = time.perf_counter()
        bridge._poll_loop()
        elapsed = time.perf_counter() - t0

        # Both updates must start concurrently without waiting 1.5s sequentially
        self.assertTrue(done_event.wait(timeout=1.0))
        self.assertEqual(sorted(started), [101, 102])
        self.assertLess(elapsed, 1.0)

        release_event.set()
        bridge.stop()

    def test_groq_client_thread_local_session(self):
        client = GroqClient()
        s1 = client._get_session()
        s2 = client._get_session()
        self.assertIs(s1, s2)


if __name__ == "__main__":
    unittest.main()
