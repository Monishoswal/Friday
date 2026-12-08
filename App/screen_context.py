"""
Screen-Context Assistant for Friday AI (App/screen_context.py)
Captures the active window + OCR text and explains errors, summarizes articles/PDFs,
or drafts replies to whatever chat/email is currently on screen.
"""
from __future__ import annotations

import os
import sys
from typing import Any, Dict, Tuple


def get_active_window_title() -> str:
    if sys.platform != "win32":
        return ""
    try:
        import win32gui
        hwnd = win32gui.GetForegroundWindow()
        return win32gui.GetWindowText(hwnd) or ""
    except Exception:
        return ""


def _capture_and_ocr() -> Tuple[str, str]:
    """Returns (active_window_title, extracted_ocr_text)."""
    title = get_active_window_title()
    ocr_text = ""
    try:
        from screen import take_screenshot
        from ocr import extract_text_from_image
        img_path = take_screenshot()
        if img_path and os.path.exists(img_path):
            ocr_text = (extract_text_from_image(img_path) or "").strip()
            try:
                os.remove(img_path)
            except Exception:
                pass
    except Exception:
        pass
    return title, ocr_text


def analyze_active_screen(
    question: str = "",
    mode: str = "auto",
    ocr_override: Optional[str] = None,
    title_override: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Analyzes the current screen (active window title + OCR) and returns
    {'ok': bool, 'mode': str, 'window': str, 'reply': str}.
    mode: 'auto' | 'explain' | 'summarize' | 'reply'
    """
    title = title_override if title_override is not None else get_active_window_title()
    if ocr_override is not None:
        ocr_text = ocr_override.strip()
    else:
        captured_title, ocr_text = _capture_and_ocr()
        title = title or captured_title

    if not ocr_text and not title:
        return {
            "ok": False,
            "mode": mode,
            "window": "",
            "reply": "I couldn't read any text from your active screen, Sir.",
        }

    q_low = (question or "").lower()
    eff_mode = mode
    if eff_mode == "auto":
        if any(k in q_low for k in ("reply", "respond", "answer this", "draft")):
            eff_mode = "reply"
        elif any(k in q_low for k in ("summarize", "summary", "tldr")):
            eff_mode = "summarize"
        elif any(k in q_low or k in ocr_text.lower() for k in ("error", "exception", "traceback", "failed")):
            eff_mode = "explain"
        else:
            eff_mode = "summarize"

    if eff_mode == "reply":
        instruction = "Draft a polite, ready-to-send reply to the message/email shown on screen."
    elif eff_mode == "explain":
        instruction = "Explain the error or technical issue shown on screen and give the exact fix in 2-4 concise bullets."
    else:
        instruction = "Summarize what is on the user's screen clearly and concisely."

    if question:
        instruction += f" User question: {question}"

    try:
        from groq_client import groq_client
        prompt = (
            f"Active Window: {title or 'Unknown'}\n"
            f"Task: {instruction}\n\n"
            f"Screen Text (OCR):\n{ocr_text[:4500]}"
        )
        reply = groq_client.chat(prompt)
        if reply and reply.strip():
            return {"ok": True, "mode": eff_mode, "window": title, "reply": reply.strip()}
    except Exception:
        pass

    snippet = ocr_text[:320].replace("\n", " ").strip()
    fallback = f"Active window: {title or 'Desktop'}. Screen text: {snippet}" if snippet else f"Active window: {title}."
    return {"ok": True, "mode": eff_mode, "window": title, "reply": fallback}
