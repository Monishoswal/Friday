"""
Work Status Inspector for Friday Desktop AI Assistant
Inspects the live Antigravity transcript, focus timers, and system activities
to report precisely what the user and Friday are currently working on.
"""
import os
import glob
import json
import re
import time
from typing import Dict, Any, Optional

def _find_latest_transcript(base_dir: Optional[str] = None) -> Optional[str]:
    """Finds the most recently modified transcript.jsonl file."""
    if not base_dir:
        base_dir = os.path.expanduser(r"~\.gemini\antigravity\brain")
    pattern = os.path.join(base_dir, "*", ".system_generated", "logs", "transcript.jsonl")
    matches = glob.glob(pattern)
    if not matches:
        return None
    matches.sort(key=lambda p: os.path.getmtime(p), reverse=True)
    return matches[0]

def _clean_user_prompt(content: str) -> str:
    """Extracts a clean, human-readable user prompt string from transcript content."""
    if not content:
        return "New task"
    
    # Strip <USER_REQUEST> if present
    if "<USER_REQUEST>" in content:
        m = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", content, re.DOTALL)
        if m:
            content = m.group(1).strip()
    
    # Remove XML-like tags like <ADDITIONAL_METADATA>...</ADDITIONAL_METADATA> or <CONTEXT_SUMMARY>...</CONTEXT_SUMMARY>
    content = re.sub(r"<CONTEXT_SUMMARY>.*?</CONTEXT_SUMMARY>", "", content, flags=re.DOTALL)
    content = re.sub(r"<ADDITIONAL_METADATA>.*?</ADDITIONAL_METADATA>", "", content, flags=re.DOTALL)
    content = re.sub(r"<[^>]+>", "", content).strip()
    
    # Clean up whitespace
    lines = [line.strip() for line in content.splitlines() if line.strip()]
    cleaned = " ".join(lines)
    
    # Limit length so spoken output is natural and doesn't drag on
    if len(cleaned) > 110:
        cleaned = cleaned[:107] + "..."
    return cleaned

def get_exact_work_status() -> Dict[str, Any]:
    """
    Inspects live Antigravity transcripts and timer status to produce an exact report
    of what the workstation & agent are working on.
    """
    transcript_path = _find_latest_transcript()
    last_user_prompt = "Desktop Standby"
    current_action = "standing by for commands"
    is_active = False
    
    if transcript_path and os.path.exists(transcript_path):
        try:
            mtime = os.path.getmtime(transcript_path)
            now = time.time()
            time_since_touch = now - mtime
            
            with open(transcript_path, "r", encoding="utf-8", errors="replace") as f:
                lines = f.readlines()
            
            entries = []
            for line in lines[-50:]:  # Inspect last 50 entries
                line = line.strip()
                if line:
                    try:
                        entries.append(json.loads(line))
                    except Exception:
                        pass
            
            # 1. Extract latest user prompt by scanning backwards
            for line in reversed(lines):
                line = line.strip()
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                    if ev.get("type") == "USER_INPUT":
                        last_user_prompt = _clean_user_prompt(ev.get("content", ""))
                        break
                except Exception:
                    pass
            
            # 2. Extract current action and determine activity
            if entries:
                last_ev = entries[-1]
                ev_type = last_ev.get("type", "")
                status = last_ev.get("status", "")
                tool_calls = last_ev.get("tool_calls", [])
                thinking = last_ev.get("thinking", "")
                content = last_ev.get("content", "")
                
                # Check for active tool execution
                if tool_calls:
                    tc = tool_calls[0]
                    t_name = tc.get("name", "tool")
                    args = tc.get("args", {})
                    if isinstance(args, dict) and "toolSummary" in args:
                        current_action = f"executing '{str(args['toolSummary']).strip(chr(34)).strip(chr(39))}'"
                    elif t_name == "edit_file" and isinstance(args, dict) and "Path" in args:
                        current_action = f"editing '{os.path.basename(str(args['Path']))}'"
                    elif t_name == "write_file" and isinstance(args, dict) and "Path" in args:
                        current_action = f"writing '{os.path.basename(str(args['Path']))}'"
                    elif t_name == "read_file" and isinstance(args, dict) and "Path" in args:
                        current_action = f"inspecting '{os.path.basename(str(args['Path']))}'"
                    elif t_name == "run_command" and isinstance(args, dict) and "CommandLine" in args:
                        cmd = str(args["CommandLine"])[:28]
                        current_action = f"running shell command '{cmd}'"
                    else:
                        current_action = f"executing {t_name}"
                    is_active = True
                elif ev_type == "GENERIC":
                    # Recent tool output received, agent planning next move
                    current_action = "processing action results"
                    is_active = True
                elif ev_type == "PLANNER_RESPONSE":
                    if thinking and not content:
                        current_action = "analyzing context & formulating next steps"
                        is_active = True
                    elif content or status == "DONE":
                        if time_since_touch < 45:
                            current_action = "finalizing changes & delivering results"
                            is_active = True
                        else:
                            current_action = "completed successfully; standing by"
                            is_active = False
                elif ev_type == "USER_INPUT":
                    current_action = "receiving prompt & preparing execution"
                    is_active = True
        except Exception:
            pass

    # 3. Check Focus Timer
    timer_str = None
    try:
        from timer import focus_timer, format_duration
        if focus_timer.is_running:
            rem = max(0, focus_timer.remaining_seconds)
            timer_str = f"{format_duration(rem)} remaining on your focus timer"
    except Exception:
        pass

    # 4. Synthesize conversational speech / reply
    # Strict rule: Use 'Sir', never 'BruceB'
    if is_active:
        reply = f"Right now, we are working on: '{last_user_prompt}'. Antigravity is currently {current_action}, Sir."
        if timer_str:
            reply += f" Also, you have {timer_str}."
    else:
        if last_user_prompt and last_user_prompt != "Desktop Standby":
            reply = f"Our latest task was: '{last_user_prompt}'. Everything has been completed, Sir. I am currently standing by for your next instruction."
            if timer_str:
                reply += f" Additionally, you have {timer_str}."
        else:
            reply = "We are currently standing by at the desktop with no active background tasks, Sir. Ready whenever you need me!"
            if timer_str:
                reply += f" You have {timer_str}."

    return {
        "prompt": last_user_prompt,
        "action": current_action,
        "is_active": is_active,
        "timer_str": timer_str,
        "reply": reply,
        "title": "Current Work Status",
        "short_label": "Working on Task" if is_active else "Standing By, Sir"
    }
