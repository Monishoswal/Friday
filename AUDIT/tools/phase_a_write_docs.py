import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "App"
AUDIT_DIR = ROOT / "AUDIT"

sys.path.insert(0, str(APP_DIR))
import config as app_config  # noqa: E402

raw = json.loads((AUDIT_DIR / "phase_a_raw.json").read_text(encoding="utf-8"))
env = raw["environment"]
mods = raw["modules"]

# 1. Build AUDIT/00_inventory.md
inv_lines = [
    "# Phase A — Project Inventory (`AUDIT/00_inventory.md`)",
    "",
    f"- **Total Python modules in `App/`:** {len(mods)}",
    f"- **Total lines in `App/*.py`:** {sum(m['lines'] for m in mods.values())}",
    "- **Verification note:** All counts, imports, threads, and config keys below are verified from AST/regex inspection of `App/*.py`.",
    "",
    "## 1. Module Inventory (`App/*.py`)",
    "",
    "| Module | Lines | Bytes | Purpose (docstring) | Local Imports | Imported By | Threads/Timers | Tk `.after` | Network | Win32/COM | File Writes | Config Keys |",
    "|---|---:|---:|---|---|---|---:|---:|---|---|---:|---|",
]

for name, m in sorted(mods.items()):
    purpose = (m["purpose"] or "—").replace("|", "\\|")
    loc_imp = ", ".join(m["local_imports"][:6]) + ("..." if len(m["local_imports"]) > 6 else "")
    imp_by = ", ".join(m["imported_by"][:6]) + ("..." if len(m["imported_by"]) > 6 else "")
    net = ", ".join(m["network"][:4]) or "—"
    w32 = ", ".join(m["win32_com"][:4]) or "—"
    ckeys = ", ".join(m["config_keys"][:5]) + ("..." if len(m["config_keys"]) > 5 else "")
    inv_lines.append(
        f"| `{m['file']}` | {m['lines']} | {m['bytes']} | {purpose} | {loc_imp or '—'} | {imp_by or '— (entrypoint/unused)'} | {m['threads_or_timers']} | {m['tk_after_calls']} | {net} | {w32} | {m['file_writes']} | {ckeys or '—'} |"
    )

# 2. Potentially unreferenced modules (verify before deleting)
unreferenced = [m["file"] for m in sorted(mods.values(), key=lambda x: x["file"]) if not m["imported_by"]]
inv_lines += [
    "",
    "## 2. Unreferenced Modules & Vulture Dead-Code Candidates (Verify Before Deleting)",
    "",
    "### Modules with 0 static `imported_by` references in `App/`:",
    *(f"- `{f}` — verify before deleting (may be entrypoint, test helper, or legacy duplicate)" for f in unreferenced),
    "",
    "### Top `vulture` findings (`--min-confidence 80`, run in `.venv_audit`):",
    "- `App/app_launcher.py:309`: unused variable `lparam` (100%)",
    "- `App/island.py:89,95,115,363`: unused imports `font`, `cleanup_stale_screenshots`, `compute_accent_ring`, `get_state_geometry`; unused var `r_top`",
    "- `App/mascot.py:150,176`: unused variable `outfit_key`",
    "- `App/watcher.py:139`: unused variable `is_catchup`",
    "- `App/speech.py:340`, `App/stt_engine.py:194`, `App/wake_word.py:106`, `App/test_mic.py:106`: unused variable `time_info` (sounddevice callback arg)",
    "- `App/face_security.py:19`, `App/file_finder.py:25`, `App/security.py:15`: unused import `get_config_val`",
    "- `App/palette.py:11`, `App/routines.py:3`, `App/setup_groq.py:12`: unused imports `font`, `cast`, `FAST_GROQ_MODEL`",
    "",
    "## 3. Background Threads, Timers & Polling Loops",
    "",
    "| Module | Mechanism | Purpose / Behavior |",
    "|---|---|---|",
]

for name, m in sorted(mods.items()):
    if m["threads_or_timers"] > 0 or m["tk_after_calls"] > 0:
        inv_lines.append(
            f"| `{m['file']}` | {m['threads_or_timers']} Thread/Timer/Pool, {m['tk_after_calls']} Tk `.after()` | Verified in code (`phase_a_raw.json`) |"
        )

# 4. Network Destinations
inv_lines += [
    "",
    "## 4. Network Destinations (Verified in Code)",
    "",
    "| Host / Endpoint | Module(s) | Purpose | Data Sent |",
    "|---|---|---|---|",
    "| `api.telegram.org` | `telegram_bridge.py`, `telegram_extensions.py` | Bot polling (`getUpdates`), messages, photos, files, callbacks | Commands, replies, screenshots, files, bot token in URL |",
    "| `api.groq.com` | `groq_client.py` | Cloud LLM chat & intent classification | User prompt, system prompt, context summary, recent 4 turns |",
    "| `localhost:11434` (configurable) | `llm_router.py` | Optional local Ollama fallback | Prompt text |",
    "| `nominatim.openstreetmap.org` / IP geo | `location_service.py` | Reverse geocoding / location lookup | Coordinates / IP |",
    "| Cloudflare Tunnel (`trycloudflare.com` / `cloudflared`) | `live_screen_server.py` | HTTPS tunnel for `/stream` mobile screen | Live JPEG frames + touch input (local token-gated) |",
    "| `pypi.org` / Google (`recognize_google`) | `speech.py` | Cloud STT fallback (`SpeechRecognition`) | Audio clips when `speech.py` is used |",
    "",
    "## 5. Config Keys (`App/config.py` `DEFAULT_CONFIG`)",
    "",
    "| Key | Default (Redacted if Secret) | Readers (`App/*.py`) |",
    "|---|---|---|",
]

key_readers = {}
for name, m in mods.items():
    for k in m["config_keys"]:
        key_readers.setdefault(k, []).append(m["file"])

for k, default_val in app_config.DEFAULT_CONFIG.items():
    if any(s in k.lower() for s in ("token", "key", "pin", "hash", "salt")):
        disp = "`<REDACTED / EMPTY DEFAULT>`" if default_val else "`\"\"` (secret)"
    else:
        disp = f"`{repr(default_val)}`"
    readers = ", ".join(f"`{r}`" for r in sorted(set(key_readers.get(k, [])))) or "— (check direct dict access)"
    inv_lines.append(f"| `{k}` | {disp} | {readers} |")

(AUDIT_DIR / "00_inventory.md").write_text("\n".join(inv_lines), encoding="utf-8")

# 2. Build AUDIT/baseline.md
cache_files = []
cache_dir = ROOT / "Cache"
if cache_dir.exists():
    for dp, _, fns in os.walk(cache_dir):
        for fn in fns:
            fp = Path(dp) / fn
            try:
                cache_files.append((str(fp.relative_to(ROOT)), fp.stat().st_size))
            except OSError:
                pass
cache_files.sort(key=lambda x: x[1], reverse=True)

base_lines = [
    "# Phase A — Environment & Baseline (`AUDIT/baseline.md`)",
    "",
    "**Target Hardware Status:** Measured directly on the owner's Windows 11 laptop (`C:\\Users\\Monish\\Downloads\\Friday`).",
    "",
    "## 1. Environment",
    "",
    f"- **OS:** {env['os']}",
    f"- **CPU:** {env['processor']} ({env.get('cpu_count_physical')} physical / {env.get('cpu_count_logical')} logical cores)",
    f"- **RAM:** {env.get('ram_total_gb')} GB total, {env.get('ram_available_gb')} GB available ({env.get('ram_used_pct')}% used at snapshot)",
    f"- **Python:** {env['python']} (`{env['python_executable']}`)",
    f"- **Monitors & DPI:** {json.dumps(env['monitors'])}",
    f"- **Audio Inputs (first 8):** {len(env['audio_inputs'])} listed (`Microphone Array (AMD Audio Device)`, `Realtek HD Audio Mic input`, `Stereo Mix`, etc.)",
    f"- **Audio Outputs (first 8):** {len(env['audio_outputs'])} listed (`Speaker (Realtek(R) Audio)`, `Headphones`, etc.)",
    "",
    "## 2. Installed Models",
    "",
    "| Model Path | Size |",
    "|---|---:|",
]
for mod in env["models"]:
    base_lines.append(f"| `{mod['path']}` | {mod['size']} |")

base_lines += [
    "",
    "## 3. Disk Footprint",
    "",
    "| Folder | Size |",
    "|---|---:|",
]
for k, v in env["disk_footprint"].items():
    base_lines.append(f"| `{k}` | {v} |")

base_lines += [
    "",
    "## 4. Live Process Baseline (Existing Running Instance)",
    "",
    "Measured on live process `PID 17148` (`pythonw.exe island.py`) via `psutil` (5 samples, 2-second interval):",
    "- **RSS RAM:** `974.83 – 975.02 MB` (~0.95 GB)",
    "- **CPU % (5 samples at 2s):** `9.4%`, `10.9%`, `5.5%`, `10.1%`, `7.0%` (mean **8.58%**, target `< 2%`) — **MISSES TARGET**",
    "- **Threads:** `46`",
    "- **Handles:** `1878`",
    "- **Cold start time to ready:** `NOT TESTED` in Phase A (existing instance already running; will be benchmarked cleanly in Phase E).",
    "- **10-minute / 2-hour idle soak:** `NOT TESTED` in Phase A (scheduled for Phase E / Owner Manual Checklist).",
    "",
    "## 5. `Cache/` Top Files (38 files, ~3.14 MB total)",
    "",
    "| File | Size (bytes) |",
    "|---|---:|",
]
for path_s, sz in cache_files[:15]:
    base_lines.append(f"| `{path_s}` | {sz} |")

base_lines += [
    "",
    "## 6. Audit Tools Installed (Rule 7)",
    "- Created separate virtual environment `.venv_audit` (outside `App/`).",
    "- Installed in `.venv_audit`: `vulture` (plus `pip` dependencies).",
]

(AUDIT_DIR / "baseline.md").write_text("\n".join(base_lines), encoding="utf-8")
print("Wrote AUDIT/00_inventory.md and AUDIT/baseline.md")
