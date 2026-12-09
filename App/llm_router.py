"""
Optional Local AI (Ollama) Intent Router for Friday (Milestone M9)
1. Used ONLY when no deterministic rule matches the user prompt.
2. Runs 100% locally via Ollama (http://localhost:11434). Zero cloud models or accounts.
3. Uses llama3.2:3b class model with short keep_alive="5m" to protect RAM on 8 GB laptops.
4. Strictly constrained structured JSON schema: {"intent": "chat|open_app|play_music|timer", "arg": "text"}.
5. Maps parsed intent strictly to existing plan types with existing security tier gates.
6. Never executes raw model text directly.
7. Wrapped in try/except; on any failure, offline status, or timeout, immediately falls back to deterministic reply.
8. Default setting: local_ai_enabled = False.
"""
import time
import json
import requests
import psutil
from typing import Dict, Any, Optional

from config import load_config

try:
    import ollama
    HAS_OLLAMA_LIB = True
except ImportError:
    ollama = None
    HAS_OLLAMA_LIB = False


SYSTEM_INTENT_PROMPT = """You are Friday's desktop intent classifier. Categorize the user request into JSON format:
{"intent": "chat"|"open_app"|"play_music"|"timer"|"whatsapp"|"type_text", "arg": "<extracted argument or reply>"}
Rules:
- For open_app, arg is the application name (e.g. "calculator", "chrome", "notepad").
- For play_music, arg is the music query (e.g. "lofi", "queen", or empty string).
- For timer, arg is the duration (e.g. "10m", "25m", "5 minutes").
- For whatsapp, user wants to type or message in WhatsApp. arg is the message body or contact:message.
- For type_text, user wants to type text into active window. arg is the text to type.
- For chat, arg is a polite, concise Friday response under 25 words addressing BruceB as Sir.
- Return ONLY valid JSON with keys "intent" and "arg". Never output markdown or extra text.
"""

VALID_INTENTS = {"chat", "open_app", "play_music", "timer", "whatsapp", "type_text"}


class LLMRouter:
    """
    Safe, optional local LLM intent classifier fallback using Ollama.
    """

    def __init__(self):
        pass

    def is_enabled(self) -> bool:
        """Checks if local AI fallback is enabled in configuration."""
        cfg = load_config()
        return bool(cfg.get("local_ai_enabled", False))

    def get_model_name(self) -> str:
        """Returns the configured local model name (default llama3.2:3b)."""
        cfg = load_config()
        return cfg.get("local_ai_model", "llama3.2:3b")

    def get_host(self) -> str:
        """Returns the local Ollama server address."""
        cfg = load_config()
        return cfg.get("local_ai_host", "http://localhost:11434")

    def is_server_available(self) -> bool:
        """Fast cached check whether local Ollama server is running (caches offline result 30s)."""
        now = time.monotonic() if hasattr(self, "_avail_cache_t") else 0.0
        import time as _t
        cur = _t.monotonic()
        if cur - getattr(self, "_avail_cache_t", -999.0) < 30.0:
            return bool(getattr(self, "_avail_cache_val", False))
        try:
            host = self.get_host()
            r = requests.get(f"{host}/api/tags", timeout=0.35)
            ok = (r.status_code == 200)
        except Exception:
            ok = False
        self._avail_cache_t = cur
        self._avail_cache_val = ok
        return ok

    def route_unmatched_prompt(self, user_prompt: str) -> Optional[Dict[str, Any]]:
        """
        Attempts to classify an unmatched prompt using local Ollama.
        Returns a validated Friday plan dict, or None if unavailable/failed.
        """
        if not self.is_enabled() or not HAS_OLLAMA_LIB:
            return None

        if not self.is_server_available():
            return None

        clean_text = user_prompt.strip()
        if not clean_text:
            return None

        model_name = self.get_model_name()
        host = self.get_host()

        try:
            client = ollama.Client(host=host)
            response = client.chat(
                model=model_name,
                messages=[
                    {"role": "system", "content": SYSTEM_INTENT_PROMPT},
                    {"role": "user", "content": clean_text}
                ],
                format="json",
                keep_alive="5m",  # Unload from RAM quickly when idle
                options={"temperature": 0.0}
            )

            raw_content = response.get("message", {}).get("content", "")
            if not raw_content:
                return None

            data = json.loads(raw_content)
            intent = str(data.get("intent", "")).strip().lower()
            arg = str(data.get("arg", "")).strip()

            if intent not in VALID_INTENTS:
                return None

            # Map intent safely to standard Friday plan types
            if intent == "open_app" and arg:
                return {
                    "type": "APP_LAUNCH",
                    "app_query": arg,
                    "display_name": arg.title(),
                    "title": f"Opening {arg.title()}",
                    "reply": f"Opening {arg.title()} for you, Sir.",
                    "icon": "🚀",
                    "short_label": f"Open {arg.title()}"
                }
            elif intent == "play_music":
                return {
                    "type": "SPOTIFY_PLAY",
                    "query": arg if arg else None,
                    "title": "Playing Music",
                    "reply": f"Playing {arg or 'music'} on Spotify, Sir.",
                    "icon": "🎵",
                    "short_label": "Playing Music"
                }
            elif intent == "timer" and arg:
                return {
                    "type": "TIMER",
                    "duration_str": arg,
                    "minutes": 10,
                    "total_seconds": 600,
                    "title": f"Focus Timer ({arg})",
                    "reply": f"Setting your focus timer for {arg}, Sir.",
                    "icon": "⏱️",
                    "short_label": f"Timer: {arg}"
                }
            elif intent == "whatsapp":
                contact = "my chats"
                msg_body = arg
                if ":" in arg:
                    parts = arg.split(":", 1)
                    contact = parts[0].strip() or "my chats"
                    msg_body = parts[1].strip()
                return {
                    "type": "WHATSAPP_SEND",
                    "contact": contact,
                    "message": msg_body or "Hello from Friday! Connected and ready to type to your chats, Sir.",
                    "icon": "💬",
                    "title": f"WhatsApp: {contact.title()}",
                    "reply": f"Typing into WhatsApp for you, Sir.",
                    "short_label": f"WhatsApp: {contact[:14].title()}"
                }
            elif intent == "type_text" and arg:
                return {
                    "type": "TYPE_TEXT",
                    "text": arg,
                    "target_app": "active window",
                    "icon": "⌨️",
                    "title": "Type Text",
                    "reply": f"Typing text: '{arg[:32]}', Sir.",
                    "short_label": "Typing Text"
                }
            elif intent == "chat" and arg:
                return {
                    "type": "TALK",
                    "title": "Friday",
                    "reply": arg,
                    "icon": "💬",
                    "short_label": "Chat"
                }

            return None
        except Exception:
            # Clean fallback: never crash or hang Friday if Ollama fails
            return None

    def benchmark_local_ai(self) -> Dict[str, Any]:
        """
        Benchmarks local Ollama performance and resource impact.
        Returns metrics if available or honest offline status.
        """
        proc = psutil.Process()
        ram_before = proc.memory_info().rss / (1024 * 1024)

        if not HAS_OLLAMA_LIB:
            return {
                "status": "unavailable",
                "available": False,
                "reason": "ollama python library not installed"
            }

        if not self.is_server_available():
            return {
                "status": "offline",
                "available": False,
                "reason": f"Ollama daemon not reachable at {self.get_host()}. Friday works 100% offline via deterministic rules.",
                "recommendation": "Run 'ollama serve' and 'ollama pull llama3.2:3b' to enable local AI assistance."
            }

        model_name = self.get_model_name()
        client = ollama.Client(host=self.get_host())

        t0 = time.perf_counter()
        try:
            res = client.chat(
                model=model_name,
                messages=[{"role": "user", "content": "Respond with JSON: {\"intent\": \"chat\", \"arg\": \"Ready\"}"}],
                format="json",
                keep_alive="5m",
                options={"temperature": 0.0}
            )
            elapsed = time.perf_counter() - t0
            ram_after = proc.memory_info().rss / (1024 * 1024)

            eval_count = res.get("eval_count", 1)
            eval_dur_ns = res.get("eval_duration", 1)
            tok_per_sec = (eval_count / (eval_dur_ns / 1e9)) if eval_dur_ns else 0.0

            return {
                "status": "online",
                "available": True,
                "model": model_name,
                "latency_sec": round(elapsed, 3),
                "tokens_per_sec": round(tok_per_sec, 1),
                "ram_delta_mb": round(ram_after - ram_before, 2),
                "sample_reply": res.get("message", {}).get("content", "")
            }
        except Exception as e:
            return {
                "status": "error",
                "available": False,
                "error": str(e)[:80]
            }


# Global singleton
llm_router = LLMRouter()
