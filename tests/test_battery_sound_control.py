"""
Unit & Integration Test Suite for Battery Watching and Master Sound Control in Friday.
Verifies:
1. BatteryService telemetry queries, time formatting, progress bars, threshold sentinel alerts, and Telegram bridge attachment.
2. SoundController COM volume setting, relative deltas, mute/unmute, progress bars, and Telegram bridge attachment.
   (SAFELY MOCKED: Never modifies host audio hardware during tests).
3. AssistantRouter intent classification, short labels, and regex coverage.
4. Permissions & ActionCategory classifications.
"""

import sys
import os
import unittest
from unittest.mock import MagicMock, patch

# Ensure App directory is in path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "App"))

from battery_service import BatteryService, format_secs_left, make_battery_progress_bar
from sound_controller import SoundController, make_volume_progress_bar
from assistant_router import AssistantRouter
from permissions import classify_action, ActionCategory


class TestBatteryService(unittest.TestCase):
    def setUp(self):
        self.battery_svc = BatteryService()

    def test_format_secs_left(self):
        self.assertEqual(format_secs_left(None), "Calculating...")
        self.assertEqual(format_secs_left(-1), "Calculating...")
        self.assertIn("1 hour and 30 minutes remaining", format_secs_left(5400))
        self.assertIn("2 hours remaining", format_secs_left(7200))
        self.assertIn("45 minutes remaining", format_secs_left(2700))
        self.assertEqual(format_secs_left(20), "Less than a minute remaining")

    def test_make_battery_progress_bar(self):
        bar_100 = make_battery_progress_bar(100, length=10)
        self.assertEqual(bar_100, "██████████")
        bar_50 = make_battery_progress_bar(50, length=10)
        self.assertEqual(bar_50, "█████░░░░░")
        bar_0 = make_battery_progress_bar(0, length=10)
        self.assertEqual(bar_0, "░░░░░░░░░░")

    @patch("psutil.sensors_battery")
    def test_get_battery_status_charging(self, mock_sb):
        mock_battery = MagicMock()
        mock_battery.percent = 85
        mock_battery.power_plugged = True
        mock_battery.secsleft = -2
        mock_sb.return_value = mock_battery

        status = self.battery_svc.get_battery_status()
        self.assertTrue(status["available"])
        self.assertEqual(status["percent"], 85)
        self.assertTrue(status["plugged"])
        self.assertEqual(status["status_text"], "Charging")
        self.assertIn("85%", status["summary"])
        self.assertIn("charging on AC power", status["summary"])

    @patch("psutil.sensors_battery")
    def test_get_battery_status_discharging_low(self, mock_sb):
        mock_battery = MagicMock()
        mock_battery.percent = 18
        mock_battery.power_plugged = False
        mock_battery.secsleft = 1800  # 30 mins
        mock_sb.return_value = mock_battery

        status = self.battery_svc.get_battery_status()
        self.assertTrue(status["available"])
        self.assertEqual(status["percent"], 18)
        self.assertFalse(status["plugged"])
        self.assertTrue(status["is_low"])
        self.assertFalse(status["is_critical"])
        self.assertIn("running low at 18%", status["summary"])

    @patch("psutil.sensors_battery")
    def test_get_battery_status_critical(self, mock_sb):
        mock_battery = MagicMock()
        mock_battery.percent = 8
        mock_battery.power_plugged = False
        mock_battery.secsleft = 600  # 10 mins
        mock_sb.return_value = mock_battery

        status = self.battery_svc.get_battery_status()
        self.assertTrue(status["available"])
        self.assertEqual(status["percent"], 8)
        self.assertFalse(status["plugged"])
        self.assertTrue(status["is_critical"])
        self.assertIn("critically low at 8%", status["summary"])

    @patch("psutil.sensors_battery", return_value=None)
    @patch("ctypes.windll.kernel32.GetSystemPowerStatus", return_value=0)
    def test_get_battery_status_desktop_pc(self, mock_power, mock_sb):
        status = self.battery_svc.get_battery_status()
        self.assertFalse(status["available"])
        self.assertIn("direct AC desktop power", status["summary"])

    def test_telegram_bridge_attachment(self):
        bridge = MagicMock()
        bridge._handle_message = MagicMock()
        bridge.send_message = MagicMock()

        self.battery_svc.attach_to_telegram_bridge(bridge)
        self.assertTrue(getattr(bridge, "_battery_attached", False))

        # Test /battery triggers send_message
        msg = {"chat": {"id": 12345}, "text": "/battery"}
        bridge._handle_message(msg)
        bridge.send_message.assert_called_once()
        args, _ = bridge.send_message.call_args
        self.assertEqual(args[0], 12345)
        self.assertTrue("Battery Telemetry Status" in args[1] or "System Power Status" in args[1])


class TestSoundController(unittest.TestCase):
    def setUp(self):
        self.sound_ctrl = SoundController()
        # Mock the endpoint volume so real hardware audio is NEVER modified
        self.mock_vol = MagicMock()
        self.mock_vol.GetMasterVolumeLevelScalar.return_value = 0.50
        self.mock_vol.GetMute.return_value = 0
        SoundController._mock_endpoint = self.mock_vol

    def tearDown(self):
        SoundController._mock_endpoint = None

    def test_make_volume_progress_bar(self):
        self.assertEqual(make_volume_progress_bar(100), "██████████")
        self.assertEqual(make_volume_progress_bar(50), "█████░░░░░")
        self.assertEqual(make_volume_progress_bar(0), "░░░░░░░░░░")

    def test_get_volume(self):
        vol, muted = self.sound_ctrl.get_volume()
        self.assertEqual(vol, 50)
        self.assertFalse(muted)

    def test_set_volume(self):
        ok, msg = self.sound_ctrl.set_volume(80)
        self.assertTrue(ok)
        self.mock_vol.SetMasterVolumeLevelScalar.assert_called_with(0.80, None)
        self.assertIn("80%", msg)

    def test_set_volume_auto_unmute(self):
        self.mock_vol.GetMute.return_value = 1
        ok, msg = self.sound_ctrl.set_volume(70)
        self.assertTrue(ok)
        self.mock_vol.SetMute.assert_called_with(False, None)

    def test_change_volume(self):
        self.mock_vol.GetMasterVolumeLevelScalar.return_value = 0.50
        ok, msg, target = self.sound_ctrl.change_volume(15)
        self.assertTrue(ok)
        self.assertEqual(target, 65)
        self.mock_vol.SetMasterVolumeLevelScalar.assert_called_with(0.65, None)

    def test_change_volume_clamping(self):
        self.mock_vol.GetMasterVolumeLevelScalar.return_value = 0.95
        ok, msg, target = self.sound_ctrl.change_volume(20)
        self.assertTrue(ok)
        self.assertEqual(target, 100)
        self.mock_vol.SetMasterVolumeLevelScalar.assert_called_with(1.0, None)

    def test_mute_and_unmute(self):
        ok, msg = self.sound_ctrl.mute()
        self.assertTrue(ok)
        self.mock_vol.SetMute.assert_called_with(True, None)

        ok, msg = self.sound_ctrl.unmute()
        self.assertTrue(ok)
        self.mock_vol.SetMute.assert_called_with(False, None)

    def test_toggle_mute(self):
        self.mock_vol.GetMute.return_value = 0
        ok, msg, is_muted = self.sound_ctrl.toggle_mute()
        self.assertTrue(ok)
        self.assertTrue(is_muted)
        self.mock_vol.SetMute.assert_called_with(True, None)

    def test_telegram_bridge_attachment(self):
        bridge = MagicMock()
        bridge._handle_message = MagicMock()
        bridge.send_message = MagicMock()

        self.mock_vol.SetMasterVolumeLevelScalar.side_effect = lambda s, ctx: setattr(
            self.mock_vol.GetMasterVolumeLevelScalar, "return_value", s
        )

        self.sound_ctrl.attach_to_telegram_bridge(bridge)
        self.assertTrue(getattr(bridge, "_sound_attached", False))

        # 1. /mute
        bridge._handle_message({"chat": {"id": 111}, "text": "/mute"})
        bridge.send_message.assert_called()
        self.assertIn("Muted", bridge.send_message.call_args[0][1])

        # 2. /volume 75
        bridge._handle_message({"chat": {"id": 111}, "text": "/volume 75"})
        self.assertIn("75%", bridge.send_message.call_args[0][1])


class TestAssistantRouterBatterySound(unittest.TestCase):
    def setUp(self):
        self.router = AssistantRouter()

    def test_battery_intents(self):
        prompts = [
            "what is my battery percentage",
            "what is my battery level",
            "what's my battery",
            "battery percentage",
            "how much battery is left",
            "how much battery",
            "is my laptop charging",
            "battery status",
            "check battery",
            "battery",
            "/battery",
            "/power",
            "system power"
        ]
        for p in prompts:
            plan = self.router.classify_and_route(p)
            self.assertEqual(plan["type"], "BATTERY_STATUS", f"Failed for prompt: '{p}'")
            self.assertEqual(self.router.get_short_label(plan), "Battery Status")

    def test_volume_set_intents(self):
        plan = self.router.classify_and_route("set volume to 80%")
        self.assertEqual(plan["type"], "VOLUME_SET")
        self.assertEqual(plan["level"], 80)
        self.assertEqual(self.router.get_short_label(plan), "Volume 80%")

        plan2 = self.router.classify_and_route("volume 50")
        self.assertEqual(plan2["type"], "VOLUME_SET")
        self.assertEqual(plan2["level"], 50)

        plan3 = self.router.classify_and_route("turn sound to 30%")
        self.assertEqual(plan3["type"], "VOLUME_SET")
        self.assertEqual(plan3["level"], 30)

        plan_max = self.router.classify_and_route("max volume")
        self.assertEqual(plan_max["type"], "VOLUME_SET")
        self.assertEqual(plan_max["level"], 100)

        plan_min = self.router.classify_and_route("min volume")
        self.assertEqual(plan_min["type"], "VOLUME_SET")
        self.assertEqual(plan_min["level"], 0)

        plan_cmd = self.router.classify_and_route("/volume 65")
        self.assertEqual(plan_cmd["type"], "VOLUME_SET")
        self.assertEqual(plan_cmd["level"], 65)

    def test_volume_change_intents(self):
        # Louder / Up
        for p in ["volume up", "increase volume", "turn it up", "louder", "make it louder"]:
            plan = self.router.classify_and_route(p)
            self.assertEqual(plan["type"], "VOLUME_CHANGE", f"Failed for '{p}'")
            self.assertGreater(plan["delta"], 0)

        # Quieter / Down
        for p in ["volume down", "decrease volume", "turn it down", "quieter", "make it quieter", "lower the volume"]:
            plan = self.router.classify_and_route(p)
            self.assertEqual(plan["type"], "VOLUME_CHANGE", f"Failed for '{p}'")
            self.assertLess(plan["delta"], 0)

    def test_mute_unmute_intents(self):
        for p in ["mute", "mute sound", "mute pc", "silence audio", "turn off sound", "/mute"]:
            plan = self.router.classify_and_route(p)
            self.assertEqual(plan["type"], "VOLUME_MUTE", f"Failed for '{p}'")
            self.assertEqual(self.router.get_short_label(plan), "Muted Audio")

        for p in ["unmute", "unmute sound", "turn sound back on", "restore sound", "/unmute"]:
            plan = self.router.classify_and_route(p)
            self.assertEqual(plan["type"], "VOLUME_UNMUTE", f"Failed for '{p}'")
            self.assertEqual(self.router.get_short_label(plan), "Unmuted Audio")

    def test_volume_status_intents(self):
        for p in ["what is the volume", "sound level", "current volume", "check volume", "volume status", "/volume"]:
            plan = self.router.classify_and_route(p)
            self.assertEqual(plan["type"], "VOLUME_STATUS", f"Failed for '{p}'")
            self.assertEqual(self.router.get_short_label(plan), "Volume Status")


class TestPermissionsClassification(unittest.TestCase):
    def test_battery_read_only(self):
        cat, desc = classify_action("BATTERY_STATUS")
        self.assertEqual(cat, ActionCategory.READ_ONLY)

        cat2, desc2 = classify_action("VOLUME_STATUS")
        self.assertEqual(cat2, ActionCategory.READ_ONLY)

    def test_volume_reversible_write(self):
        cat, desc = classify_action("VOLUME_SET", {"level": 70})
        self.assertEqual(cat, ActionCategory.REVERSIBLE_WRITE)
        self.assertIn("70%", desc)

        cat_chg, desc_chg = classify_action("VOLUME_CHANGE", {"delta": 10})
        self.assertEqual(cat_chg, ActionCategory.REVERSIBLE_WRITE)

        cat_mute, _ = classify_action("VOLUME_MUTE")
        self.assertEqual(cat_mute, ActionCategory.REVERSIBLE_WRITE)

        cat_unmute, _ = classify_action("VOLUME_UNMUTE")
        self.assertEqual(cat_unmute, ActionCategory.REVERSIBLE_WRITE)


if __name__ == "__main__":
    unittest.main()
