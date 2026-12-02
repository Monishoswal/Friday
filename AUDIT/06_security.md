# Phase G — Security & Privacy Review (`AUDIT/06_security.md`)

Consolidated from Phases B, D9, D10, D11, and E, ranked by real-world risk for a single-user personal Windows setup.

## 1. Risk-Ranked Findings Summary

| Rank | Severity | Area | Verified Evidence | Impact & Mitigation |
|---:|---|---|---|---|
| 1 | **S0** | Audit Log Integrity (`App/audit.py`) | `audit_logger.verify_chain()` failed on live log: `Broken chain at line 189: expected prev_hash b2273444..., found 13067fae...` (Phase D9-001) | Tamper-evident chain is broken mid-log (likely concurrent writes or truncation); add file-lock/atomic append or daily rotation with root anchor. |
| 2 | **S1** | Clipboard Privacy (`App/clipboard_manager.py`) | `has_sensitive_filter=False` (Phase D8-002); `clipboard_history_limit=20`, `clipboard_history_expiry_days=7` (`App/config.py`) | Passwords, OTPs, API keys, and card numbers copied to Windows clipboard are stored in plain history; add regex exclusion for secrets/OTPs. |
| 3 | **S1** | Subprocess / Shell Injection Surface (Phase B) | 6 Bandit HIGH findings: `mirror_assistant.py:73`, `setup_telegram.py:68`, `telegram_bridge.py:905` (`shell=True`); `spotify_controller.py:147,184` (`os.system`); `voice_cloner.py:340` (`md5`) | Replace `shell=True` / `os.system` with argument-list `subprocess.run([...], shell=False)` (Note: `telegram_bridge.py` is report-only per Rule 5). |
| 4 | **S1** | Router Negative False Positives (`App/assistant_router.py`) | `"go to hell Friday"` & `"shutdown is a Windows command"` → `FRIDAY_SHUTDOWN`; `"maximize your potential"` → `WINDOW_STATE` (Phase D1) | Unintended shutdown/sleep/window actions from casual speech; tighten verb+target guards & negation checks. |
| 5 | **S2** | Plaintext Local Secrets (`App/config.json`) | Redacted secret scan found `tg_token` (`App/config.json:11`) and `groq_key` (`App/config.json:62`); `0` real secrets in `App/*.py`, `Cache/`, or `installer/` | `config.json` is gitignored, but stored plaintext on disk; optional DPAPI (`CryptProtectData`) encryption at rest would protect against local disk read. |
| 6 | **S2** | Prompt Injection via OCR / Clipboard / Docs | `assistant_router` + `groq_client` pass screen OCR / user text to LLM | Keep strict action whitelisting in `dispatcher.py` / `permissions.py` so LLM text never directly executes shell commands. |

## 2. Threat Model Scenarios (Single-User Personal Setup)

1. **Phone or Telegram Account Compromised:**
   - Attacker can issue Tier 0/1 commands and `/stream` (live desktop view + mouse/keyboard) until `telegram_allowed_user_id` is revoked or `/lockbot` / PIN lockout triggers. Tier 2 actions require the 6–32 char PIN (`pin_max_attempts`, `pin_lockout_minutes`).
2. **Telegram Bot Token Leaks:**
   - Anyone with the token could poll `getUpdates` (`409 Conflict` observed in `telegram_bridge.py:419`) or message the owner's chat, **but** `telegram_bridge.py:610` silently drops any `user_id != allowed_user_id`. Rotate token via `@BotFather` if leaked.
3. **Someone Sits at the Unlocked Laptop:**
   - Can read `App/config.json` (plaintext Groq key & Telegram token), `Cache/` clipboard history, and trigger desktop commands unless Windows lock or Friday Face Lock (`face_security.py`) is active.
4. **Malicious Web Page / Document / Screen Text (Prompt Injection):**
   - Text read via `/readscreen` or `/vision` goes to OCR/Groq. Because `dispatcher.py` routes actions through explicit `permissions.py` and `approvals.py` rather than `eval()`/`exec()` (0 `eval`/`exec` calls verified in Phase B), raw LLM text cannot run arbitrary shell code.

## 3. Data Flow & Retention

| Data Type | Where It Goes | Retention / Cleanup |
|---|---|---|
| **Voice / Text Prompts** | `api.groq.com` (if Groq enabled), or local `localhost:11434` (Ollama) | Recent 4 turns in `conversation_memory` (`groq_client.py:150`) |
| **Telegram Commands & Screenshots** | `api.telegram.org` (HTTPS) | `screen.py` temp screenshots cleaned after send (`telegram_bridge.py:740`), check `Cache/` |
| **Live Screen Stream (`/stream`)** | Local LAN + Cloudflare Tunnel (`trycloudflare.com`, token-gated) | Ephemeral JPEG frames in memory |
| **GPS / Location** | `nominatim.openstreetmap.org` (reverse geocode) + local cache (`location_service.py`) | Stored locally until overwritten/cleared |
| **Clipboard History** | Local `Cache/` (`clipboard_manager.py`) | `clipboard_history_limit: 20`, `clipboard_history_expiry_days: 7` (`App/config.py`) |
| **Audio / Wake Word / Face Lock** | **100% Local** (`faster-whisper`, `openWakeWord`, `Kokoro`, `OpenCV LBPH`) | Never sent to cloud |
