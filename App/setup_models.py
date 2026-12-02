"""
Offline Model Setup Script for Friday Desktop AI Agent
Pre-downloads Faster-Whisper and openWakeWord ONNX models so Friday operates 100% offline.
Usage:
    python setup_models.py
"""
import os
import sys
import urllib.request
from config import load_config

MODELS_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "models"))
WHISPER_DIR = os.path.join(MODELS_DIR, "whisper")
WAKEWORD_DIR = os.path.join(MODELS_DIR, "wakeword")

DEFAULT_WAKEWORD_URL = "https://raw.githubusercontent.com/dscripka/openWakeWord/main/openwakeword/resources/models/hey_jarvis_v0.1.onnx"

def download_file_with_progress(url: str, dest_path: str):
    print(f"Downloading {os.path.basename(dest_path)}...")
    def _reporthook(count, block_size, total_size):
        if total_size > 0:
            pct = int(count * block_size * 100 / total_size)
            sys.stdout.write(f"\r  [{'=' * (pct // 5):20s}] {pct}%")
            sys.stdout.flush()
    try:
        urllib.request.urlretrieve(url, dest_path, reporthook=_reporthook)
        print("\n  Done.")
        return True
    except Exception as e:
        print(f"\n  Download failed: {e}")
        return False

def setup_whisper_model():
    cfg = load_config()
    model_name = cfg.get("stt_model", "base.en")
    print(f"[1/2] Verifying Faster-Whisper Model ({model_name})...")
    os.makedirs(WHISPER_DIR, exist_ok=True)
    try:
        from faster_whisper import WhisperModel
        print(f"  Downloading/Verifying '{model_name}' into {WHISPER_DIR}...")
        model = WhisperModel(model_name, device="cpu", compute_type="int8", download_root=WHISPER_DIR)
        print(f"  Faster-Whisper '{model_name}' is verified and ready for offline use.")
        return True
    except Exception as e:
        print(f"  Warning: Faster-Whisper model setup encountered an issue: {e}")
        print("  Voice features will be disabled gracefully until model is present.")
        return False

def setup_wakeword_model():
    print("[2/2] Verifying openWakeWord ONNX Model...")
    os.makedirs(WAKEWORD_DIR, exist_ok=True)
    target_onnx = os.path.join(WAKEWORD_DIR, "hey_jarvis_v0.1.onnx")

    if os.path.exists(target_onnx) and os.path.getsize(target_onnx) > 1000:
        print(f"  Wake word model exists: {target_onnx}")
        return True

    print("  Downloading default 'hey_jarvis' ONNX model...")
    ok = download_file_with_progress(DEFAULT_WAKEWORD_URL, target_onnx)
    return ok

def main():
    print("=" * 60)
    print("Friday Offline Model Setup")
    print("=" * 60)
    w_ok = setup_whisper_model()
    ww_ok = setup_wakeword_model()

    print("\nSummary:")
    print(f"  • Faster-Whisper (STT): {'READY' if w_ok else 'SKIPPED/OFFLINE'}")
    print(f"  • openWakeWord (Wake):  {'READY' if ww_ok else 'SKIPPED/OFFLINE'}")
    print("=" * 60)
    return 0

if __name__ == "__main__":
    sys.exit(main())
