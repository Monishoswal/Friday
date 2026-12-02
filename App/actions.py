"""
Action Dispatcher & Approval Controller
Handles sending user prompts and recording inline tool approvals/denials.
"""
import os
import json
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPTS_FILE = os.path.join(BASE_DIR, "pending_prompts.jsonl")
APPROVALS_FILE = os.path.join(BASE_DIR, "approvals.jsonl")

def dispatch_prompt(text: str, copy_to_clipboard_fn=None):
    text = text.strip()
    if not text:
        return False
    
    entry = {
        "timestamp": time.time(),
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "prompt": text
    }
    
    try:
        with open(PROMPTS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception as e:
        print(f"Failed to record prompt: {e}")

    # Copy to clipboard for instant pasting into Antigravity / IDE
    if copy_to_clipboard_fn:
        try:
            copy_to_clipboard_fn(text)
        except Exception:
            pass

    return True

def record_approval(action_id: str, tool_name: str, detail: str, decision: str):
    entry = {
        "timestamp": time.time(),
        "date": time.strftime("%Y-%m-%d %H:%M:%S"),
        "action_id": action_id,
        "tool_name": tool_name,
        "detail": detail,
        "decision": decision  # 'ALLOW' or 'DENY'
    }
    try:
        with open(APPROVALS_FILE, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception as e:
        print(f"Failed to record approval: {e}")
    return entry
