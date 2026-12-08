"""
Conversation & User Memory Engine for Friday
Maintains persistent conversational continuity, multi-turn history,
and extracts/recalls learned facts about BruceB across desktop sessions.
"""
import os
import json
import time
import re

SECRET_PATTERNS = [
    re.compile(r"\b\d{8,11}:[A-Za-z0-9_-]{30,45}\b"),  # Bot tokens
    re.compile(r"\b(?:bearer|token|apikey|api_key|password|pin|secret)\s*[:=]\s*\S+", re.I),
    re.compile(r"\b(?:sk-[a-zA-Z0-9_-]{20,})\b"),
]

def contains_secret(text: str) -> bool:
    if not text or not isinstance(text, str):
        return False
    for pat in SECRET_PATTERNS:
        if pat.search(text):
            return True
    return False
from typing import Optional, Dict, Any, List, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
try:
    from cache_manager import cache_manager
    TURNS_FILE = cache_manager.get_history_file("conversation_memory.json")
except Exception:
    TURNS_FILE = os.path.join(BASE_DIR, "conversation_memory.json")
FACTS_FILE = os.path.join(BASE_DIR, "user_memories.json")

class ConversationMemory:
    def __init__(self):
        self.turns: List[Dict[str, Any]] = []
        self.facts: Dict[str, Any] = {}
        self.max_turns = 40
        self._load_memory()

    def clear_turns(self):
        """Clears all stored conversation turns, order history, and past queries."""
        self.turns = []
        try:
            with open(TURNS_FILE, "w", encoding="utf-8") as f:
                json.dump([], f, indent=2)
        except Exception:
            pass

    def _load_memory(self):
        # 1. Load conversation turns
        if os.path.exists(TURNS_FILE):
            try:
                with open(TURNS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        self.turns = data[-self.max_turns:]
            except Exception:
                self.turns = []

        # 2. Load learned facts & preferences about BruceB
        if os.path.exists(FACTS_FILE):
            try:
                with open(FACTS_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict):
                        self.facts = data
            except Exception:
                self.facts = {}

    def _save_turns(self):
        snapshot = list(self.turns[-self.max_turns:])
        def _write():
            try:
                with open(TURNS_FILE, "w", encoding="utf-8") as f:
                    json.dump(snapshot, f, indent=2, ensure_ascii=False)
            except Exception:
                pass
        import threading
        threading.Thread(target=_write, daemon=True, name="SaveTurnsThread").start()

    def _save_facts(self):
        snapshot = dict(self.facts)
        def _write():
            try:
                with open(FACTS_FILE, "w", encoding="utf-8") as f:
                    json.dump(snapshot, f, indent=2, ensure_ascii=False)
            except Exception:
                pass
        import threading
        threading.Thread(target=_write, daemon=True, name="SaveFactsThread").start()

    # ---------------- Turn Recording ----------------
    def record_user_turn(self, text: str):
        if not self.is_enabled():
            return
        if not text or not text.strip():
            return
        if contains_secret(text):
            return
        turn = {
            "role": "user",
            "text": text.strip(),
            "timestamp": time.time()
        }
        self.turns.append(turn)
        if len(self.turns) > self.max_turns:
            self.turns.pop(0)
        self._save_turns()

    def record_friday_turn(self, text: str, title: str = "", intent: str = ""):
        if not text or not text.strip():
            return
        turn = {
            "role": "friday",
            "text": text.strip(),
            "title": title,
            "intent": intent,
            "timestamp": time.time()
        }
        self.turns.append(turn)
        if len(self.turns) > self.max_turns:
            self.turns.pop(0)
        self._save_turns()

    def get_last_turn(self, role: Optional[str] = None) -> Optional[Dict[str, Any]]:
        for t in reversed(self.turns):
            if role is None or t.get("role") == role:
                return t
        return None

    def get_recent_history(self, limit: int = 6) -> List[Dict[str, Any]]:
        return self.turns[-limit:]

    def search_turns(self, query: str, days: int = 7, limit: int = 5) -> List[Dict[str, Any]]:
        """Searches timestamped conversation history for matching links, commands, or topics."""
        q_words = [
            w for w in re.findall(r"[a-z0-9_./:-]+", (query or "").lower())
            if w not in {"what", "was", "that", "the", "about", "yesterday", "earlier", "asked", "you", "link", "command", "did", "say", "tell"}
        ]
        cutoff = time.time() - max(1, int(days)) * 86400.0
        scored: List[tuple[int, Dict[str, Any]]] = []
        wants_link = "link" in (query or "").lower() or "url" in (query or "").lower()
        for t in reversed(self.turns):
            ts = float(t.get("timestamp", 0.0) or 0.0)
            if ts < cutoff:
                continue
            txt = str(t.get("text", ""))
            low = txt.lower()
            score = sum(2 for w in q_words if w in low)
            if wants_link and ("http://" in low or "https://" in low):
                score += 3
            if score > 0 or not q_words:
                scored.append((score, t))
        scored.sort(key=lambda item: (item[0], float(item[1].get("timestamp", 0.0) or 0.0)), reverse=True)
        return [item[1] for item in scored[:max(1, int(limit))]]

    def recall_answer(self, query: str, days: int = 7) -> str:
        matches = self.search_turns(query, days=days, limit=3)
        if not matches:
            return "I couldn't find anything matching that in our recent conversation history, Sir."
        lines = ["Here is what I found from our recent conversations:"]
        for m in matches:
            role = "You" if m.get("role") == "user" else "Friday"
            lines.append(f"- {role}: {str(m.get('text', ''))[:140]}")
        return "\n".join(lines)

    def is_enabled(self) -> bool:
        now = time.time()
        if hasattr(self, "_cached_enabled") and hasattr(self, "_cached_enabled_time"):
            if now - self._cached_enabled_time < 2.0:
                return self._cached_enabled
        try:
            from config import load_config
            val = bool(load_config().get("memory_enabled", True))
            self._cached_enabled = val
            self._cached_enabled_time = now
            return val
        except Exception:
            return True

    # ---------------- Facts & Preferences Management ----------------
    def remember_fact(self, key: str, value: str, raw_statement: str = "", source: str = "user") -> bool:
        if not self.is_enabled():
            return False
        if contains_secret(key) or contains_secret(value) or contains_secret(raw_statement):
            return False
        if not key.strip() or not value.strip():
            return False

        k = key.strip().lower().replace(" ", "_")
        now = time.time()
        self.facts[k] = {
            "value": value.strip(),
            "raw": raw_statement.strip(),
            "source": source,
            "updated_at": now,
            "timestamp": now
        }
        self._save_facts()
        return True

    def edit_fact(self, key: str, new_value: str) -> bool:
        if not self.is_enabled():
            return False
        if contains_secret(new_value):
            return False
        k = key.strip().lower().replace(" ", "_")
        target_k = None
        if k in self.facts:
            target_k = k
        else:
            for ek in self.facts:
                if k in ek or ek in k:
                    target_k = ek
                    break
        if target_k:
            self.facts[target_k]["value"] = new_value.strip()
            self.facts[target_k]["updated_at"] = time.time()
            self._save_facts()
            return True
        return False

    def list_facts(self) -> List[Dict[str, Any]]:
        results = []
        for k, v in sorted(self.facts.items()):
            results.append({
                "key": k,
                "value": v.get("value", ""),
                "source": v.get("source", "user"),
                "updated_at": v.get("updated_at", v.get("timestamp", 0.0))
            })
        return results

    def delete_fact(self, key: str) -> bool:
        return self.forget_fact(key)

    def get_fact(self, key: str) -> Optional[str]:
        k = key.strip().lower().replace(" ", "_")
        if k in self.facts:
            return self.facts[k].get("value")
        # Fuzzy match
        for existing_k, data in self.facts.items():
            if k in existing_k or existing_k in k:
                return data.get("value")
        return None

    def get_all_facts(self) -> Dict[str, str]:
        return {k: v.get("value", "") for k, v in self.facts.items()}

    def forget_fact(self, key: str) -> bool:
        k = key.strip().lower().replace(" ", "_")
        found = False
        keys_to_del = [existing for existing in self.facts if k in existing or existing in k]
        for dk in keys_to_del:
            del self.facts[dk]
            found = True
        if found:
            self._save_facts()
        return found

    def clear_history(self):
        self.turns.clear()
        self._save_turns()

    def clear_all(self):
        self.turns.clear()
        self.facts.clear()
        self._save_turns()
        self._save_facts()

    # ---------------- Natural Language Memory Extraction & Answering ----------------
    def process_memory_query(self, clean_prompt: str, raw_prompt: str = "") -> Optional[Dict[str, Any]]:
        p = clean_prompt.strip().lower()
        src = raw_prompt.strip() if raw_prompt else clean_prompt.strip()

        # 1. "What did I just say?" / "What was my last question?" / "What did I say earlier?"
        if re.search(r"\b(?:what did i (?:just )?say|what was my (?:last|previous) (?:prompt|message|question|statement))\b", p):
            user_turns = [t for t in self.turns if t.get("role") == "user"]
            if len(user_turns) >= 2:
                prev = user_turns[-2]["text"]
                return {
                    "type": "MEMORY",
                    "icon": "🧠",
                    "title": "Your Last Message",
                    "reply": f"You previously said: \"{prev}\", Sir."
                }
            elif len(user_turns) == 1:
                return {
                    "type": "MEMORY",
                    "icon": "🧠",
                    "title": "Your Last Message",
                    "reply": f"You just asked: \"{user_turns[-1]['text']}\", Sir."
                }
            return {
                "type": "MEMORY",
                "icon": "🧠",
                "title": "Memory Fresh",
                "reply": "We just started our session, Sir! You haven't asked anything before this."
            }

        # 2. "What did you just say?" / "Repeat that" / "Say that again" / "Pardon" / "What was that"
        if re.search(r"\b(?:repeat (?:that|what you said)|say that again|what did you (?:just )?say|what was that|repeat yourself|pardon)\b", p):
            last_friday = self.get_last_turn(role="friday")
            if last_friday:
                rep = last_friday.get("text", "")
                return {
                    "type": "MEMORY",
                    "icon": "🔁",
                    "title": "Repeating Myself",
                    "reply": f"I said: \"{rep}\", Sir."
                }
            return {
                "type": "MEMORY",
                "icon": "🔁",
                "title": "Memory Empty",
                "reply": "I haven't said anything yet today, Sir. What's on your mind?"
            }

        # 3. Explicit Instruction to Remember:
        rem_match = re.search(r"^(?:remember (?:that|this)|don'?t forget (?:that|this)|keep in mind (?:that|this)|note (?:that|this))\s+(.+)", src, re.IGNORECASE)
        if rem_match:
            statement = rem_match.group(1).strip()
            fav_m = re.search(r"my favorite (\w+(?:\s+\w+)?) is (.+)", statement, re.IGNORECASE)
            if fav_m:
                thing = fav_m.group(1).strip()
                val = fav_m.group(2).strip().rstrip(".!")
                self.remember_fact(f"favorite_{thing}", val, statement)
                return {
                    "type": "MEMORY",
                    "icon": "📝",
                    "title": "Memory Stored",
                    "reply": f"Logged into memory, Sir: your favorite {thing} is {val}."
                }
            proj_m = re.search(r"(?:i'?m|i am) working on (.+)", statement, re.IGNORECASE)
            if proj_m:
                proj = proj_m.group(1).strip().rstrip(".!")
                self.remember_fact("current_project", proj, statement)
                return {
                    "type": "MEMORY",
                    "icon": "🚀",
                    "title": "Project Remembered",
                    "reply": f"Locked into memory, Sir: you're working on {proj}."
                }
            key = statement[:24].replace(" ", "_")
            self.remember_fact(key, statement, statement)
            return {
                "type": "MEMORY",
                "icon": "🧠",
                "title": "Noted & Saved",
                "reply": f"Understood, Sir. I've committed that to memory: \"{statement}\"."
            }

        # 4. Declarative Personal Fact: "My favorite [thing] is [value]"
        fav_stmt = re.search(r"\bmy favorite (\w+(?:\s+\w+)?) (?:is|are) (.+)", src, re.IGNORECASE)
        if fav_stmt:
            thing = fav_stmt.group(1).strip()
            val = fav_stmt.group(2).strip().rstrip(".!")
            self.remember_fact(f"favorite_{thing}", val, src)
            return {
                "type": "MEMORY",
                "icon": "💖",
                "title": f"Favorite {thing.title()}",
                "reply": f"Noted, BruceB! I'll remember that your favorite {thing} is {val}, Sir."
            }

        # 5. Declarative Project / Goal: "I'm working on [project]" / "My project is [project]"
        proj_stmt = re.search(r"\b(?:i(?:'m| am) working on|my project is|i'm building|i am building)\s+(.+)", src, re.IGNORECASE)
        if proj_stmt and not any(k in p for k in ["what", "how", "why"]):
            proj_val = proj_stmt.group(1).strip().rstrip(".!")
            self.remember_fact("current_project", proj_val, src)
            return {
                "type": "MEMORY",
                "icon": "💻",
                "title": "Project Saved",
                "reply": f"Got it, Sir! I've noted that you are working on {proj_val}."
            }

        # 6. User Queries about Memories:
        # "What is my favorite [thing]?"
        fav_query = re.search(r"\bwhat(?:'s| is) my favorite (\w+(?:\s+\w+)?)\b", p)
        if fav_query:
            thing = fav_query.group(1).strip()
            val = self.get_fact(f"favorite_{thing}") or self.get_fact(thing)
            if val:
                return {
                    "type": "MEMORY",
                    "icon": "🌟",
                    "title": f"Favorite {thing.title()}",
                    "reply": f"Your favorite {thing} is {val}, Sir."
                }
            else:
                return {
                    "type": "MEMORY",
                    "icon": "💭",
                    "title": "Unknown Preference",
                    "reply": f"You haven't told me your favorite {thing} yet, BruceB. What is it, Sir?"
                }

        # 7. "What am I working on?" / "What is my project?"
        if re.search(r"\bwhat (?:am i working on|is my project|am i building)\b", p):
            proj = self.get_fact("current_project")
            if proj:
                return {
                    "type": "MEMORY",
                    "icon": "🚀",
                    "title": "Your Project",
                    "reply": f"You're working on {proj}, Sir. Ready to execute whenever you are."
                }
            return {
                "type": "MEMORY",
                "icon": "🚀",
                "title": "No Project Logged",
                "reply": "You haven't told me what project you're working on yet, Sir. What are we building?"
            }

        # 8. "What do you know about me?" / "What do you remember about me?" / "What's in your memory?"
        if re.search(r"\b(?:what do you (?:know|remember) about me|what is in (?:your )?memory|show (?:my )?memories)\b", p):
            all_facts = self.get_all_facts()
            if all_facts:
                bullet_pts = [f"{k.replace('_', ' ').title()}: {v}" for k, v in list(all_facts.items())[:4]]
                summary = "; ".join(bullet_pts)
                return {
                    "type": "MEMORY",
                    "icon": "🧠",
                    "title": "Memory Bank",
                    "reply": f"Here is what I remember, Sir: {summary}."
                }
            return {
                "type": "MEMORY",
                "icon": "🧠",
                "title": "Memory Bank",
                "reply": "I know you are BruceB, my creator and boss, Sir! Tell me more about your preferences and I'll remember them."
            }

        # 8.5 Explicit Forget Fact: "forget [key]" / "delete memory [key]"
        forget_m = re.search(r"^(?:forget (?:about )?|delete memory (?:about )?|remove memory (?:about )?)(.+)", p)
        if forget_m and not re.search(r"^(?:everything|what i said|all|memories)$", forget_m.group(1).strip()):
            target_k = forget_m.group(1).strip()
            forgotten = self.forget_fact(target_k)
            if forgotten:
                return {
                    "type": "MEMORY",
                    "icon": "🧹",
                    "title": "Fact Forgotten",
                    "reply": f"I've removed '{target_k}' from my memory bank, Sir."
                }
            else:
                return {
                    "type": "MEMORY",
                    "icon": "💭",
                    "title": "Not Found",
                    "reply": f"I didn't have '{target_k}' stored in my memory bank, Sir."
                }

        # 9. "Clear memory" / "Forget what I said" / "Reset memories"
        if re.search(r"\b(?:clear (?:my |all )?memory|forget everything|reset memories|wipe memory)\b", p):
            self.clear_all()
            return {
                "type": "MEMORY",
                "icon": "🧹",
                "title": "Memory Cleared",
                "reply": "Memory wiped clean, Sir. Starting fresh with a blank slate."
            }

        # 10. Conversational Follow-up: "Tell me more" / "Explain further" / "Why is that?" / "Elaborate"
        if re.search(r"^(?:tell me more(?: about it)?|explain (?:that|further|more)|why is that|can you elaborate|elaborate|go on|keep talking)$", p):
            last_friday = self.get_last_turn(role="friday")
            if last_friday:
                prev_text = last_friday.get("text", "")
                prev_title = last_friday.get("title", "")
                prev_intent = last_friday.get("intent", "")
                
                # If last was quantum computing
                if "quantum" in prev_text.lower():
                    return {
                        "type": "TALK",
                        "icon": "⚛️",
                        "title": "Quantum Physics",
                        "reply": "Unlike classical bits that are either 0 or 1, quantum qubits use entanglement and superposition to explore every possible calculation path simultaneously, Sir."
                    }
                # If last was Rayleigh scattering / sky
                elif "scattering" in prev_text.lower() or "sky" in prev_text.lower():
                    return {
                        "type": "TALK",
                        "icon": "🌤️",
                        "title": "Atmospheric Light",
                        "reply": "Shorter blue wavelengths scatter roughly ten times more efficiently than longer red light. At sunset, light passes through much more atmosphere, leaving only warm reds, Sir."
                    }
                # If last was a joke
                elif "joke" in prev_title.lower() or prev_intent == "JOKE":
                    return {
                        "type": "TALK",
                        "icon": "😂",
                        "title": "Behind the Joke",
                        "reply": "Classic developer truth, Sir! If you want another joke, just say 'tell me another one' and I'll deliver."
                    }
                # General continuation
                return {
                    "type": "TALK",
                    "icon": "💬",
                    "title": f"More on {prev_title or 'Topic'}",
                    "reply": f"Continuing on that, Sir: every layer of your desktop setup is engineered for peak productivity. Let me know what specific detail you'd like to dive into."
                }

        # 11. "Tell me another one" / "Another joke" / "One more"
        if re.search(r"^(?:tell me another(?: one)?|another joke|one more joke|another one|more jokes)$", p):
            return None  # Will be picked up by joke router in conversation_engine

        return None

conversation_memory = ConversationMemory()
