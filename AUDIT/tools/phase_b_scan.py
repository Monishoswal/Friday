import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "App"
OUT_JSON = ROOT / "AUDIT" / "static" / "ast_scan.json"

results = {
    "long_functions_gt_150": [],
    "bare_excepts": [],
    "silent_except_pass": [],
    "shell_true_or_os_system": [],
    "eval_exec": [],
    "hardcoded_paths_or_users": [],
    "requests_without_timeout": [],
    "island_time_sleep": [],
    "todo_fixme_hack": [],
}

for p in sorted(APP_DIR.glob("*.py")):
    text = p.read_text(encoding="utf-8", errors="replace")
    lines = text.splitlines()
    rel = f"App/{p.name}"

    try:
        tree = ast.parse(text, filename=str(p))
    except SyntaxError as e:
        results["syntax_errors"] = results.get("syntax_errors", []) + [f"{rel}:{e.lineno}: {e.msg}"]
        continue

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            end = getattr(node, "end_lineno", node.lineno)
            length = end - node.lineno + 1
            if length > 150:
                results["long_functions_gt_150"].append({
                    "file": rel,
                    "function": node.name,
                    "start": node.lineno,
                    "end": end,
                    "lines": length,
                })

        elif isinstance(node, ast.ExceptHandler):
            is_bare = node.type is None
            is_pass = len(node.body) == 1 and isinstance(node.body[0], ast.Pass)
            if is_bare:
                results["bare_excepts"].append(f"{rel}:{node.lineno}")
            if is_pass:
                results["silent_except_pass"].append(f"{rel}:{node.lineno}")

        elif isinstance(node, ast.Call):
            fn_name = ""
            if isinstance(node.func, ast.Name):
                fn_name = node.func.id
            elif isinstance(node.func, ast.Attribute):
                val = node.func.value.id if isinstance(node.func.value, ast.Name) else ""
                fn_name = f"{val}.{node.func.attr}" if val else node.func.attr

            if fn_name in ("eval", "exec"):
                results["eval_exec"].append(f"{rel}:{node.lineno}: {fn_name}()")
            if fn_name == "os.system":
                results["shell_true_or_os_system"].append(f"{rel}:{node.lineno}: os.system()")
            for kw in node.keywords:
                if kw.arg == "shell" and isinstance(kw.value, ast.Constant) and kw.value.value is True:
                    results["shell_true_or_os_system"].append(f"{rel}:{node.lineno}: {fn_name}(..., shell=True)")

            if fn_name in ("requests.get", "requests.post", "requests.put", "requests.delete", "requests.request", "session.get", "session.post"):
                has_timeout = any(kw.arg == "timeout" for kw in node.keywords)
                if not has_timeout:
                    results["requests_without_timeout"].append(f"{rel}:{node.lineno}: {fn_name}")

    for idx, line in enumerate(lines, 1):
        if re.search(r"C:\\\\Users\\\\Monish|C:/Users/Monish", line, re.IGNORECASE):
            results["hardcoded_paths_or_users"].append(f"{rel}:{idx}: {line.strip()[:90]}")
        if p.name == "island.py" and "time.sleep(" in line:
            results["island_time_sleep"].append(f"{rel}:{idx}: {line.strip()[:90]}")
        if re.search(r"\b(TODO|FIXME|HACK)\b", line):
            results["todo_fixme_hack"].append(f"{rel}:{idx}: {line.strip()[:90]}")

results["long_functions_gt_150"].sort(key=lambda x: x["lines"], reverse=True)
OUT_JSON.write_text(json.dumps(results, indent=2), encoding="utf-8")
print(
    f"Long fns (>150L): {len(results['long_functions_gt_150'])}, "
    f"bare except: {len(results['bare_excepts'])}, "
    f"silent pass: {len(results['silent_except_pass'])}, "
    f"shell/os.system: {len(results['shell_true_or_os_system'])}, "
    f"eval/exec: {len(results['eval_exec'])}, "
    f"requests no timeout: {len(results['requests_without_timeout'])}, "
    f"island time.sleep: {len(results['island_time_sleep'])}"
)
