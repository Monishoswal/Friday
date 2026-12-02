import json
import sys
import time
import tracemalloc
from pathlib import Path
from unittest.mock import MagicMock, patch
import psutil

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "App"
sys.path.insert(0, str(APP_DIR))

OUT_JSON = ROOT / "AUDIT" / "static" / "phase_e_raw.json"


def pct(vals, p):
    s = sorted(vals)
    return round(s[min(len(s) - 1, int(p * len(s)))], 3)


def med(vals):
    s = sorted(vals)
    return round(s[len(s) // 2], 3)


# 1. Latency timelines (20 runs each)
from assistant_router import assistant_router
from dispatcher import dispatcher
from groq_client import groq_client

local_route_ms, local_exec_ms = [], []
with patch("groq_client.groq_client.is_enabled", return_value=False):
    for _ in range(20):
        t0 = time.perf_counter()
        plan = assistant_router.classify_and_route("open notepad")
        t1 = time.perf_counter()
        # Mocked execution
        with patch("app_launcher.app_launcher.launch", return_value=(True, "Notepad", "ok")):
            from app_launcher import app_launcher
            app_launcher.launch(plan.get("app_query", "notepad"))
        t2 = time.perf_counter()
        local_route_ms.append((t1 - t0) * 1000)
        local_exec_ms.append((t2 - t1) * 1000)

fallback_ms = []
with patch("groq_client.groq_client.is_enabled", return_value=False):
    for _ in range(20):
        t0 = time.perf_counter()
        assistant_router.classify_and_route("tell me something interesting")
        fallback_ms.append((time.perf_counter() - t0) * 1000)

tg_ms = []
mock_bridge = MagicMock()
dispatcher.register_bridge(mock_bridge)
for _ in range(20):
    t0 = time.perf_counter()
    dispatcher.dispatch_remote_command(user_id="111", chat_id="111", text="/status", source="telegram")
    tg_ms.append((time.perf_counter() - t0) * 1000)

groq_live_ms = []
if groq_client.is_enabled():
    for _ in range(3):
        t0 = time.perf_counter()
        res = groq_client.chat("Reply with just: OK")
        if res:
            groq_live_ms.append((time.perf_counter() - t0) * 1000)

# 2. Motion / draw_apple_body frame time (50 frames on mocked canvas)
import island_style
mock_canvas = MagicMock()
render_ms = []
for i in range(50):
    t0 = time.perf_counter()
    island_style.draw_apple_body(mock_canvas, 10, 10, 230, 52, 21, True)
    render_ms.append((time.perf_counter() - t0) * 1000)

# 3. tracemalloc short soak (50 commands)
tracemalloc.start()
snap1 = tracemalloc.take_snapshot()
with patch("groq_client.groq_client.is_enabled", return_value=False):
    for i in range(50):
        assistant_router.classify_and_route(f"open notepad {i}")
        dispatcher.dispatch_remote_command(user_id="111", chat_id="111", text="/status", source="telegram")
snap2 = tracemalloc.take_snapshot()
top_stats = snap2.compare_to(snap1, "lineno")[:10]
tracemalloc_top = [
    {"loc": str(st.traceback[0]), "size_diff_kb": round(st.size_diff / 1024, 2), "count_diff": st.count_diff}
    for st in top_stats
]
tracemalloc.stop()

# 4. Live PID 17148 snapshot if alive
live_proc = {}
for p in psutil.process_iter(["pid", "name", "cmdline"]):
    cmd = " ".join(p.info["cmdline"] or [])
    if "island.py" in cmd:
        p.cpu_percent(interval=None)
        time.sleep(1.0)
        live_proc = {
            "pid": p.pid,
            "cpu_pct": p.cpu_percent(interval=None),
            "rss_mb": round(p.memory_info().rss / (1024 * 1024), 2),
            "threads": p.num_threads(),
            "handles": p.num_handles(),
        }
        break

out = {
    "local_cmd": {
        "route_median_ms": med(local_route_ms), "route_p95_ms": pct(local_route_ms, 0.95),
        "exec_mock_median_ms": med(local_exec_ms), "exec_mock_p95_ms": pct(local_exec_ms, 0.95),
    },
    "groq_down_fallback": {"median_ms": med(fallback_ms), "p95_ms": pct(fallback_ms, 0.95)},
    "telegram_cmd_mocked": {"median_ms": med(tg_ms), "p95_ms": pct(tg_ms, 0.95)},
    "groq_live": {
        "tested": len(groq_live_ms) > 0,
        "samples_ms": [round(x, 1) for x in groq_live_ms],
        "median_ms": med(groq_live_ms) if groq_live_ms else None,
    },
    "render_mock_frame": {"median_ms": med(render_ms), "p95_ms": pct(render_ms, 0.95)},
    "tracemalloc_50_cmds_top10": tracemalloc_top,
    "live_process": live_proc,
}
OUT_JSON.write_text(json.dumps(out, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in out.items() if k != "tracemalloc_50_cmds_top10"}, indent=2))
