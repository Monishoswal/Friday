"""
Local Offline Wake Word Detection Engine for Friday Desktop AI Agent
1. Uses openWakeWord / ONNX Runtime to detect wake word ("hey_jarvis")
2. Suppresses detection during full-screen games (is_game_hidden)
3. On wake: switches Notch Aura to LISTENING (pink aura + pulsing eyes),
   initiates 5s listening window, and returns to IDLE if no command received
4. Controlled via config "wake_word_enabled" or /wake [on|off]
"""
import os
import time
import threading
from typing import Optional, Callable

import numpy as np
from config import load_config, save_config
from aura import aura, AuraState

MODELS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "models"))
WAKEWORD_DIR = os.path.join(MODELS_DIR, "wakeword")

class WakeWordDetector:
    def __init__(self, island_app=None):
        self.island_app = island_app
        self._enabled = False
        self._stop_event = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._oww_model = None
        self._lock = threading.Lock()

    def register_island(self, island_app):
        self.island_app = island_app

    def is_enabled(self) -> bool:
        cfg = load_config()
        return cfg.get("wake_word_enabled", False)

    def set_enabled(self, enabled: bool):
        cfg = load_config()
        cfg["wake_word_enabled"] = enabled
        save_config(cfg)
        if enabled:
            self.start()
        else:
            self.stop()

    def start(self):
        """Starts background wake word listener thread if enabled in config."""
        if not self.is_enabled():
            return

        with self._lock:
            if self._thread and self._thread.is_alive():
                return
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._listener_worker, daemon=True)
            self._thread.start()

    def stop(self):
        """Stops background wake word listener thread."""
        with self._lock:
            self._stop_event.set()

    def _load_model(self):
        """Loads openWakeWord model or returns None if dependencies are missing."""
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            return None
        if self._oww_model is not None:
            return self._oww_model

        try:
            from openwakeword.model import Model
            cfg = load_config()
            custom_path = cfg.get("wake_word_model")
            if custom_path and os.path.exists(custom_path):
                self._oww_model = Model(wakeword_models=[custom_path])
            else:
                default_onnx = os.path.join(WAKEWORD_DIR, "hey_jarvis_v0.1.onnx")
                if os.path.exists(default_onnx):
                    self._oww_model = Model(wakeword_models=[default_onnx])
                else:
                    # Default built-in
                    self._oww_model = Model(wakeword_models=["hey_jarvis"])
            return self._oww_model
        except Exception as e:
            print(f"[WakeWord] openWakeWord model could not be loaded: {e}")
            return None

    def _listener_worker(self):
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            return
        try:
            import sounddevice as sd
        except ImportError:
            print("[WakeWord] sounddevice is not available.")
            return

        model = self._load_model()
        if not model:
            return

        cfg = load_config()
        threshold = float(cfg.get("wake_word_threshold", 0.5))
        sample_rate = 16000
        chunk_size = 1280  # 80ms chunks at 16kHz for openWakeWord

        def _callback(indata, frames, time_info, status):
            if status:
                pass
            if self._stop_event.is_set():
                return

            # Check Game Mode: suppress wake word during gaming sessions
            if self.island_app and getattr(self.island_app, "is_game_hidden", False):
                return

            audio_data = indata[:, 0]
            # Convert to 16-bit PCM integer
            audio_int16 = (audio_data * 32767).astype(np.int16)

            # Predict
            try:
                prediction = model.predict(audio_int16)
                for mdl_name, score in prediction.items():
                    if score >= threshold:
                        model.reset()
                        self._on_wake_word_detected()
                        break
            except Exception:
                pass

        try:
            with sd.InputStream(samplerate=sample_rate, channels=1, dtype="float32",
                                blocksize=chunk_size, callback=_callback):
                while not self._stop_event.is_set():
                    self._stop_event.wait(0.5)
        except Exception as e:
            print(f"[WakeWord] Stream error: {e}")

    def _on_wake_word_detected(self):
        """Dispatches wake event to Island and starts 5s listening timer."""
        print("[WakeWord] 'Hey Jarvis' / Wake word triggered!")
        aura.set_state(AuraState.LISTENING, "Listening, Sir...")

        if self.island_app:
            try:
                self.island_app.after(0, self._expand_and_listen)
            except Exception:
                pass

    def _expand_and_listen(self):
        if not self.island_app:
            return
        self.island_app.status_title = "🎙️ Listening, Sir..."
        self.island_app.status_detail = "Say your command..."
        self.island_app.state_color = "#f472b6"
        self.island_app.spring_w.target = float(self.island_app.expanded_w)
        self.island_app.spring_h.target = float(self.island_app.compact_h)

        # 5 second auto-timeout: collapse to IDLE if no speech follows
        self.island_app.after(5000, self._timeout_listening)

    def _timeout_listening(self):
        if self.island_app and aura.get_state() == AuraState.LISTENING:
            aura.set_state(AuraState.IDLE, "")
            self.island_app._set_idle()


wake_word = WakeWordDetector()
