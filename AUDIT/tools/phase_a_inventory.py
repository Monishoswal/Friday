import ast
import ctypes
import json
import os
import platform
import re
import sys
import time
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "App"
AUDIT_DIR = ROOT / "AUDIT"


def get_dir_size(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for dirpath, _, filenames in os.walk(path):
        for fn in filenames:
            fp = os.path.join(dirpath, fn)
            try:
                total += os.path.getsize(fp)
            except OSError:
                pass
    return total


def fmt_mb(n: int) -> str:
    return f"{n / (1024 * 1024):.2f} MB"


def collect_environment():
    info = {
        "os": f"{platform.system()} {platform.release()} ({platform.version()})",
        "machine": platform.machine(),
        "processor": platform.processor(),
        "python": sys.version.split()[0],
        "python_executable": sys.executable,
    }
    try:
        import psutil
        vm = psutil.virtual_memory()
        info["ram_total_gb"] = round(vm.total / (1024 ** 3), 2)
        info["ram_available_gb"] = round(vm.available / (1024 ** 3), 2)
        info["ram_used_pct"] = vm.percent
        info["cpu_count_logical"] = psutil.cpu_count(logical=True)
        info["cpu_count_physical"] = psutil.cpu_count(logical=False)
    except Exception as e:
        info["psutil_error"] = str(e)

    # Monitors & DPI
    monitors = []
    try:
        user32 = ctypes.windll.user32
        shcore = ctypes.windll.shcore
        MONITORENUMPROC = ctypes.WINFUNCTYPE(
            ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p, ctypes.POINTER(ctypes.c_long * 4), ctypes.c_void_p
        )

        def _cb(hmon, hdc, lprect, lparam):
            r = lprect.contents
            w, h = r[2] - r[0], r[3] - r[1]
            dx, dy = ctypes.c_uint(), ctypes.c_uint()
            try:
                shcore.GetDpiForMonitor(ctypes.c_void_p(hmon), 0, ctypes.byref(dx), ctypes.byref(dy))
                scale = f"{round(dx.value / 96 * 100)}%"
            except Exception:
                scale = "unknown"
            monitors.append({"rect": [r[0], r[1], r[2], r[3]], "size": f"{w}x{h}", "dpi_scale": scale})
            return 1

        user32.EnumDisplayMonitors(None, None, MONITORENUMPROC(_cb), 0)
    except Exception as e:
        monitors.append({"error": str(e)})
    info["monitors"] = monitors

    # Audio devices
    audio_in, audio_out = [], []
    try:
        import sounddevice as sd
        for idx, d in enumerate(sd.query_devices()):
            if d.get("max_input_channels", 0) > 0:
                audio_in.append(f"{idx}: {d['name']} ({int(d['default_samplerate'])}Hz)")
            if d.get("max_output_channels", 0) > 0:
                audio_out.append(f"{idx}: {d['name']} ({int(d['default_samplerate'])}Hz)")
    except Exception as e:
        audio_in.append(f"sounddevice unavailable: {e}")
    info["audio_inputs"] = audio_in[:8]
    info["audio_outputs"] = audio_out[:8]

    # Disk footprint
    footprint = {}
    for sub in ["App", "Cache", "models", "tests", "installer", "tools", ".git"]:
        p = ROOT / sub
        if p.exists():
            footprint[sub] = fmt_mb(get_dir_size(p))
    footprint["TOTAL_PROJECT"] = fmt_mb(get_dir_size(ROOT))
    info["disk_footprint"] = footprint

    # Models
    models = []
    for base in [ROOT / "models", APP_DIR / "models", ROOT / "Cache"]:
        if base.exists():
            for dp, _, fns in os.walk(base):
                for fn in fns:
                    if fn.endswith((".onnx", ".bin", ".pt", ".pth", ".xml", ".gguf", ".safetensors")):
                        fp = Path(dp) / fn
                        models.append({"path": str(fp.relative_to(ROOT)), "size": fmt_mb(fp.stat().st_size)})
    # Also check App/face_model.xml etc.
    for fn in os.listdir(APP_DIR):
        if fn.endswith((".onnx", ".bin", ".pt", ".pth", ".xml")):
            fp = APP_DIR / fn
            models.append({"path": str(fp.relative_to(ROOT)), "size": fmt_mb(fp.stat().st_size)})
    info["models"] = models
    return info


def analyze_modules():
    py_files = sorted(APP_DIR.glob("*.py"))
    local_names = {p.stem for p in py_files}
    modules = {}
    imported_by = defaultdict(set)

    for p in py_files:
        text = p.read_text(encoding="utf-8", errors="replace")
        lines = text.splitlines()
        tree = None
        try:
            tree = ast.parse(text, filename=str(p))
        except SyntaxError:
            pass

        imports = set()
        local_imports = set()
        if tree:
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    for alias in node.names:
                        top = alias.name.split(".")[0]
                        imports.add(top)
                        if top in local_names and top != p.stem:
                            local_imports.add(top)
                            imported_by[top].add(p.stem)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    top = node.module.split(".")[0]
                    imports.add(top)
                    if top in local_names and top != p.stem:
                        local_imports.add(top)
                        imported_by[top].add(p.stem)

        threads = len(re.findall(r"threading\.Thread\(|ThreadPoolExecutor\(|threading\.Timer\(", text))
        after_calls = len(re.findall(r"\.after\(", text))
        net_hits = sorted(set(re.findall(r"(?:requests\.\w+|urllib\.\w+|http\.client|socket\.|cloudflared)", text)))
        win32_hits = sorted(set(re.findall(r"(?:ctypes\.|win32\w+|comtypes|pywinauto|wmi\.|SendInput|SetWindowPos|ShowWindow)", text)))
        file_writes = sorted(set(re.findall(r"(?:open\([^)]*['\"][wa]['\"]|save_config|sqlite3\.connect|os\.makedirs)", text)))
        cfg_keys = sorted(set(re.findall(r"(?:cfg\.get|get_config_val)\(\s*['\"]([a-zA-Z0-9_]+)['\"]", text)))

        doc = ast.get_docstring(tree) if tree else ""
        purpose = (doc or "").strip().splitlines()[0] if doc else ""

        modules[p.stem] = {
            "file": f"App/{p.name}",
            "lines": len(lines),
            "bytes": len(text.encode("utf-8")),
            "purpose": purpose[:100],
            "local_imports": sorted(local_imports),
            "external_imports": sorted(imports - local_names),
            "threads_or_timers": threads,
            "tk_after_calls": after_calls,
            "network": net_hits,
            "win32_com": win32_hits,
            "file_writes": len(file_writes),
            "config_keys": cfg_keys,
        }

    for name, data in modules.items():
        data["imported_by"] = sorted(imported_by.get(name, set()))

    return modules


if __name__ == "__main__":
    AUDIT_DIR.mkdir(parents=True, exist_ok=True)
    env = collect_environment()
    mods = analyze_modules()
    out = {"environment": env, "modules": mods}
    (AUDIT_DIR / "phase_a_raw.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(f"Analyzed {len(mods)} modules. Environment keys: {list(env.keys())}")
