"""
Biometric Face Lock & Face Recognition Engine for Friday Desktop AI Agent (BruceB)
100% offline, privacy-first local facial recognition using OpenCV Haar Cascades
and LBPH (Local Binary Patterns Histograms) Face Recognizer.
"""
import os
import sys
import time
import json
import threading
from typing import Tuple, Optional, List, Dict, Any, Callable
import numpy as np

try:
    import cv2
except ImportError:
    cv2 = None

from config import load_config, save_config, get_config_val, set_config_val

# Default model save path in App directory
DEFAULT_FACE_MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "face_model.xml")


class FaceSecurityEngine:
    """
    Offline biometric engine for Friday Face Lock.
    Extracts facial geometric features and computes local binary pattern histograms.
    Zero cloud dependencies, zero external network traffic.
    """
    def __init__(self, model_path: Optional[str] = None, cfg_path: Optional[str] = None):
        self.model_path = model_path or DEFAULT_FACE_MODEL_PATH
        self.cfg_path = cfg_path
        self._cascade = None
        self._cascade_lock = threading.Lock()

    def _load_cfg(self) -> Dict[str, Any]:
        if self.cfg_path and os.path.exists(self.cfg_path):
            try:
                with open(self.cfg_path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return load_config()

    def _save_cfg(self, cfg: Dict[str, Any]):
        if self.cfg_path:
            with open(self.cfg_path, "w", encoding="utf-8") as f:
                json.dump(cfg, f, indent=2)
        else:
            save_config(cfg)

    def is_opencv_available(self) -> bool:
        """Returns True if cv2 and cv2.face are installed and operational."""
        return bool(cv2 is not None and hasattr(cv2, "face") and hasattr(cv2.face, "LBPHFaceRecognizer_create"))

    def _get_cascade(self):
        """Loads and caches the Haar Cascade frontal face classifier."""
        if not self.is_opencv_available():
            return None
        with self._cascade_lock:
            if self._cascade is None:
                cascade_file = os.path.join(cv2.data.haarcascades, "haarcascade_frontalface_default.xml")
                if os.path.exists(cascade_file):
                    self._cascade = cv2.CascadeClassifier(cascade_file)
            return self._cascade

    def _create_recognizer(self):
        """Creates a fresh LBPH Face Recognizer."""
        if not self.is_opencv_available():
            return None
        return cv2.face.LBPHFaceRecognizer_create(radius=1, neighbors=8, grid_x=8, grid_y=8)

    def is_enrolled(self) -> bool:
        """Checks if a trained face model file exists and is recorded in config."""
        if not os.path.exists(self.model_path):
            return False
        cfg = self._load_cfg()
        if not cfg.get("face_lock_enrolled", False):
            cfg["face_lock_enrolled"] = True
            cfg["face_lock_enabled"] = True
            self._save_cfg(cfg)
        return True

    def is_enabled(self) -> bool:
        """Returns True if face lock is both enrolled and enabled by the user."""
        if not self.is_enrolled():
            return False
        cfg = self._load_cfg()
        return bool(cfg.get("face_lock_enabled", False))

    def set_enabled(self, enabled: bool) -> bool:
        """Enables or disables Face Lock."""
        cfg = self._load_cfg()
        cfg["face_lock_enabled"] = bool(enabled)
        self._save_cfg(cfg)
        return True

    def get_confidence_threshold(self) -> float:
        """
        Returns the Chi-Square distance threshold.
        Lower values = stricter match. Default is 68.0.
        """
        cfg = self._load_cfg()
        return float(cfg.get("face_lock_confidence_threshold", 68.0))

    def set_confidence_threshold(self, threshold: float):
        cfg = self._load_cfg()
        cfg["face_lock_confidence_threshold"] = float(threshold)
        self._save_cfg(cfg)

    def extract_face(self, frame_or_path: Any, target_size: Tuple[int, int] = (120, 120)) -> Tuple[bool, Optional[np.ndarray], Optional[Tuple[int, int, int, int]]]:
        """
        Extracts, equalizes, and normalizes a facial crop from an image or frame.
        Returns (success, normalized_face_crop, bounding_box_xywh).
        """
        if not self.is_opencv_available():
            return False, None, None

        if isinstance(frame_or_path, str):
            if not os.path.exists(frame_or_path):
                return False, None, None
            frame = cv2.imread(frame_or_path)
            if frame is None:
                return False, None, None
        elif isinstance(frame_or_path, np.ndarray):
            frame = frame_or_path
        else:
            return False, None, None

        # Convert to single-channel grayscale if colored
        if len(frame.shape) == 3:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        else:
            gray = frame.copy()

        # If already exact target size or small crop, equalize and return
        cascade = self._get_cascade()
        if cascade is None or cascade.empty():
            eq = cv2.equalizeHist(gray)
            resized = cv2.resize(eq, target_size, interpolation=cv2.INTER_AREA)
            return True, resized, (0, 0, gray.shape[1], gray.shape[0])

        faces = cascade.detectMultiScale(
            gray,
            scaleFactor=1.1,
            minNeighbors=4,
            minSize=(40, 40)
        )

        if len(faces) == 0:
            # If no face found by cascade, but input was already cropped (small aspect ratio square)
            h, w = gray.shape[:2]
            if 0.7 <= (w / max(1, h)) <= 1.3 and max(w, h) <= 240:
                eq = cv2.equalizeHist(gray)
                resized = cv2.resize(eq, target_size, interpolation=cv2.INTER_AREA)
                return True, resized, (0, 0, w, h)
            return False, None, None

        # Select the largest face detected in the frame
        best_face = max(faces, key=lambda f: f[2] * f[3])
        x, y, w, h = best_face
        crop = gray[y:y+h, x:x+w]
        eq = cv2.equalizeHist(crop)
        resized = cv2.resize(eq, target_size, interpolation=cv2.INTER_AREA)
        return True, resized, (int(x), int(y), int(w), int(h))

    def enroll_from_samples(self, sample_frames: List[Any]) -> Tuple[bool, str]:
        """
        Enrolls BruceB's face using a collection of image frames or face crops.
        """
        if not self.is_opencv_available():
            return False, "OpenCV face module is not available in the environment, Sir."

        if not sample_frames:
            return False, "No image samples provided for enrollment, Sir."

        processed_crops = []
        for s in sample_frames:
            ok, crop, _ = self.extract_face(s)
            if ok and crop is not None:
                processed_crops.append(crop)

        if not processed_crops:
            return False, "Could not detect a clear face in the provided images, Sir."

        recognizer = self._create_recognizer()
        labels = np.array([1] * len(processed_crops), dtype=np.int32)
        try:
            recognizer.train(processed_crops, labels)
            os.makedirs(os.path.dirname(os.path.abspath(self.model_path)), exist_ok=True)
            recognizer.write(self.model_path)
        except Exception as e:
            return False, f"Failed to train and save biometric model: {str(e)[:40]}, Sir."

        cfg = self._load_cfg()
        cfg["face_lock_enrolled"] = True
        cfg["face_lock_enabled"] = True
        cfg["face_lock_enrolled_at"] = time.time()
        self._save_cfg(cfg)

        return True, f"Face enrollment successful! Learned {len(processed_crops)} facial patterns, Sir."

    def enroll_from_photo(self, photo_path: str) -> Tuple[bool, str]:
        """
        Enrolls BruceB's face from a single high-quality photo or selfie.
        Generates augmented variations (slight rotation, scale, contrast, flip)
        to train a robust LBPH recognition model.
        """
        if not self.is_opencv_available():
            return False, "OpenCV face module is not available, Sir."

        if not os.path.exists(photo_path):
            return False, "The selected image file was not found, Sir."

        ok, base_crop, _ = self.extract_face(photo_path)
        if not ok or base_crop is None:
            return False, "Could not detect a clear face in the uploaded image, Sir. Please choose a front-facing photo with good lighting."

        # Generate augmented variations for high-accuracy LBPH recognition
        crops = [base_crop]
        # 1. Horizontal mirror
        crops.append(cv2.flip(base_crop, 1))

        # 2. Slight brightness / contrast shifts
        for alpha, beta in [(0.9, -10), (1.1, 10), (0.95, 0), (1.05, 0)]:
            adj = cv2.convertScaleAbs(base_crop, alpha=alpha, beta=beta)
            crops.append(adj)

        # 3. Slight micro-rotations (±3 degrees)
        h, w = base_crop.shape[:2]
        center = (w // 2, h // 2)
        for angle in [-3.0, 3.0]:
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            rot = cv2.warpAffine(base_crop, M, (w, h), borderMode=cv2.BORDER_REPLICATE)
            crops.append(rot)

        return self.enroll_from_samples(crops)

    def _open_camera(self) -> Optional[Any]:
        """
        Attempts to open camera across available devices and backends (DSHOW, MSMF, DEFAULT).
        """
        if cv2 is None:
            return None
        for idx in (0, 1):
            for api in (getattr(cv2, "CAP_DSHOW", cv2.CAP_ANY), getattr(cv2, "CAP_MSMF", cv2.CAP_ANY), cv2.CAP_ANY):
                try:
                    c = cv2.VideoCapture(idx, api)
                    if c.isOpened():
                        ret, f = c.read()
                        if ret and f is not None:
                            c.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
                            c.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
                            return c
                        c.release()
                except Exception:
                    pass
        return None

    def enroll_from_camera(
        self,
        num_samples: int = 10,
        timeout_sec: float = 6.0,
        progress_cb: Optional[Callable[[int, int, str], None]] = None
    ) -> Tuple[bool, str]:
        """
        Captures facial frames via local webcam and trains the LBPH model.
        """
        if not self.is_opencv_available():
            return False, "OpenCV face recognition module is not installed, Sir."

        # Verify camera permission
        try:
            from permissions import is_action_permitted
            allowed, reason = is_action_permitted("CAMERA")
            if not allowed:
                return False, f"Camera permission denied: {reason}"
        except Exception:
            pass

        cap = self._open_camera()
        if cap is None:
            return False, (
                "Could not open camera device (Access Denied / Shutter Closed).\n"
                "• Check your HP Camera Shutter or F9/F10 Camera key.\n"
                "• Check Windows Settings > Privacy & Security > Camera.\n"
                "• Or use 'Upload Photo' to enroll instantly with a selfie!"
            )

        try:
            collected_crops = []
            start_time = time.time()

            while len(collected_crops) < num_samples and (time.time() - start_time) < timeout_sec:
                ret, frame = cap.read()
                if not ret or frame is None:
                    time.sleep(0.05)
                    continue

                ok, crop, _ = self.extract_face(frame)
                if ok and crop is not None:
                    collected_crops.append(crop)
                    if progress_cb:
                        try:
                            progress_cb(len(collected_crops), num_samples, f"Learning face profile {len(collected_crops)}/{num_samples}...")
                        except Exception:
                            pass
                    time.sleep(0.12)  # Short pause between samples to capture slight head angles
                else:
                    time.sleep(0.05)

            if len(collected_crops) < max(2, num_samples // 3):
                return False, f"Only captured {len(collected_crops)}/{num_samples} clear frames. Please ensure good lighting and look directly at camera, Sir."

            return self.enroll_from_samples(collected_crops)

        except Exception as e:
            return False, f"Error during camera enrollment: {str(e)[:40]}, Sir."
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass

    def verify_frame(self, frame_or_path: Any, threshold: Optional[float] = None) -> Tuple[bool, float, str]:
        """
        Verifies a single image frame against the enrolled face model.
        Returns (is_match, confidence_score, status_message).
        """
        if not self.is_enrolled():
            return False, 999.0, "Face lock is not enrolled yet, Sir."

        if not self.is_opencv_available():
            return False, 999.0, "OpenCV face recognition is not available, Sir."

        thresh = threshold if threshold is not None else self.get_confidence_threshold()

        ok, crop, _ = self.extract_face(frame_or_path)
        if not ok or crop is None:
            return False, 999.0, "No face detected in camera frame, Sir."

        recognizer = self._create_recognizer()
        try:
            recognizer.read(self.model_path)
            label, confidence = recognizer.predict(crop)
        except Exception as e:
            return False, 999.0, f"Error reading biometric face model: {str(e)[:30]}"

        # With LBPH, lower confidence = closer distance to enrolled face
        is_match = (label == 1 and confidence <= thresh)
        if is_match:
            return True, float(confidence), f"Face recognized (distance: {confidence:.1f} <= {thresh:.1f}), Sir."
        else:
            return False, float(confidence), f"Face mismatch (distance: {confidence:.1f} > {thresh:.1f}), Sir."

    def verify_from_camera(
        self,
        timeout_sec: float = 3.5,
        threshold: Optional[float] = None,
        progress_cb: Optional[Callable[[str], None]] = None
    ) -> Tuple[bool, float, str]:
        """
        Activates webcam briefly to verify BruceB's face in real-time.
        """
        if not self.is_enrolled():
            return False, 999.0, "Face lock is not enrolled yet, Sir."

        try:
            from permissions import is_action_permitted
            allowed, reason = is_action_permitted("CAMERA")
            if not allowed:
                return False, 999.0, f"Camera permission denied: {reason}"
        except Exception:
            pass

        thresh = threshold if threshold is not None else self.get_confidence_threshold()
        cap = None
        best_conf = 999.0

        try:
            cap = self._open_camera()
            if cap is None:
                return False, 999.0, "Webcam could not be opened (Access Denied / Shutter Closed), Sir."

            start_t = time.time()
            if progress_cb:
                progress_cb("Scanning face...")

            while (time.time() - start_t) < timeout_sec:
                ret, frame = cap.read()
                if not ret or frame is None:
                    time.sleep(0.04)
                    continue

                matched, conf, msg = self.verify_frame(frame, threshold=thresh)
                if conf < best_conf:
                    best_conf = conf

                if matched:
                    return True, conf, f"Face verified successfully ({conf:.1f}), Sir."

                time.sleep(0.06)

            return False, best_conf, f"Face not recognized within time limit (best score: {best_conf:.1f}), Sir."

        except Exception as e:
            return False, 999.0, f"Camera error: {str(e)[:30]}, Sir."
        finally:
            if cap is not None:
                try:
                    cap.release()
                except Exception:
                    pass

    def verify_and_unlock(self, frame: Optional[Any] = None, timeout_sec: float = 3.5) -> Tuple[bool, str]:
        """
        High-level unlock action: verifies face and immediately unlocks session.
        Integrates directly with Friday's PinSecurity session state.
        """
        if not self.is_enrolled():
            return False, "Face lock is not enrolled yet, Sir. Please set it up in Friday Settings under Permissions."

        if frame is not None:
            matched, conf, msg = self.verify_frame(frame)
        else:
            matched, conf, msg = self.verify_from_camera(timeout_sec=timeout_sec)

        if matched:
            from security import pin_security
            cfg = self._load_cfg()
            unlock_mins = cfg.get("pin_unlock_minutes", 1440)
            pin_security.unlocked_until = time.time() + (unlock_mins * 60)
            pin_security.failed_attempts = 0
            cfg["pin_lockout_until"] = 0.0
            self._save_cfg(cfg)
            return True, "Welcome back, Sir! Face recognition verified."
        else:
            return False, "Face not recognized, Sir. Please retry or enter your PIN."

    def delete_face_data(self) -> Tuple[bool, str]:
        """Permanently deletes the stored face recognition model."""
        if os.path.exists(self.model_path):
            try:
                os.remove(self.model_path)
            except Exception as e:
                return False, f"Could not delete face model file: {e}"

        cfg = self._load_cfg()
        cfg["face_lock_enrolled"] = False
        cfg["face_lock_enabled"] = False
        if "face_lock_enrolled_at" in cfg:
            del cfg["face_lock_enrolled_at"]
        self._save_cfg(cfg)

        return True, "Face recognition profile deleted, Sir."

    def get_status(self) -> Dict[str, Any]:
        """Returns comprehensive status dictionary for diagnostics and UI."""
        return {
            "opencv_available": self.is_opencv_available(),
            "enrolled": self.is_enrolled(),
            "enabled": self.is_enabled(),
            "confidence_threshold": self.get_confidence_threshold(),
            "model_path": self.model_path,
            "model_exists": os.path.exists(self.model_path)
        }


# Singleton instance
face_security = FaceSecurityEngine()
