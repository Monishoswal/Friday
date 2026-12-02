"""
Friday Desktop AI Agent - Notch Aura Demo & Benchmark
Cycles through every AuraState (sleep, alert, working, done, idle, listening)
for 3 seconds each, rendering the dynamic bezel underglow, rotating arc,
listening ripples, and mascot moods. Measures and logs frame times.
"""

import sys
import os
import time
import statistics

# Ensure scratch project directory is in sys.path
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

from aura import aura, AuraState
import island
from island import AntigravityIsland, ensure_single_instance

DEMO_SEQUENCE = [
    (AuraState.SLEEP, "Sleeping... zzz", 3.0),
    (AuraState.ALERT, "New task from your phone, Sir", 3.0),
    (AuraState.WORKING, "Working: organizing Downloads", 3.0),
    (AuraState.DONE, "Done, Sir", 3.0),
    (AuraState.IDLE, "", 3.0),
    (AuraState.LISTENING, "Listening to you, Sir", 3.0),
]

state_metrics = {s[0]: [] for s in DEMO_SEQUENCE}
current_step_idx = 0

def run_demo():
    print("=" * 68)
    print("  FRIDAY NOTCH AURA - VISUAL DEMO & 60 FPS BENCHMARK")
    print("=" * 68)
    print("Starting Antigravity Island with dynamic Notch Aura...")

    if not ensure_single_instance():
        print("[!] Another instance of Friday Island is running.")
        print("    Please close it first so this benchmark can bind cleanly.")
        sys.exit(1)

    app = AntigravityIsland()

    # Disable audio greeting during automated demo
    app.tts_enabled = False

    # Instrument _render to profile frame time per state with microsecond precision
    original_render = app._render

    def profiled_render(w, h, x1, x2, mx, my):
        t0 = time.perf_counter()
        original_render(w, h, x1, x2, mx, my)
        dur_ms = (time.perf_counter() - t0) * 1000.0
        cur_st = aura.get_state()
        if cur_st in state_metrics:
            state_metrics[cur_st].append(dur_ms)

    app._render = profiled_render

    def step_next():
        global current_step_idx
        if current_step_idx < len(DEMO_SEQUENCE):
            st, sample_text, dur = DEMO_SEQUENCE[current_step_idx]
            current_step_idx += 1
            print(f"\n[AURA DEMO] State {current_step_idx}/{len(DEMO_SEQUENCE)}: {st.value.upper()} ({dur}s)")
            if sample_text:
                print(f"            Sample text: '{sample_text}'")

            # In the demo we disable auto-sleep and auto-return during the test steps
            aura.set_state(st, sample_text)
            app._update_mode_targets()

            # Schedule next transition
            app.after(int(dur * 1000), step_next)
        else:
            # Benchmark complete! Print report and exit
            print("\n" + "=" * 68)
            print("  NOTCH AURA PERFORMANCE BENCHMARK REPORT (TARGET: < 16.6ms / 60 FPS)")
            print("=" * 68)
            print(f"{'STATE':<12} | {'FRAMES':<8} | {'AVG (ms)':<10} | {'MIN (ms)':<10} | {'MAX (ms)':<10} | {'95th% (ms)':<10}")
            print("-" * 68)

            idle_ok = True
            for st, _, _ in DEMO_SEQUENCE:
                times = state_metrics[st]
                if times:
                    avg_t = statistics.mean(times)
                    min_t = min(times)
                    max_t = max(times)
                    p95_t = sorted(times)[int(len(times) * 0.95)] if len(times) > 1 else max_t
                    print(f"{st.value.upper():<12} | {len(times):<8} | {avg_t:<10.3f} | {min_t:<10.3f} | {max_t:<10.3f} | {p95_t:<10.3f}")
                    if st == AuraState.IDLE and avg_t >= 16.0:
                        idle_ok = False
                else:
                    print(f"{st.value.upper():<12} | 0        | N/A        | N/A        | N/A        | N/A")

            print("=" * 68)
            if idle_ok:
                print(">>> PASSED: IDLE frame time is well under the 16.0ms budget for silky 60 FPS!")
            else:
                print(">>> WARNING: IDLE frame time exceeded 16.0ms budget.")
            print("=" * 68)
            print("Notch Aura visual verification complete. Closing demo.\n")
            app.destroy()

    # Begin sequence after 500ms initial stabilization
    app.after(500, step_next)

    try:
        app.mainloop()
    except KeyboardInterrupt:
        pass

if __name__ == "__main__":
    run_demo()
