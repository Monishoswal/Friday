"""
Utility script to bundle Friday's entire source code base into a clean,
structured Markdown document for AI consumption, review, and archival.
"""
import os
import re

root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
artifact_dir = r"C:\Users\Monish\.gemini\antigravity\brain\fe7b4f9c-139b-4208-a138-75b2f67a28bb"
out_doc_path = os.path.join(root_dir, "Documentation", "FRIDAY_COMPLETE_CODEBASE.md")
out_artifact_path = os.path.join(artifact_dir, "FRIDAY_COMPLETE_CODEBASE.md")

categories = {
    "1. Core Dynamic Island UI & Mascot": [
        "App/island.py",
        "App/mascot.py",
        "App/aura.py",
        "App/palette.py",
        "App/aura_demo.py",
        "App/history_view.py"
    ],
    "2. Intent Classification & Assistant Router": [
        "App/assistant_router.py",
        "App/context_tracker.py",
        "App/conversation_memory.py",
        "App/conversation_engine.py",
        "App/groq_client.py",
        "App/llm_router.py"
    ],
    "3. Neural Audio, STT & Voice Cloner": [
        "App/voice_cloner.py",
        "App/tts_engine.py",
        "App/stt_engine.py",
        "App/speech.py",
        "App/wake_word.py",
        "App/sound_controller.py",
        "App/sound.py",
        "App/test_mic.py"
    ],
    "4. Desktop Automation, Vision & OCR": [
        "App/app_brain.py",
        "App/app_launcher.py",
        "App/screen_interactor.py",
        "App/screen.py",
        "App/ocr.py",
        "App/run_ocr_native.ps1",
        "App/window_automator.py",
        "App/app_awareness.py",
        "App/file_finder.py",
        "App/file_transfer.py"
    ],
    "5. Hardware, Battery & System Power": [
        "App/battery_service.py",
        "App/system_power.py",
        "App/spotify_controller.py",
        "App/location_service.py",
        "App/game_detector.py",
        "App/timer.py",
        "App/work_status.py"
    ],
    "6. Remote Telegram Gateway & Extensions": [
        "App/telegram_extensions.py",
        "App/telegram_bridge.py",
        "App/setup_telegram.py"
    ],
    "7. Cache, Memory, Security & Audit": [
        "App/cache_manager.py",
        "App/security.py",
        "App/audit.py",
        "App/permissions.py",
        "App/approvals.py",
        "App/actions.py",
        "App/clipboard_manager.py",
        "App/clipboard_sync.py",
        "App/memory_store.py",
        "App/user_profile.py",
        "App/routines.py",
        "App/bridge.py",
        "App/dispatcher.py",
        "App/task_coordinator.py",
        "App/diagnostics.py",
        "App/startup.py",
        "App/hotkey.py",
        "App/inspector.py",
        "App/mirror_assistant.py",
        "App/notifier.py",
        "App/undo_manager.py",
        "App/watcher.py",
        "App/web_assistant.py"
    ],
    "8. Configuration, Launchers & Controls": [
        "App/config.py",
        "App/config.example.json",
        "App/requirements.txt",
        "Friday Controls/Start_Friday.bat",
        "Friday Controls/Stop_Friday.bat",
        "Friday Controls/Restart_Friday.bat",
        "Friday Controls/Clear_Cache.bat",
        "Utilities/Create_Desktop_Shortcut.bat",
        "Utilities/Install_Startup.bat",
        "Utilities/Remove_Startup.bat",
        "Utilities/Setup_Groq.bat",
        "Utilities/Test_Microphone.bat"
    ]
}


def sanitize(code: str) -> str:
    # Redact actual Telegram Bot tokens or private keys if present
    code = re.sub(r'(\d{8,11}:[A-Za-z0-9_-]{30,45})', '[REDACTED_TELEGRAM_TOKEN]', code)
    code = re.sub(r'(gsk_[A-Za-z0-9_-]{40,})', '[REDACTED_GROQ_KEY]', code)
    return code


def get_lang(file_path: str) -> str:
    if file_path.endswith(".py"):
        return "python"
    elif file_path.endswith(".ps1"):
        return "powershell"
    elif file_path.endswith(".bat"):
        return "batch"
    elif file_path.endswith(".json"):
        return "json"
    return "text"


def run_bundle():
    lines_out = []
    lines_out.append("# FRIDAY AI: COMPLETE SOURCE CODE BASE ARCHIVE")
    lines_out.append("**Generated:** 2026-11-21  ")
    lines_out.append("**Repository:** Friday AI Desktop System  ")
    lines_out.append("**Description:** Complete, consolidated, and unabridged source code for Friday AI, structured for AI context ingestion, engineering reviews, and technical analysis.")
    lines_out.append("\n---\n")

    # Table of Contents
    lines_out.append("## Table of Contents\n")
    for cat_name, file_list in categories.items():
        lines_out.append(f"- **{cat_name}**")
        for f in file_list:
            f_slug = re.sub(r'[^a-zA-Z0-9_-]', '', f.lower().replace('/', '-').replace('\\', '-').replace('.', '-'))
            lines_out.append(f"  - [{f}](#{f_slug})")
    lines_out.append("\n---\n")

    total_files_written = 0
    total_lines_written = 0

    for cat_name, file_list in categories.items():
        lines_out.append(f"## {cat_name}\n")
        for f in file_list:
            full_p = os.path.join(root_dir, f.replace('/', os.sep))
            if not os.path.exists(full_p):
                continue
            try:
                with open(full_p, "r", encoding="utf-8", errors="ignore") as fp:
                    content = fp.read()
                clean_code = sanitize(content)
                code_lines = len(clean_code.splitlines())
                file_sz_kb = round(os.path.getsize(full_p) / 1024, 1)
                lang = get_lang(f)
                f_slug = re.sub(r'[^a-zA-Z0-9_-]', '', f.lower().replace('/', '-').replace('\\', '-').replace('.', '-'))

                lines_out.append(f'<a id="{f_slug}"></a>')
                lines_out.append(f"### File: `{f}`")
                lines_out.append(f"- **Language:** `{lang}` | **Lines:** `{code_lines}` | **Size:** `{file_sz_kb} KB`\n")
                lines_out.append(f"```{lang}")
                lines_out.append(clean_code.rstrip())
                lines_out.append("```\n\n---\n")
                total_files_written += 1
                total_lines_written += code_lines
            except Exception as e:
                lines_out.append(f"*(Error reading {f}: {e})*\n\n---\n")

    full_text = "\n".join(lines_out)

    os.makedirs(os.path.dirname(out_doc_path), exist_ok=True)
    with open(out_doc_path, "w", encoding="utf-8") as fp:
        fp.write(full_text)

    os.makedirs(artifact_dir, exist_ok=True)
    with open(out_artifact_path, "w", encoding="utf-8") as fp:
        fp.write(full_text)

    print("Successfully generated complete codebase archive!")
    print(f"Total files bundled: {total_files_written}")
    print(f"Total lines written: {total_lines_written}")
    print(f"Doc path: {out_doc_path} ({round(os.path.getsize(out_doc_path)/1024, 1)} KB)")
    print(f"Artifact path: {out_artifact_path} ({round(os.path.getsize(out_artifact_path)/1024, 1)} KB)")


if __name__ == "__main__":
    run_bundle()
