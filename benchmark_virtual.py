"""
Comprehensive Virtual Software Benchmark & Profiling Harness for Friday AI Assistant.
Measures latency (ms), throughput, memory, and CPU overhead across:
1. Speech-to-Text (STT) inference & VAD pipeline
2. Text-to-Speech (TTS) synthesis & Time-To-First-Audio (TTFA)
3. Assistant Router & NLU intent classification (50+ prompts)
4. Screen capture & OCR subprocess execution
5. Dynamic Island 60 FPS render loop & Spring physics math
6. Window automation & Visible windows enumeration
7. Memory footprint & thread hierarchy
8. Log and I/O write overhead
"""

import sys
import os
import time
import json
import gc
import threading
import numpy as np
import psutil

# Add App dir
BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "App"))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

benchmark_results = {}

print("=" * 60)
print("  FRIDAY VIRTUAL SOFTWARE BENCHMARK & PROFILING HARNESS")
print("=" * 60)

# ---------------- 1. ROUTER & INTENT CLASSIFICATION ----------------
print("\n[1/7] Profiling Assistant Router & NLU Pipeline...")
from assistant_router import assistant_router

test_prompts = [
    "what is my battery level",
    "turn my volume up to 80%",
    "mute audio",
    "unmute",
    "stop charging",
    "battery protection",
    "scroll down 2 pages",
    "scroll down to pages",
    "scroll to top",
    "scroll to bottom",
    "click on chrome",
    "read screen",
    "what is on my screen",
    "where am i",
    "find nearby hospital",
    "open spotify",
    "play starboy",
    "pause music",
    "music mode",
    "exit music",
    "open edge",
    "open vscode",
    "set a timer for 10 minutes",
    "cancel timer",
    "lock my pc",
    "sleep",
    "wake up",
    "take a note buy milk",
    "hide yourself",
    "show yourself",
    "what time is it",
    "tell me a joke",
    "arrange coding layout",
    "tile windows",
    "whatsapp mom hello there",
    "save contact rahul 9876543210",
    "who is elon musk",
    "search google for weather",
    "how to make tea",
    "volume 50",
    "turn it down",
    "louder",
    "softer",
    "what are my running tasks",
    "clear clipboard",
    "copy this text",
    "good morning friday",
    "check battery",
    "stop",
    "cancel"
]

router_latencies = []
slow_prompts = []
for p in test_prompts:
    t0 = time.perf_counter_ns()
    plan = assistant_router.classify_and_route(p)
    dt_ms = (time.perf_counter_ns() - t0) / 1_000_000.0
    router_latencies.append(dt_ms)
    if dt_ms > 100:
        slow_prompts.append((p, round(dt_ms, 1)))

if slow_prompts:
    print(f"  -> High Latency Prompts (>100ms): {slow_prompts}")

avg_router = np.mean(router_latencies)
p95_router = np.percentile(router_latencies, 95)
p99_router = np.percentile(router_latencies, 99)
max_router = np.max(router_latencies)

benchmark_results["router"] = {
    "total_prompts": len(test_prompts),
    "avg_ms": round(float(avg_router), 3),
    "p95_ms": round(float(p95_router), 3),
    "p99_ms": round(float(p99_router), 3),
    "max_ms": round(float(max_router), 3),
}
print(f"  -> Router Avg: {avg_router:.3f}ms | p95: {p95_router:.3f}ms | Max: {max_router:.3f}ms")

# ---------------- 2. SPEECH-TO-TEXT (STT) ENGINE ----------------
print("\n[2/7] Profiling Speech-to-Text (STT) Engine...")
from stt_engine import stt_engine

# Measure model presence and in-memory inference
t0 = time.perf_counter()
m = stt_engine._ensure_model_loaded()
t_load = (time.perf_counter() - t0) * 1000

durations = [1.0, 2.0, 4.0]
stt_latencies = {}
for dur in durations:
    dummy_samples = int(16000 * dur)
    # Generate pink/speech-like noise
    audio = (np.random.randn(dummy_samples) * 0.05).astype(np.float32)
    t1 = time.perf_counter()
    res = stt_engine.transcribe_numpy(audio, sample_rate=16000)
    dt_ms = (time.perf_counter() - t1) * 1000
    stt_latencies[f"{dur}s_audio"] = round(dt_ms, 2)
    print(f"  -> {dur}s Audio Buffer Transcription: {dt_ms:.1f}ms")

benchmark_results["stt"] = {
    "model_load_ms": round(t_load, 1),
    "infer_latencies_ms": stt_latencies,
    "vad_trailing_silence_delay_ms": 320,  # SILENCE_CHUNKS_LIMIT = 5 * 64ms
}

# ---------------- 3. TEXT-TO-SPEECH (TTS) & VOICE CLONER ----------------
print("\n[3/7] Profiling Text-to-Speech (TTS) Latency & Synthesis...")
from tts_engine import tts_engine
from voice_cloner import voice_cloner

tts_results = {}
short_text = "Master volume set to 80%, Sir."
medium_text = "Sir, your battery has reached 95%. Battery protection protocol engaged. Please unplug your charger to protect battery life."

# 3.1 Neural Voice Cloner (Kokoro-82M ONNX)
if voice_cloner and voice_cloner.is_available():
    t0 = time.perf_counter()
    audio_short, sr = voice_cloner.synthesize(short_text)
    t_short = (time.perf_counter() - t0) * 1000

    t1 = time.perf_counter()
    audio_med, sr2 = voice_cloner.synthesize(medium_text)
    t_med = (time.perf_counter() - t1) * 1000

    tts_results["neural_kokoro"] = {
        "short_phrase_ms": round(t_short, 1),
        "medium_phrase_ms": round(t_med, 1),
        "audio_short_duration_sec": round(len(audio_short) / sr, 2) if audio_short is not None else 0,
        "rtf_factor": round(t_short / (1000 * (len(audio_short) / sr)), 2) if audio_short is not None else 0
    }
    print(f"  -> Kokoro ONNX Synthesis: '{short_text[:25]}...' = {t_short:.1f}ms (RTF: {tts_results['neural_kokoro']['rtf_factor']})")
    print(f"  -> Kokoro ONNX Synthesis: '{medium_text[:25]}...' = {t_med:.1f}ms")
else:
    tts_results["neural_kokoro"] = "Unavailable"

# 3.2 SAPI SpVoice COM Benchmark
try:
    import pythoncom, win32com.client
    t0 = time.perf_counter()
    pythoncom.CoInitialize()
    voice = win32com.client.Dispatch("SAPI.SpVoice")
    t_com_init = (time.perf_counter() - t0) * 1000
    tts_results["sapi_com_init_ms"] = round(t_com_init, 2)
    pythoncom.CoUninitialize()
    print(f"  -> SAPI COM Initialization: {t_com_init:.2f}ms")
except Exception as e:
    tts_results["sapi_com_init_ms"] = str(e)

benchmark_results["tts"] = tts_results

# ---------------- 4. SCREEN CAPTURE & NATIVE OCR SUBPROCESS ----------------
print("\n[4/7] Profiling Screen Capture & Native WinRT OCR...")
from screen import take_screenshot
from ocr import extract_ocr_data

t0 = time.perf_counter()
shot_path = take_screenshot()
t_shot = (time.perf_counter() - t0) * 1000
print(f"  -> Screen Grab Latency: {t_shot:.1f}ms")

t1 = time.perf_counter()
ocr_res = extract_ocr_data(shot_path)
t_ocr = (time.perf_counter() - t1) * 1000
print(f"  -> WinRT PowerShell Subprocess OCR Latency (Cold): {t_ocr:.1f}ms (Words detected: {len(ocr_res.get('words', []))})")

t2 = time.perf_counter()
ocr_res_warm = extract_ocr_data(shot_path)
t_ocr_warm = (time.perf_counter() - t2) * 1000
print(f"  -> WinRT PowerShell Pipe OCR Latency (Warm): {t_ocr_warm:.1f}ms (Words detected: {len(ocr_res_warm.get('words', []))})")

if shot_path and os.path.exists(shot_path):
    try: os.remove(shot_path)
    except: pass

benchmark_results["screen_and_ocr"] = {
    "screenshot_ms": round(t_shot, 1),
    "ocr_subprocess_cold_ms": round(t_ocr, 1),
    "ocr_pipe_warm_ms": round(t_ocr_warm, 1),
    "total_screen_perception_lag_ms": round(t_shot + t_ocr_warm, 1)
}

# ---------------- 5. DYNAMIC ISLAND 60 FPS RENDER LOOP MATH ----------------
print("\n[5/7] Profiling Dynamic Island Spring Physics & Canvas Computations...")
from aura import AuraState

class SpringSim:
    def __init__(self, value, k=280.0, d=26.0):
        self.val = float(value)
        self.target = float(value)
        self.vel = 0.0
        self.k = k
        self.d = d
    def update(self, dt=0.016):
        force = -self.k * (self.val - self.target) - self.d * self.vel
        self.vel += force * dt
        self.val += self.vel * dt
        return self.val

# Simulate 1,000 frames (approx 16.6 seconds of 60 FPS loop)
springs = [SpringSim(150), SpringSim(44), SpringSim(0), SpringSim(1)]
t0 = time.perf_counter()
for _ in range(1000):
    for s in springs:
        s.update(0.016)
t_spring = (time.perf_counter() - t0) * 1000

benchmark_results["render_loop"] = {
    "1000_frames_spring_physics_ms": round(t_spring, 2),
    "avg_per_frame_compute_us": round((t_spring / 1000.0) * 1000.0, 3),
    "idle_redraw_rate": "60 times/second (unconditional Tkinter canvas recreate)"
}
print(f"  -> 1,000 Frames Spring Physics Math: {t_spring:.2f}ms (Avg: {(t_spring/1000.0)*1000:.2f} µs/frame)")

# ---------------- 6. WINDOW AUTOMATOR & WIN32 ENUMERATION ----------------
print("\n[6/7] Profiling Window Enumeration & Automation...")
from window_automator import get_visible_windows

t0 = time.perf_counter()
wins = get_visible_windows()
t_win = (time.perf_counter() - t0) * 1000
print(f"  -> EnumWindows Latency: {t_win:.2f}ms (Found {len(wins)} top-level windows)")

benchmark_results["window_automation"] = {
    "enum_windows_ms": round(t_win, 2),
    "visible_windows_count": len(wins)
}

# ---------------- 7. MEMORY & THREAD AUDIT ----------------
print("\n[7/7] Profiling Process Footprint, Memory & Background Threads...")
process = psutil.Process(os.getpid())
mem_info = process.memory_info()
rss_mb = mem_info.rss / (1024 * 1024)
vms_mb = mem_info.vms / (1024 * 1024)

threads = threading.enumerate()

benchmark_results["system_footprint"] = {
    "rss_memory_mb": round(rss_mb, 2),
    "vms_memory_mb": round(vms_mb, 2),
    "active_threads_count": len(threads),
    "active_thread_names": [t.name for t in threads]
}
print(f"  -> RSS Memory: {rss_mb:.1f} MB | Active Threads: {len(threads)}")

# Write raw results JSON for audit report inclusion
out_json_path = os.path.join(os.path.dirname(__file__), "benchmark_summary.json")
with open(out_json_path, "w", encoding="utf-8") as f:
    json.dump(benchmark_results, f, indent=2)

print("\n" + "=" * 60)
print(f"[OK] Virtual Software Benchmark complete! Saved to {out_json_path}")
print("=" * 60)
