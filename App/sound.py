"""
Antigravity Island - Sound Notification System
Provides high-fidelity audio chimes, timer alarms, and sound effects.
"""

import io
import os
import math
import struct
import threading
import wave

try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    winsound = None
    HAS_WINSOUND = False


def _build_timer_alarm_wav() -> bytes:
    """
    Synthesizes a rich, pleasant 3-burst digital chime alarm in memory.
    Uses fundamental + harmonic overtones with natural exponential bell decay.
    """
    sample_rate = 44100
    pattern = [
        # Burst 1
        (1046.50, 0.12, 0.02),  # C6
        (1318.51, 0.12, 0.02),  # E6
        (1567.98, 0.28, 0.10),  # G6
        # Burst 2
        (1046.50, 0.12, 0.02),  # C6
        (1318.51, 0.12, 0.02),  # E6
        (1567.98, 0.28, 0.12),  # G6
        # Burst 3 (Grand resolution chime)
        (1046.50, 0.12, 0.02),  # C6
        (1318.51, 0.12, 0.02),  # E6
        (1567.98, 0.16, 0.02),  # G6
        (2093.00, 0.55, 0.05),  # C7
    ]
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        for freq, dur, gap in pattern:
            n_samples = int(sample_rate * dur)
            for i in range(n_samples):
                t = float(i) / sample_rate
                # Bell strike exponential decay
                env = math.exp(-3.5 * (float(i) / n_samples))
                # Primary sine + 2nd harmonic for rich bell timbre
                val = 0.75 * math.sin(2.0 * math.pi * freq * t) + 0.25 * math.sin(4.0 * math.pi * freq * t)
                sample = int(32767.0 * 0.48 * env * val)
                wf.writeframes(struct.pack("<h", sample))
            if gap > 0:
                silence_samples = int(sample_rate * gap)
                wf.writeframes(struct.pack("<h", 0) * silence_samples)
    return buf.getvalue()


# Pre-generate and cache the WAV in memory
try:
    _TIMER_RING_WAV = _build_timer_alarm_wav()
except Exception:
    _TIMER_RING_WAV = None


def _play_tones_winsound_beep():
    """Fallback tone sequence using winsound.Beep."""
    if not HAS_WINSOUND or not hasattr(winsound, "Beep"):
        return
    import time
    chimes = [
        (1046, 120), (1318, 120), (1568, 250),
        (0, 100),
        (1046, 120), (1318, 120), (1568, 250),
        (0, 120),
        (1046, 120), (1318, 120), (1568, 150), (2093, 450)
    ]
    for freq, dur in chimes:
        if freq == 0:
            time.sleep(dur / 1000.0)
        else:
            try:
                winsound.Beep(freq, dur)
            except Exception:
                pass


def _execute_timer_ring():
    """Worker function executed in background daemon thread to ring the timer."""
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        is_mocked = HAS_WINSOUND and hasattr(winsound, "PlaySound") and (
            hasattr(winsound.PlaySound, "mock_calls") or hasattr(winsound.PlaySound, "assert_called")
        )
        if not is_mocked:
            return

    # 1. Try synthesized WAV via winsound.PlaySound
    if HAS_WINSOUND and _TIMER_RING_WAV:
        try:
            winsound.PlaySound(_TIMER_RING_WAV, winsound.SND_MEMORY)
            return
        except Exception:
            pass

    # 2. Try direct hardware Beep sequence
    try:
        _play_tones_winsound_beep()
        return
    except Exception:
        pass

    # 3. Last-ditch Windows exclamation alert sound
    if HAS_WINSOUND and hasattr(winsound, "MessageBeep"):
        try:
            winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        except Exception:
            pass


class SoundFX:
    def __init__(self, enabled=False, timer_ring_enabled=True):
        self.enabled = enabled
        self.timer_ring_enabled = timer_ring_enabled

    def toggle(self):
        self.enabled = not self.enabled
        return self.enabled

    def play_timer_ring(self, force=True):
        """
        Rings the timer alarm loudly and clearly.
        Always non-blocking (runs in a daemon thread).
        If force=True, rings even if general UI sounds are muted.
        """
        if not force and not self.timer_ring_enabled:
            return None
        t = threading.Thread(target=_execute_timer_ring, daemon=True, name="TimerRingThread")
        t.start()
        return t

    def play_chime(self):
        if not self.enabled or not HAS_WINSOUND or os.environ.get("FRIDAY_TEST_MODE") == "1":
            return
        def _chime():
            try:
                winsound.Beep(880, 100)
                winsound.Beep(1174, 150)
            except Exception:
                pass
        threading.Thread(target=_chime, daemon=True).start()

    def play_tool_start(self):
        if not self.enabled or not HAS_WINSOUND or os.environ.get("FRIDAY_TEST_MODE") == "1":
            return
        def _beep():
            try:
                winsound.Beep(700, 60)
            except Exception:
                pass
        threading.Thread(target=_beep, daemon=True).start()

    def play_prompt_sent(self):
        if not self.enabled or not HAS_WINSOUND or os.environ.get("FRIDAY_TEST_MODE") == "1":
            return
        def _beep():
            try:
                winsound.Beep(900, 80)
            except Exception:
                pass
        threading.Thread(target=_beep, daemon=True).start()

    def play_denied(self):
        if not self.enabled or not HAS_WINSOUND or os.environ.get("FRIDAY_TEST_MODE") == "1":
            return
        def _beep():
            try:
                winsound.Beep(400, 150)
            except Exception:
                pass
        threading.Thread(target=_beep, daemon=True).start()


sound = SoundFX(enabled=False, timer_ring_enabled=True)
play_timer_ring = sound.play_timer_ring
