"""
Assistant Intent Router for Friday (Dynamic Island)
Classifies user speech/text input into:
1. Conversational AI responses (Greetings, Identity, Time, Jokes, Appreciation)
2. Application Launching (Chrome, Spotify, VS Code, Calculator, etc.)
3. File Downloads (URLs directly to ~/Downloads)
4. Internet Search & Web Answering (DuckDuckGo / Web)
5. Focus Timer commands (/25m, "set timer 15m")
6. Antigravity AI Agent coding tasks
"""
import os
import re
import datetime
import urllib.parse
from typing import Dict, Any, Optional, Tuple
from app_launcher import app_launcher, COMMON_STOP_WORDS
KNOWN_STANDALONE_APPS = {
    "chrome", "google chrome", "firefox", "edge", "msedge", "brave", "browser",
    "spotify", "discord", "steam", "calculator", "calc", "notepad", "notes",
    "vlc", "paint", "mspaint", "terminal", "powershell", "cmd", "task manager",
    "taskmgr", "settings", "control panel", "explorer", "file explorer",
    "youtube", "github", "reddit", "twitter", "whatsapp", "netflix",
    "word", "excel", "powerpoint", "vscode", "vs code", "antigravity",
    "screenbot", "screen bot", "antigravity screenbot", "antigravity chat", "screenbot chat"
}

from web_assistant import web_assistant
from user_profile import match_profile_query
from conversation_engine import conversation_engine
from conversation_memory import conversation_memory
from context_tracker import context_tracker
from hinglish_normalizer import normalize_hinglish
from hinglish_intent_mapper import (
    parse_hinglish_confirmation,
    map_hinglish_intent_with_llm,
    intent_payload_to_canonical,
)
from hinglish_replies import choose_reply_language, localize_plan_reply
from hinglish_persona import HINGLISH_SYSTEM_PROMPT, sanitize_hinglish_reply
from config import load_config, set_config_val

class AssistantRouter:
    def __init__(self):
        self._pending_hinglish_canonical: Optional[str] = None
        self._last_lang: str = "en"

    def clean_text(self, text: str) -> str:
        s = (text or "").strip().lower()
        # Normalize WhatsApp phonetic / spacing / apostrophe variants
        s = re.sub(r"\b(?:whats\s*app|what's\s*app|what\s+app)\b", "whatsapp", s)
        prefix_pattern = (
            r"^(?:"
            r"hi[,\s]+|hello[,\s]+|hey[,\s]+|yo[,\s]+|ok[,\s]+|okay[,\s]+|good morning[,\s]+|good afternoon[,\s]+|good evening[,\s]+|"
            r"friday[,\s]+|cosmo[,\s]+|"
            r"please[,\s]+|can you[,\s]+|could you[,\s]+|would you[,\s]+|will you[,\s]+|"
            r"can you please[,\s]+|could you please[,\s]+|would you please[,\s]+|"
            r"i want you to[,\s]+|i need you to[,\s]+|help me to[,\s]+|"
            r"go ahead and[,\s]+|just[,\s]+|listen[,\s]+|listen to me[,\s]+"
            r")+"
        )
        while True:
            new_s = re.sub(prefix_pattern, "", s).strip()
            if new_s == s:
                break
            s = new_s

        suffix_pattern = (
            r"(?:"
            r"\s+for me please|"
            r"\s+for me|"
            r"\s+and stuff|"
            r"\s+and everything|"
            r"\s+and things|"
            r"\s+on my (?:pc|computer)|"
            r"\s+in my (?:pc|computer)|"
            r"\s+please|"
            r"\s+now|"
            r"\s+right now|"
            r"\s+immediately|"
            r"\s+asap"
            r")+$"
        )
        s = re.sub(suffix_pattern, "", s).strip()
        s = re.sub(r"[.!?]+$", "", s).strip()
        return s

    def _parse_file_send_intent(self, raw: str, clean_prompt: str) -> Optional[Tuple[str, Optional[str]]]:
        """
        Parses requests to transmit files/documents to Telegram or phone:
        e.g. 'Friday send me the CodeX.pdf from my downloads folder'
             'send me CodeX.pdf from downloads'
             'send me the file report.docx from desktop'
             'send me invoice.pdf'
             'send CodeX.pdf to my phone'
             'from downloads send CodeX.pdf'
             '/send CodeX.pdf'
        """
        text = raw.strip()
        lower = text.lower()

        # Command format: /send <file> [from <folder>]
        if lower.startswith(("/send ", "/sendfile ", "/senddoc ")):
            body = re.sub(r"^/(?:send|sendfile|senddoc)\s+", "", text, flags=re.IGNORECASE).strip()
            if " from " in body.lower():
                parts = re.split(r"\s+from\s+", body, flags=re.IGNORECASE, maxsplit=1)
                return parts[0].strip().strip("'\""), parts[1].strip().strip("'\"")
            return body.strip().strip("'\""), None

        # Clean polite prefixes
        clean = re.sub(r"^(?:hey|ok|okay|hi|hello)\s+friday[,\s]*", "", text, flags=re.IGNORECASE).strip()
        clean = re.sub(r"^friday[,\s]*", "", clean, flags=re.IGNORECASE).strip()
        clean = re.sub(r"^(?:can\s+you\s+|could\s+you\s+|please\s+)", "", clean, flags=re.IGNORECASE).strip()

        desc_types = r"(?:file|document|doc|pdf|image|photo|pic|picture|video|movie|archive|presentation|slides|sheet|spreadsheet|audio|song|track|report)"

        # Pattern 1: [send/get/transfer] [me] [the] [descriptor] <filename> from [my] <folder> [to phone]
        p1 = re.match(
            rf"^(?:send|get|transfer|fetch|dispatch|forward)(?:\s+me)?(?:\s+the)?(?:\s+{desc_types})?\s+[\'\"]?([^\'\"]+?)[\'\"]?\s+from\s+(?:my\s+)?([^\'\"]+?)(?:\s+folder|\s+directory)?(?:\s+(?:to\s+(?:my\s+)?(?:phone|telegram|me)))?$",
            clean, re.IGNORECASE
        )
        if p1:
            fname = p1.group(1).strip().strip("'\"")
            fname = re.sub(rf"^{desc_types}\s+", "", fname, flags=re.IGNORECASE).strip()
            folder = p1.group(2).strip().strip("'\"")
            return fname, folder

        # Pattern 2: from [my] <folder> [send/get] [me] [the] [descriptor] <filename>
        p2 = re.match(
            rf"^(?:from\s+(?:my\s+)?([^\'\"]+?)(?:\s+folder|\s+directory)?)\s+(?:send|get|transfer|fetch|dispatch|forward)(?:\s+me)?(?:\s+the)?(?:\s+{desc_types})?\s+[\'\"]?([^\'\"]+?)[\'\"]?(?:\s+(?:to\s+(?:my\s+)?(?:phone|telegram|me)))?$",
            clean, re.IGNORECASE
        )
        if p2:
            folder = p2.group(1).strip().strip("'\"")
            fname = p2.group(2).strip().strip("'\"")
            fname = re.sub(rf"^{desc_types}\s+", "", fname, flags=re.IGNORECASE).strip()
            return fname, folder

        # Pattern 3: [send/get/transfer] [me] [the] descriptor <filename> (explicit indicator)
        p3 = re.match(
            rf"^(?:send|get|transfer|fetch|dispatch|forward)(?:\s+me)?(?:\s+the)?\s+{desc_types}\s+[\'\"]?([^\'\"]+?)[\'\"]?(?:\s+(?:to\s+(?:my\s+)?(?:phone|telegram|me)))?$",
            clean, re.IGNORECASE
        )
        if p3:
            fname = p3.group(1).strip().strip("'\"")
            fname = re.sub(rf"^{desc_types}\s+", "", fname, flags=re.IGNORECASE).strip()
            return fname, None

        # Pattern 4: [send/get/transfer] [me] [the] <filename.ext> (has extension)
        p4 = re.match(
            r"^(?:send|get|transfer|fetch|dispatch|forward)(?:\s+me)?(?:\s+the)?\s+[\'\"]?([^\'\"]+?\.[a-zA-Z0-9]{1,10})[\'\"]?(?:\s+(?:to\s+(?:my\s+)?(?:phone|telegram|me)))?$",
            clean, re.IGNORECASE
        )
        if p4:
            fname = p4.group(1).strip().strip("'\"")
            return fname, None

        return None

    def classify_and_route(self, text: str) -> Dict[str, Any]:
        conversation_memory.record_user_turn(text)
        plan = self._route_internal(text)
        if isinstance(plan, dict):
            if "short_label" not in plan:
                plan["short_label"] = self.get_short_label(plan)
            rep = plan.get("reply") or plan.get("title", "")
            conversation_memory.record_friday_turn(rep, title=plan.get("title", ""), intent=plan.get("type", ""))
        return plan

    def get_short_label(self, plan: Dict[str, Any]) -> str:
        """Generates a concise on-screen aura status label (<= 32 chars)."""
        p_type = plan.get("type", "")
        if p_type == "APP_LAUNCH":
            app = plan.get("app_query", "App").title()
            return f"Opening {app}"
        elif p_type == "APP_CLOSE":
            app = plan.get("app_query", "App").title()
            return f"Closing {app}"
        elif p_type == "COMPOUND_LAUNCH_AND_TYPE":
            app = plan.get("app_query", "App").title()
            return f"Type in {app[:12]}"
        elif p_type == "APP_LAUNCH_EXPLICIT":
            return f"Opening {plan.get('title', 'Browser')}"
        elif p_type == "SPOTIFY_PLAY":
            q = plan.get("query")
            return f"Playing {q[:16]}" if q else "Playing Spotify"
        elif p_type == "SPOTIFY_CONTROL":
            return f"Spotify {plan.get('action', 'Media').title()}"
        elif p_type == "WEB_SEARCH":
            q = plan.get("query", "")[:18]
            return f"Searching: {q}"
        elif p_type == "FRIDAY_SLEEP":
            return "Standing by"
        elif p_type == "FRIDAY_WAKE":
            return "Online"
        elif p_type == "FRIDAY_HIDE":
            return "Hidden"
        elif p_type == "FRIDAY_SHOW":
            return "Online"
        elif p_type == "FRIDAY_OPEN_SETTINGS":
            return "Settings"
        elif p_type == "FRIDAY_FACE_UNLOCK":
            return "Face Unlock"
        elif p_type == "FRIDAY_LOCK_SESSION":
            return "Session Locked"
        elif p_type == "FRIDAY_SET_VOICE_VOLUME":
            return f"Voice Vol {plan.get('volume', 100)}%"
        elif p_type == "FRIDAY_MUSIC_MODE":
            return "Music Mode"
        elif p_type == "FRIDAY_EXIT_MUSIC_MODE":
            return "Normal Mode"
        elif p_type == "FRIDAY_SHUTDOWN":
            return "Shutting Down"
        elif p_type == "SYSTEM_POWER":
            act = plan.get("action", "Power").title()
            return f"System {act}"
        elif p_type == "BATTERY_STATUS":
            return "Battery Status"
        elif p_type == "CACHE_CONTROL":
            return "Cache Status" if plan.get("action") == "status" else ("Clear History" if plan.get("action") == "clear_history" else "Clear Cache")
        elif p_type == "VOLUME_SET":
            return f"Volume {plan.get('level', 50)}%"
        elif p_type == "VOLUME_CHANGE":
            d = plan.get("delta", 10)
            return f"Volume {'+' if d > 0 else ''}{d}%"
        elif p_type == "VOLUME_MUTE":
            return "Muted Audio"
        elif p_type == "VOLUME_UNMUTE":
            return "Unmuted Audio"
        elif p_type == "VOLUME_STATUS":
            return "Volume Status"
        elif p_type == "TIMER":
            dur = plan.get("duration_str") or f"{plan.get('minutes', 0)}m"
            return f"Timer: {dur}"
        elif p_type == "CANCEL_TIMER":
            return "Timer Stopped"
        elif p_type == "CUSTOM_TIMER_PROMPT":
            return "Custom Timer"
        elif p_type == "DOWNLOAD":
            return "Downloading file"
        elif p_type == "SCREEN_VISION":
            return "Analyzing Screen"
        elif p_type == "SCREEN_READ":
            return "Reading Screen"
        elif p_type == "SCREEN_SCROLL":
            d = plan.get("direction", "down").title()
            return f"Scroll {d}"
        elif p_type == "SCREEN_CLICK":
            tgt = plan.get("target", "Target")[:16].title()
            return f"Click: {tgt}"
        elif p_type in ("VIRTUAL_MOUSE_CONTROL", "FRIDAY_GHOST_CURSOR"):
            return "Virtual Mouse"
        elif p_type == "FILE_OPEN":
            return "Opening File"
        elif p_type == "FILE_SEARCH":
            return "Searching Files"
        elif p_type == "FILE_SEND":
            fn = plan.get("filename", "File")
            return f"Send {fn[:12]}"
        elif p_type == "DIAGNOSTICS":
            return "Diagnostics"
        elif p_type == "PERMISSIONS_MATRIX":
            return "Permissions"
        elif p_type == "HISTORY_VIEW":
            return "Activity History"
        elif p_type == "CLOSE_ALL_APPS":
            return "Closing All Apps"
        elif p_type == "ANTIGRAVITY_AGENT":
            return "Prompting Antigravity"
        elif p_type == "CURRENT_TASK":
            return plan.get("short_label", "Work Status")
        elif p_type == "MIRROR_COMPLIMENT":
            return "Checking Your Look"
        elif p_type in ("GREETING", "CHITCHAT", "FLIRT", "SAVAGE", "INTELLIGENT", "NERDY", "PERSONA_MODE",
                        "JOKE", "TALK", "ROAST", "PROFILE_QUERY", "MEMORY",
                        "USER_IDENTITY", "USER_BEHAVIOR", "USER_SPEECH", "AGENT_DIRECTIVES", "AGENT_IDENTITY"):
            return plan.get("short_label", "Responding, Sir")
        elif p_type == "STOP":
            return "Stopped"
        elif p_type == "WHATSAPP_SEND":
            contact = plan.get("contact", "Contact").title()
            return f"WhatsApp: {contact[:16]}"
        elif p_type == "LOCATION_SEARCH":
            cat = plan.get("category", "Places").title()
            return f"Find {cat[:16]}"
        elif p_type == "LOCATION_CURRENT":
            return "Current Location"
        elif p_type == "LOCATION_REQUEST":
            return "Request GPS"
        elif p_type == "LOCATION_LIVE_STATUS":
            return "Live GPS Status"
        elif p_type == "LOCATION_STOP_LIVE":
            return "Stop Live GPS"
        return "Working, Sir"

    def _route_internal(self, text: str, _skip_hg: bool = False) -> Dict[str, Any]:
        """
        Analyzes user input and returns an action plan dictionary.
        Uses clean ASCII strings for titles to prevent charmap encoding errors.
        """
        raw = text.strip()
        lower = raw.lower()
        clean_prompt = self.clean_text(raw)

        if not _skip_hg:
            # Voice & text language mode switches (persist immediately, no restart)
            low_clean = re.sub(r"[?!.,\"']+", "", lower).strip()
            if re.search(r"\b(?:hinglish mein bolo|hindi mode on|speak hinglish|hinglish mode on)\b", low_clean):
                set_config_val("language_mode", "hinglish")
                return {
                    "type": "CHITCHAT",
                    "icon": "🌐",
                    "title": "Language: Hinglish",
                    "reply": "Theek hai Sir, ab main Hinglish mein baat karungi.",
                    "short_label": "Mode: Hinglish",
                }
            if re.search(r"\b(?:english mein baat karo|hindi mode off|speak english|english mode on)\b", low_clean):
                set_config_val("language_mode", "en")
                return {
                    "type": "CHITCHAT",
                    "icon": "🌐",
                    "title": "Language: English",
                    "reply": "Sure Sir, switching to English.",
                    "short_label": "Mode: English",
                }
            if re.search(r"\b(?:language auto kar do|auto language mode|language mode auto)\b", low_clean):
                set_config_val("language_mode", "auto")
                return {
                    "type": "CHITCHAT",
                    "icon": "🌐",
                    "title": "Language: Auto",
                    "reply": "Done Sir, ab main aapki language mirror karungi.",
                    "short_label": "Mode: Auto",
                }

            # Handle pending Hinglish dangerous-action confirmation first
            if self._pending_hinglish_canonical:
                decision = parse_hinglish_confirmation(raw)
                if decision is True:
                    pending = self._pending_hinglish_canonical
                    self._pending_hinglish_canonical = None
                    plan = self._route_internal(pending, _skip_hg=True)
                    if isinstance(plan, dict):
                        plan["_hg_confirmed"] = True
                    return plan
                elif decision is False:
                    self._pending_hinglish_canonical = None
                    return {
                        "type": "CHITCHAT",
                        "icon": "🛑",
                        "title": "Cancelled",
                        "reply": "Theek hai, nahi kar rahi, Sir.",
                        "short_label": "Cancelled",
                    }
                # Otherwise new command supersedes pending confirmation
                self._pending_hinglish_canonical = None

            norm = normalize_hinglish(raw, prev_lang=self._last_lang)
            self._last_lang = str(norm.get("lang", "en"))

            if norm["lang"] != "en":
                if norm["negated"]:
                    return {
                        "type": "CHITCHAT",
                        "icon": "🛑",
                        "title": "Cancelled",
                        "reply": "Theek hai, nahi kar rahi, Sir.",
                        "short_label": "Nahi Kar Rahi",
                        "_hg_meta": norm,
                    }

                if norm["canonical_en"] == "clarify":
                    return {
                        "type": "CLARIFY",
                        "icon": "❓",
                        "title": "Clarify",
                        "reply": "Kya band karun, Sir? App, music ya laptop?",
                        "short_label": "Clarify?",
                        "_hg_meta": norm,
                    }

                if norm["is_question"] and "ability_question" in norm.get("matched_rules", []):
                    return {
                        "type": "CHITCHAT",
                        "icon": "✨",
                        "title": "Friday",
                        "reply": "Haan Sir, main ye kar sakti hoon. Karun kya?",
                        "short_label": "Haan, Kar Sakti Hoon",
                        "_hg_meta": norm,
                    }

                if norm["needs_confirmation"]:
                    self._pending_hinglish_canonical = str(norm["canonical_en"])
                    return {
                        "type": "CONFIRM_REQUIRED",
                        "icon": "⚠️",
                        "title": "Confirm Action",
                        "reply": "Pakka karna hai, Sir? Haan bolo ya nahi.",
                        "requires_confirmation": True,
                        "pending_canonical": norm["canonical_en"],
                        "short_label": "Confirm?",
                        "_hg_meta": norm,
                    }

                canon = str(norm.get("canonical_en") or "")
                cfg = load_config()
                reply_lang = choose_reply_language(norm["lang"], cfg.get("language_mode", "auto"))
                gender = str(cfg.get("friday_gender", "female"))
                if canon and canon not in ("chat", "none", "context_followup"):
                    plan = self._route_internal(canon, _skip_hg=True)
                    if isinstance(plan, dict):
                        plan["_hg_meta"] = norm
                        localize_plan_reply(plan, reply_lang, gender=gender)
                    return plan

                if canon == "chat" and float(norm.get("confidence", 0.0)) < 0.7:
                    payload = map_hinglish_intent_with_llm(raw)
                    if payload:
                        mapped_canon = intent_payload_to_canonical(payload)
                        if mapped_canon:
                            if payload.get("needs_confirmation"):
                                self._pending_hinglish_canonical = mapped_canon
                                return {
                                    "type": "CONFIRM_REQUIRED",
                                    "icon": "⚠️",
                                    "title": "Confirm Action",
                                    "reply": "Pakka karna hai, Sir? Haan bolo ya nahi.",
                                    "requires_confirmation": True,
                                    "pending_canonical": mapped_canon,
                                    "short_label": "Confirm?",
                                    "_hg_meta": norm,
                                }
                            plan = self._route_internal(mapped_canon, _skip_hg=True)
                            if isinstance(plan, dict):
                                plan["_hg_meta"] = norm
                            return plan
                    elif float(norm.get("confidence", 0.0)) < 0.6:
                        return {
                            "type": "CLARIFY",
                            "icon": "❓",
                            "title": "Clarify",
                            "reply": "Samajh nahi aaya, Sir. Ek baar phir se bolo?",
                            "short_label": "Phir Se Bolo?",
                            "_hg_meta": norm,
                        }

                # Open conversation in Hinglish: use Hinglish persona (Groq) or Hinglish fallback
                if reply_lang == "hinglish":
                    try:
                        from groq_client import groq_client
                        if groq_client.is_enabled():
                            hg_prompt = f"{HINGLISH_SYSTEM_PROMPT}\nUser: {raw}"
                            groq_reply = groq_client.chat(hg_prompt, persona="default")
                            if groq_reply:
                                return {
                                    "type": "TALK",
                                    "icon": "✨",
                                    "title": "Friday",
                                    "reply": sanitize_hinglish_reply(groq_reply, gender=gender),
                                    "short_label": "Friday AI",
                                    "_hg_meta": norm,
                                }
                    except Exception:
                        pass
                    fb = conversation_engine.get_hinglish_fallback(clean_prompt, gender=gender)
                    if isinstance(fb, dict):
                        fb["_hg_meta"] = norm
                    return fb

        # 0. Conversational Greetings & Check-ins
        if re.search(r"^(?:hi|hello|hey|good morning|good afternoon|good evening|howdy|what'?s up|yo|friday)(?:\s+(?:friday|there|bruceb))?$", clean_prompt) or re.search(r"^(?:hi|hello|hey|good morning|good afternoon|good evening|howdy|what'?s up|yo|friday)(?:\s+(?:friday|there|bruceb))?$", lower):
            return {
                "type": "GREETING",
                "icon": "👋",
                "title": "Hi BruceB!",
                "reply": "Hi BruceB! I'm Friday. How can I help you, Sir?"
            }

        # 0.00 Friday Mic & Hearing Check
        if re.search(r"^(?:mic\s+check|mic\s+test|test\s+mic|test\s+hearing|check\s+mic|can\s+you\s+hear\s+me|are\s+you\s+hearing\s+me)[.!?]?$", clean_prompt) or re.search(r"^(?:mic\s+check|mic\s+test|test\s+mic|test\s+hearing|check\s+mic|can\s+you\s+hear\s+me|are\s+you\s+hearing\s+me)[.!?]?$", lower):
            return {
                "type": "MIC_TEST",
                "icon": "🎙️",
                "title": "Hearing Test: 100% Active",
                "reply": "I hear you loud and clear, Sir! Microphone is active and listening perfectly.",
                "short_label": "Hearing 100%"
            }

        # 0.0 Stop / Interrupt Commands
        if re.search(r"^(?:stop|cancel|shut up|be quiet|quiet|silence|hush|abort|halt|enough|stop it|stop talking|pause)$", clean_prompt):
            return {
                "type": "STOP",
                "icon": "⏹️",
                "title": "Stopped",
                "reply": "Stopped, Sir."
            }

        # 0.01 Wardrobe Removed (Pure Native Aesthetic)
        if re.search(r"\b(?:outfits?|wardrobe)\b", clean_prompt):
            return {
                "type": "CHITCHAT",
                "icon": "✨",
                "title": "Native Aesthetic",
                "reply": "The wardrobe feature has been removed, Sir. I am rocking my sleek, pure native design.",
                "short_label": "Pure Aesthetic"
            }

        # 0.015 Custom User Voice Shortcuts
        try:
            from custom_shortcuts import custom_shortcuts_manager
            sc = custom_shortcuts_manager.match(raw)
            if sc:
                ok_sc, msg_sc = custom_shortcuts_manager.execute(sc)
                return {
                    "type": "CUSTOM_SHORTCUT",
                    "icon": "⚡",
                    "title": f"Shortcut: {sc.get('phrase', '')[:22]}",
                    "reply": msg_sc,
                    "short_label": "Shortcut",
                }
        except Exception:
            pass

        # 0.016 Google Calendar & Schedule
        if re.search(r"\b(?:on\s+my\s+schedule|today'?s\s+schedule|my\s+calendar|upcoming\s+meetings|aaj\s+ka\s+schedule|aaj\s+ka\s+plan)\b", lower):
            try:
                from google_calendar import calendar_manager
                sched = calendar_manager.format_today_schedule()
                return {"type": "CALENDAR_QUERY", "icon": "📅", "title": "Today's Schedule", "reply": sched, "short_label": "Schedule"}
            except Exception as e:
                return {"type": "CALENDAR_QUERY", "icon": "📅", "title": "Schedule", "reply": f"Calendar check failed: {e}"}

        m_free = re.search(r"\bam\s+i\s+free\s+(?:at\s+)?(.+?)(?:\?|$)", lower)
        if m_free:
            try:
                from google_calendar import calendar_manager
                _, msg_f = calendar_manager.is_free_at(m_free.group(1))
                return {"type": "CALENDAR_QUERY", "icon": "📅", "title": "Availability", "reply": msg_f, "short_label": "Calendar"}
            except Exception as e:
                return {"type": "CALENDAR_QUERY", "icon": "📅", "title": "Calendar", "reply": f"Calendar error: {e}"}

        m_sched = re.search(r"^(?:schedule|create|add|book)\s+(?:a\s+)?(?:meeting|event|call)\s+(?:called\s+|titled\s+)?(.+?)\s+(?:at|for)\s+(.+)$", lower)
        if m_sched:
            try:
                from google_calendar import calendar_manager, parse_natural_time
                dt = parse_natural_time(m_sched.group(2))
                if dt:
                    _, msg_c, _ = calendar_manager.create_event(m_sched.group(1).strip(), dt)
                    return {"type": "CALENDAR_CREATE", "icon": "📅", "title": "Event Scheduled", "reply": msg_c, "short_label": "Scheduled"}
            except Exception:
                pass

        m_resched = re.search(r"^reschedule\s+(.+?)\s+(?:to|for)\s+(.+)$", lower)
        if m_resched:
            try:
                from google_calendar import calendar_manager, parse_natural_time
                dt = parse_natural_time(m_resched.group(2))
                if dt:
                    _, msg_r = calendar_manager.reschedule_event(m_resched.group(1).strip(), dt)
                    return {"type": "CALENDAR_RESCHEDULE", "icon": "📅", "title": "Rescheduled", "reply": msg_r, "short_label": "Rescheduled"}
            except Exception:
                pass

        # 0.017 Morning / Evening Daily Digest
        if re.search(r"\b(?:morning|evening|daily)\s+digest\b", lower):
            try:
                from assistant_tools import build_daily_digest
                period = "evening" if "evening" in lower else "morning"
                return {"type": "DAILY_DIGEST", "icon": "☀️", "title": f"{period.title()} Digest", "reply": build_daily_digest(period), "short_label": "Daily Digest"}
            except Exception as e:
                return {"type": "DAILY_DIGEST", "icon": "☀️", "title": "Digest", "reply": f"Digest error: {e}"}

        # 0.018 Voice Notes & Meeting Recorder
        m_note = re.search(r"^(?:friday[, ]+)?take\s+a\s+note[: ]+(.+)$", lower)
        if m_note:
            try:
                from voice_notes import voice_notes_manager
                entry = voice_notes_manager.take_note(raw.split("note", 1)[1].lstrip(": ").strip())
                return {"type": "VOICE_NOTE", "icon": "📝", "title": "Note Saved", "reply": f"Saved note ({entry['id']}), Sir.", "short_label": "Note Saved"}
            except Exception as e:
                return {"type": "VOICE_NOTE", "icon": "📝", "title": "Note Error", "reply": f"Note error: {e}"}

        if re.search(r"\b(?:summarize\s+this\s+meeting|record\s+(?:a\s+)?meeting|meeting\s+recorder)\b", lower):
            try:
                from voice_notes import voice_notes_manager
                voice_notes_manager.record_and_summarize_async(duration_sec=20, send_to_telegram=True)
                return {"type": "MEETING_RECORDER", "icon": "🎙️", "title": "Recording Meeting", "reply": "Recording meeting audio now; I'll summarize the key bullets once finished, Sir.", "short_label": "Recording"}
            except Exception as e:
                return {"type": "MEETING_RECORDER", "icon": "🎙️", "title": "Recorder Error", "reply": f"Recorder error: {e}"}

        # 0.019 Screen-Context Assistant (let SCREEN_VISION handle "what's on my screen" / "explain my screen")
        if re.search(r"\b(?:explain\s+this\s+error|draft\s+(?:a\s+)?reply\s+to\s+this|summarize\s+(?:this|my)\s+screen)\b", lower):
            try:
                from screen_context import analyze_active_screen
                res = analyze_active_screen(question=raw)
                return {"type": "SCREEN_CONTEXT", "icon": "🖥️", "title": res.get("window") or "Screen Context", "reply": res["reply"], "short_label": "Screen AI"}
            except Exception as e:
                return {"type": "SCREEN_CONTEXT", "icon": "🖥️", "title": "Screen Context", "reply": f"Screen analysis error: {e}"}

        # 0.01a Automated Focus Profiles ("Coding mode" / "Night mode")
        if re.search(r"^(?:start|enable|activate|enter)?\s*(?:coding|night)\s+mode$|^exit\s+focus\s+mode$", lower):
            try:
                from routines import activate_focus_profile
                prof = "off" if "exit" in lower else ("night" if "night" in lower else "coding")
                _, msg_p = activate_focus_profile(prof)
                return {"type": "FOCUS_PROFILE", "icon": "🛡️", "title": f"{prof.title()} Mode", "reply": msg_p, "short_label": f"{prof.title()} Mode"}
            except Exception as e:
                return {"type": "FOCUS_PROFILE", "icon": "🛡️", "title": "Focus Profile", "reply": f"Profile error: {e}"}

        # 0.01b Multi-turn Memory Recall
        if re.search(r"^what\s+(?:was|did)\s+(?:that|i)\s+(?:link|command|ask|say)\b|\byesterday\b.*\b(?:link|command|asked)\b", lower):
            try:
                from conversation_memory import memory_manager
                return {"type": "MEMORY_RECALL", "icon": "🧠", "title": "Memory Recall", "reply": memory_manager.recall_answer(raw), "short_label": "Memory"}
            except Exception:
                pass

        # 0.01c Auto-Updater Check
        if re.search(r"\b(?:check\s+for\s+updates|update\s+friday)\b", lower):
            try:
                from auto_updater import check_for_updates
                u = check_for_updates()
                if u.get("update_available"):
                    msg_u = f"Friday v{u['latest']} is available (you are on v{u['current']}): {u['url']}"
                else:
                    msg_u = f"Friday v{u.get('current', '2.1.2')} is up to date, Sir."
                return {"type": "AUTO_UPDATE", "icon": "⬆️", "title": "Friday Updater", "reply": msg_u, "short_label": "Updater"}
            except Exception:
                pass

        # 0.02 Routines Trigger Pattern Match
        try:
            from routines import routine_manager
            matched_routine = routine_manager.find_routine_by_phrase(clean_prompt) or routine_manager.find_routine_by_phrase(raw)
            if matched_routine:
                return {
                    "type": "ROUTINE",
                    "routine_id": matched_routine["id"],
                    "icon": "⚡",
                    "title": f"Routine: {matched_routine['name']}",
                    "reply": f"Starting {matched_routine['name']}, Sir.",
                    "short_label": f"Routine: {matched_routine['name'][:16]}"
                }
        except Exception:
            pass

        # 0.05 Multi-Turn Conversation Memory & User Fact Recall
        memory_match = conversation_memory.process_memory_query(clean_prompt, raw_prompt=raw)
        if memory_match:
            return memory_match

        # 0.06 Compound Launch & Type Commands (e.g. "open notepad and type hello")
        compound_match = re.match(
            r"^(?:(?:can\s+you\s+|please\s+)?(?:open|launch|start))\s+([a-zA-Z0-9_\s]+?)\s+(?:and\s+then\s+|and\s+)(?:type|write)\s+(.+)$",
            clean_prompt,
            re.IGNORECASE
        )
        if compound_match:
            cand_app = compound_match.group(1).strip()
            content = compound_match.group(2).strip()
            # Do not intercept Antigravity / ScreenBot prompt commands or prompt keyword queries
            if cand_app.lower() not in ("antigravity", "screenbot", "screen bot") and "prompt" not in clean_prompt.lower():
                if content.startswith(('"', "'", "“", "”")) and content.endswith(('"', "'", "“", "”")) and len(content) >= 2:
                    content = content[1:-1].strip()
                if content.lower() in ("something", "something in it", "in it", "hello"):
                    content = "Hello! Friday is connected and typing for you, Sir."
                found = app_launcher.find_app(cand_app)
                display_name = found[0] if found else cand_app.title()
                context_tracker.record_app_launch(cand_app, display_name, found[1] if found else "")
                return {
                    "type": "COMPOUND_LAUNCH_AND_TYPE",
                    "app_query": cand_app,
                    "text": content,
                    "icon": "⌨️",
                    "title": f"Open & Type in {display_name}",
                    "reply": f"Opening {display_name} and typing for you, Sir.",
                    "short_label": f"Type in {display_name[:12]}"
                }

        # 0.07 Questions asking what app Friday recently opened or desktop context
        if re.search(r"^(?:what\s+(?:did\s+you\s+)?(?:just\s+)?(?:open|launch|start)|what\s+app\s+is\s+(?:open|running|active)|what\s+did\s+i\s+(?:ask|tell)\s+you\s+to\s+open)$", clean_prompt):
            last_app = context_tracker.get_last_app_name()
            if last_app:
                return {
                    "type": "MEMORY",
                    "icon": "🧠",
                    "title": "Recent Action",
                    "reply": f"You asked me to open {last_app.title()}, Sir. It is currently running on your desktop."
                }

        # 0.1 Deep Knowledge of User & Agent Persona (Who Friday is, Who BruceB is, How user talks & behaves)
        profile_match = match_profile_query(clean_prompt)
        if profile_match:
            return profile_match

        # 0.14 Current Work Status & Exact Task Inspector (only explicit workspace/task status queries)
        if re.search(r"\b(?:what(?:\s+are|\'?re)\s+(?:we|you)\s+(?:working on|building)|what(?:'s|\s+is)\s+(?:the\s+|our\s+)?(?:current\s+)?(?:task|goal|status|work)|current\s+(?:task|work|status|goal)|what\s+are\s+we\s+doing\s+exactly)\b", clean_prompt):
            from work_status import get_exact_work_status
            status_data = get_exact_work_status()
            return {
                "type": "CURRENT_TASK",
                "icon": "🎯",
                "title": status_data["title"],
                "reply": status_data["reply"],
                "task_prompt": status_data["prompt"],
                "action": status_data["action"],
                "is_active": status_data["is_active"],
                "short_label": status_data["short_label"]
            }

        # 0.144 Auto Demo & UI Lifecycle Preview ("play demo", "auto demo", "demo ui")
        if re.search(r"\b(?:auto demo|play demo|demo ui|show demo|preview ui|test ui|cycle states)\b", clean_prompt):
            return {
                "type": "AUTO_DEMO",
                "icon": "▶",
                "title": "Playing Auto Demo",
                "reply": "Starting live Dynamic Island auto demo, Sir...",
                "short_label": "Auto Demo"
            }

        # 0.145 Appearance & Mirror Compliment Check ("How do I look?")
        if re.search(r"\b(?:how (?:do i|am i) look(?:ing)?|check (?:how i look|my look)|how(?:\'s|\s+is) my look|rate my look|am i look(?:ing)? (?:good|sharp|nice|ok)|look at me|compliment (?:my look|me))\b", clean_prompt):
            from mirror_assistant import get_compliment
            compliment = get_compliment()
            return {
                "type": "MIRROR_COMPLIMENT",
                "icon": "📷",
                "title": "Checking Your Look",
                "initial_reply": "Opening your camera to check your look, Sir...",
                "compliment": compliment,
                "reply": compliment,
                "short_label": "Checking Your Look"
            }

        # 0.15 Friday's Dynamic Conversational Engine (Flirting, Joking, Savage/Roasts, Casual Talk, Hype)
        conv_match = conversation_engine.classify_and_respond(clean_prompt)
        if conv_match:
            return conv_match

        # 0.2 How are you
        if re.search(r"^(?:(?:hey|hi|hello|yo|friday)\s+)?(?:how are you|how'?s it going|how are you doing)[\s?!.]*$", clean_prompt) or (
            re.search(r"\b(?:how are you|how'?s it going|how are you doing)\b", clean_prompt)
            and not re.match(r"^(?:type|write|send|text|message|msg|search|google|find|open|launch|start|play)\b", clean_prompt)
        ):
            return {
                "type": "CHITCHAT",
                "icon": "😊",
                "title": "Feeling Great!",
                "reply": "I'm doing wonderful, Sir! Ready and listening whenever you need me."
            }

        # 0.3 Thanks & Appreciation
        if re.search(r"\b(?:thank you|thanks|thanks friday|good job|you'?re awesome|you'?re great)\b", clean_prompt):
            return {
                "type": "APPRECIATION",
                "icon": "💖",
                "title": "You're Welcome!",
                "reply": "You're very welcome, Sir! I'm always right here for you."
            }

        # 0.4 Time & Date
        if any(t in clean_prompt for t in ["what time is it", "what's the time", "what is the time", "tell me the time", "tell the time", "current time", "what time", "time now"]):
            now_time = datetime.datetime.now().strftime("%I:%M %p")
            return {
                "type": "TIME",
                "icon": "🕒",
                "title": "Current Time",
                "reply": f"The current time is {now_time}, Sir."
            }
        if any(t in clean_prompt for t in ["what day is it", "what's the date", "what is the date", "what is today's date", "today's date", "current date", "what date is it"]):
            now_date = datetime.datetime.now().strftime("%A, %B %d")
            return {
                "type": "TIME",
                "icon": "📅",
                "title": "Today's Date",
                "reply": f"Today is {now_date}, Sir."
            }

        # 0.5 Jokes
        if any(j in clean_prompt for j in ["tell me a joke", "say a joke", "make me laugh", "say something funny"]):
            return {
                "type": "JOKE",
                "icon": "😄",
                "title": "Friday's Joke",
                "reply": "Why do programmers prefer dark mode? Because light attracts bugs!"
            }

        # 0.6 Voice Control Intents
        if re.search(r"\b(?:mute voice|mute speech|turn off voice|disable voice|silence voice|mute audio)\b", clean_prompt):
            from tts_engine import tts_engine
            tts_engine.enabled = False
            return {
                "type": "VOICE_CONTROL",
                "icon": "🔇",
                "title": "Voice Muted",
                "reply": "Voice replies are now muted, Sir."
            }
        if re.search(r"\b(?:unmute voice|unmute speech|enable voice|turn on voice|speak to me|enable audio)\b", clean_prompt):
            from tts_engine import tts_engine
            tts_engine.enabled = True
            return {
                "type": "VOICE_CONTROL",
                "icon": "🔊",
                "title": "Voice Enabled",
                "reply": "Voice replies are active! I will speak back to you, Sir."
            }

        # 0.7 Hotkey Configuration Intents
        if re.search(r"\b(?:edit hotkeys?|customize hotkeys?|change hotkeys?|show hotkeys?)\b", clean_prompt):
            return {
                "type": "OPEN_HOTKEYS_MENU",
                "icon": "⌨️",
                "title": "Hotkey Manager",
                "reply": "Opening the Hotkey Manager on your Dynamic Island."
            }

        hk_change_match = re.search(r"(?:set|change)\s+(?:the\s+)?(prompt|voice|toggle|hide|visibility)?\s*hotkey\s+(?:to\s+)?([a-zA-Z0-9+`~_-]+)", clean_prompt)
        if hk_change_match:
            target_type = (hk_change_match.group(1) or "prompt").lower()
            new_combo = hk_change_match.group(2).strip()
            is_toggle = any(w in target_type for w in ["toggle", "hide", "visibility"])
            return {
                "type": "CHANGE_HOTKEY",
                "is_toggle": is_toggle,
                "target_type": "Toggle" if is_toggle else "Prompt",
                "combo": new_combo,
                "icon": "⌨️",
                "title": "Hotkey Updated",
                "reply": f"Updating your {'Hide' if is_toggle else 'Prompt'} hotkey to '{new_combo}'."
            }

        # 1.2 System Power Management Intents (Shutdown, Restart, Abort, Sleep, Lock)
        # 1.2.1 Abort / Cancel Shutdown
        if re.search(r"^(?:cancel\s+(?:shutdown|restart|power)|abort\s+(?:shutdown|restart|power)|stop\s+(?:shutdown|restart))$", clean_prompt):
            return {
                "type": "SYSTEM_POWER",
                "action": "ABORT",
                "icon": "⏹️",
                "title": "Shutdown Cancelled",
                "reply": "Aborted system shutdown, Sir. Your computer will stay on."
            }

        # 1.2.2 Shutdown Computer
        if re.search(r"^(?:shut\s*down(?:\s+(?:my\s+)?(?:pc|computer|system|workstation|laptop))?|turn\s+off(?:\s+(?:my\s+)?(?:pc|computer|system|workstation|laptop))|power\s+off(?:\s+(?:my\s+)?(?:pc|computer|system|workstation|laptop))?)$", clean_prompt):
            return {
                "type": "SYSTEM_POWER",
                "action": "SHUTDOWN",
                "delay": 5,
                "icon": "⏻",
                "title": "Shutting Down PC",
                "reply": "Initiating computer shutdown, Sir. Say 'stop' or press Esc to cancel."
            }

        # 1.2.3 Restart Computer
        if re.search(r"^(?:restart(?:\s+(?:my\s+)?(?:pc|computer|system|workstation|laptop))?|reboot(?:\s+(?:my\s+)?(?:pc|computer|system|workstation|laptop))?)$", clean_prompt):
            return {
                "type": "SYSTEM_POWER",
                "action": "RESTART",
                "delay": 5,
                "icon": "🔄",
                "title": "Restarting PC",
                "reply": "Restarting your computer in 5 seconds, Sir. Say 'stop' or press Esc to cancel."
            }

        # 1.2.4 Sleep PC (Explicit PC/Computer only)
        if re.search(r"^(?:sleep\s+(?:my\s+)?(?:pc|computer|system|workstation)|put\s+(?:my\s+)?(?:pc|computer)\s+to\s+sleep)$", clean_prompt):
            return {
                "type": "SYSTEM_POWER",
                "action": "SLEEP",
                "icon": "🌙",
                "title": "Sleep PC",
                "reply": "Putting computer to sleep, Sir."
            }

        # 1.2.4b Friday Assistant Sleep (Word 'Sleep' puts Friday to sleep)
        if not re.search(r"\b(?:pc|computer|system|workstation|windows|laptop)\b", clean_prompt):
            if re.search(
                r"\b(?:go\s+to\s+sleep|take\s+(?:a\s+)?(?:nap|rest)|enter\s+sleep\s+mode|put\s+yourself\s+to\s+sleep|time\s+to\s+sleep|shut\s+your\s+eyes|close\s+your\s+eyes)\b",
                clean_prompt
            ) or re.search(r"^(?:friday\s+)?(?:enter\s+)?sleep\s+mode(?:\s+(?:friday|now|please|sir))?$", clean_prompt) or re.search(r"^(?:sleep|rest|goodnight|nap)(?:\s+(?:friday|cosmo|now|please|sir))?$", clean_prompt) or re.search(r"^(?:friday|cosmo)[,\s]+(?:sleep|rest|goodnight|nap)$", lower) or re.search(r"^(?:sleep|rest|goodnight)[,\s]+(?:friday|cosmo)$", lower):
                return {
                    "type": "FRIDAY_SLEEP",
                    "icon": "💤",
                    "title": "Friday Asleep",
                    "reply": "Standing by, Sir. Call me whenever you need me."
                }

        # 1.2.4b2 Friday Mic & Hearing Check
        if re.search(r"^(?:mic\s+check|mic\s+test|test\s+mic|test\s+hearing|check\s+mic|can\s+you\s+hear\s+me|are\s+you\s+hearing\s+me)[.!?]?$", clean_prompt):
            return {
                "type": "MIC_TEST",
                "icon": "🎙️",
                "title": "Hearing Test: 100% Active",
                "reply": "I hear you loud and clear, Sir! Microphone is active and listening perfectly.",
                "short_label": "Hearing 100%"
            }

        # 1.2.4c Friday Assistant Wake Up
        if re.search(r"\b(?:wake(?:\s+up)?|awake|start\s+up|online)\b", clean_prompt) and not re.search(r"\b(?:pc|computer|system|windows)\b", clean_prompt):
            return {
                "type": "FRIDAY_WAKE",
                "icon": "✨",
                "title": "Friday Online",
                "reply": "Online and ready, Sir."
            }

        # 1.2.4c2 Friday Hide Yourself (Disappears from screen but stays active everywhere)
        if re.search(r"\b(?:hide\s+(?:your\s*sel\w*|ur\s*sel\w*|friday|notch|island))\b|\b(?:disappear|vanish|conceal(?:\s+(?:your\s*sel\w*|ur\s*sel\w*|friday|notch|island))?)\b|^(?:(?:friday\s*[,]?\s*)?hide[.!?]?)$|^/(?:hide|conceal)$", clean_prompt):
            return {
                "type": "FRIDAY_HIDE",
                "icon": "👻",
                "title": "Hiding Notch",
                "reply": "Hiding myself now, Sir. Just say 'Friday show yourself' whenever you need me.",
                "short_label": "Hidden"
            }

        # 1.2.4c3 Friday Show Yourself (Reappears at original notch location)
        show_match = (
            re.search(r"\b(?:show\s+(?:your\s*sel\w*|ur\s*sel\w*|friday|notch|island|up))\b", clean_prompt)
            or re.search(r"\b(?:unhide(?:\s+(?:your\s*sel\w*|ur\s*sel\w*|friday|notch|island))?)\b", clean_prompt)
            or re.search(r"\b(?:reveal(?:\s+(?:your\s*sel\w*|ur\s*sel\w*|friday|notch|island))?)\b", clean_prompt)
            or re.search(r"\b(?:come\s+back(?:\s+friday)?)\b", clean_prompt)
            or re.search(r"\b(?:bring\s+(?:back\s+)?(?:your\s*sel\w*|ur\s*sel\w*|friday|notch|island))\b", clean_prompt)
            or re.search(r"\b(?:reappear|appear)\b", clean_prompt)
            or re.search(r"^(?:(?:friday\s*[,]?\s*)?show[.!?]?)$", clean_prompt)
            or re.search(r"^/(?:show|reveal|unhide)$", clean_prompt)
        )
        if show_match:
            return {
                "type": "FRIDAY_SHOW",
                "icon": "✨",
                "title": "Friday Online",
                "reply": "I am back at your service, Sir.",
                "short_label": "Online"
            }

        # 1.2.4c4 Friday Music Mode (Stops listening completely, displays only pause button on notch)
        if re.search(
            r"\b(?:music\s+mode|activate\s+music\s+mode|turn\s+on\s+music\s+mode|switch\s+to\s+music\s+mode|"
            r"enable\s+music\s+mode|start\s+music\s+mode|enter\s+music\s+mode)\b|"
            r"^(?:music\s+mode|play(?:ing)?\s+music\s+mode)$|"
            r"^(?:(?:i\s+am|im|i\'m)\s+)?(?:hearing|listening)(?:\s+to)?\s+(?:music|songs?)$|"
            r"\b(?:should\s+not\s+hear\s+me|don\'?t\s+(?:hear|listen\s+to)\s+me|stop\s+(?:hearing|listening\s+to)\s+me)\b.*?\b(?:music|songs?)\b|"
            r"^/(?:music|musicmode)$",
            clean_prompt,
            re.IGNORECASE
        ):
            return {
                "type": "FRIDAY_MUSIC_MODE",
                "icon": "🎵",
                "title": "Music Mode",
                "reply": "Music mode activated, Sir. I will stop listening until you tap the pause button.",
                "short_label": "Music Mode"
            }

        # 1.2.4c5 Friday Exit Music Mode
        if re.search(r"\b(?:exit\s+music\s+mode|turn\s+off\s+music\s+mode|disable\s+music\s+mode|stop\s+music\s+mode|leave\s+music\s+mode)\b|^/(?:exitmusic|closemusic|stopmusic)$", clean_prompt):
            return {
                "type": "FRIDAY_EXIT_MUSIC_MODE",
                "icon": "✨",
                "title": "Normal Mode",
                "reply": "Music mode disabled, Sir.",
                "short_label": "Normal Mode"
            }

        # 1.2.4c6 Friday Open Standalone Settings Window
        if re.search(
            r"^(?:/?(?:settings|config|preferences|setup)|(?:open|show|launch|bring\s+up|display)\s+(?:the\s+)?(?:friday\s+)?(?:settings|preferences|config(?:uration)?|setup)(?:\s+window)?|(?:friday\s+)?(?:settings|preferences|config)\s+window)$",
            clean_prompt,
            re.IGNORECASE
        ):
            return {
                "type": "FRIDAY_OPEN_SETTINGS",
                "icon": "⚙️",
                "title": "Friday Settings",
                "reply": "Opening Friday Settings, Sir.",
                "short_label": "Settings"
            }

        # 1.2.4c6a Friday Voice & Audio Settings Window directly
        if re.search(
            r"^(?:/?(?:voice\s+settings|audio\s+settings|voice\s+volume\s+settings)|(?:open|show|launch|display)\s+(?:the\s+)?(?:friday\s+)?(?:voice|audio|volume)\s+settings(?:\s+window)?)$",
            clean_prompt,
            re.IGNORECASE
        ):
            return {
                "type": "FRIDAY_OPEN_SETTINGS",
                "initial_category": "audio",
                "icon": "🎙️",
                "title": "Voice Settings",
                "reply": "Opening Friday Audio and Voice Settings, Sir.",
                "short_label": "Voice Settings"
            }

        # 1.2.4c6a2 Friday Permissions & Security Settings Window directly
        if re.search(
            r"^(?:/?(?:permission\s+settings|permissions\s+settings|security\s+settings|action\s+permissions)|(?:open|show|launch|display)\s+(?:the\s+)?(?:friday\s+)?(?:permissions?|security|action\s+permissions?)\s+settings(?:\s+window)?|(?:open|launch)\s+(?:friday\s+)?permissions(?:\s+window)?)$",
            clean_prompt,
            re.IGNORECASE
        ):
            return {
                "type": "FRIDAY_OPEN_SETTINGS",
                "initial_category": "permissions",
                "icon": "🛡️",
                "title": "Permissions Settings",
                "reply": "Opening Friday Permissions and Security Settings, Sir.",
                "short_label": "Permissions"
            }

        # 1.2.4c6a3 Friday Face Lock Settings Window directly
        if re.search(
            r"^(?:/?(?:face\s*lock\s+settings|facelock\s+settings|face\s*id\s+settings|biometric\s+settings)|(?:open|show|launch|display)\s+(?:the\s+)?(?:friday\s+)?(?:face\s*lock|facelock|face\s*id|biometric)\s+settings(?:\s+window)?)$",
            clean_prompt,
            re.IGNORECASE
        ):
            return {
                "type": "FRIDAY_OPEN_SETTINGS",
                "initial_category": "permissions",
                "icon": "👤",
                "title": "Face Lock Settings",
                "reply": "Opening Friday Face Lock and Biometric Settings, Sir.",
                "short_label": "Face Lock Settings"
            }

        # 1.2.4c6c Friday Biometric Face Unlock
        if re.search(
            r"^(?:/?(?:unlock\s+(?:with\s+)?face|face\s+unlock|unlock\s+friday|scan\s+(?:my\s+)?face|verify\s+(?:my\s+)?face|look\s+at\s+(?:my\s+)?face|face\s+recognition\s+unlock)|(?:friday\s+)?(?:unlock\s+(?:with\s+)?face|face\s+unlock|scan\s+my\s+face|verify\s+my\s+face))$",
            clean_prompt,
            re.IGNORECASE
        ):
            return {
                "type": "FRIDAY_FACE_UNLOCK",
                "icon": "👤",
                "title": "Face Unlock",
                "reply": "Scanning your face, Sir...",
                "short_label": "Face Unlock"
            }

        # 1.2.4c6d Friday Session Lock
        if re.search(
            r"^(?:/?(?:lock\s+friday|lock\s+session|lock\s+bot|lock\s+agent)|(?:friday\s+)?(?:lock\s+session|lock\s+friday))$",
            clean_prompt,
            re.IGNORECASE
        ):
            return {
                "type": "FRIDAY_LOCK_SESSION",
                "icon": "🔒",
                "title": "Lock Session",
                "reply": "Locking Friday session, Sir.",
                "short_label": "Session Locked"
            }

        # 1.2.4c6b Friday Direct Voice Volume Control
        vol_match = re.search(
            r"^(?:friday\s+)?(?:set|change|adjust)\s+(?:friday(?:'s)?\s+)?(?:voice|speech)\s+volume\s+(?:to\s+)?(\d{1,3})\s*%?$|"
            r"^(?:friday\s+)?(?:voice|speech)\s+volume\s+(?:to\s+)?(\d{1,3})\s*%?$|"
            r"^/?(?:voicevol|voice_volume|vvol)(?:\s+(\d{1,3}))?\s*%?$",
            clean_prompt,
            re.IGNORECASE
        )
        if vol_match:
            val_str = vol_match.group(1) or vol_match.group(2) or vol_match.group(3)
            vol_val = max(0, min(100, int(val_str))) if val_str else 100
            return {
                "type": "FRIDAY_SET_VOICE_VOLUME",
                "volume": vol_val,
                "icon": "🔊" if vol_val > 0 else "🔇",
                "title": "Voice Volume",
                "reply": f"Adjusting voice volume to {vol_val}%, Sir.",
                "short_label": f"Voice Vol {vol_val}%"
            }

        # 1.2.4d Friday Complete Shutdown ("Hell" kill switch & explicit Friday shutdown commands)
        if (
            re.search(
                r"^/?(?:shut\s*down\s+friday|close\s+friday|exit\s+friday|quit\s+friday|kill\s+friday|terminate\s+friday)$|"
                r"^/?(?:friday\s+)?(?:terminate\s+yourself|exit\s+yourself)$|"
                r"^/?(?:hell|hell\s+friday|friday\s+hell|go\s+to\s+hell|go\s+to\s+hell\s+friday|friday\s+go\s+to\s+hell|to\s+hell\s+with\s+(?:you|friday)|just\s+go\s+to\s+hell)$",
                clean_prompt
            )
            or re.search(r"\b(?:go\s+to\s+hell(?:\s+friday)?|to\s+hell\s+with\s+(?:you|friday)|shut\s*down\s+friday|kill\s+friday|terminate\s+friday)\b", clean_prompt)
        ) and not re.search(r"\b(?:what\s+the\s+hell|who\s+the\s+hell|why\s+the\s+hell|how\s+the\s+hell|hell\s+no|don'?t|do\s+not|never)\b", clean_prompt):
            return {
                "type": "FRIDAY_SHUTDOWN",
                "icon": "🛑",
                "title": "Shutting Down Friday",
                "reply": "Shutting down Friday completely. Goodbye, Sir.",
                "short_label": "Shutting Down"
            }

        # 1.2.5 Lock PC
        if re.search(r"^(?:lock(?:\s+(?:my\s+)?(?:pc|computer|workstation|screen))?|lock\s+screen)$", clean_prompt):
            return {
                "type": "SYSTEM_POWER",
                "action": "LOCK",
                "icon": "🔒",
                "title": "Workstation Locked",
                "reply": "Locking workstation for you, Sir."
            }

        # 1.2.6 Battery Watching & Telemetry
        if (
            re.search(
                r"^(?:what(?:'s|\s+is)\s+(?:my\s+)?battery(?:\s+(?:percentage|percent|level|status))?|"
                r"battery(?:\s+(?:percentage|percent|level|status))?|"
                r"check\s+battery|"
                r"how\s+much\s+battery(?:\s+is\s+left)?|"
                r"is\s+my\s+laptop\s+charging|"
                r"is\s+(?:the\s+)?(?:laptop|pc|computer)\s+charging|"
                r"power\s+status|"
                r"system\s+power)$",
                clean_prompt
            )
            or clean_prompt in ("/battery", "/power", "battery")
            or lower in ("/battery", "/power")
        ):
            return {
                "type": "BATTERY_STATUS",
                "icon": "🔋",
                "title": "Checking Battery",
                "reply": "Checking system battery telemetry, Sir...",
                "short_label": "Battery Status"
            }

        # 1.2.6.2 Battery 95% Charge Protection & Cut-Off
        if (
            re.search(
                r"^(?:(?:enable|turn\s+on|activate|start)\s+(?:battery\s+protection|charge\s+limit|95%?\s+limit)|"
                r"(?:disable|turn\s+off|deactivate|stop)\s+(?:battery\s+protection|charge\s+limit)|"
                r"stop\s+charging(?:\s+(?:my\s+)?(?:laptop|pc|computer))?|"
                r"battery\s+protection(?:\s+status)?|"
                r"(?:charge|battery)\s+cutoff|"
                r"protect(?:\s+my)?\s+battery|"
                r"limit\s+battery(?:\s+to\s+95%?)?)$",
                clean_prompt
            )
            or clean_prompt in ("/battery_protect", "/protect_battery", "battery protection", "stop charging")
            or lower in ("/battery_protect", "/protect_battery")
        ):
            is_disable = bool(re.search(r"\b(disable|turn\s+off|deactivate|cancel)\b", clean_prompt))
            return {
                "type": "BATTERY_PROTECT",
                "action": "disable" if is_disable else "enable",
                "icon": "🛡️",
                "title": "Battery Protection",
                "reply": "Configuring 95% battery charge protection protocol, Sir.",
                "short_label": "Battery Protection"
            }

        # 1.2.6.5 Cache & Conversation History Management
        if (
            re.search(
                r"^(?:(?:can\s+you\s+|please\s+)?(?:clear|clean|empty|wipe|purge|delete|reset)\s+(?:the\s+)?(?:friday\s+)?(?:cache|temporary\s+files|temp\s+files)|"
                r"(?:can\s+you\s+|please\s+)?(?:clear|clean|empty|wipe|purge|delete|reset)\s+(?:the\s+)?(?:conversation\s+history|chat\s+history|order\s+history|previous\s+orders|orders\s+history|history|orders)|"
                r"(?:can\s+you\s+|please\s+)?(?:clear|wipe)\s+(?:everything\s+in\s+)?cache|"
                r"/clearcache|/cleartemp|/clear_cache)$",
                clean_prompt
            )
            or clean_prompt in ("/clearcache", "/cleartemp", "/clear_cache", "clear cache", "clean cache")
            or lower in ("/clearcache", "/cleartemp", "/clear_cache")
        ):
            clear_history_only = bool(re.search(r"\b(conversation|chat|order|orders|history)\b", clean_prompt) and not re.search(r"\b(cache|temp|temporary)\b", clean_prompt))
            return {
                "type": "CACHE_CONTROL",
                "action": "clear_history" if clear_history_only else "clear_all",
                "icon": "🧹",
                "title": "Clearing History" if clear_history_only else "Clearing Cache",
                "reply": "Clearing conversation history and past orders, Sir." if clear_history_only else "Purging temporary cache, screenshots, voice clips, and past orders, Sir.",
                "short_label": "Clear History" if clear_history_only else "Clear Cache"
            }

        if (
            re.search(r"^(?:(?:check|get|show|view)\s+(?:the\s+)?(?:friday\s+)?cache(?:\s+status|\s+size|\s+info)?|cache\s+(?:status|size|info)|how\s+much\s+cache)$", clean_prompt)
            or clean_prompt in ("/cache", "cache status", "cache info")
            or lower in ("/cache", "cache status")
        ):
            return {
                "type": "CACHE_CONTROL",
                "action": "status",
                "icon": "💾",
                "title": "Cache Telemetry",
                "reply": "Checking Friday cache footprint and telemetry, Sir...",
                "short_label": "Cache Status"
            }

        # 1.2.7 Entire Master Sound Control (Volume, Mute, Unmute)
        # 1.2.7.1 Mute
        if (
            re.search(r"^(?:mute(?:\s+(?:sound|audio|volume|pc|system|computer))?|silence\s+audio|turn\s+off\s+sound)$", clean_prompt)
            or clean_prompt in ("/mute", "mute")
            or lower in ("/mute",)
        ):
            return {
                "type": "VOLUME_MUTE",
                "icon": "🔇",
                "title": "Muting Audio",
                "reply": "Muting master audio, Sir.",
                "short_label": "Mute Audio"
            }

        # 1.2.7.2 Unmute
        if (
            re.search(r"^(?:unmute(?:\s+(?:sound|audio|volume|pc|system|computer))?|turn\s+sound\s+(?:back\s+)?on|restore\s+sound)$", clean_prompt)
            or clean_prompt in ("/unmute", "unmute")
            or lower in ("/unmute",)
        ):
            return {
                "type": "VOLUME_UNMUTE",
                "icon": "🔊",
                "title": "Unmuting Audio",
                "reply": "Unmuting master audio, Sir.",
                "short_label": "Unmute Audio"
            }

        # 1.2.7.3 Explicit Volume Level (e.g. "set volume to 80%", "volume 50", "max volume")
        if re.search(r"^(?:max\s+volume|maximum\s+volume|full\s+volume|volume\s+100)$", clean_prompt):
            return {
                "type": "VOLUME_SET",
                "level": 100,
                "icon": "🔊",
                "title": "Setting Volume 100%",
                "reply": "Setting master volume to 100%, Sir.",
                "short_label": "Volume 100%"
            }

        if re.search(r"^(?:min\s+volume|minimum\s+volume|zero\s+volume|volume\s+0)$", clean_prompt):
            return {
                "type": "VOLUME_SET",
                "level": 0,
                "icon": "🔇",
                "title": "Setting Volume 0%",
                "reply": "Setting master volume to 0%, Sir.",
                "short_label": "Volume 0%"
            }

        vm = (
            re.search(
                r"^(?:(?:set|change|adjust|put|turn)\s+(?:my\s+|the\s+)?(?:volume|vol|sound)\s+(?:up\s+to|down\s+to|at|to)|"
                r"turn\s+(?:my\s+|the\s+)?(?:volume|vol)\s+(?:up\s+to|down\s+to|to)|"
                r"turn\s+(?:it\s+)?(?:up\s+to|down\s+to|to)|"
                r"(?:volume|vol)\s+(?:to|at)?)\s*(\d+)\s*(?:%|percent)?$",
                clean_prompt
            )
            or re.search(r"^(?:volume|vol)\s+(\d+)\s*(?:%|percent)?$", clean_prompt)
            or re.search(r"^/volume\s+(\d+)$", clean_prompt)
            or re.search(r"\b(?:turn\s+(?:my\s+|the\s+)?volume\s+(?:up\s+to|down\s+to|to))\s+(\d+)%?\b", clean_prompt)
        )
        if vm:
            target_lvl = max(0, min(100, int(vm.group(1))))
            return {
                "type": "VOLUME_SET",
                "level": target_lvl,
                "icon": "🔊",
                "title": f"Setting Volume {target_lvl}%",
                "reply": f"Setting master volume to {target_lvl}%, Sir.",
                "short_label": f"Volume {target_lvl}%"
            }

        # 1.2.7.4 Relative Volume Adjustment (Volume Up / Down / Louder / Quieter)
        vup = re.search(
            r"^(?:volume\s+up|increase\s+(?:the\s+)?volume|turn\s+it\s+up(?:\s+a\s+bit)?|turn\s+(?:the\s+)?volume\s+up|turn\s+up\s+(?:the\s+)?volume|turn\s+(?:the\s+)?sound\s+up|make\s+it\s+louder|louder|raise\s+(?:the\s+)?volume|boost\s+volume)(?:\s+(?:by\s+)?(\d+)%?)?$",
            clean_prompt
        )
        if vup:
            amt = int(vup.group(1)) if vup.group(1) else 10
            return {
                "type": "VOLUME_CHANGE",
                "delta": amt,
                "icon": "🔊",
                "title": f"Volume +{amt}%",
                "reply": f"Increasing volume by {amt}%, Sir.",
                "short_label": f"Volume +{amt}%"
            }

        vdown = re.search(
            r"^(?:volume\s+down|decrease\s+(?:the\s+)?volume|turn\s+it\s+down(?:\s+a\s+bit)?|turn\s+(?:the\s+)?volume\s+down|turn\s+down\s+(?:the\s+)?volume|turn\s+(?:the\s+)?sound\s+down|make\s+it\s+quieter|quieter|lower\s+(?:the\s+)?volume|soften\s+volume|softer)(?:\s+(?:by\s+)?(\d+)%?)?$",
            clean_prompt
        )
        if vdown:
            amt = int(vdown.group(1)) if vdown.group(1) else 10
            return {
                "type": "VOLUME_CHANGE",
                "delta": -amt,
                "icon": "🔉",
                "title": f"Volume -{amt}%",
                "reply": f"Decreasing volume by {amt}%, Sir.",
                "short_label": f"Volume -{amt}%"
            }

        # 1.2.7.5 Volume Status / Query
        if (
            re.search(r"^(?:what(?:'s|\s+is)\s+(?:the\s+)?volume|check\s+volume|current\s+volume|sound\s+level|volume\s+level|volume\s+status|what\s+is\s+my\s+sound\s+level)$", clean_prompt)
            or clean_prompt in ("/volume", "volume", "/sound")
            or lower in ("/volume", "/sound")
        ):
            return {
                "type": "VOLUME_STATUS",
                "icon": "🔊",
                "title": "Checking Volume",
                "reply": "Checking master volume level, Sir...",
                "short_label": "Volume Status"
            }

        # 1.3 Spotify & Music Automation Intents
        # 1.3.1 Media Playback Controls (Pause, Resume, Next, Previous)
        if re.search(r"^(?:pause\s+(?:the\s+)?(?:music|song|track|spotify)|stop\s+(?:playing\s+)?(?:the\s+)?(?:music|song|track|spotify)|pause)$", clean_prompt):
            return {
                "type": "SPOTIFY_CONTROL",
                "action": "PAUSE",
                "icon": "⏸️",
                "title": "Spotify: Paused",
                "reply": "Paused music on Spotify, Sir."
            }

        if re.search(r"^(?:resume|unpause|continue)(?:\s+(?:the\s+)?(?:music|song|track|spotify|playing))?$", clean_prompt):
            return {
                "type": "SPOTIFY_CONTROL",
                "action": "RESUME",
                "icon": "▶️",
                "title": "Spotify: Resumed",
                "reply": "Resumed music playback on Spotify, Sir."
            }

        if re.search(r"^(?:next\s+(?:song|track|music)|skip\s+(?:this\s+)?(?:song|track)|skip)$", clean_prompt):
            return {
                "type": "SPOTIFY_CONTROL",
                "action": "NEXT",
                "icon": "⏭️",
                "title": "Spotify: Next",
                "reply": "Skipping to the next track on Spotify, Sir."
            }

        if re.search(r"^(?:previous\s+(?:song|track)|prev\s+(?:song|track)|last\s+song|go back\s+(?:a\s+)?song)$", clean_prompt):
            return {
                "type": "SPOTIFY_CONTROL",
                "action": "PREVIOUS",
                "icon": "⏮️",
                "title": "Spotify: Previous",
                "reply": "Returning to the previous track, Sir."
            }

        # 1.3.2 "open spotify and play music" / "open spotify and play songs" / "launch spotify and play"
        if re.search(r"^(?:open|launch|start)\s+spotify\s+and\s+play(?:\s+(?:some\s+)?(?:music|songs?))?$", clean_prompt):
            return {
                "type": "SPOTIFY_PLAY",
                "query": None,
                "icon": "🎵",
                "title": "Spotify: Playing",
                "reply": "Opening Spotify and playing your music, Sir."
            }

        # 1.3.3 "play music on spotify" / "play spotify"
        if re.search(r"^(?:play\s+(?:some\s+)?(?:music|songs?)\s+(?:on|in)\s+spotify|play\s+spotify)$", clean_prompt):
            return {
                "type": "SPOTIFY_PLAY",
                "query": None,
                "icon": "🎵",
                "title": "Spotify: Playing",
                "reply": "Starting Spotify music playback, Sir."
            }

        # 1.3.4 "play [song/artist/genre] on spotify"
        spotify_search_match = re.search(r"^(?:play|put on|start playing)\s+(.+?)\s+(?:on|in)\s+spotify$", clean_prompt)
        if spotify_search_match:
            song_query = spotify_search_match.group(1).strip()
            return {
                "type": "SPOTIFY_PLAY",
                "query": song_query,
                "icon": "🎵",
                "title": f"Spotify: {song_query.title()}",
                "reply": f"Playing '{song_query.title()}' on Spotify, Sir."
            }

        # 1.3.5 General "play music" / "play some music" / "put on some music"
        if re.search(r"^(?:play\s+(?:some\s+)?(?:music|songs?)|put on\s+(?:some\s+)?(?:music|songs?)|start\s+(?:playing\s+)?(?:some\s+)?(?:music|songs?))$", clean_prompt):
            return {
                "type": "SPOTIFY_PLAY",
                "query": None,
                "icon": "🎵",
                "title": "Spotify: Playing",
                "reply": "Opening Spotify and starting your music, Sir."
            }

        # 1.3.6 Quick Genre Play: "play lofi", "play phonk", "play jazz"
        genre_match = re.search(r"^(?:play|put on)\s+(lo-?fi|phonk|jazz|rock|pop|classical|ambient|chill|workout|synthwave)(?:\s+music|\s+beats|\s+songs?)?$", clean_prompt)
        if genre_match:
            g_name = genre_match.group(1).strip()
            return {
                "type": "SPOTIFY_PLAY",
                "query": f"{g_name} beats",
                "icon": "🎵",
                "title": f"Spotify: {g_name.title()}",
                "reply": f"Playing {g_name.title()} beats on Spotify, Sir."
            }

        # 1.3.7 General Play Song / Artist Intent: "play starboy", "play coldplay", "play shape of you"
        general_play_match = re.search(r"^(?:play|put on|start playing)\s+(.+)$", clean_prompt)
        if general_play_match:
            q_cand = general_play_match.group(1).strip()
            # Exclude non-media targets
            if not any(k in q_cand for k in ["youtube", "game", "with me", "roleplay", "video", "clip", "screen"]):
                return {
                    "type": "SPOTIFY_PLAY",
                    "query": q_cand,
                    "icon": "🎵",
                    "title": f"Spotify: {q_cand.title()}",
                    "reply": f"Playing '{q_cand.title()}' on Spotify, Sir."
                }

        # 1. Download Intents: "download https://...", "download file from https://..."
        url_match = re.search(r"https?://\S+", raw)
        if url_match and any(w in clean_prompt for w in ["download", "save", "fetch", "grab", "get"]):
            url = url_match.group(0)
            return {
                "type": "DOWNLOAD",
                "url": url,
                "icon": "📥",
                "title": "Downloading File",
                "reply": f"Starting download from {url} directly to your Downloads folder."
            }

        # 1.5 YouTube Search & Video Intents: "play music on youtube", "search youtube for lo-fi"
        yt_match = re.search(r"(?:play|search|find|listen to)\s+(.+?)\s+(?:on|in)\s+youtube", clean_prompt)
        if yt_match:
            song = yt_match.group(1).strip()
            yt_url = f"https://www.youtube.com/results?search_query={urllib.parse.quote_plus(song)}"
            return {
                "type": "APP_LAUNCH",
                "app_query": "youtube",
                "display_name": f"YouTube: {song.title()}",
                "target": yt_url,
                "icon": "▶️",
                "title": f"YouTube: {song.title()}",
                "reply": f"Playing {song} on YouTube for you, Sir."
            }

        # 1.8 Explicit In-Chrome Actions: e.g. "open youtube in chrome", "search python on chrome"
        chrome_match = re.match(r"^(?:open|launch|go to|search|look up)\s+(.+?)\s+(?:in|on)\s+(?:google\s+)?chrom(?:e)?$", clean_prompt)
        if chrome_match:
            target = chrome_match.group(1).strip()
            chrome_exe = app_launcher._app_paths.get("chrome", "chrome.exe")
            target_clean = re.sub(r"^(?:a|an|the|my)\s+", "", target).strip()

            # Location and Maps redirect for Chrome queries
            if any(k in target.lower() for k in ["near me", "around me", "nearby", "close to me", "in my area"]):
                loc_cat = re.sub(r"\s+(?:near\s+me|around\s+me|nearby|close\s+to\s+me|in\s+my\s+area)", "", target).strip()
                loc_cat = re.sub(r"^(?:maps\s+(?:for\s+)?|location\s+(?:for\s+)?|find\s+|some\s+|a\s+|the\s+)", "", loc_cat).strip()
                if loc_cat:
                    return {
                        "type": "LOCATION_SEARCH",
                        "category": loc_cat,
                        "icon": "📍",
                        "title": f"Finding {loc_cat.title()}",
                        "reply": f"Searching for {loc_cat.title()} near you in Chrome, Sir...",
                        "short_label": f"Find {loc_cat.title()[:16]}"
                    }
            if target.lower() in ("maps", "google maps", "google map", "location", "location and maps", "maps and location"):
                return {
                    "type": "APP_LAUNCH_EXPLICIT",
                    "cmd": f'"{chrome_exe}" "https://www.google.com/maps"',
                    "display_name": "Google Maps",
                    "icon": "🗺️",
                    "title": "Opening Google Maps",
                    "reply": "Opening Google Maps in Chrome for you, Sir."
                }

            site = app_launcher.find_app(target_clean) or app_launcher.find_app(target)
            if site and (site[1].startswith("http://") or site[1].startswith("https://")):
                return {
                    "type": "APP_LAUNCH_EXPLICIT",
                    "cmd": f'"{chrome_exe}" "{site[1]}"',
                    "display_name": site[0],
                    "icon": "🌐",
                    "title": f"Opening {site[0]}",
                    "reply": f"Opening {site[0]} in Chrome for you, Sir."
                }
            elif any(target_clean.endswith(tld) for tld in [".com", ".org", ".net", ".io", ".tv", ".ai", ".co", ".app"]):
                url = target_clean if target_clean.startswith("http") else f"https://{target_clean}"
                return {
                    "type": "APP_LAUNCH_EXPLICIT",
                    "cmd": f'"{chrome_exe}" "{url}"',
                    "display_name": target_clean.title(),
                    "icon": "🌐",
                    "title": f"Opening {target_clean.title()}",
                    "reply": f"Opening {target_clean.title()} in Chrome for you, Sir."
                }
            else:
                search_url = f"https://www.google.com/search?q={urllib.parse.quote_plus(target)}"
                return {
                    "type": "APP_LAUNCH_EXPLICIT",
                    "cmd": f'"{chrome_exe}" "{search_url}"',
                    "display_name": f"Google: {target.title()}",
                    "icon": "🌐",
                    "title": f"Searching Chrome",
                    "reply": f"Searching for '{target}' in Chrome, Sir."
                }

        # 1.9 Focus & Custom Timer Intents
        if clean_prompt in ("cancel timer", "stop timer", "reset timer", "/timer cancel", "/timer stop"):
            return {
                "type": "CANCEL_TIMER",
                "icon": "⏹️",
                "title": "Timer Cancelled",
                "reply": "Focus timer was stopped, Sir."
            }
        if clean_prompt in ("timer", "custom timer", "set timer", "start timer", "set a timer", "start a timer", "/timer"):
            return {
                "type": "CUSTOM_TIMER_PROMPT",
                "icon": "⏱️",
                "title": "Set Custom Timer",
                "reply": "Please specify your custom timer duration, Sir (e.g. 'timer 10m', 'timer 45m', 'timer 1h 30m', 'timer 90s')."
            }
        timer_cmd_match = re.match(r"^(?:/timer|custom timer|set\s+(?:a\s+)?timer|start\s+(?:a\s+)?timer|timer)\s*(.*)$", clean_prompt)
        slash_m_match = re.match(r"^/(\d+)m$", clean_prompt)
        if timer_cmd_match or slash_m_match:
            duration_text = slash_m_match.group(1) + "m" if slash_m_match else timer_cmd_match.group(1).strip()
            if duration_text:
                from timer import parse_duration, format_duration
                total_sec = parse_duration(duration_text)
                if total_sec and total_sec > 0:
                    dur_str = format_duration(total_sec)
                    mins = max(1, round(total_sec / 60))
                    return {
                        "type": "TIMER",
                        "total_seconds": total_sec,
                        "minutes": mins,
                        "duration_str": dur_str,
                        "icon": "⏱️",
                        "title": f"Focus Timer ({dur_str})",
                        "reply": f"Started your {dur_str} focus timer, Sir."
                    }

        # 1.94a Screen Vision & Understanding Intents (Milestone Hybrid Powerhouse)
        # e.g. "what's on my screen", "look at my screen", "explain my screen", "diagnose this error", "what am i looking at"
        if re.search(r"^(?:what(?:'s|\s+is)\s+(?:on\s+)?(?:my\s+)?screen|look\s+at\s+(?:my\s+)?screen|see\s+(?:my\s+)?screen|explain\s+(?:my\s+|the\s+)?screen|diagnose\s+(?:this\s+)?(?:error|screen|issue)|what\s+(?:error\s+is\s+this|am\s+i\s+looking\s+at)|check\s+(?:my\s+)?screen)$", clean_prompt) \
           or re.search(r"\b(?:what(?:'s|\s+is)\s+on\s+(?:my\s+)?screen|look\s+at\s+(?:my\s+)?screen|diagnose\s+this\s+error)\b", clean_prompt) \
           or re.match(r"^/(?:vision|analyze|screenlook)(?:\s+(.*))?$", clean_prompt):
            v_m = re.match(r"^/(?:vision|analyze|screenlook)(?:\s+(.*))?$", clean_prompt)
            v_query = v_m.group(1).strip() if (v_m and v_m.group(1)) else clean_prompt
            return {
                "type": "SCREEN_VISION",
                "query": v_query,
                "icon": "👁️",
                "title": "Screen Vision",
                "reply": "Analyzing your screen right now, Sir.",
                "short_label": "Analyzing Screen"
            }

        # 1.94b Screen Read Text Out Loud Intents
        # e.g. "read my screen", "read this out to me", "read the text on screen"
        if re.search(r"^(?:read\s+(?:my\s+|the\s+)?screen|read\s+(?:this\s+)?(?:out\s+)?(?:to\s+me)?|read\s+(?:the\s+)?text\s+on\s+screen)$", clean_prompt) \
           or re.search(r"\b(?:read\s+(?:my\s+)?screen|read\s+this\s+out(?:\s+to\s+me)?)\b", clean_prompt) \
           or re.search(r"^/(?:readscreen|screenread)$", clean_prompt):
            return {
                "type": "SCREEN_READ",
                "icon": "📖",
                "title": "Reading Screen",
                "reply": "Reading text from your screen, Sir.",
                "short_label": "Reading Screen"
            }

        # 1.94c Screen Scroll & Page Navigation Intents
        # e.g. "to the next page", "next page", "page down", "scroll down to pages", "scroll down pages",
        #      "scroll down 2 pages", "scroll down a bit", "scroll down in edge", "previous page", "scroll to top"
        scroll_intent = None
        NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "couple": 2, "few": 3, "a": 1}

        # Jump / scroll directly to a specific page number (e.g., "scroll down to page 90", "go to page 90")
        m_goto_pg = re.search(
            r"\b(?:scroll(?:\s+(?:down|up))?\s+to|go\s+to|jump\s+to|turn\s+to|skip\s+to|open)\s+page\s+(?:number\s+)?(\d+)\b"
            r"|\bscroll\s+(?:down|up)?\s*page\s+(\d+)\b",
            clean_prompt,
        )
        if m_goto_pg:
            pg_num = int(m_goto_pg.group(1) or m_goto_pg.group(2))
            scroll_intent = {
                "direction": "goto",
                "unit": "goto_page",
                "count": max(1, pg_num),
                "amount": max(1, pg_num),
                "target_app": "pdf",
            }

        # Boundary scrolling (top / bottom)
        elif re.search(r"\b(?:scroll\s+(?:to\s+(?:the\s+)?|all\s+the\s+way\s+to\s+(?:the\s+)?)(?:top|beginning)|go\s+to\s+(?:the\s+)?top)\b", clean_prompt):
            scroll_intent = {"direction": "top", "unit": "all", "count": 1, "amount": 0, "target_app": None}
        elif re.search(r"\b(?:scroll\s+(?:to\s+(?:the\s+)?|all\s+the\s+way\s+to\s+(?:the\s+)?)(?:bottom|end)|go\s+to\s+(?:the\s+)?bottom)\b", clean_prompt):
            scroll_intent = {"direction": "bottom", "unit": "all", "count": 1, "amount": 0, "target_app": None}

        # Page down / next page
        elif re.search(r"^(?:(?:to\s+|go\s+to\s+|turn\s+to\s+|flip\s+to\s+)?(?:the\s+)?next\s+page|page\s+down)$", clean_prompt) \
             or re.search(r"\b(?:(?:turn|flip|move|advance)\s+to\s+(?:the\s+)?next\s+page)\b", clean_prompt):
            scroll_intent = {"direction": "down", "unit": "page", "count": 1, "amount": 10, "target_app": None}

        # Page up / previous page
        elif re.search(r"^(?:(?:to\s+|go\s+to\s+|turn\s+to\s+|flip\s+to\s+)?(?:the\s+)?(?:previous|prev|prior|last)\s+page|page\s+up)$", clean_prompt) \
             or re.search(r"\b(?:(?:turn|flip|move)\s+to\s+(?:the\s+)?(?:previous|prior)\s+page)\b", clean_prompt):
            scroll_intent = {"direction": "up", "unit": "page", "count": 1, "amount": 10, "target_app": None}

        # General "scroll down / up" with optional pages / count / app / modifiers
        elif re.search(r"\bscroll\b", clean_prompt) or re.search(r"\bpage\s+(?:down|up)\b", clean_prompt):
            m = re.search(
                r"\bscroll(?:\s+(?:the\s+)?page)?\s+(down|up)"
                r"(?:\s+(?:to\s+)?(?:pages?|the\s+next\s+page))?"
                r"(?:\s+(?:by\s+)?(\d+|one|two|three|four|five|couple|few)\s+pages?)?"
                r"(?:\s+(?:a\s+bit|a\s+little|slightly|more|further))?"
                r"(?:\s+(?:in|on)\s+(edge|chrome|brave|firefox|pdf|browser))?\b",
                clean_prompt
            )
            if not m:
                # Fallback: "scroll the page (down|up)" or "scroll (down|up)"
                m2 = re.search(r"\bscroll\s+(?:the\s+page\s+)?(down|up)\b", clean_prompt)
                d = m2.group(1).lower() if m2 else ("down" if "down" in clean_prompt else "up")
                scroll_intent = {
                    "direction": d,
                    "unit": "page" if "page" in clean_prompt else "line",
                    "count": 1,
                    "amount": 8,
                    "target_app": None
                }
            else:
                d = m.group(1).lower()
                num_str = m.group(2)
                app_target = m.group(3)
                cnt = 1
                if num_str:
                    cnt = int(num_str) if num_str.isdigit() else NUM_WORDS.get(num_str.lower(), 1)

                is_page = bool("page" in clean_prompt)
                is_bit = bool(re.search(r"\b(?:a\s+bit|a\s+little|slightly)\b", clean_prompt))
                is_more = bool(re.search(r"\b(?:more|further|lot)\b", clean_prompt))
                amt = 4 if is_bit else (12 if is_more else 8)

                scroll_intent = {
                    "direction": d,
                    "unit": "page" if is_page else "line",
                    "count": cnt,
                    "amount": amt,
                    "target_app": app_target
                }

        if scroll_intent:
            d = scroll_intent["direction"]
            u = scroll_intent["unit"]
            cnt = scroll_intent.get("count", 1)
            target_app = scroll_intent.get("target_app")

            if d == "top":
                reply = "Scrolling to the top for you, Sir."
                title = "Scroll to Top"
            elif d == "bottom":
                reply = "Scrolling to the bottom for you, Sir."
                title = "Scroll to Bottom"
            elif u == "goto_page":
                reply = f"Jumping to page {cnt} for you, Sir."
                title = f"Page {cnt}"
            elif u == "page":
                if cnt > 1:
                    reply = f"Scrolling {d} {cnt} pages for you, Sir."
                    title = f"Scroll {d.title()} ({cnt} Pages)"
                else:
                    reply = f"Turning to the {'next' if d == 'down' else 'previous'} page for you, Sir."
                    title = f"Page {'Down' if d == 'down' else 'Up'}"
            else:
                reply = f"Scrolling {d} for you, Sir."
                title = f"Scroll {d.title()}"

            return {
                "type": "SCREEN_SCROLL",
                "direction": d,
                "unit": u,
                "count": cnt,
                "amount": scroll_intent.get("amount", 8),
                "target_app": target_app,
                "icon": "📜",
                "title": title,
                "reply": reply,
                "short_label": title
            }

        # 1.94 Virtual Mouse & Remote Trackpad Intent
        # e.g. "virtual mouse", "/mouse", "/trackpad", "show ghost cursor", "hide ghost cursor",
        # "move mouse to 500 500", "move cursor to 500 500", "click mouse", "double click mouse", "/vscreen"
        if (
            re.search(
                r"^(?:/?(?:mouse|trackpad|virtual\s*mouse|virtual\s*cursor|ghost\s*cursor|vscreen|virtual\s*screen)|"
                r"(?:show|enable|activate|open)\s+(?:the\s+)?(?:ghost\s*cursor|virtual\s*mouse|trackpad|virtual\s*screen|vscreen)|"
                r"(?:hide|disable|turn\s*off)\s+(?:the\s+)?(?:ghost\s*cursor|virtual\s*mouse)|"
                r"(?:move|glide|position)\s+(?:the\s+)?(?:mouse|cursor)(?:\s+to)?\s+(\d+)[,\s]+(\d+)|"
                r"(?:click|right\s*click|double\s*click)\s+(?:the\s+)?(?:mouse|cursor))$",
                clean_prompt,
                re.IGNORECASE
            )
            or clean_prompt in ("/mouse", "/trackpad", "/virtualmouse", "mouse", "trackpad", "virtual mouse", "/vscreen", "/virtualscreen", "vscreen", "virtual screen")
            or lower in ("/mouse", "/trackpad", "/virtualmouse", "/vscreen", "/virtualscreen")
            or lower.startswith(("/mouse ", "/trackpad ", "/vscreen "))
        ):
            sub_act = "trackpad"
            coords = None
            if "screen" in clean_prompt or "vscreen" in clean_prompt or "view" in clean_prompt:
                sub_act = "vscreen"
            elif "zoom" in clean_prompt or "loupe" in clean_prompt:
                sub_act = "zoom"
            elif "hide" in clean_prompt or "disable" in clean_prompt:
                sub_act = "hide"
            elif "show" in clean_prompt or "enable" in clean_prompt:
                sub_act = "show"
            elif "right" in clean_prompt:
                sub_act = "right_click"
            elif "double" in clean_prompt:
                sub_act = "double_click"
            elif "click" in clean_prompt:
                sub_act = "click"
            coord_match = re.search(r"(\d+)[,\s]+(\d+)", clean_prompt)
            if coord_match:
                sub_act = "move"
                coords = (int(coord_match.group(1)), int(coord_match.group(2)))

            return {
                "type": "VIRTUAL_MOUSE_CONTROL",
                "action": sub_act,
                "coordinates": coords,
                "icon": "🖱️",
                "title": "Virtual Mouse",
                "reply": f"Adjusting virtual mouse control ({sub_act}), Sir.",
                "short_label": "Virtual Mouse"
            }

        # 1.94d Screen Click by Text / Button Name Intents
        # e.g. "click Overview", "click on Patch Notes", "press the Submit button", "/click Submit"
        click_match = re.match(r"^(?:(?:/click|click)(?:\s+on)?|press|tap(?:\s+on)?)\s+(?:the\s+)?(.+?)(?:\s+button|\s+link|\s+tab)?$", clean_prompt)
        if click_match:
            target_cand = click_match.group(1).strip()
            clean_tgt = re.sub(r"^(?:the\s+|a\s+|an\s+|my\s+)", "", target_cand).strip()
            if clean_tgt and clean_tgt not in ("to do", "picture", "photo", "selfie", "button", "link", "screen", "window", "apps", "mouse", "cursor", "virtual mouse", "ghost cursor"):
                return {
                    "type": "SCREEN_CLICK",
                    "target": clean_tgt,
                    "icon": "🎯",
                    "title": f"Click: {clean_tgt.title()}",
                    "reply": f"Clicking {clean_tgt} on your screen, Sir.",
                    "short_label": f"Click: {clean_tgt[:16].title()}"
                }

        # 1.95 Close All Apps Intent
        if (
            re.search(r"^(?:close|quit|kill|exit|terminate)\s+(?:all\s+apps|all\s+windows|all\s+programs|all\s+applications|everything)$", clean_prompt)
            or clean_prompt in ("closeall", "/closeall", "close all", "/close_all", "close_all", "closeallapps", "/closeallapps")
        ):
            return {
                "type": "CLOSE_ALL_APPS",
                "icon": "🛑",
                "title": "Closing All Apps",
                "reply": "Closing all open application windows for you, Sir.",
                "short_label": "Closing All Apps"
            }

        # 1.95 Dedicated ScreenBot / Antigravity Chat Launch Intents
        # e.g. "open screenbot", "launch screenbot", "open screen bot", "open antigravity and open screenbot",
        # "access chats", "open chats in antigravity", "access chats in antigravity", "open antigravity chat"
        if re.search(r"^(?:open|launch|start|show|bring up|focus|switch to)\s+(?:the\s+)?(?:screenbot|screen\s+bot|antigravity\s+screenbot|antigravity\s+chat|screenbot\s+chat)$", clean_prompt) \
           or re.search(r"^(?:open\s+antigravity\s+and\s+)?(?:access|open)\s+(?:the\s+)?(?:chats?|screenbot)(?:\s+(?:in|on)\s+antigravity)?$", clean_prompt) \
           or clean_prompt in ("screenbot", "screen bot", "antigravity screenbot", "antigravity chat", "screenbot chat", "access chats", "open chats"):
            return {
                "type": "APP_LAUNCH",
                "app_query": "antigravity",
                "display_name": "Antigravity (ScreenBot)",
                "open_screenbot": True,
                "icon": "🤖",
                "title": "Opening ScreenBot",
                "reply": "Opening Antigravity and launching ScreenBot chat for you, Sir.",
                "short_label": "Opening ScreenBot"
            }

        # 1.96 Antigravity & ScreenBot Prompting Intents
        # e.g. "open antigravity and type this prompt 'Hi'", "give antigravity this prompt ...", "write this prompt in antigravity ...", "/prompt ..."
        antigravity_patterns = [
            # "write this prompt in/to antigravity/screenbot ...", "write to/in antigravity/screenbot ..."
            r"^(?:write|type)\s+(?:this\s+)?(?:prompt\s+)?(?:in|to|into)\s+(?:antigravity|screenbot|screen\s+bot)(?:\s*:\s*|\s+)(.+)$",
            r"^(?:write|type)\s+(?:in|to|into)\s+(?:antigravity|screenbot|screen\s+bot)(?:\s+(?:this\s+)?prompt)?(?:\s*:\s*|\s+)(.+)$",
            # "give/send/submit/pass/forward antigravity/screenbot this prompt ...", "give/send ... to antigravity/screenbot"
            r"^(?:give|send|submit|pass|forward)\s+(?:to\s+)?(?:antigravity|screenbot|screen\s+bot)(?:\s+(?:this\s+)?prompt)?(?:\s*:\s*|\s+)(.+)$",
            r"^(?:give|send|submit|pass|forward)\s+(?:this\s+)?prompt\s+(?:to|in|into)\s+(?:antigravity|screenbot|screen\s+bot)(?:\s*:\s*|\s+)(.+)$",
            # "open/launch antigravity/screenbot and type/write/prompt/ask/send ..."
            r"^(?:open|launch)\s+(?:antigravity|screenbot|screen\s+bot)\s+and\s+(?:type\s+(?:this\s+)?prompt|write\s+(?:this\s+)?prompt|prompt|type|write|ask|send)\s+(.+)$",
            # "prompt/ask/tell antigravity/screenbot ..."
            r"^(?:prompt|ask|tell)\s+(?:antigravity|screenbot|screen\s+bot)(?:\s+to)?(?:\s*:\s*|\s+)(.+)$",
            # "in antigravity/screenbot type/write/prompt/ask/send ..."
            r"^in\s+(?:antigravity|screenbot|screen\s+bot)\s+(?:type\s+(?:this\s+)?prompt|write\s+(?:this\s+)?prompt|prompt|type|write|ask|send)\s+(.+)$",
            # "antigravity: <prompt>", "screenbot: <prompt>"
            r"^(?:antigravity|screenbot|screen\s+bot)\s*:\s*(.+)$",
            # "/prompt <prompt>", "/ask <prompt>"
            r"^/(?:prompt|ask)\s+(.+)$",
        ]
        for pat in antigravity_patterns:
            pm = re.match(pat, raw, re.IGNORECASE)
            if pm:
                prompt_content = pm.group(1).strip()
                conv_match = re.search(r"\s+(?:in|on)\s+(?:the\s+)?(?:chat|conversation)\s+[\"']?([^\"']+)[\"']?$", prompt_content, re.IGNORECASE)
                conv_name = None
                if conv_match:
                    conv_name = conv_match.group(1).strip()
                    prompt_content = prompt_content[:conv_match.start()].strip()

                if prompt_content.startswith(('"', "'", "“", "”")) and prompt_content.endswith(('"', "'", "“", "”")) and len(prompt_content) >= 2:
                    prompt_content = prompt_content[1:-1].strip()

                reply_txt = f"Submitting prompt to Antigravity: '{prompt_content[:45]}...', Sir." if len(prompt_content) > 45 else f"Submitting prompt to Antigravity: '{prompt_content}', Sir."
                return {
                    "type": "ANTIGRAVITY_AGENT",
                    "prompt": prompt_content,
                    "conversation": conv_name,
                    "open_app": True,
                    "icon": "🚀",
                    "title": "Antigravity Prompt",
                    "reply": reply_txt,
                    "short_label": "Prompting Antigravity"
                }

        # 1.962 Notes Creation Intent
        # e.g. "take a note buy groceries", "write note buy groceries", "write a note to buy milk", "save note meeting at 5pm", "/note call mom"
        note_match = re.match(
            r"^(?:/note\s+|take\s+(?:a\s+)?note\s+(?:to\s+|that\s+)?|write\s+(?:a\s+)?note\s+(?:to\s+|that\s+)?|save\s+(?:a\s+)?note\s+(?:to\s+|that\s+)?|add\s+(?:a\s+)?note\s+(?:to\s+|that\s+)?)(.+)$",
            raw,
            re.IGNORECASE
        )
        if note_match:
            note_txt = note_match.group(1).strip()
            if note_txt.startswith(('"', "'", "“", "”")) and note_txt.endswith(('"', "'", "“", "”")) and len(note_txt) >= 2:
                note_txt = note_txt[1:-1].strip()
            disp = f"'{note_txt[:40]}...'" if len(note_txt) > 40 else f"'{note_txt}'"
            return {
                "type": "NOTE_CREATE",
                "content": note_txt,
                "icon": "📝",
                "title": "Create Note",
                "reply": f"Saving note: {disp}, Sir.",
                "short_label": "Saving Note"
            }

        # 1.958 WhatsApp Contact Texting & Messaging
        # Examples:
        # "text Monish on whatsapp hey are you coming today"
        # "send message to Dad on whatsapp saying I will be late"
        # "whatsapp Sarah saying happy birthday"
        # "message Alex on whatsapp: check your email"
        # "whatsapp 9876543210 hello there"
        # "type to my chats in whatsapp hello"
        # "type in whatsapp saying I will be late"
        # "type on whatsapp to Monish: on my way"

        # Pattern 1: (type|send message to|text|message) [to] <contact> (on|in) whatsapp [:|saying|that|with] <message>
        m1 = re.match(r"^(?:(?:can\s+you\s+|please\s+)?(?:just\s+)?)?(?:type(?:\s+(?:a\s+)?(?:message|msg|text))?(?:\s+to)?|send\s+(?:a\s+)?(?:message|msg|text)\s+to|text|message|msg)\s+([a-zA-Z0-9_+]+(?:\s+[a-zA-Z0-9_+]+)?)\s+(?:on|in)\s+whatsapp(?:\s*:\s*|\s+saying\s+|\s+that\s+|\s+with\s+|\s+the\s+text\s+|\s+)(.+)$", raw, re.I)
        # Pattern 2: (type|send|write) (on|in) whatsapp to <contact> [:|saying|that|with] <message>
        m2 = re.match(r"^(?:(?:can\s+you\s+|please\s+)?(?:just\s+)?)?(?:type(?:\s+(?:a\s+)?(?:message|msg|text))?|send\s+(?:a\s+)?(?:message|msg|text)?|write)\s+(?:on|in)\s+whatsapp\s+to\s+([a-zA-Z0-9_+]+(?:\s+[a-zA-Z0-9_+]+)?)(?:\s*:\s*|\s+saying\s+|\s+that\s+|\s+with\s+|\s+the\s+text\s+|\s+)(.+)$", raw, re.I)
        # Pattern 3: send whatsapp [message] to <contact> [saying/that/with/:] <message>
        m3 = re.match(r"^(?:send\s+whatsapp(?:\s+message)?\s+to)\s+([a-zA-Z0-9_+]+(?:\s+[a-zA-Z0-9_+]+)?)(?:\s*:\s*|\s+saying\s+|\s+that\s+|\s+with\s+|\s+)(.+)$", raw, re.I)
        # Pattern 4: whatsapp <number> <message>
        m4 = re.match(r"^(?:whatsapp|/whatsapp)\s+([+0-9]+)\s+(.+)$", raw, re.I)
        # Pattern 5: whatsapp/text/message <contact> [:|saying|that|with] <message>
        m5 = re.match(r"^(?:whatsapp|/whatsapp|text|message)\s+([a-zA-Z0-9_+]+(?:\s+[a-zA-Z0-9_+]+)?)\s*(?::|\s+saying\s+|\s+that\s+|\s+with\s+)\s*(.+)$", raw, re.I)
        # Pattern 6: whatsapp/text/message <contact> <message> (single word contact)
        m6 = re.match(r"^(?:whatsapp|/whatsapp)\s+([a-zA-Z0-9_+]+)\s+(.+)$", raw, re.I)

        wa_contact_match = m1 or m2 or m3 or m4 or m5 or m6
        if wa_contact_match:
            contact_target = wa_contact_match.group(1).strip()
            message_body = wa_contact_match.group(2).strip()
            if message_body.startswith(('"', "'", "“", "”")) and message_body.endswith(('"', "'", "“", "”")) and len(message_body) >= 2:
                message_body = message_body[1:-1].strip()
            return {
                "type": "WHATSAPP_SEND",
                "contact": contact_target,
                "message": message_body,
                "icon": "💬",
                "title": f"WhatsApp: {contact_target.title()}",
                "reply": f"Sending WhatsApp message to {contact_target.title()}, Sir.",
                "short_label": f"WhatsApp: {contact_target[:14].title()}"
            }

        # Pattern 0: Direct Chat Typing into WhatsApp (e.g. "type to my chats in whatsapp hello", "type in whatsapp saying hi", "type to my chats in whatsapp")
        m0 = re.match(
            r"^(?:(?:can\s+you\s+|please\s+|could\s+you\s+)?(?:just\s+)?)?"
            r"(?:type(?:\s+(?:a\s+)?(?:message|msg|text))?|write|send\s+(?:a\s+)?(?:message|msg|text))\s+"
            r"(?:to\s+(?:my\s+)?chats?(?:\s+(?:in|on)\s+whatsapp)?|"
            r"(?:in|into|on)\s+(?:my\s+)?(?:whatsapp(?:\s+chats?)?|chats?\s+(?:in|on)\s+whatsapp)|"
            r"to\s+(?:my\s+)?whatsapp(?:\s+chats?)?)"
            r"(?:\s*:\s*|\s+saying\s+|\s+that\s+|\s+with\s+|\s+the\s+text\s+|\s+text\s+|\s+)?(.*)$",
            raw,
            re.IGNORECASE
        )
        if m0:
            msg_raw = m0.group(1).strip() if m0.group(1) else ""
            if msg_raw.startswith(('"', "'", "“", "”")) and msg_raw.endswith(('"', "'", "“", "”")) and len(msg_raw) >= 2:
                msg_raw = msg_raw[1:-1].strip()

            # If user is inquiring about permissions / ability (with no message text), confirm permissions
            if not msg_raw and re.match(r"^(?:can\s+you|could\s+you|are\s+you\s+able\s+to|do\s+you\s+have\s+perms?|do\s+you\s+have\s+permissions?\s+to)\b", raw, re.I):
                return {
                    "type": "WHATSAPP_PERMISSION",
                    "icon": "💬",
                    "title": "WhatsApp Permissions",
                    "reply": "I have full permissions to type and send messages to your WhatsApp chats, Sir.",
                    "short_label": "WhatsApp Permissions"
                }

            if not msg_raw or msg_raw.lower() in ("something", "something in it", "in it"):
                msg_raw = "Hello from Friday! Connected and ready to type to your chats, Sir."
            reply_disp = f"'{msg_raw[:30]}...'" if len(msg_raw) > 30 else f"'{msg_raw}'"
            return {
                "type": "WHATSAPP_SEND",
                "contact": "my chats",
                "message": msg_raw,
                "icon": "💬",
                "title": "WhatsApp Chat",
                "reply": f"Typing into your WhatsApp chat: {reply_disp}, Sir.",
                "short_label": "WhatsApp Chat"
            }

        # 1.959 Contact Book Management (save/add contact, list contacts)
        save_contact_match = re.match(r"^(?:(?:/savecontact|/contact\s+save)|(?:save|add)\s+contact)\s+([a-zA-Z0-9_]+)\s+([+0-9\s-]+)$", clean_prompt, re.I)
        if save_contact_match:
            c_name = save_contact_match.group(1).strip()
            c_phone = save_contact_match.group(2).strip()
            return {
                "type": "CONTACT_SAVE",
                "name": c_name,
                "phone": c_phone,
                "icon": "📇",
                "title": "Contact Saved",
                "reply": f"Saving contact {c_name.title()} with number {c_phone}, Sir.",
                "short_label": f"Contact: {c_name.title()}"
            }

        if clean_prompt in ("list contacts", "show contacts", "show my contacts", "contacts list", "my contacts", "contacts", "/contacts", "/contact list"):
            return {
                "type": "CONTACT_LIST",
                "icon": "📇",
                "title": "Contact Book",
                "reply": "Displaying your saved contacts, Sir.",
                "short_label": "Contacts"
            }

        # 1.959 Window Minimize / Maximize / Restore
        win_state_match = re.match(
            r"^(?:please\s+|can\s+you\s+|could\s+you\s+|friday\s+)?(?:/?(minimize|minimise|maximize|maximise|restore|unminimize))\b(?:\s+(?:the\s+|my\s+)?(.+?))?$",
            clean_prompt,
        )
        if win_state_match:
            raw_act = win_state_match.group(1).lower()
            act = "minimize" if raw_act.startswith("minim") else ("maximize" if raw_act.startswith("maxim") else "restore")
            tgt = (win_state_match.group(2) or "").strip()
            if any(w in tgt for w in ("potential", "profit", "profits", "efficiency", "productivity", "happiness", "life", "impact", "effort")):
                win_state_match = None
        if win_state_match:
            raw_act = win_state_match.group(1).lower()
            act = "minimize" if raw_act.startswith("minim") else ("maximize" if raw_act.startswith("maxim") else "restore")
            tgt = (win_state_match.group(2) or "").strip()
            if act == "minimize" and tgt in ("screen", "my screen", "all", "everything", "all windows", "desktop"):
                tgt = "all"
            return {
                "type": "WINDOW_STATE",
                "action": act,
                "target": tgt,
                "icon": "🗖" if act == "maximize" else ("🗕" if act == "minimize" else "🗗"),
                "title": f"{act.title()} Window",
                "reply": f"{act.title()}ing {tgt or 'active window'}, Sir.",
                "short_label": f"{act.title()}"
            }

        if clean_prompt in ("show desktop", "hide all windows"):
            return {
                "type": "WINDOW_STATE",
                "action": "minimize",
                "target": "all",
                "icon": "🗕",
                "title": "Minimize All",
                "reply": "Minimizing all windows to show desktop, Sir.",
                "short_label": "Minimize All"
            }

        # 1.959b Smart Gmail Assistant (Write/Send, Read/Search, Summarize/Brief)
        send_mail_m = re.match(
            r"^(?:/?sendmail\s+|(?:please\s+|can\s+you\s+|could\s+you\s+)?(?:write|send|compose|draft)\s+(?:a\s+|an\s+)?(?:new\s+)?(?:e-?mail|mail|gmail)\s+(?:to\s+)?)(.+)$",
            clean_prompt,
        )
        if send_mail_m:
            rest = send_mail_m.group(1).strip()
            email_m = re.search(r"([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)", raw)
            to_addr = email_m.group(1) if email_m else ""
            instr = raw
            if email_m:
                instr = (raw[:email_m.start()] + raw[email_m.end():]).strip()
                instr = re.sub(r"^(?:write|send|compose|draft)\s+(?:a\s+|an\s+)?(?:new\s+)?(?:e-?mail|mail|gmail)\s+(?:to\s+)?(?:about|regarding|for|saying|with|:)?\s*", "", instr, flags=re.I).strip()
            return {
                "type": "EMAIL_SEND",
                "to": to_addr,
                "instruction": instr or rest,
                "icon": "✉️",
                "title": f"Drafting Mail{(' to ' + to_addr) if to_addr else ''}",
                "reply": f"Drafting email{(' to ' + to_addr) if to_addr else ''}, Sir.",
                "short_label": "Draft Email",
            }

        read_mail_m = re.match(
            r"^(?:/readmail(?:\s+(.*))?|(?:please\s+|can\s+you\s+|could\s+you\s+)?read\s+(?:me\s+)?(?:the\s+|my\s+)?(?:latest\s+|last\s+|recent\s+|newest\s+)?(?:e-?mail|mail|gmail)(?:\s+(?:from|about|regarding|with)\s+(.+))?)$",
            clean_prompt,
        )
        if read_mail_m:
            q = (read_mail_m.group(1) or read_mail_m.group(2) or "latest").strip()
            return {
                "type": "EMAIL_READ",
                "query": q,
                "icon": "📧",
                "title": "Reading Email",
                "reply": f"Fetching your {q} email, Sir.",
                "short_label": "Read Email",
            }

        if re.search(
            r"^(?:/?(?:emails?|mails?|gmail|email\s+brief|email\s+updates?|mail\s+updates?|mail\s+brief)|"
            r"(?:please\s+|can\s+you\s+|could\s+you\s+|give\s+me\s+|show\s+me\s+|get\s+me\s+)?(?:my\s+)?(?:e-?mails?|mails?|gmail|inbox)\s*(?:brief|updates?|summary)?|"
            r"(?:please\s+|can\s+you\s+|could\s+you\s+)?(?:check|read|scan|summarize|summarise|brief)\s+(?:me\s+(?:on\s+)?)?(?:my\s+|the\s+)?(?:e-?mails?|mails?|gmail|inbox)(?:\s+updates?)?|"
            r"(?:any|do\s+i\s+have)\s+(?:new\s+|important\s+|internship\s+|college\s+)?(?:e-?mails?|mails?|gmail)(?:\s+updates?)?)$",
            clean_prompt,
        ):
            return {
                "type": "EMAIL_BRIEF",
                "icon": "📬",
                "title": "Checking Emails",
                "reply": "Scanning your emails and sending the brief to Telegram, Sir.",
                "short_label": "Email Brief",
            }

        # 1.959c Follow-up: Reply to last referenced email ("reply to that email saying ...")
        reply_mail_m = re.match(r"^(?:reply\s+to\s+(?:that|the\s+last|this)\s+(?:e-?mail|mail)(?:\s+(?:saying|with|:)\s+(.+))?)$", clean_prompt)
        if reply_mail_m:
            last_em = context_tracker.get_last_email() if hasattr(context_tracker, "get_last_email") else None
            to_addr = (last_em or {}).get("sender", "")
            subj = (last_em or {}).get("subject", "")
            instr = (reply_mail_m.group(1) or raw).strip()
            return {
                "type": "EMAIL_SEND",
                "to": to_addr,
                "instruction": f"Reply to email '{subj}': {instr}" if subj else instr,
                "icon": "✉️",
                "title": f"Replying to {to_addr[:24] or 'Email'}",
                "reply": f"Drafting reply{(' to ' + to_addr) if to_addr else ''}, Sir.",
                "short_label": "Reply Email",
            }

        # 1.959d Follow-up: "close it" / "close that app"
        if clean_prompt in ("close it", "close that", "close that app", "quit it"):
            last_app = context_tracker.get_last_app_name()
            if last_app:
                return {
                    "type": "APP_CLOSE",
                    "app_query": last_app,
                    "display_name": last_app.title(),
                    "icon": "🛑",
                    "title": f"Closing {last_app.title()}",
                    "reply": f"Closing {last_app.title()}, Sir.",
                    "short_label": f"Close {last_app.title()}",
                }

        # 1.959e Morning / Daily Briefing
        if re.search(r"^(?:/?briefing|morning\s+briefing?|daily\s+briefing?|give\s+me\s+(?:my\s+)?(?:morning|daily)\s+brief(?:ing)?)$", clean_prompt):
            return {
                "type": "MORNING_BRIEFING",
                "icon": "☀️",
                "title": "Morning Briefing",
                "reply": "Preparing your morning briefing, Sir.",
                "short_label": "Morning Brief",
            }

        # 1.959f Alarms & Reminders
        if clean_prompt in ("/reminders", "my reminders", "list reminders", "show reminders", "show alarms"):
            return {"type": "REMINDER_LIST", "icon": "⏰", "title": "Reminders", "reply": "Fetching your pending reminders, Sir.", "short_label": "Reminders"}
        if clean_prompt in ("/clearreminders", "clear reminders", "delete all reminders"):
            return {"type": "REMINDER_CLEAR", "icon": "🧹", "title": "Clear Reminders", "reply": "Clearing your reminders, Sir.", "short_label": "Clear Reminders"}
        if re.match(r"^(?:/remind\s+|remind\s+me\s+|set\s+(?:an?\s+)?(?:alarm|reminder)\s+)", clean_prompt):
            kind = "alarm" if "alarm" in clean_prompt else "reminder"
            return {"type": "REMINDER_SET", "raw": raw, "kind": kind, "icon": "⏰", "title": f"Setting {kind.title()}", "reply": f"Setting your {kind}, Sir.", "short_label": f"Set {kind.title()}"}

        # 1.959g Native Windows Quick Controls (Brightness, Dark/Light Mode, Wi-Fi, Bluetooth, DND)
        bright_m = re.search(r"^(?:/brightness\s+(\d+)|(?:set\s+)?(?:screen\s+)?brightness\s+(?:to\s+)?(\d+)%?)$", clean_prompt)
        if bright_m:
            lvl = int(bright_m.group(1) or bright_m.group(2))
            return {"type": "SYSTEM_TOGGLE", "target": "brightness", "value": max(0, min(100, lvl)), "icon": "🔆", "title": f"Brightness {lvl}%", "reply": f"Setting brightness to {lvl}%, Sir.", "short_label": f"Bright {lvl}%"}
        if re.search(r"^(?:/?(?:darkmode|dark\s+mode)|(?:enable|turn\s+on|switch\s+to)\s+dark\s+mode)$", clean_prompt):
            return {"type": "SYSTEM_TOGGLE", "target": "dark_mode", "value": True, "icon": "🌙", "title": "Dark Mode", "reply": "Switching Windows to Dark Mode, Sir.", "short_label": "Dark Mode"}
        if re.search(r"^(?:/?(?:lightmode|light\s+mode)|(?:enable|turn\s+on|switch\s+to)\s+light\s+mode)$", clean_prompt):
            return {"type": "SYSTEM_TOGGLE", "target": "dark_mode", "value": False, "icon": "☀️", "title": "Light Mode", "reply": "Switching Windows to Light Mode, Sir.", "short_label": "Light Mode"}
        wifi_m = re.search(r"^(?:/wifi\s+(on|off)|(?:turn|switch)\s+(on|off)\s+wi-?fi|(?:enable|disable)\s+wi-?fi|wi-?fi\s+(on|off))$", clean_prompt)
        if wifi_m:
            state_str = (wifi_m.group(1) or wifi_m.group(2) or wifi_m.group(3) or ("off" if "disable" in clean_prompt else "on")).lower()
            return {"type": "SYSTEM_TOGGLE", "target": "wifi", "value": (state_str == "on"), "icon": "📶", "title": f"Wi-Fi {state_str.upper()}", "reply": f"Turning Wi-Fi {state_str}, Sir.", "short_label": f"Wi-Fi {state_str.upper()}"}
        bt_m = re.search(r"^(?:/bluetooth\s+(on|off)|(?:turn|switch)\s+(on|off)\s+bluetooth|(?:enable|disable)\s+bluetooth|bluetooth\s+(on|off))$", clean_prompt)
        if bt_m:
            state_str = (bt_m.group(1) or bt_m.group(2) or bt_m.group(3) or ("off" if "disable" in clean_prompt else "on")).lower()
            return {"type": "SYSTEM_TOGGLE", "target": "bluetooth", "value": (state_str == "on"), "icon": "🔵", "title": f"Bluetooth {state_str.upper()}", "reply": f"Turning Bluetooth {state_str}, Sir.", "short_label": f"BT {state_str.upper()}"}
        dnd_m = re.search(r"^(?:/dnd\s+(on|off)|(?:turn|switch)\s+(on|off)\s+do\s+not\s+disturb|(?:enable|disable)\s+do\s+not\s+disturb)$", clean_prompt)
        if dnd_m:
            state_str = (dnd_m.group(1) or dnd_m.group(2) or ("off" if "disable" in clean_prompt else "on")).lower()
            return {"type": "SYSTEM_TOGGLE", "target": "dnd", "value": (state_str == "on"), "icon": "🔕", "title": f"DND {state_str.upper()}", "reply": f"Turning Do Not Disturb {state_str}, Sir.", "short_label": f"DND {state_str.upper()}"}

        # 1.959h Weather
        w_m = re.search(r"^(?:/weather(?:\s+(.*))?|(?:what'?s|what\s+is)\s+the\s+weather(?:\s+in\s+(.+))?|weather(?:\s+in\s+(.+))?)$", clean_prompt)
        if w_m:
            city = (w_m.group(1) or w_m.group(2) or w_m.group(3) or "").strip()
            return {"type": "WEATHER", "city": city, "icon": "🌤️", "title": "Weather", "reply": "Checking the weather, Sir.", "short_label": "Weather"}

        # 1.959i Offline Calculator, Unit & Timezone Converter
        from assistant_tools import safe_calculate, convert_units_or_currency
        conv_res = convert_units_or_currency(raw)
        if conv_res:
            return {"type": "CALCULATE_CONVERT", "answer": conv_res, "icon": "🔄", "title": "Converted", "reply": f"{conv_res}", "short_label": conv_res[:18]}
        if re.match(r"^(?:/calc\s+|calculate\s+|compute\s+|solve\s+|what\s+is\s+[\d\s\+\-\*/\^\(\)\.]+)", clean_prompt):
            calc_in = re.sub(r"^/calc\s+", "", raw, flags=re.I)
            calc_res = safe_calculate(calc_in)
            if calc_res is not None:
                return {"type": "CALCULATE_CONVERT", "answer": calc_res, "icon": "🧮", "title": "Calculator", "reply": f"The answer is {calc_res}, Sir.", "short_label": f"= {calc_res}"}

        # 1.960 Window Layout Management
        layout_match = re.search(r"\b(?:(?:arrange\s+)?coding\s+layout|split\s+screen|tile\s+windows|tile\s+split|focus\s+(?:active\s+)?window)\b|^/(?:layout|coding|tile|focuswin)(?:\s+(coding|tile|focus))?$", clean_prompt)
        if layout_match:
            l_type = "coding"
            if "tile" in clean_prompt or "split" in clean_prompt:
                l_type = "tile"
            elif "focus" in clean_prompt:
                l_type = "focus"
            elif layout_match.group(1):
                l_type = layout_match.group(1).lower()
            return {
                "type": "WINDOW_LAYOUT",
                "layout_type": l_type,
                "icon": "📐",
                "title": f"{l_type.title()} Layout",
                "reply": f"Applying {l_type.title()} window layout for you, Sir.",
                "short_label": f"{l_type.title()} Layout"
            }

        # 1.961 Context-Aware Desktop Typing & Text Injection
        # A. Demo typing: "type something in it", "write something in it", "type in it", "write in it", "type something"
        demo_type = re.match(
            r"^(?:(?:can\s+you\s+|please\s+|could\s+you\s+)?(?:just\s+)?(?:type|write)\s+something(?:\s+(?:in|into)\s+(it|the\s+app|this\s+app|that|[a-zA-Z0-9_]+))?|(?:can\s+you\s+|please\s+|could\s+you\s+)?(?:just\s+)?(?:type\s+in\s+it|write\s+in\s+it|type\s+into\s+it|write\s+into\s+it|type\s+something|write\s+something))$",
            clean_prompt,
            re.IGNORECASE
        )
        if demo_type:
            raw_target = demo_type.group(1) if demo_type.lastindex else "it"
            resolved_app = context_tracker.resolve_app_reference(raw_target) or context_tracker.get_last_app_name() or "active window"
            demo_text = "Hello! Friday is connected and typing for you, Sir."
            return {
                "type": "TYPE_TEXT",
                "text": demo_text,
                "target_app": resolved_app,
                "icon": "⌨️",
                "title": f"Typing in {resolved_app.title()}",
                "reply": f"Typing text into {resolved_app.title()} for you, Sir.",
                "short_label": f"Typing in {resolved_app.title()[:12]}"
            }

        # B. Prefix targeting: "type in it <text>", "type in notepad <text>", "write into it: <text>"
        prefix_type = re.match(
            r"^(?:(?:can\s+you\s+|please\s+|could\s+you\s+)?(?:just\s+)?(?:type|write)\s+(?:in|into)\s+(it|the\s+app|this\s+app|that|[a-zA-Z0-9_]+)(?:\s*:|\s+that|\s+saying|\s+the\s+text)?\s+)(.+)$",
            raw,
            re.IGNORECASE
        )
        if prefix_type:
            raw_target = prefix_type.group(1).strip()
            content = prefix_type.group(2).strip()
            if content.startswith(('"', "'", "“", "”")) and content.endswith(('"', "'", "“", "”")) and len(content) >= 2:
                content = content[1:-1].strip()
            if not content.lower().startswith(("note ", "notes ", "a note ")):
                resolved_app = context_tracker.resolve_app_reference(raw_target) or context_tracker.get_last_app_name() or "active window"
                if content.lower() in ("something", "something in it"):
                    content = "Hello! Friday is connected and typing for you, Sir."
                reply_disp = f"'{content[:32]}...'" if len(content) > 32 else f"'{content}'"
                return {
                    "type": "TYPE_TEXT",
                    "text": content,
                    "target_app": resolved_app,
                    "icon": "⌨️",
                    "title": f"Typing in {resolved_app.title()}",
                    "reply": f"Typing {reply_disp} into {resolved_app.title()}, Sir.",
                    "short_label": f"Typing in {resolved_app.title()[:12]}"
                }

        # C. Suffix targeting: "type <text> in it", "type <text> into notepad", "write <text> in it"
        suffix_type = re.match(
            r"^(?:(?:can\s+you\s+|please\s+|could\s+you\s+)?(?:just\s+)?(?:type|write)\s+)(.+?)\s+(?:in|into)\s+(it|the\s+app|this\s+app|that|[a-zA-Z0-9_]+)(?:\s+for\s+me)?$",
            raw,
            re.IGNORECASE
        )
        if suffix_type:
            content = suffix_type.group(1).strip()
            raw_target = suffix_type.group(2).strip()
            if content.startswith(('"', "'", "“", "”")) and content.endswith(('"', "'", "“", "”")) and len(content) >= 2:
                content = content[1:-1].strip()
            if not content.lower().startswith(("note ", "notes ", "a note ")):
                resolved_app = context_tracker.resolve_app_reference(raw_target) or context_tracker.get_last_app_name() or "active window"
                if content.lower() in ("something", "something in it"):
                    content = "Hello! Friday is connected and typing for you, Sir."
                reply_disp = f"'{content[:32]}...'" if len(content) > 32 else f"'{content}'"
                return {
                    "type": "TYPE_TEXT",
                    "text": content,
                    "target_app": resolved_app,
                    "icon": "⌨️",
                    "title": f"Typing in {resolved_app.title()}",
                    "reply": f"Typing {reply_disp} into {resolved_app.title()}, Sir.",
                    "short_label": f"Typing in {resolved_app.title()[:12]}"
                }

        # D. General Type / Write commands: "type fix this", "/type hello", "write: hello there", "type text <text>"
        type_match = re.match(
            r"^(?:/(?:type|write)|type\s*:|write\s*:|type\s+text\s+|write\s+text\s+|type\s+|write\s+)(.+)$",
            raw,
            re.IGNORECASE
        )
        if type_match:
            text_to_type = type_match.group(1).strip()
            if text_to_type.startswith(('"', "'", "“", "”")) and text_to_type.endswith(('"', "'", "“", "”")) and len(text_to_type) >= 2:
                text_to_type = text_to_type[1:-1].strip()

            if not text_to_type.lower().startswith(("note ", "notes ", "a note ")):
                target_app = context_tracker.get_last_app_name()
                it_suffix = re.search(r"\s+(?:in|into)\s+(?:it|the\s+app|that)$", text_to_type, re.IGNORECASE)
                if it_suffix:
                    text_to_type = text_to_type[:it_suffix.start()].strip()
                if text_to_type.lower() in ("something", "something in it"):
                    text_to_type = "Hello! Friday is connected and typing for you, Sir."
                reply_disp = f"'{text_to_type[:40]}...'" if len(text_to_type) > 40 else f"'{text_to_type}'"
                target_disp = f" into {target_app.title()}" if target_app else " on your screen"
                return {
                    "type": "TYPE_TEXT",
                    "text": text_to_type,
                    "target_app": target_app,
                    "icon": "⌨️",
                    "title": "Type Text",
                    "reply": f"Typing text{target_disp}: {reply_disp}, Sir.",
                    "short_label": f"Typing in {target_app.title()[:12]}" if target_app else "Typing Text"
                }

        # 1.963 Clipboard Actions: "copy this text", "copy", "clear clipboard"
        if re.search(r"^(?:clear\s+clipboard|empty\s+clipboard|delete\s+clipboard|wipe\s+clipboard)$", clean_prompt) or clean_prompt in ("/clip clear",):
            return {
                "type": "CLIPBOARD_CLEAR",
                "icon": "🗑️",
                "title": "Clear Clipboard",
                "reply": "Clipboard history cleared for you, Sir.",
                "short_label": "Clear Clipboard"
            }

        if re.search(r"^(?:copy\s+(?:this\s+)?(?:text|selection|word|content)?|copy\s+that|copy\s+to\s+clipboard|copy)$", clean_prompt):
            return {
                "type": "CLIPBOARD_COPY",
                "icon": "📋",
                "title": "Copy Text",
                "reply": "Copying to clipboard, Sir.",
                "short_label": "Copy"
            }

        # 1.964 Tasks & Work Status: "what are my running tasks", "running tasks", "show tasks"
        if re.search(r"^(?:(?:what\s+are\s+my\s+|show\s+|list\s+|check\s+)?(?:running\s+|active\s+)?tasks|tasks\s+status)$", clean_prompt) or clean_prompt in ("/tasks", "tasks"):
            return {
                "type": "TASKS_STATUS",
                "icon": "⏱️",
                "title": "Running Tasks",
                "reply": "Checking running tasks for you, Sir.",
                "short_label": "Tasks Status"
            }

        # 1.965 Diagnostics, Permissions, History Intents (Milestone M8)
        if re.search(r"^(?:/diagnostics|diagnostics|system diagnostics|system health|diagnostic report)$", clean_prompt):
            from diagnostics import run_diagnostics, format_diagnostics_report
            diag = run_diagnostics()
            return {
                "type": "DIAGNOSTICS",
                "icon": "🛠️",
                "title": "System Diagnostics",
                "reply": "System diagnostics complete, Sir. All local components are operating nominally.",
                "data": diag,
                "report": format_diagnostics_report(),
                "short_label": "Diagnostics"
            }

        if re.search(r"^(?:/?(?:permissions|perms)|permissions matrix|show permissions)$", clean_prompt):
            from permissions import format_permissions_table
            return {
                "type": "PERMISSIONS_MATRIX",
                "icon": "🛡️",
                "title": "Permissions Matrix",
                "reply": "Loaded permissions matrix, Sir.",
                "table": format_permissions_table(),
                "short_label": "Permissions"
            }

        if re.search(r"^(?:/history|activity history|show history|audit history)$", clean_prompt):
            from history_view import history_viewer
            return {
                "type": "HISTORY_VIEW",
                "icon": "📜",
                "title": "Activity History",
                "reply": "Loaded recent activity history, Sir.",
                "table": history_viewer.format_history_table(limit=10),
                "short_label": "Activity History"
            }

        # 1.97 Smart File Finder Intents
        open_file_match = re.match(r"^open\s+file\s+(.+)$", raw, re.IGNORECASE)
        if open_file_match:
            filepath = open_file_match.group(1).strip().strip('"\'')
            return {
                "type": "FILE_OPEN",
                "path": filepath,
                "icon": "📄",
                "title": f"Opening {os.path.basename(filepath)}",
                "reply": f"Opening {os.path.basename(filepath)}, Sir.",
                "short_label": "Opening File"
            }

        search_file_match = re.match(r"^(?:find\s+files?|search\s+files?|search\s+documents?|find\s+docs?)\s*(?:for\s+)?(.+)?$", clean_prompt)
        if search_file_match:
            sq = (search_file_match.group(1) or "").strip()
            return {
                "type": "FILE_SEARCH",
                "query": sq,
                "icon": "🔍",
                "title": f"Searching: {sq}" if sq else "File Search",
                "reply": f"Searching your indexed documents for '{sq}', Sir." if sq else "Searching indexed files, Sir.",
                "short_label": "Searching Files"
            }

        # 1.98 Remote File Dispatch Intents ("Friday send me the CodeX.pdf from my downloads folder", "send me CodeX.pdf")
        file_send_match = self._parse_file_send_intent(raw, clean_prompt)
        if file_send_match:
            fname, folder = file_send_match
            folder_str = f" from {folder}" if folder else ""
            return {
                "type": "FILE_SEND",
                "filename": fname,
                "folder": folder,
                "icon": "📤",
                "title": f"Sending {fname}",
                "reply": f"Locating and sending {fname}{folder_str} to your phone, Sir.",
                "short_label": "Sending File"
            }

        # 2. Application & Web App Launch Intents: "open calculator", "open chrome", "start spotify"
        app_match = re.match(r"^(?:open|launch|start|run|bring up|show me|go to|pull up|fire up|switch to)\s+(.+)", clean_prompt)
        if app_match:
            candidate = app_match.group(1).strip()
            candidate = re.sub(r"\b(?:whats\s*app|what's\s*app|what\s+app)\b", "whatsapp", candidate)
            # Clean common trailing or leading words inside candidate
            clean_cand = re.sub(r"^(?:up\s+|the\s+|a\s+|an\s+|my\s+|our\s+)", "", candidate).strip()
            if clean_cand != "whatsapp":
                clean_cand = re.sub(r"\s+(?:browser|app|application|program|software|tool)$", "", clean_cand).strip()
            
            cand_words = clean_cand.split()
            is_conversational = (
                not clean_cand
                or clean_cand in COMMON_STOP_WORDS
                or (len(cand_words) > 2 and any(w in COMMON_STOP_WORDS for w in cand_words))
            )
            if not is_conversational:
                found = app_launcher.find_app(clean_cand) or app_launcher.find_app(candidate)
                if found:
                    is_screenbot = clean_cand.lower() in ("antigravity", "screenbot", "screen bot", "antigravity screenbot", "antigravity chat")
                    context_tracker.record_app_launch(clean_cand, found[0], found[1])
                    return {
                        "type": "APP_LAUNCH",
                        "app_query": clean_cand,
                        "display_name": found[0],
                        "target": found[1],
                        "open_screenbot": is_screenbot,
                        "icon": "🤖" if is_screenbot else "🚀",
                        "title": f"Opening {found[0]}",
                        "reply": f"Opening {found[0]} on your desktop for you, Sir."
                    }
                elif len(cand_words) <= 2 and not any(w in COMMON_STOP_WORDS for w in cand_words):
                    return {
                        "type": "APP_NOT_FOUND",
                        "app_query": clean_cand,
                        "display_name": clean_cand.title(),
                        "icon": "⚠️",
                        "title": "App Not Found",
                        "reply": f"Could not find '{clean_cand.title()}' on your desktop, Sir."
                    }

        # 2.1 Direct App Name Mention: e.g. user just said "chrome", "google chrome", "youtube", "spotify", "calculator", "notepad"
        prompt_words = clean_prompt.split()
        if (
            1 <= len(prompt_words) <= 2
            and "?" not in raw
            and not any(w in COMMON_STOP_WORDS for w in prompt_words)
            and (clean_prompt in KNOWN_STANDALONE_APPS or clean_prompt in app_launcher._app_paths)
        ):
            direct_app = app_launcher.find_app(clean_prompt)
            if direct_app:
                context_tracker.record_app_launch(clean_prompt, direct_app[0], direct_app[1])
                return {
                    "type": "APP_LAUNCH",
                    "app_query": clean_prompt,
                    "display_name": direct_app[0],
                    "target": direct_app[1],
                    "icon": "🚀",
                    "title": f"Opening {direct_app[0]}",
                    "reply": f"Opening {direct_app[0]} on your desktop for you, Sir."
                }

        # 2.2 Application Close Intents: "close chrome", "quit spotify", "exit edge", "close it"
        close_match = re.match(r"^(?:close|quit|exit|kill|terminate|stop)\s+(?:down\s+)?(?:the\s+)?(.+)", clean_prompt)
        if close_match:
            cand = close_match.group(1).strip()
            if cand.lower() in ("it", "the app", "this app", "that", "this window", "the window", "active window"):
                resolved = context_tracker.get_last_app_name()
                if resolved:
                    cand = resolved
            cand_lower = cand.lower()
            if not any(k in cand_lower for k in [
                "timer", "music", "spotify", "routine", "friday", "tracking", "live", "location", "gps",
                "flirt", "flirting", "savage", "roast", "roasting", "nerd", "nerdy", "intelligent", "smart",
                "persona", "mode", "talking", "speaking", "chatter", "banter"
            ]):
                return {
                    "type": "APP_CLOSE",
                    "app_query": cand,
                    "icon": "🛑",
                    "title": f"Closing {cand.title()}",
                    "reply": f"Closing {cand.title()} on your PC, Sir."
                }


        # 3.9 Real-Time GPS Location & Nearby Places Engine
        # 3.9.0 Continuous Live Tracking Status & Controls
        if re.search(r"\b(?:live\s+(?:location|gps)\s+status|am\s+i\s+(?:being\s+)?tracked|tracking\s+status|check\s+live\s+tracking)\b", clean_prompt) or clean_prompt in ("/livestatus", "/tracking"):
            return {
                "type": "LOCATION_LIVE_STATUS",
                "icon": "🟢",
                "title": "Live GPS Tracking Status",
                "reply": "Checking continuous live tracking status, Sir...",
                "short_label": "Live Tracking"
            }

        if re.search(r"\b(?:stop\s+(?:live\s+)?tracking|disable\s+(?:live\s+)?tracking|turn\s+off\s+(?:live\s+)?tracking|stop\s+live\s+location)\b", clean_prompt) or clean_prompt in ("/stoplive", "/stoptracking"):
            return {
                "type": "LOCATION_STOP_LIVE",
                "icon": "⏹️",
                "title": "Stop Live Tracking",
                "reply": "Stopping continuous live tracking, Sir.",
                "short_label": "Stop Live GPS"
            }

        # 3.9.1 Update / Request / Share GPS via Telegram
        if (
            re.search(
                r"\b(?:"
                r"update\s+(?:my\s+)?(?:current\s+)?location|"
                r"refresh\s+(?:my\s+)?(?:current\s+)?location|"
                r"request\s+(?:my\s+)?(?:current\s+)?location|"
                r"share\s+(?:my\s+)?(?:current\s+)?location(?:\s+with\s+friday)?|"
                r"send\s+(?:my\s+)?(?:current\s+)?location(?:\s+to\s+friday)?|"
                r"give(?:\s+me)?\s+(?:an\s+)?option(?:\s+in\s+telegram)?\s+to\s+share(?:\s+my)?(?:\s+current)?\s+location|"
                r"get\s+(?:my\s+)?gps|"
                r"grant\s+gps|"
                r"request\s+gps|"
                r"share\s+gps|"
                r"send\s+gps"
                r")\b",
                clean_prompt
            )
            or clean_prompt in ("/location", "/gps", "/sharelocation", "location", "share location", "gps")
        ):
            return {
                "type": "LOCATION_REQUEST",
                "icon": "📍",
                "title": "Requesting GPS",
                "reply": "Sending location authorization option to your Telegram, Sir...",
                "short_label": "Request GPS"
            }

        # 3.9.2 Where am I / Check current location
        if re.search(
            r"^(?:where\s+am\s+i|what(?:\'s|\s+is)\s+my\s+(?:current\s+)?location|my\s+location|current\s+location|"
            r"check\s+(?:my\s+)?location|show\s+(?:my\s+)?location(?:\s+(?:in|on)\s+(?:google\s+)?maps)?|"
            r"open\s+(?:my\s+)?location(?:\s+in\s+chrom(?:e)?)?(?:\s+(?:in|on)\s+(?:google\s+)?maps)?|"
            r"gps\s+status)$",
            clean_prompt
        ):
            return {
                "type": "LOCATION_CURRENT",
                "icon": "📍",
                "title": "Current Location",
                "reply": "Checking your GPS coordinates, Sir...",
                "short_label": "Current Location",
                "raw_prompt": clean_prompt
            }

        # 3.9.3 Find nearby places / amenities (medicals, general stores, stationery, hospitals, restaurants, etc.)
        loc_patterns = [
            r"^(?:(?:friday\s+)?(?:open|show|find|search|locate|look\s+for|get))(?:\s+(?:me\s+)?(?:the\s+)?)?\s*(?:nearby\s+)(.+?)(?:\s+in\s+chrom(?:e)?)?$",
            r"^(?:(?:friday\s+)?(?:is\s+not\s+opening|open|show|find|search|locate|look\s+for|get))(?:\s+(?:me\s+)?(?:the\s+)?)?\s*(?:location\s+(?:and|&)\s+)?(?:maps\s+(?:in\s+chrom(?:e)?\s+)?(?:for\s+)?|google\s+maps\s+(?:for\s+)?|nearest\s+)?(.+?)\s+(?:near\s+me|around\s+me|nearby|in\s+my\s+area|around\s+here|close\s+to\s+me)(?:\s+in\s+chrom(?:e)?)?\b",
            r"^(?:where(?:\'s|\s+is)\s+(?:the\s+)?nearest\s+)(.+)",
            r"^(?:nearest\s+)(.+)",
            r"^(?:open|show)\s+(?:location\s+(?:and|&)\s+)?(?:maps|google\s+maps)\s+(?:for\s+)?(.+)",
            r"^(.+?)\s+(?:near\s+me|around\s+me|nearby|in\s+my\s+area|around\s+here|close\s+to\s+me)(?:\s+in\s+chrom(?:e)?)?$"
        ]
        for pattern in loc_patterns:
            lm = re.match(pattern, clean_prompt)
            if lm:
                cand_cat = lm.group(1).strip()
                cand_cat = re.sub(r"^(?:when\s+asked\s+for|when\s+i\s+ask\s+for|some|a|an|any|the|for)\s+", "", cand_cat).strip()
                cand_cat = re.sub(r"\s+in\s+chrom(?:e)?$", "", cand_cat).strip()
                if cand_cat and not any(k in cand_cat for k in ["this code", "this function", "this file", "my repository", "my project"]):
                    return {
                        "type": "LOCATION_SEARCH",
                        "category": cand_cat,
                        "icon": "📍",
                        "title": f"Finding {cand_cat.title()}",
                        "reply": f"Searching for {cand_cat.title()} around you, Sir...",
                        "short_label": f"Find {cand_cat.title()[:16]}"
                    }

        # 4. Explicit Internet Search (ONLY triggers on deliberate search commands, never casual conversation)
        search_triggers = [
            r"^(?:search\s+(?:the\s+)?(?:web|internet|google)\s+for|search\s+for|google|look\s+up\s+on\s+(?:the\s+)?(?:web|internet|google)|find\s+on\s+(?:the\s+)?web|browse\s+for)\s+(.+)",
            r"^(?:weather\s+(?:in|for|today)|current\s+weather|forecast\s+for|temperature\s+in)\s*(.*)",
            r"^(?:news\s+(?:about|on)|latest\s+news\s+(?:about|on)?)\s*(.*)",
            r"^(?:who\s+invented|who\s+discovered|who\s+founded|population\s+of|capital\s+of)\s+(.+)"
        ]
        for pattern in search_triggers:
            sm = re.match(pattern, clean_prompt)
            if sm:
                clean_query = sm.group(1).strip()
                if not any(k in clean_query for k in ["this code", "this function", "this file", "my repository", "my project", "the error above"]):
                    return {
                        "type": "WEB_SEARCH",
                        "query": clean_query,
                        "icon": "🌐",
                        "title": "Searching Web",
                        "reply": f"Searching the internet for '{clean_query}'..."
                    }

        # Note: General coding keywords block removed per M1 plan.
        # Prompts reach Antigravity ONLY through explicit commands (e.g. 'ask antigravity ...').

        # 5. Groq Cloud AI Engine: Instant LLM Intelligence & Conversational Brain
        try:
            from groq_client import groq_client
            if groq_client.is_enabled():
                # Attempt intent classification only for short imperative commands (avoids double LLM latency on chat)
                words = clean_prompt.split()
                is_question = "?" in raw or (words and words[0] in ("how", "what", "why", "when", "who", "where", "can", "do", "is"))
                if len(words) <= 7 and not is_question and any(w in words for w in ["open", "launch", "play", "timer", "start"]):
                    intent_data = groq_client.classify_intent(raw)
                    if intent_data and isinstance(intent_data, dict):
                        itype = str(intent_data.get("intent", "")).lower()
                        iarg = str(intent_data.get("arg", "")).strip()
                        if itype == "open_app" and iarg:
                            return {
                                "type": "APP_LAUNCH",
                                "app_query": iarg,
                                "display_name": iarg.title(),
                                "title": f"Opening {iarg.title()}",
                                "reply": f"Opening {iarg.title()} for you, Sir.",
                                "icon": "🚀",
                                "short_label": f"Open {iarg.title()}"
                            }
                        elif itype == "play_music":
                            return {
                                "type": "SPOTIFY_PLAY",
                                "query": iarg if iarg else None,
                                "title": "Playing Music",
                                "reply": f"Playing {iarg or 'music'} on Spotify, Sir.",
                                "icon": "🎵",
                                "short_label": "Playing Music"
                            }
                        elif itype == "timer" and iarg:
                            return {
                                "type": "TIMER",
                                "duration_str": iarg,
                                "minutes": 10,
                                "total_seconds": 600,
                                "title": f"Focus Timer ({iarg})",
                                "reply": f"Setting your focus timer for {iarg}, Sir.",
                                "icon": "⏱️",
                                "short_label": f"Timer: {iarg}"
                            }
                        elif itype == "whatsapp":
                            target = str(intent_data.get("contact", "")).strip() or "my chats"
                            msg_to_send = iarg or "Hello from Friday! Connected and ready to type to your chats, Sir."
                            return {
                                "type": "WHATSAPP_SEND",
                                "contact": target,
                                "message": msg_to_send,
                                "icon": "💬",
                                "title": f"WhatsApp: {target.title()}",
                                "reply": f"Typing into WhatsApp for you, Sir.",
                                "short_label": f"WhatsApp: {target[:14].title()}"
                            }
                        elif itype == "type_text" and iarg:
                            return {
                                "type": "TYPE_TEXT",
                                "text": iarg,
                                "target_app": "active window",
                                "icon": "⌨️",
                                "title": "Type Text",
                                "reply": f"Typing text: '{iarg[:32]}', Sir.",
                                "short_label": "Typing Text"
                            }
                        elif itype == "chat" and iarg:
                            return {
                                "type": "TALK",
                                "icon": "✨",
                                "title": "Friday",
                                "reply": iarg,
                                "short_label": "Friday AI"
                            }

                # Direct high-speed conversational AI response (dynamically tuned to active persona)
                groq_reply = groq_client.chat(raw, persona=conversation_engine.active_persona)
                if groq_reply:
                    curr_p = conversation_engine.active_persona
                    title_map = {
                        "flirting": "Friday: Flirt",
                        "intelligent": "Friday: Genius",
                        "nerdy": "Friday: Nerdy",
                        "savage": "Friday: Savage",
                        "default": "Friday"
                    }
                    icon_map = {
                        "flirting": "💖",
                        "intelligent": "🧠",
                        "nerdy": "🤓",
                        "savage": "🔥",
                        "default": "✨"
                    }
                    short_label_map = {
                        "flirting": "Flirting 💖",
                        "intelligent": "Genius 🧠",
                        "nerdy": "Nerdy 🤓",
                        "savage": "Savage 🔥",
                        "default": "Friday AI"
                    }
                    return {
                        "type": "TALK" if curr_p == "default" else curr_p.upper(),
                        "icon": icon_map.get(curr_p, "✨"),
                        "title": title_map.get(curr_p, "Friday"),
                        "reply": groq_reply,
                        "short_label": short_label_map.get(curr_p, "Friday AI")
                    }
        except Exception:
            pass

        # 6. Optional Local AI (Ollama) Fallback: Used ONLY when Groq is unconfigured (Milestone M9)
        try:
            from llm_router import llm_router
            if llm_router.is_enabled():
                llm_plan = llm_router.route_unmatched_prompt(raw)
                if llm_plan:
                    return llm_plan
        except Exception:
            pass

        # 7. Conversational Fallback: Personal Assistant Dialogue (NEVER dump into Google Search!)
        return conversation_engine.get_friendly_fallback(clean_prompt)

assistant_router = AssistantRouter()
