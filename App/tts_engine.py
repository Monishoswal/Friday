"""
Text-to-Speech (TTS) Voice Engine for Friday (Dynamic Island)
Uses native Windows SAPI SpVoice (Microsoft Zira / Female) with per-thread COM CoInitialize.
Features instantaneous purge/interruption support via SAPI SVSFPurgeBeforeSpeak (Flag 2),
async non-blocking speech playback (Flag 1), and phrase length limiting.
"""
import os
import threading
import re
import subprocess
import time
from typing import Optional

try:
    from voice_cloner import voice_cloner
except ImportError:
    voice_cloner = None

class TTSEngine:
    def __init__(self):
        self.enabled = True
        self._is_speaking = False
        self._active_voice = None
        self._stop_requested = False
        self._current_text = ""
        self._thread: Optional[threading.Thread] = None
        self._fallback_proc: Optional[subprocess.Popen] = None
        self._lock = threading.Lock()
        self._last_spoken_time: float = 0.0
        self._recent_spoken = []  # List of (normalized_text, timestamp)
        self._volume: int = 100
        try:
            from config import load_config
            self._volume = int(load_config().get("voice_volume", 100))
            if voice_cloner:
                voice_cloner.set_volume(self._volume)
        except Exception:
            pass

    def set_volume(self, volume: int):
        """Sets voice volume level (0 to 100)."""
        try:
            self._volume = max(0, min(100, int(volume)))
            if voice_cloner:
                voice_cloner.set_volume(self._volume)
        except Exception:
            pass

    def get_volume(self) -> int:
        """Gets current voice volume level (0 to 100)."""
        return getattr(self, "_volume", 100)

    @property
    def current_text(self) -> str:
        return self._current_text

    @property
    def is_speaking(self) -> bool:
        return self._is_speaking

    @property
    def last_spoken_time(self) -> float:
        return self._last_spoken_time

    def is_echo(self, heard_text: str, window_sec: float = 5.0) -> bool:
        """Checks if heard_text is an acoustic echo of something Friday spoke recently."""
        if not heard_text:
            return False
        clean_heard = re.sub(r"[^\w\s]", "", heard_text.lower()).strip()
        if not clean_heard:
            return False

        # User greetings, wake words, and commands addressed to Friday are NEVER echoes!
        EXEMPT_USER_PHRASES = {
            "hello friday", "hi friday", "hey friday", "ok friday", "okay friday",
            "yo friday", "good morning friday", "good afternoon friday", "good evening friday",
            "good morning", "good afternoon", "good evening", "howdy",
            "friday", "hello", "hi", "hey", "yo",
            "can you hear me", "can you hear me friday", "are you hearing me",
            "mic check", "mic test", "test mic", "test hearing",
            "wake up", "wake up friday", "friday wake up", "are you awake", "are you there",
            "what time is it", "what is the time", "tell me the time", "current time", "how are you", "who are you",
            "friday hide yourself", "friday show yourself", "hide yourself", "show yourself"
        }
        if clean_heard in EXEMPT_USER_PHRASES:
            return False

        heard_words = set(clean_heard.split())
        now = time.time()
        with self._lock:
            self._recent_spoken = [(t, ts) for t, ts in self._recent_spoken if now - ts < window_sec]
            recent_list = list(self._recent_spoken)

        if not recent_list:
            return False

        for sp_text, ts in recent_list:
            sp_words = set(sp_text.split())
            if not sp_words:
                continue
            # Single-word utterances (e.g. "friday") addressing the assistant are not echoes of longer sentences
            if len(heard_words) == 1 and len(sp_words) > 1:
                continue
            # If 50% or more of heard words are in what Friday spoke
            overlap = heard_words.intersection(sp_words)
            if len(heard_words) > 0 and len(overlap) / len(heard_words) >= 0.5:
                return True
            # Substring match (for multi-word phrases)
            if len(clean_heard.split()) >= 2 and (clean_heard in sp_text or sp_text in clean_heard):
                return True
            try:
                from rapidfuzz import fuzz
                if fuzz.ratio(clean_heard, sp_text) >= 60:
                    return True
            except Exception:
                pass
        return False

    def clean_text_for_speech(self, text: str) -> str:
        """Strips emojis, markdown syntax, and URLs to ensure clean, loud spoken cadence without cutting off sentences."""
        if not text:
            return ""
        t = re.sub(r"https?://\S+", "", text)
        t = re.sub(r"[`*_~#\[\]()<>|\\]", " ", t)
        t = t.replace("“", '"').replace("”", '"').replace("’", "'").replace("‘", "'").replace("—", " - ").replace("–", " - ")
        # Preserve ASCII, Devanagari (\u0900-\u097F), and accented Latin (\u00C0-\u024F); strip emojis/symbols
        t = re.sub(r"[^\x20-\x7E\u0900-\u097F\u00C0-\u024F]", " ", t)
        t = re.sub(r"\s+", " ", t).strip()
        # Preserve complete full sentences up to 1000 characters
        if len(t) > 1000:
            cand = t[:1000]
            last_punct = max(cand.rfind('.'), cand.rfind('!'), cand.rfind('?'))
            if last_punct > 200:
                return cand[:last_punct + 1].strip()
            return cand.rsplit(" ", 1)[0] + "."
        return t

    def speak(self, text: str, on_start=None, on_done=None):
        return self.speak_async(text, on_start, on_done)

    def speak_async(self, text: str, on_start=None, on_done=None):
        """Speaks the text asynchronously in a background thread with instant interruption capability."""
        if not self.enabled:
            if on_done:
                on_done()
            return

        # Interrupt any ongoing speech immediately before starting
        if self._is_speaking or self._active_voice:
            self.stop()

        clean = self.clean_text_for_speech(text)
        if not clean:
            if on_done:
                on_done()
            return

        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            self._current_text = clean
            self._last_spoken_time = time.time()
            norm_clean = re.sub(r"[^\w\s]", "", clean.lower()).strip()
            self._recent_spoken.append((norm_clean, time.time()))
            if on_start:
                try:
                    on_start()
                except Exception:
                    pass
            if on_done:
                try:
                    on_done()
                except Exception:
                    pass
            return

        def _worker():
            with self._lock:
                self._stop_requested = False
                self._is_speaking = True
                self._current_text = clean
                norm_clean = re.sub(r"[^\w\s]", "", clean.lower()).strip()
                self._recent_spoken.append((norm_clean, time.time()))
                if len(self._recent_spoken) > 10:
                    self._recent_spoken.pop(0)

            if on_start:
                try:
                    on_start()
                except Exception:
                    pass

            spoken = False

            # 1. Primary & Exclusive: Friday's Single Cloned Voice (matching HEARME.wav)
            # Ensures Friday speaks with ONLY ONE consistent, studio-quality female voice.
            # Never switches between different voice engines mid-conversation.
            if voice_cloner and voice_cloner.is_available():
                if not self._stop_requested:
                    try:
                        tts_text = clean
                        lang_ov = None
                        voice_ov = None
                        try:
                            from config import load_config
                            from lang_detect import detect_language
                            from hinglish_lexicon import respell_hinglish_for_tts
                            if detect_language(clean).get("lang") != "en":
                                mode = load_config().get("tts_hinglish_mode", "hindi_voice")
                                if mode == "hindi_voice":
                                    lang_ov = "hi"
                                    voice_ov = "hf_alpha"
                                elif mode == "respell":
                                    tts_text = respell_hinglish_for_tts(clean)
                        except Exception:
                            tts_text = clean
                        spoken = voice_cloner.speak(
                            tts_text,
                            stop_requested_fn=lambda: self._stop_requested,
                            on_start=on_start,
                            on_done=None,
                            lang_override=lang_ov,
                            voice_override=voice_ov,
                        )
                    except Exception as e:
                        print(f"[TTS] Voice cloner error: {e}")
                # Exclusively preserve Friday's single voice identity (no alternation with SAPI/Zira)

            # 2. Offline Fallback: Used ONLY if Neural Voice Cloner is completely uninstalled/unavailable
            elif not self._stop_requested:
                voice = None
                try:
                    try:
                        import comtypes.client
                        voice = comtypes.client.CreateObject("SAPI.SpVoice")
                    except Exception:
                        import pythoncom
                        import win32com.client
                        pythoncom.CoInitialize()
                        voice = win32com.client.Dispatch("SAPI.SpVoice")

                    if voice:
                        voices = voice.GetVoices()
                        for i in range(voices.Count):
                            desc = voices.Item(i).GetDescription().lower()
                            if any(k in desc for k in ["zira", "female", "eva", "hazel", "catherine"]):
                                voice.Voice = voices.Item(i)
                                break
                        voice.Rate = 0
                        voice.Volume = int(self.get_volume())
                        self._active_voice = voice

                        # Flag 1 = SVSFlagsAsync (returns immediately so we can monitor interruption)
                        voice.Speak(clean, 1)

                        # Monitor speech completion or stop request
                        while True:
                            if self._stop_requested:
                                # Flag 2 = SVSFPurgeBeforeSpeak (immediately purges audio)
                                try:
                                    voice.Speak("", 2)
                                except Exception:
                                    pass
                                break

                            try:
                                done = voice.WaitUntilDone(50)
                                if done:
                                    break
                            except Exception:
                                break

                        spoken = True
                except Exception:
                    pass
                finally:
                    self._active_voice = None
                    try:
                        import pythoncom
                        pythoncom.CoUninitialize()
                    except Exception:
                        pass

                # Fail-safe fallback to PowerShell SAPI only if COM failed completely and not interrupted
                if not spoken and not self._stop_requested:
                    try:
                        esc = clean.replace("'", "''").replace('"', '`"')
                        vol = int(self.get_volume())
                        ps_cmd = (
                            "Add-Type -AssemblyName System.Speech; "
                            f"$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; $s.Volume = {vol}; "
                            "$v = $s.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Gender -eq 'Female' }; "
                            "if ($v) { $s.SelectVoice($v[0].VoiceInfo.Name) }; "
                            f"$s.Speak('{esc}')"
                        )
                        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
                        self._fallback_proc = subprocess.Popen(
                            ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", ps_cmd],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                            creationflags=flags
                        )
                        self._fallback_proc.wait(timeout=10)
                    except Exception:
                        pass
                    finally:
                        self._fallback_proc = None

            with self._lock:
                self._is_speaking = False
                self._current_text = ""
                self._last_spoken_time = time.time()
                self._recent_spoken.append((norm_clean, time.time()))
                if len(self._recent_spoken) > 10:
                    self._recent_spoken.pop(0)

            if on_done:
                try:
                    on_done()
                except Exception:
                    pass

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()

    def speak_stream(self, sentence_iter, on_start=None, on_done=None):
        """Speaks streamed sentences sequentially as they arrive without waiting for full LLM completion."""
        if not self.enabled:
            if on_done:
                on_done()
            return

        self.stop()

        def _worker():
            started = False
            try:
                for raw_sent in sentence_iter:
                    if self._stop_requested:
                        break
                    clean = self.clean_text_for_speech(raw_sent)
                    if not clean:
                        continue
                    if not started:
                        started = True
                        if on_start:
                            try:
                                on_start()
                            except Exception:
                                pass
                    if voice_cloner and voice_cloner.is_available():
                        voice_cloner.speak(clean, stop_requested_fn=lambda: self._stop_requested)
            finally:
                with self._lock:
                    self._is_speaking = False
                    self._current_text = ""
                if on_done:
                    try:
                        on_done()
                    except Exception:
                        pass

        self._thread = threading.Thread(target=_worker, daemon=True)
        self._thread.start()

    def stop(self):
        """Interrupts speech immediately within milliseconds."""
        with self._lock:
            self._stop_requested = True
            self._is_speaking = False
            self._current_text = ""
            self._last_spoken_time = time.time()

        # Instantly interrupt offline neural voice cloner playback
        if voice_cloner:
            try:
                voice_cloner.stop()
            except Exception:
                pass

        # Instantly purge SAPI buffer
        if self._active_voice:
            try:
                self._active_voice.Speak("", 2)  # SVSFPurgeBeforeSpeak
            except Exception:
                pass

        # Kill any fallback process immediately
        if self._fallback_proc:
            try:
                self._fallback_proc.terminate()
            except Exception:
                pass
            self._fallback_proc = None

tts_engine = TTSEngine()
