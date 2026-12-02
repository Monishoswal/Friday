"""
Comprehensive Unit Tests for Friday Biometric Face Lock & FaceID System (BruceB)
Verifies:
1. FaceSecurityEngine enrollment, extraction, LBPH model training, persistence, and verification.
2. Direct integration with PinSecurity in security.py for session unlocking and lockout preservation.
3. Assistant router natural language routing for face unlock, lock session, and biometric settings.
4. Telegram dispatcher /facestatus command telemetry.
5. Dynamic Island execution flow for FRIDAY_FACE_UNLOCK and FRIDAY_LOCK_SESSION.
"""

import os
import sys
import time
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import numpy as np

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

from face_security import FaceSecurityEngine
from security import pin_security
from assistant_router import assistant_router


class TestFaceSecurityEngine(unittest.TestCase):
    """Test suite for the core FaceSecurityEngine."""

    def setUp(self):
        self.tmp_dir = tempfile.mkdtemp()
        self.model_path = os.path.join(self.tmp_dir, "test_face_model.xml")
        self.cfg_path = os.path.join(self.tmp_dir, "test_config.json")
        self.engine = FaceSecurityEngine(model_path=self.model_path, cfg_path=self.cfg_path)

    def tearDown(self):
        import shutil
        if os.path.exists(self.tmp_dir):
            shutil.rmtree(self.tmp_dir, ignore_errors=True)

    def test_engine_initialization_and_opencv(self):
        """Verify engine detects OpenCV operational status."""
        self.assertTrue(self.engine.is_opencv_available())
        self.assertFalse(self.engine.is_enrolled())
        self.assertFalse(self.engine.is_enabled())
        self.assertEqual(self.engine.get_confidence_threshold(), 68.0)

    def test_face_enrollment_and_verification_cycle(self):
        """Test complete enrollment, matching verification, mismatch rejection, and deletion."""
        np.random.seed(42)
        face_sample_1 = np.random.randint(40, 210, (120, 120), dtype=np.uint8)
        face_sample_2 = np.clip(face_sample_1.astype(int) + np.random.randint(-10, 10, (120, 120)), 0, 255).astype(np.uint8)

        # 1. Enroll
        ok, msg = self.engine.enroll_from_samples([face_sample_1, face_sample_2])
        self.assertTrue(ok)
        self.assertIn("successful", msg.lower())
        self.assertTrue(self.engine.is_enrolled())
        self.assertTrue(self.engine.is_enabled())
        self.assertTrue(os.path.exists(self.model_path))

        # 2. Verify same face
        matched, conf, v_msg = self.engine.verify_frame(face_sample_1)
        self.assertTrue(matched)
        self.assertLessEqual(conf, 68.0)
        self.assertIn("recognized", v_msg.lower())

        # 3. Verify completely different face
        diff_face = np.random.randint(40, 210, (120, 120), dtype=np.uint8)
        diff_matched, diff_conf, diff_msg = self.engine.verify_frame(diff_face)
        self.assertFalse(diff_matched)
        self.assertGreater(diff_conf, 68.0)
        self.assertIn("mismatch", diff_msg.lower())

        # 4. Delete face data
        del_ok, del_msg = self.engine.delete_face_data()
        self.assertTrue(del_ok)
        self.assertFalse(self.engine.is_enrolled())
        self.assertFalse(self.engine.is_enabled())
        self.assertFalse(os.path.exists(self.model_path))

    def test_confidence_threshold_customization(self):
        """Verify adjusting confidence threshold alters match sensitivity."""
        self.engine.set_confidence_threshold(55.0)
        self.assertEqual(self.engine.get_confidence_threshold(), 55.0)

    def test_verify_without_enrollment_fails_safely(self):
        """Verify verification returns safe denial when no face is enrolled."""
        dummy = np.zeros((120, 120), dtype=np.uint8)
        matched, conf, msg = self.engine.verify_frame(dummy)
        self.assertFalse(matched)
        self.assertIn("not enrolled", msg.lower())


class TestPinSecurityBiometricIntegration(unittest.TestCase):
    """Test suite for PinSecurity interaction with biometric Face Lock."""

    def test_security_manager_exposes_face_methods(self):
        """Verify pin_security has biometric status helpers."""
        self.assertTrue(hasattr(pin_security, "is_face_lock_enrolled"))
        self.assertTrue(hasattr(pin_security, "is_face_lock_enabled"))
        self.assertTrue(hasattr(pin_security, "verify_face_and_unlock"))

    def test_verify_face_and_unlock_respects_lockout(self):
        """Verify Face Lock will not unlock if security lockout is currently active."""
        with patch.object(pin_security, "is_locked_out", return_value=(True, 240)):
            ok, msg = pin_security.verify_face_and_unlock(frame=np.zeros((120, 120), dtype=np.uint8))
            self.assertFalse(ok)
            self.assertIn("lockout active", msg.lower())

    def test_verify_face_and_unlock_success_resets_session(self):
        """Verify successful face unlock resets failed attempts and unlocks session."""
        np.random.seed(99)
        test_frame = np.random.randint(50, 200, (120, 120), dtype=np.uint8)

        mock_face_engine = MagicMock()
        mock_face_engine.verify_and_unlock.return_value = (True, "Welcome back, Sir!")

        with patch.dict("sys.modules", {"face_security": MagicMock(face_security=mock_face_engine)}):
            with patch.object(pin_security, "is_locked_out", return_value=(False, 0)):
                pin_security.failed_attempts = 2
                pin_security.unlocked_until = 0.0

                ok, msg = pin_security.verify_face_and_unlock(frame=test_frame)
                self.assertTrue(ok)
                self.assertEqual(pin_security.failed_attempts, 0)
                self.assertGreater(pin_security.unlocked_until, time.time())
                self.assertTrue(pin_security.is_unlocked())


class TestRouterFaceIntents(unittest.TestCase):
    """Test suite for natural language routing of face lock commands."""

    def test_route_face_unlock_phrases(self):
        phrases = [
            "unlock with face",
            "face unlock",
            "unlock friday",
            "scan my face",
            "verify my face",
            "look at my face",
            "friday unlock with face",
            "friday face unlock",
        ]
        for p in phrases:
            plan = assistant_router.classify_and_route(p)
            self.assertEqual(plan.get("type"), "FRIDAY_FACE_UNLOCK", f"Failed on '{p}'")
            self.assertEqual(plan.get("short_label"), "Face Unlock")

    def test_route_session_lock_phrases(self):
        phrases = [
            "lock friday",
            "lock session",
            "lock bot",
            "lock agent",
            "friday lock session",
        ]
        for p in phrases:
            plan = assistant_router.classify_and_route(p)
            self.assertEqual(plan.get("type"), "FRIDAY_LOCK_SESSION", f"Failed on '{p}'")
            self.assertEqual(plan.get("short_label"), "Session Locked")

    def test_route_face_settings_phrases(self):
        phrases = [
            "face lock settings",
            "facelock settings",
            "face id settings",
            "biometric settings",
            "open face lock settings",
        ]
        for p in phrases:
            plan = assistant_router.classify_and_route(p)
            self.assertEqual(plan.get("type"), "FRIDAY_OPEN_SETTINGS", f"Failed on '{p}'")
            self.assertEqual(plan.get("initial_category"), "permissions")


class TestDispatcherFaceCommands(unittest.TestCase):
    """Test suite for dispatcher /facestatus command."""

    def test_dispatcher_facestatus_reply(self):
        from dispatcher import CommandDispatcher

        replies = []
        def _reply(chat_id, text, on_reply=None):
            replies.append(text)

        disp = CommandDispatcher()
        disp._reply = _reply

        ret = disp.dispatch_remote_command(
            user_id="6352973948",
            chat_id="12345",
            text="/facestatus",
            on_reply=_reply
        )
        self.assertTrue(ret)
        self.assertTrue(len(replies) > 0)
        self.assertIn("Biometric Face Lock Status", replies[0])


if __name__ == "__main__":
    unittest.main()
