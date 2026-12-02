import ast
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TESTS_DIR = ROOT / "tests"
OUT_JSON = ROOT / "AUDIT" / "static" / "test_quality.json"

report = {
    "total_test_files": 0,
    "total_test_functions": 0,
    "no_assert_tests": [],
    "mock_heavy_files": [],
    "real_path_or_network_refs": [],
}

for p in sorted(TESTS_DIR.glob("test_*.py")):
    report["total_test_files"] += 1
    text = p.read_text(encoding="utf-8", errors="replace")
    rel = f"tests/{p.name}"
    try:
        tree = ast.parse(text, filename=str(p))
    except SyntaxError:
        continue

    mock_count = len(re.findall(r"\b(MagicMock|Mock|patch|monkeypatch)\b", text))
    if mock_count > 0:
        report["mock_heavy_files"].append({"file": rel, "mock_refs": mock_count})

    for idx, line in enumerate(text.splitlines(), 1):
        if re.search(r"C:\\\\Users\\\\Monish|C:/Users/Monish|api\.telegram\.org|api\.groq\.com", line, re.IGNORECASE):
            report["real_path_or_network_refs"].append(f"{rel}:{idx}: {line.strip()[:90]}")

    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test_"):
            report["total_test_functions"] += 1
            has_assert = False
            for sub in ast.walk(node):
                if isinstance(sub, ast.Assert):
                    has_assert = True
                    break
                if isinstance(sub, ast.Attribute) and (sub.attr.startswith("assert") or sub.attr == "raises"):
                    has_assert = True
                    break
            if not has_assert:
                report["no_assert_tests"].append(f"{rel}:{node.lineno}: {node.name}")

OUT_JSON.write_text(json.dumps(report, indent=2), encoding="utf-8")
print(
    f"Files: {report['total_test_files']}, Test fns: {report['total_test_functions']}, "
    f"No-assert tests: {len(report['no_assert_tests'])}, "
    f"Mock files: {len(report['mock_heavy_files'])}, "
    f"Real path/net refs: {len(report['real_path_or_network_refs'])}"
)
