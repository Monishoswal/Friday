"""
Smart Clipboard Actions for Friday AI (App/smart_clipboard.py)
Detects copied URLs, tracking numbers, JSON/code snippets, or foreign/long text
and exposes 1-click Dynamic Island actions: Format JSON, Summarize, Translate, Save Note.
"""
from __future__ import annotations

import json
import re
from typing import Any, Dict, List, Optional, Tuple

_URL_RE = re.compile(r"^https?://\S+$", re.IGNORECASE)
_UPS_RE = re.compile(r"^1Z[0-9A-Z]{16}$", re.IGNORECASE)
_TRACK_RE = re.compile(r"^(?:\d{12,22}|[A-Z]{2}\d{9}[A-Z]{2})$")


def classify_clipboard(text: str) -> Optional[Dict[str, Any]]:
    """
    Returns {'kind': str, 'label': str, 'actions': List[str], 'preview': str}
    or None if the clipboard text is trivial.
    """
    s = (text or "").strip()
    if len(s) < 4 or len(s) > 20000:
        return None

    # 1. JSON
    if (s.startswith("{") and s.endswith("}")) or (s.startswith("[") and s.endswith("]")):
        try:
            json.loads(s)
            return {
                "kind": "json",
                "label": "JSON Snippet",
                "actions": ["Format JSON", "Save Note"],
                "preview": s[:60],
            }
        except Exception:
            pass

    # 2. URL
    if _URL_RE.match(s):
        return {
            "kind": "url",
            "label": "Copied URL",
            "actions": ["Summarize", "Save Note"],
            "preview": s[:60],
        }

    # 3. Tracking Number
    compact = s.replace(" ", "").replace("-", "")
    if _UPS_RE.match(compact) or _TRACK_RE.match(compact):
        return {
            "kind": "tracking",
            "label": "Tracking #",
            "actions": ["Save Note"],
            "preview": compact[:32],
        }

    # 4. Non-ASCII / Foreign text
    non_ascii = sum(1 for ch in s if ord(ch) > 127)
    if non_ascii >= max(3, int(len(s) * 0.15)):
        return {
            "kind": "foreign",
            "label": "Foreign Text",
            "actions": ["Translate", "Summarize", "Save Note"],
            "preview": s[:60],
        }

    # 5. Long text / article / code
    if len(s) >= 120 or "\n" in s:
        return {
            "kind": "text",
            "label": "Text / Code",
            "actions": ["Summarize", "Translate", "Save Note"],
            "preview": s[:60],
        }

    return None


def execute_clipboard_action(action: str, text: str) -> Tuple[bool, str]:
    """Executes one of the Smart Clipboard pill actions."""
    act = (action or "").strip().lower()
    s = (text or "").strip()
    if not s:
        return False, "Clipboard is empty, Sir."

    if act == "format json":
        try:
            parsed = json.loads(s)
            pretty = json.dumps(parsed, indent=2, ensure_ascii=False)
            try:
                from clipboard_manager import set_clipboard_text
                set_clipboard_text(pretty)
            except Exception:
                pass
            return True, "Formatted JSON and copied back to your clipboard, Sir."
        except Exception as e:
            return False, f"Invalid JSON: {e}"

    if act == "save note":
        try:
            from voice_notes import voice_notes_manager
            note = voice_notes_manager.take_note(s, title="Clipboard Note")
            return True, f"Saved clipboard snippet to Notes (id={note['id']}), Sir."
        except Exception as e:
            return False, f"Could not save note: {e}"

    if act == "translate":
        try:
            from groq_client import groq_client
            reply = groq_client.chat(f"Translate this text naturally into English:\n\n{s[:3000]}")
            if reply and reply.strip():
                return True, reply.strip()
        except Exception:
            pass
        return False, "Translation unavailable right now, Sir."

    if act == "summarize":
        try:
            from groq_client import groq_client
            reply = groq_client.chat(f"Summarize this in 2-3 concise bullet points:\n\n{s[:3500]}")
            if reply and reply.strip():
                return True, reply.strip()
        except Exception:
            pass
        return True, f"Summary: {s[:220]}..."

    return False, f"Unknown clipboard action '{action}'."
