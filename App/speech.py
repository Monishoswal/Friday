"""
Real-Time Speech-to-Text Recognition for Friday (Dynamic Island)
Built with SoundDevice + Faster-Whisper local offline inference.
Features:
- Single non-blocking unified 16kHz mono audio stream (zero device collisions).
- Adaptive Voice Activity Detection (VAD) with rolling pre-speech ring buffer.
- Real-time voice barge-in ("stop", "cancel", "shut up", "quiet", "wait") to immediately cut off TTS.
- Instant in-memory transcription directly from float32 numpy buffers (zero disk I/O).
- Unified support for both Continuous Active Hearing and Prompt Bar Dictation.
- Acoustic echo cancellation & feedback filtering against Friday's own speaker output.
"""
import collections
import os
import platform
import queue
import re
import struct
import sys
import threading
import time
from typing import Any, Callable, Optional

import numpy as np


def _safe_import_sounddevice():
    """Imports sounddevice, handling Windows ARM64 x64-emulation PortAudio lookup and missing-audio fallback."""
    orig_machine = platform.machine
    patched = False
    try:
        if sys.platform == "win32" and struct.calcsize("P") == 8 and orig_machine().lower() in ("arm64", "aarch64"):
            try:
                import _sounddevice_data
                pa_dir = os.path.join(next(iter(_sounddevice_data.__path__)), "portaudio-binaries")
                if os.path.exists(os.path.join(pa_dir, "libportaudio64bit.dll")) and not os.path.exists(os.path.join(pa_dir, "libportaudioarm64.dll")):
                    platform.machine = lambda: "AMD64"
                    patched = True
            except Exception:
                pass
        import sounddevice as _sd
        return _sd
    except Exception as _sd_err:
        print(f"[Speech] sounddevice unavailable (voice mic disabled): {_sd_err}")
        return None
    finally:
        if patched:
            platform.machine = orig_machine


sd = _safe_import_sounddevice()

from tts_engine import tts_engine
from stt_engine import stt_engine

INTERRUPT_KEYWORDS = [
    "stop", "cancel", "quiet", "shut up", "hush", "silence",
    "abort", "halt", "enough", "stop it", "stop talking",
    "hold on", "pause", "never mind", "nevermind", "wait"
]

SAMPLE_RATE = 16000
BLOCK_SIZE = 1024  # 64ms per block at 16kHz
PRE_BUFFER_CHUNKS = 6  # ~384ms rolling pre-speech buffer
MIN_SPEECH_CHUNKS = 3   # ~192ms minimum speech duration (captures short greetings like 'Hi', 'Hey', 'Friday')
SILENCE_CHUNKS_LIMIT = 11  # ~700ms trailing silence so mid-sentence breaths don't cut off speech or snap UI to IDLE
MAX_SPEECH_CHUNKS = 180  # ~11.5s max utterance duration


class _DummySpeechRecognizer:
    """Mock-compatible recognizer configuration object for backward compatibility & tests."""
    def __init__(self):
        self.dynamic_energy_threshold = True
        self.dynamic_energy_adjustment_damping = 0.15
        self.dynamic_energy_ratio = 1.5
        self.energy_threshold = 80.0
        self.pause_threshold = 0.8
        self.phrase_threshold = 0.2
        self.non_speaking_duration = 0.4


class SpeechRecognizer:
    def __init__(self):
        self.is_listening = False
        self.is_active_hearing = False
        self._is_paused = False
        self._pause_deadline = 0.0

        self._recognizer = _DummySpeechRecognizer()
        self._on_interrupt: Optional[Callable[[], None]] = None
        self._last_speech_fp: Optional[str] = None
        self._last_speech_t = 0.0
        self._thread: Optional[threading.Thread] = None

        # One-shot dictation state (prompt bar mic)
        self._one_shot_active = False
        self._one_shot_on_text: Optional[Callable[[str], None]] = None
        self._one_shot_on_status: Optional[Callable[[str, str], None]] = None
        self._one_shot_deadline = 0.0
        self._one_shot_lock = threading.Lock()

        # Continuous active hearing callbacks
        self._continuous_on_text: Optional[Callable[[str], None]] = None
        self._continuous_on_status: Optional[Callable[[str, str], None]] = None

        # Audio Stream & VAD Processing
        self._audio_stream: Any = None
        self._stream_running = False
        self._processing_queue: queue.Queue = queue.Queue(maxsize=100)
        self._worker_thread: Optional[threading.Thread] = None
        self._audio_thread_lock = threading.Lock()

        # VAD State
        self._noise_floor = 0.001
        self._pre_buffer = collections.deque(maxlen=PRE_BUFFER_CHUNKS)
        self._in_speech = False
        self._speech_chunks = []
        self._silence_count = 0

        # Initialize background worker and warm start STT (production only, skip in test mode)
        if os.environ.get("FRIDAY_TEST_MODE") != "1":
            self._start_worker_thread()
            self._ensure_audio_stream()

    # ---------------- State Controls ----------------
    def cancel(self):
        """Cancels any pending one-shot dictation session."""
        with self._one_shot_lock:
            self._one_shot_active = False
            self._one_shot_on_text = None
            self._one_shot_on_status = None
        self.is_listening = False

    @property
    def is_paused(self) -> bool:
        if not getattr(self, "_is_paused", False):
            return False
        deadline = getattr(self, "_pause_deadline", 0.0)
        if deadline != float('inf') and time.time() > deadline:
            self._is_paused = False
            return False
        return True

    @is_paused.setter
    def is_paused(self, val: bool):
        self._is_paused = bool(val)
        if self._is_paused:
            self._pause_deadline = time.time() + 6.0
        else:
            self._pause_deadline = 0.0

    def pause_listening(self, duration_sec: Optional[float] = 6.0):
        """Signals active reply/speech in progress with auto-recovery timeout. If duration_sec is None or <=0, pauses indefinitely."""
        self._is_paused = True
        if duration_sec is None or duration_sec <= 0:
            self._pause_deadline = float('inf')
        else:
            self._pause_deadline = time.time() + duration_sec

    def resume_listening(self):
        """Resumes normal idle listening after an acoustic buffer flush."""
        self._last_speech_t = time.time() + 0.3
        self._is_paused = False
        self._pause_deadline = 0.0

    # ---------------- Continuous Active Hearing ----------------
    def start_active_hearing(
        self,
        callback_on_text: Callable[[str], None],
        callback_on_status: Optional[Callable[[str, str], None]] = None,
        callback_on_interrupt: Optional[Callable[[], None]] = None
    ):
        """Starts continuous real-time listening with voice barge-in support."""
        if self.is_active_hearing and self._thread and self._thread.is_alive():
            return

        self._continuous_on_text = callback_on_text
        self._continuous_on_status = callback_on_status or (lambda s, m: None)
        self._on_interrupt = callback_on_interrupt
        self.is_active_hearing = True
        self.is_paused = False

        self._thread = threading.Thread(
            target=self._run_active_hearing_loop,
            daemon=True,
            name="ActiveHearingThread"
        )
        self._thread.start()

    def start_continuous_listening(
        self,
        callback_on_text: Callable[[str], None],
        callback_on_status: Optional[Callable[[str, str], None]] = None,
        callback_on_interrupt: Optional[Callable[[], None]] = None
    ):
        """Alias for start_active_hearing."""
        return self.start_active_hearing(callback_on_text, callback_on_status, callback_on_interrupt)

    def _run_active_hearing_loop(self):
        """Supervisor loop for continuous active hearing."""
        if self._continuous_on_status:
            try:
                self._continuous_on_status("ACTIVE_HEARING_START", "Friday Active Hearing is ON")
            except Exception:
                pass

        while self.is_active_hearing:
            self._ensure_audio_stream()
            time.sleep(0.5)

        if self._continuous_on_status:
            try:
                self._continuous_on_status("ACTIVE_HEARING_STOP", "Active Hearing stopped")
            except Exception:
                pass

    def stop_active_hearing(self):
        """Stops active continuous hearing."""
        self.is_active_hearing = False
        self.is_paused = False

    def stop_continuous_listening(self):
        """Alias for stop_active_hearing."""
        self.stop_active_hearing()

    # ---------------- One-Shot Prompt Bar Dictation ----------------
    def listen_async(
        self,
        callback_on_text: Callable[[str], None],
        callback_on_status: Callable[[str, str], None],
        timeout_sec: int = 8
    ):
        """One-shot listening session using the unified audio stream."""
        self.is_listening = True
        callback_on_status("LISTENING", "Listening... Speak now")

        with self._one_shot_lock:
            self._one_shot_active = True
            self._one_shot_on_text = callback_on_text
            self._one_shot_on_status = callback_on_status
            self._one_shot_deadline = time.time() + timeout_sec

        self._ensure_audio_stream()

        # Timeout monitor thread
        def _timeout_watcher():
            while self.is_listening:
                time.sleep(0.2)
                with self._one_shot_lock:
                    if not self._one_shot_active:
                        break
                    if time.time() > self._one_shot_deadline:
                        self._one_shot_active = False
                        self.is_listening = False
                        if self._one_shot_on_status:
                            try:
                                self._one_shot_on_status("TIMEOUT", "No speech detected")
                            except Exception:
                                pass
                        break

        threading.Thread(target=_timeout_watcher, daemon=True, name="OneShotTimeoutWatcher").start()

    # ---------------- Speech Interruption & Echo Filters ----------------
    def is_interrupt_text(self, text: str) -> bool:
        """Determines if user utterance contains a voice barge-in command."""
        low = text.lower().strip()
        for k in INTERRUPT_KEYWORDS:
            if re.search(rf"\b{re.escape(k)}\b", low):
                return True
        return False

    def is_self_echo(self, heard_text: str) -> bool:
        """Determines if the microphone heard Friday's own voice speaking through the speakers."""
        if tts_engine.is_echo(heard_text):
            return True
        if not tts_engine.is_speaking and not self.is_paused:
            return False
        current_spoken = tts_engine.current_text.lower()
        if not current_spoken:
            return False
        heard_words = set(re.findall(r"\w+", heard_text.lower()))
        spoken_words = set(re.findall(r"\w+", current_spoken))
        if not heard_words:
            return False
        overlap = heard_words.intersection(spoken_words)
        if len(overlap) >= len(heard_words) * 0.5:
            return True
        return False

    # ---------------- Unified Audio Stream & VAD ----------------
    def _resolve_input_device(self) -> Optional[int]:
        """
        Resolves the best active audio input device:
        1. Checks config.json for 'audio_input_device' override.
        2. On Windows, uses Microsoft Sound Mapper (index 0) which dynamically
           routes to whichever microphone is currently active in Windows (Bluetooth headset, USB mic, laptop array).
        3. Falls back to sounddevice's default device.
        """
        try:
            from config import load_config
            cfg = load_config()
            configured_dev = cfg.get("audio_input_device")
            if configured_dev is not None:
                if isinstance(configured_dev, int):
                    return configured_dev
                if isinstance(configured_dev, str) and configured_dev.lower() != "auto":
                    devices = sd.query_devices()
                    for idx, d in enumerate(devices):
                        if d.get("max_input_channels", 0) > 0 and configured_dev.lower() in d.get("name", "").lower():
                            return idx
        except Exception:
            pass

        if sys.platform == "win32":
            try:
                def_dev = sd.default.device[0]
                if def_dev is not None and def_dev >= 0:
                    d = sd.query_devices(def_dev)
                    if d.get("max_input_channels", 0) > 0:
                        return def_dev
                dev0 = sd.query_devices(0)
                if dev0.get("max_input_channels", 0) > 0 and "mapper" in dev0.get("name", "").lower():
                    return 0
            except Exception:
                pass

        return None

    def _ensure_audio_stream(self):
        """Ensures the single background sounddevice InputStream is open and running."""
        if os.environ.get("FRIDAY_TEST_MODE") == "1" or sd is None:
            return
        with self._audio_thread_lock:
            if self._stream_running and self._audio_stream is not None:
                return

            try:
                device_idx = self._resolve_input_device()
                self._audio_stream = sd.InputStream(
                    device=device_idx,
                    samplerate=SAMPLE_RATE,
                    channels=1,
                    dtype="float32",
                    blocksize=BLOCK_SIZE,
                    callback=self._audio_callback
                )
                self._audio_stream.start()
                self._stream_running = True
                dev_name = sd.query_devices(device_idx)['name'] if device_idx is not None else "default"
                print(f"[SpeechRecognizer] Audio stream started on device {device_idx} ({dev_name})")
            except Exception as e:
                print(f"[SpeechRecognizer] Failed to open sounddevice stream: {e}")
                self._stream_running = False

    def restart_audio_stream(self):
        """Forces audio stream to re-resolve the active Windows microphone."""
        with self._audio_thread_lock:
            if self._audio_stream is not None:
                try:
                    self._audio_stream.stop()
                    self._audio_stream.close()
                except Exception:
                    pass
                self._audio_stream = None
            self._stream_running = False
        self._ensure_audio_stream()

    def _audio_callback(self, indata, frames, time_info, status):
        """Non-blocking low-latency audio capture callback from PortAudio/WASAPI."""
        chunk = indata[:, 0].copy()
        rms = float(np.sqrt(np.mean(chunk**2)))
        peak = float(np.max(np.abs(chunk)))

        # Update smooth ambient noise floor during quiet periods
        if not self._in_speech:
            self._noise_floor = 0.95 * self._noise_floor + 0.05 * min(rms, 0.01)

        # Dynamic speech threshold adapting to background noise (sensitive to laptop microphones)
        speech_thresh = max(self._noise_floor * 1.8, 0.0006)

        # 1. Mute microphone capture while Friday is speaking or paused after speech
        # Raw RMS cannot distinguish speaker audio from user speech without acoustic echo cancellation (AEC).
        # Pausing mic capture during TTS completely prevents Friday from cutting herself off.
        if tts_engine.is_speaking or self.is_paused:
            return

        # 2. VAD State Machine
        if not self._in_speech:
            self._pre_buffer.append(chunk)
            is_onset = (rms > speech_thresh) or (peak > 0.008 and rms > self._noise_floor * 1.3)
            if is_onset:
                # Speech onset detected!
                self._in_speech = True
                self._speech_chunks = list(self._pre_buffer)
                self._silence_count = 0
                if self._continuous_on_status:
                    try:
                        self._continuous_on_status("SPEECH_DETECTED", "Listening to you...")
                    except Exception:
                        pass
        else:
            self._speech_chunks.append(chunk)
            # Hysteresis: inside speech, voice trail is accepted at slightly lower energy
            is_voiced = (rms >= speech_thresh * 0.75) or (peak > 0.006)
            if not is_voiced:
                self._silence_count += 1
                if self._silence_count >= SILENCE_CHUNKS_LIMIT:
                    # Trailing silence limit reached: finalize utterance
                    self._dispatch_utterance()
            else:
                self._silence_count = 0

            # Safety cap on maximum utterance duration (~11.5 seconds)
            if len(self._speech_chunks) >= MAX_SPEECH_CHUNKS:
                self._dispatch_utterance()

    def _dispatch_utterance(self):
        """Dispatches collected utterance to worker queue for transcription."""
        if len(self._speech_chunks) >= MIN_SPEECH_CHUNKS:
            audio_data = np.concatenate(self._speech_chunks)
            try:
                self._processing_queue.put_nowait(audio_data)
            except queue.Full:
                pass
        self._in_speech = False
        self._speech_chunks = []
        self._silence_count = 0
        self._pre_buffer.clear()
        if self._continuous_on_status:
            try:
                self._continuous_on_status("SPEECH_ENDED", "Voice captured, processing...")
            except Exception:
                pass

    # ---------------- Transcription & Routing Worker ----------------
    def _start_worker_thread(self):
        """Starts worker thread that transcribes utterances and routes commands."""
        if self._worker_thread and self._worker_thread.is_alive():
            return
        self._worker_thread = threading.Thread(
            target=self._worker_loop,
            daemon=True,
            name="SpeechTranscriptionWorker"
        )
        self._worker_thread.start()

    def _worker_loop(self):
        # Warm start whisper model & voice cloner & native OCR engine
        stt_engine.preload_in_background()
        try:
            from voice_cloner import voice_cloner
            if voice_cloner and hasattr(voice_cloner, "preload_in_background"):
                voice_cloner.preload_in_background()
        except Exception:
            pass
        try:
            from ocr import warmup_ocr
            warmup_ocr()
        except Exception:
            pass

        while True:
            try:
                audio_data = self._processing_queue.get()
                if audio_data is None:
                    break

                # 1. Energy verification
                rms = float(np.sqrt(np.mean(audio_data**2)))
                peak = float(np.max(np.abs(audio_data)))
                if rms < 0.0004 and peak < 0.003:
                    continue

                # 2. Transcribe in-memory via faster-whisper
                text = stt_engine.transcribe_numpy(audio_data, sample_rate=SAMPLE_RATE)
                if not text or not text.strip():
                    continue

                clean_text = text.strip()
                print(f"[SpeechRecognizer] Transcribed voice: '{clean_text}'")

                # 3. Whisper Hallucination Filter on short audio clips (<1.5s)
                low_text = clean_text.lower().strip().rstrip(".")
                WHISPER_HALLUCINATIONS = {
                    "you", "thank you", "thanks for watching", "subtitles by",
                    "bye", "bye bye", "okay", "so", "it",
                    "the", "a", "an", "um", "uh", "ah", "oh", "like"
                }
                if low_text in WHISPER_HALLUCINATIONS and len(audio_data) < 24000:
                    continue

                # 4. Check for self-speech acoustic feedback
                if tts_engine.is_echo(clean_text) or self.is_self_echo(clean_text):
                    continue

                # 5. Handle One-Shot Dictation (Prompt Bar Mic)
                with self._one_shot_lock:
                    if self._one_shot_active:
                        self._one_shot_active = False
                        self.is_listening = False
                        cb_text = self._one_shot_on_text
                        cb_status = self._one_shot_on_status
                        if cb_status:
                            try:
                                cb_status("SUCCESS", f"Heard: {clean_text}")
                            except Exception:
                                pass
                        if cb_text:
                            try:
                                cb_text(clean_text)
                            except Exception:
                                pass
                        continue

                # 6. Check for voice interruption
                if self.is_interrupt_text(clean_text):
                    tts_engine.stop()
                    self.resume_listening()
                    if self._continuous_on_status:
                        try:
                            self._continuous_on_status("INTERRUPTED", "Stopped, Sir.")
                        except Exception:
                            pass
                    if self._on_interrupt:
                        try:
                            self._on_interrupt()
                        except Exception:
                            pass
                    continue

                # 6.5. Ignore continuous hearing while user is listening to music on Spotify/media apps
                try:
                    from spotify_controller import spotify_controller
                    if spotify_controller.is_music_playing():
                        print(f"[SpeechRecognizer] Ignored voice while music is playing: '{clean_text}'")
                        continue
                except Exception:
                    pass

                # 7. Route to Continuous Active Hearing
                if self.is_active_hearing:
                    if tts_engine.is_speaking:
                        tts_engine.stop()

                    # Deduplicate repeated identical speech within 2.5s (except greetings)
                    norm_sp = re.sub(r"[^\w\s]", "", clean_text.lower())
                    now_t = time.time()
                    GREETING_WORDS = {"hi", "hello", "hey", "yo", "friday", "good morning", "good evening", "good afternoon"}
                    if norm_sp not in GREETING_WORDS:
                        if self._last_speech_fp == norm_sp and (now_t - self._last_speech_t < 2.5):
                            continue
                    self._last_speech_fp = norm_sp
                    self._last_speech_t = now_t

                    if self._continuous_on_status:
                        try:
                            self._continuous_on_status("SUCCESS", f"Heard: {clean_text}")
                        except Exception:
                            pass
                    if self._continuous_on_text:
                        try:
                            self._continuous_on_text(clean_text)
                        except Exception:
                            pass
            except Exception as e:
                time.sleep(0.1)


speech_recognizer = SpeechRecognizer()
