"""
Hinglish Voice Test Recorder (tests/hinglish/record_audio.py)
Records 16 kHz mono WAV clips into tests/hinglish/recordings/ (git-ignored)
matching the phrase IDs in tests/hinglish/record_script.md.
Usage:
    python tests/hinglish/record_audio.py --take quiet
    python tests/hinglish/record_audio.py --take noise --start 1
"""
import argparse
import os
import re
import sys
import wave

import numpy as np
import sounddevice as sd

DIR = os.path.dirname(os.path.abspath(__file__))
SCRIPT_PATH = os.path.join(DIR, "record_script.md")
REC_DIR = os.path.join(DIR, "recordings")
SAMPLE_RATE = 16000


def parse_script():
    items = []
    if not os.path.exists(SCRIPT_PATH):
        return items
    with open(SCRIPT_PATH, "r", encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^\|\s*`([^`]+)`\s*\|\s*(.+?)\s*\|$", line.strip())
            if m and m.group(1) != "ID":
                items.append((m.group(1).strip(), m.group(2).strip()))
    return items


def record_clip(out_wav: str, seconds: float = 4.0):
    frames = int(seconds * SAMPLE_RATE)
    audio = sd.rec(frames, samplerate=SAMPLE_RATE, channels=1, dtype="int16")
    sd.wait()
    os.makedirs(os.path.dirname(out_wav), exist_ok=True)
    with wave.open(out_wav, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(SAMPLE_RATE)
        wf.writeframes(np.squeeze(audio).tobytes())


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--take", choices=["quiet", "noise"], default="quiet")
    parser.add_argument("--start", type=int, default=1)
    parser.add_argument("--seconds", type=float, default=4.0)
    args = parser.parse_args()

    items = parse_script()
    if not items:
        print("No phrases found in record_script.md")
        sys.exit(1)

    out_dir = os.path.join(REC_DIR, args.take)
    os.makedirs(out_dir, exist_ok=True)
    print(f"Recording {len(items) - args.start + 1} phrases into {out_dir} ({args.seconds}s each)...")
    for idx, (cid, phrase) in enumerate(items, 1):
        if idx < args.start:
            continue
        input(f"\n[{idx}/{len(items)}] Press Enter, then say: \"{phrase}\" ")
        wav_path = os.path.join(out_dir, f"{cid}.wav")
        print("  Recording...")
        record_clip(wav_path, seconds=args.seconds)
        print(f"  Saved {wav_path}")


if __name__ == "__main__":
    main()
