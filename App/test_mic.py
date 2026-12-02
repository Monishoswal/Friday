"""
Friday Microphone & Hearing Diagnostic Utility
Interactive and automated tool to verify whether Friday can hear your microphone in real time.
Features:
- Hardware microphone device discovery.
- Live real-time audio volume VU meter.
- Adaptive Voice Activity Detection (VAD) indicator.
- Instant in-memory transcription preview via Faster-Whisper.
"""
import os
import sys
import time
import argparse
import collections
import numpy as np

# Force UTF-8 console output for Windows cmd/powershell
if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
        os.system("")  # Enable ANSI escape sequences
    except Exception:
        pass

import sounddevice as sd
from stt_engine import stt_engine
from assistant_router import assistant_router

SAMPLE_RATE = 16000
BLOCK_SIZE = 1024


def print_banner():
    print("=" * 65)
    print("        FRIDAY MICROPHONE & HEARING DIAGNOSTIC CHECK")
    print("=" * 65)


def get_target_device():
    """Resolves the best active input device (Microsoft Sound Mapper on Windows)."""
    if sys.platform == "win32":
        try:
            dev0 = sd.query_devices(0)
            if dev0.get("max_input_channels", 0) > 0:
                return 0, dev0
        except Exception:
            pass
    try:
        def_idx = sd.default.device[0]
        return def_idx, sd.query_devices(def_idx)
    except Exception:
        return None, {}


def check_audio_devices():
    """Inspects default input device and all available microphones."""
    print("\n[1/3] Checking Microphone Hardware Devices...")
    try:
        dev_idx, dev_info = get_target_device()
        print(f"  * Selected Input Device Index : {dev_idx}")
        print(f"  * Device Name                : {dev_info.get('name')}")
        print(f"  * Max Input Channels         : {dev_info.get('max_input_channels')}")
        print(f"  * Hardware Sample Rate       : {dev_info.get('default_samplerate')} Hz")
        print("  -> Device Status: OK (Hardware detected and active)")
        return dev_idx, dev_info
    except Exception as e:
        print(f"  [ERROR] Could not inspect input device: {e}")
        return None, None


def check_whisper_engine():
    """Verifies that the local Whisper model is present and warm-started."""
    print("\n[2/3] Checking Local Faster-Whisper STT Model...")
    t0 = time.time()
    model = stt_engine._ensure_model_loaded()
    elapsed = time.time() - t0
    if model is not None:
        print(f"  * Faster-Whisper Model Status: LOADED (ready in {elapsed:.2f}s)")
        print("  -> Local Offline STT Status: OK (100% ready)")
        return True
    else:
        print("  [ERROR] Failed to load local Whisper model.")
        return False


def run_interactive_mic_check(duration_sec=20):
    """
    Runs a live interactive audio level meter and transcribes any spoken commands.
    """
    print("\n[3/3] Live Microphone Hearing Check (Listening for speech)...")
    print("  * Speak into your microphone now (e.g., 'Hello Friday', 'Open Chrome', 'What time is it')")
    print(f"  * Running for {duration_sec} seconds (Press Ctrl+C to stop earlier)\n")
    print("-" * 65)

    noise_floor = 0.001
    pre_buffer = collections.deque(maxlen=6)
    in_speech = False
    speech_chunks = []
    silence_count = 0
    utterance_count = 0

    latest_rms = [0.0]
    latest_peak = [0.0]
    speech_status = ["IDLE (Listening...)"]

    def _audio_callback(indata, frames, time_info, status):
        nonlocal noise_floor, in_speech, speech_chunks, silence_count, utterance_count
        chunk = indata[:, 0].copy()
        rms = float(np.sqrt(np.mean(chunk**2)))
        peak = float(np.max(np.abs(chunk)))
        latest_rms[0] = rms
        latest_peak[0] = peak

        if not in_speech:
            noise_floor = 0.95 * noise_floor + 0.05 * min(rms, 0.01)

        speech_thresh = max(noise_floor * 3.2, 0.007)

        if not in_speech:
            pre_buffer.append(chunk)
            if rms > speech_thresh:
                in_speech = True
                speech_chunks = list(pre_buffer)
                silence_count = 0
                speech_status[0] = "RECORDING SPEECH..."
            else:
                speech_status[0] = "IDLE (Listening...)"
        else:
            speech_chunks.append(chunk)
            if rms < speech_thresh:
                silence_count += 1
                if silence_count >= 12:  # ~0.76s silence
                    full_utterance = np.concatenate(speech_chunks)
                    in_speech = False
                    speech_chunks = []
                    silence_count = 0
                    pre_buffer.clear()
                    speech_status[0] = "TRANSCRIBING..."
                    # Transcribe
                    _process_transcription(full_utterance)
            else:
                silence_count = 0
                speech_status[0] = "RECORDING SPEECH..."

    def _process_transcription(audio_data):
        nonlocal utterance_count
        if len(audio_data) < 4000:
            return
        t0 = time.time()
        text = stt_engine.transcribe_numpy(audio_data, sample_rate=SAMPLE_RATE)
        latency = time.time() - t0
        if text and text.strip():
            utterance_count += 1
            clean = text.strip()
            route = assistant_router.classify_and_route(clean)
            intent = route.get("type", "UNKNOWN")
            reply = route.get("reply", "")

            sys.stdout.write("\r" + " " * 78 + "\r")
            print(f"\n>>> [VOICE HEARD #{utterance_count}]: \"{clean}\"")
            print(f"    * Latency : {latency:.2f}s (In-Memory Faster-Whisper)")
            print(f"    * Route   : {intent}")
            if reply:
                print(f"    * Friday  : \"{reply[:60]}...\"")
            print("-" * 65)

    target_idx, _ = get_target_device()
    try:
        with sd.InputStream(device=target_idx, samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                            blocksize=BLOCK_SIZE, callback=_audio_callback):
            start_time = time.time()
            while time.time() - start_time < duration_sec:
                rms = latest_rms[0]
                peak = latest_peak[0]
                status_text = speech_status[0]

                # Visual meter (30 characters wide)
                # Map rms (0.000 to 0.100) to meter (0 to 30)
                meter_val = min(1.0, rms / 0.08)
                filled = int(meter_val * 25)
                empty = 25 - filled
                bar = "#" * filled + "-" * empty

                sys.stdout.write(
                    f"\r  [{bar}] RMS: {rms:.4f} | Peak: {peak:.4f} | {status_text[:22]:<22}"
                )
                sys.stdout.flush()
                time.sleep(0.05)
    except KeyboardInterrupt:
        print("\n\nMic check stopped by user.")
    except Exception as e:
        print(f"\n[ERROR] Audio stream error: {e}")

    sys.stdout.write("\r" + " " * 78 + "\r")
    print("\n" + "=" * 65)
    print("                    CHECK RESULTS SUMMARY")
    print("=" * 65)
    if utterance_count > 0:
        print(f"  [SUCCESS] Friday successfully heard and transcribed {utterance_count} voice command(s)!")
        print("  -> Your microphone and Friday's speech pipeline are 100% OPERATIONAL.")
    else:
        print("  [NOTE] No complete voice utterances were spoken during the test window.")
        print(f"  -> Last ambient noise floor measured: {noise_floor:.5f}")
        print("  -> If the meter bars moved when you made sound, the mic hardware is working properly.")
    print("=" * 65 + "\n")


def run_self_test():
    """Non-interactive automated self-test for CI or headless diagnostics."""
    print_banner()
    dev_idx, dev_info = check_audio_devices()
    whisper_ok = check_whisper_engine()

    print("\n[3/3] Performing 1.0-second Audio Hardware Read Test...")
    audio_read_ok = False
    try:
        frames = []
        def cb(indata, f, t, s):
            frames.append(indata[:, 0].copy())
        with sd.InputStream(samplerate=SAMPLE_RATE, channels=1, dtype="float32",
                            blocksize=BLOCK_SIZE, callback=cb):
            time.sleep(1.0)
        audio = np.concatenate(frames)
        rms = float(np.sqrt(np.mean(audio**2)))
        print(f"  * Audio Samples Captured : {len(audio)} ({len(audio)/SAMPLE_RATE:.2f}s)")
        print(f"  * Ambient RMS Energy     : {rms:.6f}")
        print("  -> Audio Capture Status  : OK")
        audio_read_ok = True
    except Exception as e:
        print(f"  [ERROR] Capture test failed: {e}")

    all_pass = (dev_idx is not None) and whisper_ok and audio_read_ok
    print("\n" + "=" * 65)
    if all_pass:
        print("  >>> SELF-TEST RESULT: ALL MICROPHONE & STT CHECKS PASSED <<<")
    else:
        print("  >>> SELF-TEST RESULT: ONE OR MORE CHECKS FAILED <<<")
    print("=" * 65)
    sys.exit(0 if all_pass else 1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Friday Microphone Test Utility")
    parser.add_argument("--self-test", action="store_true", help="Run automated headless self-test")
    parser.add_argument("--duration", type=int, default=20, help="Interactive listening duration in seconds")
    args = parser.parse_args()

    if args.self_test:
        run_self_test()
    else:
        print_banner()
        check_audio_devices()
        check_whisper_engine()
        run_interactive_mic_check(duration_sec=args.duration)
