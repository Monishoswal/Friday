import json
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATIC = ROOT / "AUDIT" / "static"
OUT_MD = ROOT / "AUDIT" / "01_static_findings.md"


def read_any(path: Path) -> str:
    if not path.exists():
        return ""
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")):
        return raw.decode("utf-16", errors="replace")
    return raw.decode("utf-8-sig", errors="replace")


ast_data = json.loads((STATIC / "ast_scan.json").read_text(encoding="utf-8"))
ruff_text = read_any(STATIC / "ruff.txt")
bandit_text = read_any(STATIC / "bandit.txt")
radon_text = read_any(STATIC / "radon_cc.txt")
vulture_text = read_any(STATIC / "vulture.txt")
pip_audit_text = read_any(STATIC / "pip_audit.txt")

# Summarize Ruff by rule code
ruff_codes = Counter(re.findall(r"\b([A-Z]+\d+)\b", ruff_text))
# Summarize Bandit by severity/confidence & issue id
bandit_issues = re.findall(r">> Issue: \[([^\]]+)\] (.+)", bandit_text)
bandit_sev = re.findall(r"Severity:\s*(\w+)\s+Confidence:\s*(\w+)", bandit_text)
bandit_locs = re.findall(r"Location:\s*(.+)", bandit_text)

radon_lines = [l.strip() for l in radon_text.splitlines() if re.match(r"\s*[MFC]\s+\d+:", l)]
vulture_lines = [l.strip() for l in vulture_text.splitlines() if l.strip()]
pip_lines = [l.strip() for l in pip_audit_text.splitlines() if l.strip()]

lines = [
    "# Phase B — Static Analysis Findings (`AUDIT/01_static_findings.md`)",
    "",
    "Raw tool outputs saved in `AUDIT/static/` (`compileall.txt`, `ruff.txt`, `bandit.txt`, `radon_cc.txt`, `vulture.txt`, `pip_audit.txt`, `ast_scan.json`).",
    "Audit tools installed in `.venv_audit`: `vulture`, `ruff`, `bandit`, `pip-audit`, `radon`.",
    "",
    "## 1. Syntax & Bytecode (`python -m compileall App`)",
    "- **Result:** 0 syntax errors across all 73 modules in `App/`.",
    "",
    "## 2. Ruff Summary (`ruff check App`)",
    f"- **Total diagnostic lines:** {len([l for l in ruff_text.splitlines() if l.strip()])}",
    "- **Top rule codes:** " + ", ".join(f"`{k}` ({v})" for k, v in ruff_codes.most_common(12)),
    "",
    "## 3. Bandit Security Scan (`bandit -r App`)",
    f"- **Total findings:** {len(bandit_issues)}",
]

sev_counts = Counter(s for s, _ in bandit_sev)
lines.append("- **By severity:** " + ", ".join(f"{k}: {v}" for k, v in sev_counts.items()))
lines.append("")
lines.append("| Issue | Severity/Confidence | Location |")
lines.append("|---|---|---|")
for idx, ((code_desc, title), (sev, conf)) in enumerate(zip(bandit_issues, bandit_sev)):
    if sev in ("HIGH", "MEDIUM") or idx < 25:
        loc = bandit_locs[idx] if idx < len(bandit_locs) else "—"
        lines.append(f"| `{code_desc}` {title.strip()} | {sev}/{conf} | `{loc.strip()}` |")
    if idx >= 40 and sev == "LOW":
        break

lines += [
    "",
    "## 4. `pip-audit` (Vulnerable Dependencies)",
    "```",
    *pip_lines[:35],
    "```",
    "",
    "## 5. Complexity Hotspots (`radon cc -s -a App -n D`, Rank D/E/F)",
    f"- **Functions above Rank C (CC > 20):** {len(radon_lines)}",
    "",
    "| Block | Complexity |",
    "|---|---|",
]
for rl in radon_lines[:30]:
    lines.append(f"| `{rl}` | > 20 |")

lines += [
    "",
    "## 6. Functions Longer Than 150 Lines (AST Scan) + Safe-Split Suggestions",
    f"- **Count:** {len(ast_data['long_functions_gt_150'])}",
    "",
    "| File | Function | Lines | Span | Safe-Split Suggestion |",
    "|---|---|---:|---|---|",
]
for fn in ast_data["long_functions_gt_150"]:
    lines.append(
        f"| `{fn['file']}` | `{fn['function']}` | {fn['lines']} | L{fn['start']}-L{fn['end']} | Extract cohesive sub-handlers by command/stage into private helper methods |"
    )

lines += [
    "",
    "## 7. Manual / AST Pattern Findings",
    f"- **Bare `except:`:** {len(ast_data['bare_excepts'])}",
    f"- **Silent `except ...: pass`:** {len(ast_data['silent_except_pass'])} (hides errors across modules)",
    f"- **`eval`/`exec`:** {len(ast_data['eval_exec'])}",
    f"- **`requests` calls without `timeout=`:** {len(ast_data['requests_without_timeout'])}",
    f"- **`shell=True` or `os.system`:** {len(ast_data['shell_true_or_os_system'])}",
    *(f"  - `{x}`" for x in ast_data["shell_true_or_os_system"]),
    f"- **`time.sleep` in `App/island.py`:** {len(ast_data['island_time_sleep'])}",
    *(f"  - `{x}`" for x in ast_data["island_time_sleep"]),
    f"- **Hardcoded `C:\\Users\\Monish` paths in `App/`:** {len(ast_data['hardcoded_paths_or_users'])}",
    *(f"  - `{x}`" for x in ast_data["hardcoded_paths_or_users"][:15]),
    f"- **`TODO`/`FIXME`/`HACK` comments:** {len(ast_data['todo_fixme_hack'])}",
    *(f"  - `{x}`" for x in ast_data["todo_fixme_hack"][:15]),
    "",
    "## 8. Dead Code (`vulture App --min-confidence 80`)",
    f"- **Items flagged:** {len(vulture_lines)} (verify before deleting; see `AUDIT/static/vulture.txt`).",
]

OUT_MD.write_text("\n".join(lines), encoding="utf-8")
print(f"Wrote {OUT_MD} ({len(lines)} lines)")
