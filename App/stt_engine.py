"""
Local Offline Speech-to-Text Engine for Friday Desktop AI Agent
1. Uses faster-whisper with compute_type="int8" on CPU for low memory footprint (<200MB)
2. Transcribes Telegram voice notes (OGG Opus) locally
3. Real-time microphone listening via sounddevice (16kHz mono) with VAD filtering
4. Barge-in detection: halts TTS speech immediately when user begins speaking
"""
import gc
import os
import sys
import io
import time
import tempfile
import threading
from typing import Optional, Callable, List

import numpy as np
from config import load_config
from tts_engine import tts_engine
from script_normalizer import normalize_stt_output

HINGLISH_INITIAL_PROMPT = (
    "Friday, Sir, BruceB, Chrome, Spotify, Notepad, VS Code, volume, timer, "
    "screenshot, kholo, band karo, chalao, kam karo, badhao, batao."
)

MODELS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "models"))
if not os.path.exists(MODELS_DIR):
    MODELS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "models"))
WHISPER_DIR = os.path.join(MODELS_DIR, "whisper")

class STTEngine:
    def __init__(self):
        self._model = None
        self._loaded_model_name: Optional[str] = None
        self._is_loading = False
        self._lock = threading.Lock()
        self._mic_running = False
        self._mic_stop_event = threading.Event()
        self._mic_thread: Optional[threading.Thread] = None

    def is_ready(self) -> bool:
        """Returns True if faster-whisper is installed."""
        try:
            import faster_whisper
            return True
        except ImportError:
            return False

    def preload_in_background(self):
        """Warm start: loads faster-whisper base.en int8 in background thread on startup."""
        def _bg_load():
            try:
                self._ensure_model_loaded()
            except Exception as e:
                print(f"[STT] Background model warm start failed: {e}")
        threading.Thread(target=_bg_load, daemon=True, name="STTWarmStartThread").start()

    def _resolve_model_and_lang(self):
        cfg = load_config()
        lang_mode = str(cfg.get("language_mode", "auto")).lower().strip()
        if lang_mode == "en":
            model_name = cfg.get("stt_model", "base.en")
            stt_lang = "en"
        else:
            model_name = cfg.get("stt_model_hinglish", "base")
            hint = str(cfg.get("stt_language_hint", "auto")).lower().strip()
            stt_lang = None if hint == "auto" else hint
        return model_name, stt_lang

    def _ensure_model_loaded(self):
        """Lazy loader for faster-whisper model; unloads old model before switching."""
        model_name, _ = self._resolve_model_and_lang()
        if self._model is not None and self._loaded_model_name == model_name:
            return self._model

        with self._lock:
            model_name, _ = self._resolve_model_and_lang()
            if self._model is not None and self._loaded_model_name == model_name:
                return self._model

            # Never keep two speech models loaded on 8 GB RAM
            if self._model is not None:
                self._model = None
                self._loaded_model_name = None
                gc.collect()

            try:
                from faster_whisper import WhisperModel
                os.makedirs(WHISPER_DIR, exist_ok=True)

                model_target = model_name
                direct_dir = os.path.join(WHISPER_DIR, model_name)
                candidate_snapshots = os.path.join(WHISPER_DIR, f"models--Systran--faster-whisper-{model_name}", "snapshots")
                if os.path.exists(os.path.join(direct_dir, "model.bin")):
                    model_target = direct_dir
                elif os.path.isdir(candidate_snapshots):
                    subdirs = [os.path.join(candidate_snapshots, s) for s in os.listdir(candidate_snapshots) if os.path.isdir(os.path.join(candidate_snapshots, s))]
                    if subdirs and os.path.exists(os.path.join(subdirs[0], "model.bin")):
                        model_target = subdirs[0]
                else:
                    # Symlink-free download for Windows without Developer Mode
                    try:
                        from huggingface_hub import snapshot_download
                        snapshot_download(f"Systran/faster-whisper-{model_name}", local_dir=direct_dir)
                        if os.path.exists(os.path.join(direct_dir, "model.bin")):
                            model_target = direct_dir
                    except Exception:
                        pass

                cpu_threads = min(4, os.cpu_count() or 4)
                if model_target != model_name:
                    self._model = WhisperModel(
                        model_target,
                        device="cpu",
                        compute_type="int8",
                        cpu_threads=cpu_threads
                    )
                else:
                    self._model = WhisperModel(
                        model_name,
                        device="cpu",
                        compute_type="int8",
                        cpu_threads=cpu_threads,
                        download_root=WHISPER_DIR
                    )
                self._loaded_model_name = model_name
            except Exception as e:
                print(f"[STT] Could not load Whisper model: {e}")
                self._model = None
                self._loaded_model_name = None

        return self._model

    def transcribe_audio_bytes(self, audio_bytes: bytes) -> str:
        """
        Transcribes raw audio bytes (OGG Opus, WAV, MP3) using Faster-Whisper.
        Used for Telegram voice notes.
        """
        if not audio_bytes:
            return ""

        model = self._ensure_model_loaded()
        if not model:
            return ""

        # Write to temporary file for robust format decoding via ffmpeg/av
        suffix = ".wav" if audio_bytes.startswith(b"RIFF") else ".ogg"
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
            tmp.write(audio_bytes)
            tmp_path = tmp.name

        try:
            _, stt_lang = self._resolve_model_and_lang()
            segments, info = model.transcribe(
                tmp_path,
                beam_size=1,
                best_of=1,
                language=stt_lang,
                vad_filter=True,
                condition_on_previous_text=False,
                temperature=0.0,
                no_speech_threshold=0.6,
                log_prob_threshold=-1.0,
                initial_prompt=HINGLISH_INITIAL_PROMPT,
            )
            raw_text = " ".join(s.text.strip() for s in segments if s.text.strip())
            norm_text, _ = normalize_stt_output(raw_text)
            return norm_text
        except Exception as e:
            print(f"[STT] Transcription error: {e}")
            return ""
        finally:
            try:
                os.remove(tmp_path)
            except Exception:
                pass

    def transcribe_numpy(self, audio_data: np.ndarray, sample_rate: int = 16000) -> str:
        """Transcribes a 16kHz mono float32 numpy audio buffer."""
        if audio_data is None or len(audio_data) == 0:
            return ""

        model = self._ensure_model_loaded()
        if not model:
            return ""

        try:
            # Ensure float32 format normalized between -1.0 and 1.0
            if audio_data.dtype != np.float32:
                audio_data = audio_data.astype(np.float32) / 32768.0

            _, stt_lang = self._resolve_model_and_lang()
            segments, info = model.transcribe(
                audio_data,
                beam_size=1,
                best_of=1,
                language=stt_lang,
                vad_filter=True,
                condition_on_previous_text=False,
                temperature=0.0,
                no_speech_threshold=0.6,
                log_prob_threshold=-1.0,
                initial_prompt=HINGLISH_INITIAL_PROMPT,
            )
            raw_text = " ".join(s.text.strip() for s in segments if s.text.strip())
            norm_text, _ = normalize_stt_output(raw_text)
            return norm_text
        except Exception as e:
            print(f"[STT] Numpy transcription error: {e}")
            return ""

    def start_mic_stream(self, on_text: Callable[[str], None], on_barge_in: Optional[Callable[[], None]] = None):
        """Starts real-time microphone stream with VAD filtering and barge-in stop."""
        if self._mic_running:
            return

        self._mic_running = True
        self._mic_stop_event.clear()
        self._mic_thread = threading.Thread(
            target=self._mic_worker,
            args=(on_text, on_barge_in),
            daemon=True
        )
        self._mic_thread.start()

    def stop_mic_stream(self):
        """Stops the mic streaming thread."""
        self._mic_running = False
        self._mic_stop_event.set()

    def _mic_worker(self, on_text: Callable[[str], None], on_barge_in: Optional[Callable[[], None]]):
        try:
            import sounddevice as sd
        except ImportError:
            print("[STT] sounddevice is not installed.")
            return

        sample_rate = 16000
        block_size = 1024
        buffer = []
        is_speech = False
        silence_blocks = 0

        def _callback(indata, frames, time_info, status):
            if status:
                pass
            chunk = indata[:, 0].copy()
            # Calculate RMS energy for quick barge-in detection
            energy = np.sqrt(np.mean(chunk**2))
            if energy > 0.035:
                # User started speaking! Trigger barge-in stop immediately
                if tts_engine.is_speaking:
                    tts_engine.stop()
                    if on_barge_in:
                        try:
                            on_barge_in()
                        except Exception:
                            pass
            buffer.append(chunk)

        dev_idx = 0 if sys.platform == "win32" else None
        try:
            with sd.InputStream(device=dev_idx, samplerate=sample_rate, channels=1, dtype="float32",
                                blocksize=block_size, callback=_callback):
                while not self._mic_stop_event.is_set():
                    self._mic_stop_event.wait(0.5)
                    # Check collected buffer for utterance processing
                    if len(buffer) >= 30:  # ~2 seconds of audio
                        audio_clip = np.concatenate(buffer)
                        buffer.clear()
                        # If meaningful energy, transcribe
                        if np.sqrt(np.mean(audio_clip**2)) > 0.02:
                            txt = self.transcribe_numpy(audio_clip, sample_rate=sample_rate)
                            if txt and len(txt) > 2:
                                on_text(txt)
        except Exception as e:
            print(f"[STT] Mic worker error: {e}")


stt_engine = STTEngine()
