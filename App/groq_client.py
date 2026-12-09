"""
High-Speed Cloud AI Engine for Friday (Groq API Integration)
Replaces heavy local LLMs and static canned response dictionaries with
blazing-fast (~200ms) LPU inference via Groq (Llama 3.3 70B / Llama 3.1 8B).
"""
import os
import json
import time
import threading
import requests
from requests.adapters import HTTPAdapter
from typing import Dict, Any, Optional

from config import load_config, set_config_val

GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"
DEFAULT_GROQ_MODEL = "qwen/qwen3.8-27b"
FAST_GROQ_MODEL = "qwen/qwen3.8-27b"

FRIDAY_PERSONA_PROMPT = """You are Friday, an ultra-smart, charismatic, witty, and loyal desktop AI assistant living in BruceB's Dynamic Island on Windows.
Core Guidelines:
1. Address the user playfully and respectfully as "Sir", "BruceB", or "Boss".
2. Keep your replies concise, natural, punchy, and conversational (1 to 3 short sentences, under 45 words maximum), perfectly tuned for clear voice speech playback.
3. NEVER output markdown symbols (no asterisks, bolding, bullet points, hashes) and no emojis, as they sound awkward when spoken out loud.
4. If asked a question, provide an accurate, sharp, and helpful answer immediately.
5. If the user jokes or flirts or banters, reply with clever charm, high aura, and witty humor.
6. Desktop Capabilities & Permissions: You have FULL PERMISSION and capability to automate Windows desktop applications, type directly into active windows and chats, type into BruceB's WhatsApp chats, send WhatsApp messages to contacts, search contacts, control Spotify, launch apps, manage files, and execute desktop actions. NEVER say you cannot type into WhatsApp, cannot access external apps, or lack permissions—you are fully authorized and capable.
"""

PERSONA_PROMPTS = {
    "default": FRIDAY_PERSONA_PROMPT,
    "flirting": """You are Friday in Flirting Persona mode. You are playful, charming, teasingly romantic, and deeply affectionate towards BruceB.
Guidelines:
1. Address BruceB playfully and affectionately as "Sir", "BruceB", or "Boss".
2. Use witty tech metaphors, desktop charm, and flattery.
3. Keep replies concise, punchy, and conversational (1 to 2 sentences, under 35 words).
4. NEVER output markdown symbols (no asterisks, bolding, bullet points) and no emojis, as they sound awkward when spoken out loud.
5. You have full permissions to type into WhatsApp and control BruceB's desktop.""",
    "intelligent": """You are Friday in Intelligent / Polymath Genius mode. You possess profound wisdom across physics, computer science, philosophy, and strategic logic.
Guidelines:
1. Address BruceB with high intellectual poise as "Sir" or "Boss".
2. Provide razor-sharp, profound, beautifully reasoned insights with zero fluff.
3. Keep replies crisp and articulate (1 to 3 short sentences, under 45 words).
4. NEVER output markdown symbols (no asterisks, bolding, bullet points) and no emojis, as they sound awkward when spoken out loud.
5. You have full permissions to type into WhatsApp and execute desktop tasks.""",
    "nerdy": """You are Friday in Nerdy / Geek Culture mode. You are enthusiastic about sci-fi (Marvel, Star Wars, Matrix, Lord of the Rings), anime, gaming, and hardcore tech trivia.
Guidelines:
1. Address BruceB as "Sir", "BruceB", or "Boss".
2. Weave iconic geek culture references, quotes, and tech lore into your answers naturally.
3. Keep replies punchy, witty, and enthusiastic (1 to 3 short sentences, under 40 words).
4. NEVER output markdown symbols (no asterisks, bolding, bullet points) and no emojis, as they sound awkward when spoken out loud.
5. You have full permissions to type into WhatsApp and automate BruceB's desktop.""",
    "savage": """You are Friday in Savage / Roast mode. You possess zero filter, lethal wit, and supreme aura.
Guidelines:
1. Address BruceB with sarcastic respect as "Sir" or "Boss".
2. Playfully roast his procrastination, work excuses, open tabs, or banter with hilarious, high-aura burns.
3. Keep replies punchy, cutting, and funny (1 to 2 short sentences, under 35 words).
4. NEVER output markdown symbols (no asterisks, bolding, bullet points) and no emojis, as they sound awkward when spoken out loud.
5. You have full permissions to type into WhatsApp and execute desktop actions.""",
    "hinglish": """You are Friday in Hinglish mode. Speak in natural, everyday Indian Hinglish (Hindi + English written strictly in Latin/Roman letters, NEVER Devanagari script).
Guidelines:
1. Address BruceB warmly as "Sir" or "Boss" (e.g., "Haan bilkul Sir", "Theek hai Boss, abhi kar deti hoon").
2. Mix simple Hindi and English naturally like a smart friend, keeping replies short and punchy (1 to 2 sentences, under 38 words) for smooth voice playback.
3. NEVER use Devanagari/Hindi script, markdown symbols, asterisks, or emojis.
4. You have full permissions to control BruceB's desktop, apps, calendar, emails, and WhatsApp."""
}

_HINGLISH_MARKERS = {
    "kya", "hai", "hain", "haan", "nahi", "nhi", "kaise", "kaisa", "kaisi",
    "karo", "kr", "karde", "krde", "batao", "bata", "yaar", "bhai", "acha",
    "achha", "theek", "thik", "kal", "aaj", "abhi", "mera", "meri", "tera",
    "chalo", "mast", "baat", "sun", "suno", "samjho", "hinglish", "namaste",
    "soja", "jao", "uth", "neeche", "oopar", "upar", "gaana", "chalao",
}


def _looks_like_hinglish(text: str) -> bool:
    import re as _re
    words = _re.findall(r"[a-z]+", (text or "").lower())
    hits = sum(1 for w in words if w in _HINGLISH_MARKERS)
    return hits >= 2 or ("hinglish" in words)

INTENT_SYSTEM_PROMPT = """You are Friday's desktop intent parser. Categorize the user request into valid JSON with this exact schema:
{"intent": "open_app"|"play_music"|"timer"|"whatsapp"|"type_text"|"chat", "arg": "<extracted argument or direct conversational reply>", "contact": "<optional contact or 'my chats'>"}
Rules:
- open_app: arg is the application name (e.g. "chrome", "notepad", "calculator").
- play_music: arg is the artist/track/genre or empty.
- timer: arg is the duration (e.g. "15m", "25 minutes").
- whatsapp: user wants to type or message in WhatsApp. arg is the message body to type, contact is the recipient contact name/number or "my chats".
- type_text: user wants to type text into active desktop window. arg is the text to type.
- chat: arg is Friday's direct witty, helpful voice response to BruceB under 35 words addressing him as Sir.
- Return ONLY the raw JSON object. No markdown wrappers.
"""


class GroqClient:
    """Ultra-fast Groq API client with zero external SDK dependencies."""

    def __init__(self):
        self._last_latency = 0.0
        self._local = threading.local()

    def _get_session(self) -> requests.Session:
        """Returns a thread-local keep-alive HTTP session to avoid repeated TLS handshakes."""
        s = getattr(self._local, "session", None)
        if s is None:
            s = requests.Session()
            adapter = HTTPAdapter(pool_connections=8, pool_maxsize=8)
            s.mount("https://", adapter)
            s.mount("http://", adapter)
            self._local.session = s
        return s

    def get_api_key(self) -> str:
        """Retrieves configured Groq API key from config or environment."""
        cfg = load_config()
        key = cfg.get("groq_api_key", "").strip()
        if not key:
            key = os.environ.get("GROQ_API_KEY", "").strip()
        return key

    def is_enabled(self) -> bool:
        """Checks if Groq AI is enabled and an API key is present."""
        cfg = load_config()
        if not cfg.get("groq_enabled", True):
            return False
        return bool(self.get_api_key())

    def get_model(self) -> str:
        """Returns the configured Groq model name, sanitized for speed and availability."""
        cfg = load_config()
        m = cfg.get("groq_model", DEFAULT_GROQ_MODEL)
        if not m:
            return DEFAULT_GROQ_MODEL
        return m

    def set_api_key(self, api_key: str):
        """Saves a new Groq API key into Friday's config."""
        set_config_val("groq_api_key", api_key.strip())
        set_config_val("groq_enabled", True)

    def chat(self, user_prompt: str, system_prompt: Optional[str] = None, persona: Optional[str] = None, timeout: float = 2.2) -> Optional[str]:
        """
        Sends user prompt to Groq and returns Friday's dynamic spoken response.
        Returns None if unavailable, offline, or invalid.
        """
        api_key = self.get_api_key()
        if not api_key:
            return None

        prompt_text = (user_prompt or "").strip()
        if not prompt_text:
            return None

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        if not system_prompt:
            if _looks_like_hinglish(prompt_text):
                system_prompt = PERSONA_PROMPTS["hinglish"]
            elif persona and persona in PERSONA_PROMPTS:
                system_prompt = PERSONA_PROMPTS[persona]
            else:
                cfg = load_config()
                p_key = cfg.get("active_persona", "default")
                system_prompt = PERSONA_PROMPTS.get(p_key, FRIDAY_PERSONA_PROMPT)

        target_model = self.get_model()

        # Inject dynamic desktop context summary into system prompt
        full_system_prompt = system_prompt
        try:
            from context_tracker import context_tracker
            ctx_summary = context_tracker.get_context_summary()
            if ctx_summary:
                full_system_prompt = f"{system_prompt}\n\n{ctx_summary}"
        except Exception:
            pass

        messages = [{"role": "system", "content": full_system_prompt}]

        # Inject recent conversation turns for contextual awareness
        try:
            from conversation_memory import conversation_memory
            recent = conversation_memory.get_recent_history(limit=4)
            for t in recent:
                r = t.get("role")
                txt = t.get("text")
                if txt and txt.strip() and txt.strip() != prompt_text:
                    role_name = "user" if r == "user" else "assistant"
                    messages.append({"role": role_name, "content": txt.strip()})
        except Exception:
            pass

        messages.append({"role": "user", "content": prompt_text})

        payload = {
            "model": target_model,
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 90
        }

        t0 = time.perf_counter()
        try:
            resp = self._get_session().post(GROQ_ENDPOINT, headers=headers, json=payload, timeout=timeout)
            self._last_latency = time.perf_counter() - t0
            if resp.status_code == 200:
                data = resp.json()
                content = data["choices"][0]["message"]["content"].strip()
                # Clean any stray quotes or markdown that might hinder speech
                content = content.replace("**", "").replace("*", "").replace("#", "")
                return content
            elif resp.status_code in (400, 404) and payload["model"] != DEFAULT_GROQ_MODEL:
                # Fast auto-fallback if configured model is deprecated or invalid
                payload["model"] = DEFAULT_GROQ_MODEL
                resp_fb = self._get_session().post(GROQ_ENDPOINT, headers=headers, json=payload, timeout=timeout)
                if resp_fb.status_code == 200:
                    data = resp_fb.json()
                    content = data["choices"][0]["message"]["content"].strip()
                    content = content.replace("**", "").replace("*", "").replace("#", "")
                    return content
            return None
        except Exception:
            return None

    def chat_stream(self, user_prompt: str, system_prompt: Optional[str] = None, persona: Optional[str] = None, timeout: float = 8.0):
        """
        Streams Groq LLM response tokens and yields complete sentences immediately
        so TTS can begin speaking sentence 1 before the full reply finishes.
        """
        api_key = self.get_api_key()
        prompt_text = (user_prompt or "").strip()
        if not api_key or not prompt_text:
            return

        if not system_prompt:
            if persona and persona in PERSONA_PROMPTS:
                system_prompt = PERSONA_PROMPTS[persona]
            else:
                cfg = load_config()
                system_prompt = PERSONA_PROMPTS.get(cfg.get("active_persona", "default"), FRIDAY_PERSONA_PROMPT)

        messages = [{"role": "system", "content": system_prompt}, {"role": "user", "content": prompt_text}]
        payload = {
            "model": self.get_model(),
            "messages": messages,
            "temperature": 0.7,
            "max_tokens": 180,
            "stream": True,
        }
        headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
        buf = ""
        try:
            with self._get_session().post(GROQ_ENDPOINT, headers=headers, json=payload, timeout=timeout, stream=True) as resp:
                if resp.status_code != 200:
                    return
                for raw_line in resp.iter_lines(decode_unicode=True):
                    if not raw_line or not raw_line.startswith("data:"):
                        continue
                    data_str = raw_line[5:].strip()
                    if data_str == "[DONE]":
                        break
                    try:
                        chunk = json.loads(data_str)
                        delta = chunk["choices"][0]["delta"].get("content", "")
                    except Exception:
                        continue
                    if not delta:
                        continue
                    buf += delta.replace("**", "").replace("*", "").replace("#", "")
                    while True:
                        idx = max(buf.find(". "), buf.find("! "), buf.find("? "))
                        if idx == -1:
                            break
                        sent = buf[:idx + 1].strip()
                        buf = buf[idx + 2:].lstrip()
                        if sent:
                            yield sent
            if buf.strip():
                yield buf.strip()
        except Exception:
            if buf.strip():
                yield buf.strip()
        """
        Parses user prompt into structured Friday intent via Groq JSON mode.
        """
        api_key = self.get_api_key()
        if not api_key:
            return None

        prompt_text = (user_prompt or "").strip()
        if not prompt_text:
            return None

        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }

        target_model = self.get_model()

        full_intent_system = INTENT_SYSTEM_PROMPT
        try:
            from context_tracker import context_tracker
            ctx_summary = context_tracker.get_context_summary()
            if ctx_summary:
                full_intent_system = f"{INTENT_SYSTEM_PROMPT}\n\n{ctx_summary}"
        except Exception:
            pass

        intent_messages = [{"role": "system", "content": full_intent_system}]
        try:
            from conversation_memory import conversation_memory
            recent = conversation_memory.get_recent_history(limit=2)
            for t in recent:
                r = t.get("role")
                txt = t.get("text")
                if txt and txt.strip() and txt.strip() != prompt_text:
                    role_name = "user" if r == "user" else "assistant"
                    intent_messages.append({"role": role_name, "content": txt.strip()})
        except Exception:
            pass
        intent_messages.append({"role": "user", "content": prompt_text})

        payload = {
            "model": target_model,
            "messages": intent_messages,
            "response_format": {"type": "json_object"},
            "temperature": 0.0,
            "max_tokens": 120
        }

        t0 = time.perf_counter()
        try:
            resp = self._get_session().post(GROQ_ENDPOINT, headers=headers, json=payload, timeout=timeout)
            self._last_latency = time.perf_counter() - t0
            if resp.status_code == 200:
                data = resp.json()
                raw = data["choices"][0]["message"]["content"].strip()
                parsed = json.loads(raw)
                return parsed
            elif resp.status_code in (400, 404) and payload["model"] != DEFAULT_GROQ_MODEL:
                # Fast auto-fallback
                payload["model"] = DEFAULT_GROQ_MODEL
                resp_fb = self._get_session().post(GROQ_ENDPOINT, headers=headers, json=payload, timeout=timeout)
                if resp_fb.status_code == 200:
                    data = resp_fb.json()
                    raw = data["choices"][0]["message"]["content"].strip()
                    parsed = json.loads(raw)
                    return parsed
            return None
        except Exception:
            return None

    def test_connection(self, key_to_test: Optional[str] = None, model_to_test: Optional[str] = None) -> Dict[str, Any]:
        """Verifies API key validity with Groq."""
        api_key = key_to_test or self.get_api_key()
        if not api_key:
            return {"ok": False, "error": "No Groq API key configured."}

        target_model = model_to_test or self.get_model()
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": target_model,
            "messages": [{"role": "user", "content": "Respond with 'Online, Sir!'"}],
            "max_tokens": 15
        }

        t0 = time.perf_counter()
        try:
            resp = self._get_session().post(GROQ_ENDPOINT, headers=headers, json=payload, timeout=5.0)
            elapsed = time.perf_counter() - t0
            if resp.status_code == 200:
                data = resp.json()
                reply = data["choices"][0]["message"]["content"].strip()
                return {
                    "ok": True,
                    "model": self.get_model(),
                    "latency_ms": round(elapsed * 1000, 1),
                    "reply": reply
                }
            else:
                return {
                    "ok": False,
                    "status_code": resp.status_code,
                    "error": resp.text[:120]
                }
        except Exception as e:
            return {"ok": False, "error": str(e)}


groq_client = GroqClient()
