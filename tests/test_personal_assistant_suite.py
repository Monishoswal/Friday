import datetime
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

APP_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App"))
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

import assistant_tools
import config
import reminders
import system_toggles
from assistant_router import assistant_router
from context_tracker import DesktopContextTracker, context_tracker
from groq_client import GroqClient


class TestPersonalAssistantSuite(unittest.TestCase):
    def test_safe_calculator_and_injection_blocked(self):
        self.assertEqual(assistant_tools.safe_calculate("what is 245 * 18"), "4410")
        self.assertEqual(assistant_tools.safe_calculate("calculate sqrt(144) + 15"), "27")
        self.assertEqual(assistant_tools.safe_calculate("20% of 500"), "100")
        self.assertIsNone(assistant_tools.safe_calculate("__import__('os').system('dir')"))

    def test_unit_and_timezone_conversions(self):
        self.assertEqual(assistant_tools.convert_units_or_currency("10 km to miles"), "6.214 MILES")
        self.assertEqual(assistant_tools.convert_units_or_currency("100 c to f"), "212.00 °F")
        self.assertEqual(assistant_tools.convert_units_or_currency("12:30 pm est to ist"), "11:00 PM IST")

    def test_weather_mocked(self):
        fake_resp = MagicMock(status_code=200)
        fake_resp.json.return_value = {
            "current_condition": [{"temp_C": "28", "FeelsLikeC": "30", "weatherDesc": [{"value": "Sunny"}], "humidity": "55"}],
            "nearest_area": [{"areaName": [{"value": "Pune"}]}],
        }
        with patch("assistant_tools.requests.get", return_value=fake_resp):
            ok, msg = assistant_tools.get_weather_summary("Pune")
        self.assertTrue(ok)
        self.assertIn("Pune", msg)
        self.assertIn("28°C", msg)

    def test_reminders_parse_and_persistence(self):
        now = datetime.datetime(2026, 11, 30, 14, 0, 0)
        dt_rel = reminders.parse_reminder_time("remind me in 20 minutes to stretch", now=now)
        self.assertEqual(dt_rel, datetime.datetime(2026, 11, 30, 14, 20, 0))
        dt_clk = reminders.parse_reminder_time("remind me at 7:30 pm to submit form", now=now)
        self.assertEqual(dt_clk, datetime.datetime(2026, 11, 30, 19, 30, 0))

        with tempfile.TemporaryDirectory() as td:
            p = str(Path(td) / "rem.json")
            rm = reminders.ReminderManager(store_path=p)
            ok, item = rm.add_reminder("remind me in 10 minutes to drink water")
            self.assertTrue(ok)
            self.assertEqual(item["message"], "drink water")
            self.assertEqual(len(rm.list_pending()), 1)
            rm.clear_all()
            self.assertEqual(len(rm.list_pending()), 0)

    def test_system_toggles_mocked_no_shell(self):
        with patch("system_toggles.subprocess.run", return_value=MagicMock(returncode=0, stdout="", stderr="")) as mrun:
            ok_b, _ = system_toggles.set_brightness(70)
            self.assertTrue(ok_b)
            self.assertFalse(mrun.call_args.kwargs.get("shell", False))

    def test_dpapi_roundtrip_and_config_backup_restore(self):
        if os.name == "nt":
            enc = config.dpapi_encrypt("gsk_secret_test_value_12345")
            self.assertTrue(enc.startswith("dpapi:"))
            self.assertEqual(config.dpapi_decrypt(enc), "gsk_secret_test_value_12345")

        with tempfile.TemporaryDirectory() as td:
            cfg_p = str(Path(td) / "config.json")
            bak_p = str(Path(td) / "backup.json")
            with patch.object(config, "CONFIG_PATH", cfg_p), patch.dict(os.environ, {}, clear=True):
                config.save_config({**config.DEFAULT_CONFIG, "groq_api_key": "gsk_real_key_1234567890", "voice_rate": 1.15})
                self.assertTrue(config.export_config_backup(bak_p, include_secrets=False))
                bak_data = json.loads(Path(bak_p).read_text(encoding="utf-8"))
                self.assertEqual(bak_data["groq_api_key"], "")
                self.assertEqual(bak_data["voice_rate"], 1.15)
                # Restore preserves existing secret
                self.assertTrue(config.import_config_backup(bak_p))
                loaded = config.load_config()
                self.assertEqual(loaded["groq_api_key"], "gsk_real_key_1234567890")

    def test_groq_chat_stream_yields_sentences(self):
        client = GroqClient()
        lines = [
            'data: {"choices":[{"delta":{"content":"First sentence. "}}]}',
            'data: {"choices":[{"delta":{"content":"Second sentence!"}}]}',
            "data: [DONE]",
        ]
        mock_resp = MagicMock(status_code=200)
        mock_resp.iter_lines.return_value = iter(lines)
        mock_ctx = MagicMock()
        mock_ctx.__enter__.return_value = mock_resp
        with patch.object(client, "get_api_key", return_value="gsk_test"), \
             patch.object(client, "_get_session") as ms:
            ms.return_value.post.return_value = mock_ctx
            out = list(client.chat_stream("hi"))
        self.assertEqual(out, ["First sentence.", "Second sentence!"])

    def test_router_new_personal_assistant_intents(self):
        context_tracker.set_last_email("hr@acme.com", "Internship")
        with patch("groq_client.groq_client.is_enabled", return_value=False):
            self.assertEqual(assistant_router.classify_and_route("morning briefing")["type"], "MORNING_BRIEFING")
            self.assertEqual(assistant_router.classify_and_route("remind me in 15 minutes to stretch")["type"], "REMINDER_SET")
            self.assertEqual(assistant_router.classify_and_route("set brightness to 70")["type"], "SYSTEM_TOGGLE")
            self.assertEqual(assistant_router.classify_and_route("enable dark mode")["type"], "SYSTEM_TOGGLE")
            self.assertEqual(assistant_router.classify_and_route("what is the weather in Mumbai")["type"], "WEATHER")
            self.assertEqual(assistant_router.classify_and_route("what is 245 * 18")["answer"], "4410")
            self.assertEqual(assistant_router.classify_and_route("10 km to miles")["answer"], "6.214 MILES")
            rep = assistant_router.classify_and_route("reply to that email saying I will attend")
            self.assertEqual(rep["type"], "EMAIL_SEND")
            self.assertEqual(rep["to"], "hr@acme.com")


if __name__ == "__main__":
    unittest.main()
