"""
Voice Notes & Meeting Recorder for Friday AI (App/voice_notes.py)
- Quick voice/text notes saved to App/voice_notes.json
- Meeting audio capture (via sounddevice) + Whisper transcription + bullet-point summary
- Optional forwarding of summarized notes to Telegram or Gmail
"""
from __future__ import annotations

import datetime
import json
import os
import re
import threading
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

import numpy as np

APP_DIR = os.path.dirname(os.path.abspath(__file__))
VOICE_NOTES_PATH = os.path.join(APP_DIR, "voice_notes.json")


def _extractive_bullets(text: str, max_bullets: int = 5) -> List[str]:
    parts = [p.strip() for p in re.split(r"[.!?\n]+", text or "") if len(p.strip()) >= 6]
    if not parts:
        return [text.strip()] if (text or "").strip() else []
    return parts[:max_bullets]


def summarize_meeting_transcript(transcript: str, title: str = "Meeting Notes") -> Tuple[str, List[str]]:
    """Summarizes a transcript into crisp bullet points using Groq LLM with extractive fallback."""
    clean = (transcript or "").strip()
    if not clean:
        return "No speech detected in the recording.", []

    try:
        from groq_client import groq_client
        prompt = (
            f"Summarize the following transcript titled '{title}' into 3 to 5 concise bullet points "
            f"(action items, key decisions, and deadlines). Keep each bullet under 18 words.\n\n{clean[:4000]}"
        )
        reply = groq_client.chat(prompt)
        if reply and reply.strip():
            bullets = [
                re.sub(r"^[-*•\d.)\s]+", "", line).strip()
                for line in reply.splitlines()
                if line.strip()
            ]
            bullets = [b for b in bullets if b][:6]
            if bullets:
                formatted = "\n".join(f"• {b}" for b in bullets)
                return formatted, bullets
    except Exception:
        pass

    bullets = _extractive_bullets(clean, max_bullets=5)
    formatted = "\n".join(f"• {b}" for b in bullets)
    return formatted, bullets


class VoiceNotesManager:
    """Manages persisted notes and Whisper-backed meeting recordings."""

    def __init__(self, store_path: str = VOICE_NOTES_PATH):
        self.store_path = store_path
        self._lock = threading.Lock()
        self._recording = False

    def _load(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.store_path):
            return []
        try:
            with open(self.store_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save(self, notes: List[Dict[str, Any]]) -> None:
        with open(self.store_path, "w", encoding="utf-8") as f:
            json.dump(notes, f, indent=2)

    def take_note(self, text: str, title: str = "Quick Note", bullets: Optional[List[str]] = None) -> Dict[str, Any]:
        clean = (text or "").strip()
        b_list = bullets if bullets is not None else _extractive_bullets(clean, max_bullets=5)
        entry = {
            "id": str(uuid.uuid4())[:8],
            "title": (title or "Quick Note").strip(),
            "text": clean,
            "bullets": b_list,
            "created_at": datetime.datetime.now().isoformat(timespec="seconds"),
        }
        with self._lock:
            notes = self._load()
            notes.append(entry)
            self._save(notes[-200:])
        return entry

    def list_notes(self, limit: int = 5) -> List[Dict[str, Any]]:
        with self._lock:
            notes = self._load()
        return list(reversed(notes[-max(1, limit):]))

    def format_notes(self, limit: int = 5) -> str:
        notes = self.list_notes(limit=limit)
        if not notes:
            return "No saved voice notes yet, Sir."
        lines = [f"Recent Voice Notes ({len(notes)}):"]
        for n in notes:
            lines.append(f"- [{n.get('created_at', '')[:16]}] {n.get('title', 'Note')}: {n.get('text', '')[:90]}")
        return "\n".join(lines)

    def record_and_summarize_async(
        self,
        duration_sec: int = 20,
        title: str = "Meeting Summary",
        on_done: Optional[Callable[[bool, str, Optional[Dict[str, Any]]], None]] = None,
        send_to_telegram: bool = False,
        send_to_email: str = "",
    ) -> None:
        """Captures mic audio for duration_sec, transcribes with Whisper, summarizes, saves, and optionally forwards."""
        if self._recording:
            if on_done:
                on_done(False, "A meeting recording is already in progress, Sir.", None)
            return

        def _worker():
            self._recording = True
            try:
                from speech import sd, SAMPLE_RATE
                from stt_engine import stt_engine

                if sd is None:
                    if on_done:
                        on_done(False, "Audio capture unavailable on this device, Sir.", None)
                    return

                dur = max(3, min(300, int(duration_sec)))
                frames = int(dur * SAMPLE_RATE)
                rec = sd.rec(frames, samplerate=SAMPLE_RATE, channels=1, dtype="float32")
                sd.wait()
                audio = np.squeeze(rec).astype(np.float32)

                transcript = ""
                if stt_engine and getattr(stt_engine, "transcribe", None):
                    transcript = stt_engine.transcribe(audio, SAMPLE_RATE) or ""

                if not transcript.strip():
                    if on_done:
                        on_done(False, "No clear speech was captured during the meeting recording, Sir.", None)
                    return

                summary_str, bullets = summarize_meeting_transcript(transcript, title=title)
                note = self.take_note(transcript, title=title, bullets=bullets)

                if send_to_telegram:
                    try:
                        from telegram_bridge import telegram_bridge
                        if telegram_bridge and getattr(telegram_bridge, "allowed_user_id", ""):
                            telegram_bridge.send_message(
                                telegram_bridge.allowed_user_id,
                                f"📝 <b>{title}</b>\n\n{summary_str}",
                                parse_mode="HTML",
                            )
                    except Exception:
                        pass

                if send_to_email:
                    try:
                        from email_brief import send_email_smtp
                        send_email_smtp(send_to_email, f"Friday {title}", summary_str)
                    except Exception:
                        pass

                if on_done:
                    on_done(True, f"{title}:\n{summary_str}", note)
            except Exception as e:
                if on_done:
                    on_done(False, f"Meeting recording failed: {e}", None)
            finally:
                self._recording = False

        threading.Thread(target=_worker, daemon=True, name="VoiceNoteRecorder").start()


voice_notes_manager = VoiceNotesManager()
