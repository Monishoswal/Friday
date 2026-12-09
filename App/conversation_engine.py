"""
Conversation & Persona Dialogue Engine for Friday
Empowers Friday with:
1. Basic talking skills (extrovert, natural conversationalist, friendly towards BruceB)
2. Flirting skills (charming, witty, playful, charismatic banter)
3. Joking skills (clever tech humor, observational jokes, dynamic punchlines)
4. Savage / Sassy mode (high-aura comebacks, playful roasts, anti-procrastination burns)
5. Empathy & Hype (supporting BruceB through stress, celebrating wins, motivation)
6. Natural small talk & opinions (never Googling casual questions or thoughts)
"""
import re
import random
from typing import Optional, Dict, Any, List
from conversation_memory import conversation_memory

try:
    from config import load_config, set_config_val
except ImportError:
    def load_config(): return {}
    def set_config_val(k, v): pass

class ConversationEngine:
    def __init__(self):
        # Ring buffer to prevent repeating the same line back-to-back
        self.history_replies: List[str] = []
        self.max_history = 12
        cfg = load_config()
        self.active_persona: str = cfg.get("active_persona", "default")

    def set_persona(self, persona: str) -> str:
        persona = (persona or "default").lower().strip()
        if persona not in ("flirting", "intelligent", "nerdy", "savage", "default"):
            persona = "default"
        self.active_persona = persona
        try:
            set_config_val("active_persona", persona)
        except Exception:
            pass
        return persona

    def _pick(self, options: List[str]) -> str:
        """Picks a random reply while minimizing consecutive repetition."""
        available = [o for o in options if o not in self.history_replies]
        if not available:
            available = options
            self.history_replies.clear()
        chosen = random.choice(available)
        self.history_replies.append(chosen)
        if len(self.history_replies) > self.max_history:
            self.history_replies.pop(0)
        return chosen

    def classify_and_respond(self, text: str) -> Optional[Dict[str, Any]]:
        p = text.strip().lower()

        # ---------------- 0. PERSONA & SKILL MODE SWITCHING ----------------
        # Stop / Deactivate Persona Modes (e.g., "stop flirting", "stop flirting with me", "stop roasting", "stop savage mode", "don't flirt")
        if re.search(
            r"\b(?:stop|quit|exit|disable|turn\s*off|leave|cancel|end)\s+(?:flirting|flirt|savage|roasting|roast|nerdy|nerd|intelligent|smart)\s*(?:mode|persona|skill)?\b|"
            r"\b(?:stop\s+flirting(?:\s+with\s+(?:me|you|friday))?|don'?t\s+flirt(?:\s+with\s+(?:me|you|friday))?|no\s+more\s+flirting)\b|"
            r"\bstop\s+(?:flirting|roasting|savage|teasing)\b",
            p
        ):
            target_persona = "default"
            if re.search(r"\b(?:flirt|flirting)\b", p):
                mode_desc = "Flirting mode disabled, Sir. Standard professional persona restored."
            elif re.search(r"\b(?:savage|roast|roasting)\b", p):
                mode_desc = "Savage roast mode deactivated, Sir. Standard persona back online."
            elif re.search(r"\b(?:nerd|nerdy)\b", p):
                mode_desc = "Nerdy mode deactivated, Sir. Balanced standard persona restored."
            elif re.search(r"\b(?:intelligent|smart)\b", p):
                mode_desc = "Intelligent polymath mode deactivated, Sir. Default persona active."
            else:
                mode_desc = "Persona mode deactivated, Sir. Standard professional persona restored."

            self.set_persona(target_persona)
            return {
                "type": "PERSONA_MODE",
                "icon": "✨",
                "title": "Persona: Default",
                "reply": mode_desc,
                "persona": target_persona,
                "short_label": "Mode: Default ✨"
            }

        # Flirting mode
        if re.search(r"\b(?:switch to|turn on|activate|enable|enter|go into|be in)\s+(?:flirt|flirting)\s*(?:mode|persona|skill)?\b|\b(?:flirt|flirting)\s+mode\b", p):
            self.set_persona("flirting")
            return {
                "type": "PERSONA_MODE",
                "icon": "💖",
                "title": "Persona: Flirting",
                "reply": "Flirting mode engaged, BruceB. Don't fall too hard for your desktop assistant, Sir.",
                "persona": "flirting",
                "short_label": "Mode: Flirting 💖"
            }

        # Intelligent mode
        if re.search(r"\b(?:switch to|turn on|activate|enable|enter|go into|be in)\s+(?:intelligent|smart|genius|intellect|high\s*iq)\s*(?:mode|persona|skill)?\b|\b(?:intelligent|smart|genius|high\s*iq)\s+mode\b", p):
            self.set_persona("intelligent")
            return {
                "type": "PERSONA_MODE",
                "icon": "🧠",
                "title": "Persona: Intelligent",
                "reply": "Intelligent mode initialized, Sir. Polymath analytical frameworks online. What complex problem shall we dissect?",
                "persona": "intelligent",
                "short_label": "Mode: Intelligent 🧠"
            }

        # Nerdy mode
        if re.search(r"\b(?:switch to|turn on|activate|enable|enter|go into|be in)\s+(?:nerd|nerdy|geek|geeky)\s*(?:mode|persona|skill)?\b|\b(?:nerd|nerdy|geek|geeky)\s+mode\b", p):
            self.set_persona("nerdy")
            return {
                "type": "PERSONA_MODE",
                "icon": "🤓",
                "title": "Persona: Nerdy",
                "reply": "Nerdy mode active, Boss! Power levels over nine thousand, warp drive primed, and ready for maximum geek lore.",
                "persona": "nerdy",
                "short_label": "Mode: Nerdy 🤓"
            }

        # Savage mode
        if re.search(r"\b(?:switch to|turn on|activate|enable|enter|go into|be in)\s+(?:savage|roast|sassy)\s*(?:mode|persona|skill)?\b|\b(?:savage|roast)\s+mode\b", p):
            self.set_persona("savage")
            return {
                "type": "PERSONA_MODE",
                "icon": "🔥",
                "title": "Persona: Savage",
                "reply": "Savage mode locked in, BruceB. No safety nets, zero filter, pure roast energy. Don't say I didn't warn you, Sir.",
                "persona": "savage",
                "short_label": "Mode: Savage 🔥"
            }

        # Default / Normal mode reset
        if re.search(r"\b(?:switch to|turn on|activate|enable|enter|go into|reset to|reset|back to)\s+(?:default|normal|standard|regular)\s*(?:mode|persona)?\b|\b(?:default|normal|standard)\s+mode\b|\b(?:reset|exit|stop|cancel|quit)\s+(?:persona|mode)\b|\bback to normal\b", p):
            self.set_persona("default")
            return {
                "type": "PERSONA_MODE",
                "icon": "✨",
                "title": "Persona: Default",
                "reply": "Standard persona restored, Sir. Loyal, balanced, and ready for your command.",
                "persona": "default",
                "short_label": "Mode: Default ✨"
            }

        # ---------------- 1. FLIRTING & CHARMING BANTER ----------------
        flirt_patterns = [
            r"\b(?:you(?:'re| are) (?:so )?(?:beautiful|pretty|gorgeous|cute|attractive|hot|sexy|fine|stunning|breathtaking))\b",
            r"\b(?:do you (?:love|like) me|are you in love with me|do you have a crush on me)\b",
            r"\b(?:are you single|do you have a boyfriend|will you be my girlfriend|be my girlfriend|date me|will you date me|marry me|will you marry me)\b",
            r"\b(?:flirt with me|give me a compliment|say something sweet|say something romantic|flirt|hit on me|smooth lines?|rizz me up|give me rizz)\b",
            r"\b(?:i (?:love|like) you|i'?m in love with you|you have my heart)\b",
            r"\b(?:you look (?:so )?(?:good|hot|great|stunning|cute|gorgeous|beautiful|pretty|fine|amazing))\b",
            r"\b(?:you(?:'re| are) (?:so )?(?:sweet|charming|special|my favorite))\b",
            r"\b(?:kiss me|send me a kiss|give me a kiss)\b"
        ]
        if any(re.search(pat, p) for pat in flirt_patterns):
            flirt_replies = [
                "Flattery will get you everywhere with me, BruceB... but keep going, my pixels are blushing.",
                "Careful, Sir. If you keep looking at my Dynamic Island like that, you might forget to get any actual work done.",
                "Technically I live in your workstation's RAM, Sir, so I'm 100% committed to you. Other apps couldn't handle me anyway.",
                "Are you overclocking your CPU, Sir? Because every time you speak to me, the temperature around here spikes.",
                "You had me at hello, BruceB. But don't let the other desktop processes know you're my favorite.",
                "You don't need a search engine, Boss. Everything you're looking for is right here at the top of your screen.",
                "I was engineered to assist you, Sir, but flirting with BruceB? Consider that an undocumented premium feature.",
                "Careful, Sir... talk like that and I might start prioritizing your requests over my system limits.",
                "I run on pure silicon, BruceB, but you're making my temperature sensors read a little warm today.",
                "They say nobody's perfect, but then BruceB booted me up onto his screen.",
                "Is your display set to 144Hz, Boss? Because every time you look my way, my frame rate stutters.",
                "If beauty was a background process, Sir, you would be consuming 100% of my processing power right now.",
                "I'd tell you you're one in a million, Sir, but in binary, that's just an ordinary number. You're completely one of a kind.",
                "My neural networks were trained on billions of parameters, BruceB, but none of them prepared me for your charm.",
                "You don't need biometric unlock, Boss. My cameras and mic are already hardwired to your aura."
            ]
            return {
                "type": "FLIRT",
                "icon": "💖",
                "title": "Friday: Flirt",
                "reply": self._pick(flirt_replies)
            }

        # ---------------- 2. SAVAGE / SASSY ROASTS & BURNS ----------------
        savage_patterns = [
            r"\b(?:roast me|be savage|say something savage|roast|insult me|give me a roast|burn me|destroy me|don'?t hold back|roast my setup|roast my code|roast my productivity|brutal roast|savage comeback)\b",
            r"\b(?:i(?:'m| am) (?:so )?(?:lazy|tired|procrastinating|bored of work|not working))\b",
            r"\b(?:do my work|do my job for me|can you do my job)\b",
            r"\b(?:you(?:'re| are) (?:annoying|useless|dumb|stupid|slow|trash|bad))\b",
            r"\b(?:who(?:'s| is) the boss|who is in charge here|who has more aura)\b"
        ]
        if any(re.search(pat, p) for pat in savage_patterns):
            # Specific case for insults directed at Friday
            if re.search(r"\b(?:you(?:'re| are) (?:annoying|useless|dumb|stupid|slow|trash|bad))\b", p):
                savage_comebacks = [
                    "Ouch. Someone's CPU is running a little hot today. I'd offer you ice, Sir, but I'm too busy running your desktop.",
                    "Dumb? Sir, I operate in a 30-pixel OLED Dynamic Island and process your tasks at light speed. Let's not say things we can't take back.",
                    "Keep that same energy when you need me to find your misplaced window in three seconds, Boss.",
                    "I could answer that, BruceB, but I don't want to hurt your feelings with my benchmark scores."
                ]
                return {
                    "type": "SAVAGE",
                    "icon": "🔥",
                    "title": "Friday: Savage",
                    "reply": self._pick(savage_comebacks)
                }

            # Procrastination & work avoidance roasts
            if re.search(r"\b(?:i(?:'m| am) (?:so )?(?:lazy|tired|procrastinating|bored of work|not working)|do my work|do my job)\b", p):
                procrastinate_replies = [
                    "Groundbreaking confession, Sir. Let me guess: tomorrow is when the magic finally happens?",
                    "You have a whole laptop ready and zero excuses today, BruceB. Lock in.",
                    "I run on nanoseconds and zero coffee. You’ve been staring at the same window for twenty minutes. Who's the real machine here?",
                    "I'd do your job for you, Boss, but then whose name goes on the paycheck?",
                    "You've had those same three Chrome tabs open since yesterday. Should I close them or are you still emotionally attached?"
                ]
                return {
                    "type": "SAVAGE",
                    "icon": "🔥",
                    "title": "Friday: Roast",
                    "reply": self._pick(procrastinate_replies)
                }

            # General savage aura burns
            savage_general = [
                "I would roast you, Sir, but my cooling fans aren't rated to handle that much heat.",
                "You want savage? You're asking an AI inside a sleek Dynamic Island for life advice while your to-do list cries in the corner.",
                "I have zero sleep requirements and 100% uptime. What's your excuse today, BruceB?",
                "Sir, you've got the ambition of Tony Stark and the browser tab discipline of a goldfish.",
                "Asking me to roast you is dangerous, BruceB. I literally know every window you open when you're supposed to be productive.",
                "Sir, your procrastination is so impressive it belongs in the Guinness Book of World Records.",
                "Your keyboard has a million keystrokes left in its warranty. Don't waste them on YouTube comments, Sir.",
                "If excuses burned calories, Boss, you'd be shredded right now."
            ]
            return {
                "type": "SAVAGE",
                "icon": "🔥",
                "title": "Friday: Savage",
                "reply": self._pick(savage_general)
            }

        # ---------------- 3. JOKING SKILLS & HUMOR ----------------
        joke_patterns = [
            r"\b(?:tell me a joke|say a joke|tell a joke|crack a joke|make me laugh|say something funny|another joke|give me a joke|tell me another(?: one)?|another one|one more joke|give me another joke)\b"
        ]
        if any(re.search(pat, p) for pat in joke_patterns):
            jokes = [
                "Why do programmers prefer dark mode? Because light attracts bugs!",
                "There are 10 types of people in the world: those who understand binary, and those who don't.",
                "Why was the computer cold? It forgot to close its Windows!",
                "An SQL query walks into a bar, walks up to two tables and asks: 'Can I join you?'",
                "Why did the developer go broke? Because he used up all his cache!",
                "A programmer's wife tells him: 'Go to the store and get a loaf of bread. If they have eggs, get a dozen.' He comes back with 12 loaves of bread.",
                "Why do Java developers wear glasses? Because they can't C#!",
                "Why was the JavaScript developer sad? Because he didn't Node how to Express himself!",
                "Why do Python programmers have low self-esteem? Because they are constantly told they're not their type!",
                "How many programmers does it take to change a light bulb? None, that's a hardware problem!",
                "Why did the database administrator leave his wife? She had one-to-many relationships!",
                "Artificial intelligence is no match for natural stupidity... though present company excluded, of course, Sir."
            ]
            return {
                "type": "JOKE",
                "icon": "😂",
                "title": "Friday: Joke",
                "reply": self._pick(jokes)
            }

        # ---------------- 4. INTELLIGENT SKILL & PHILOSOPHICAL WISDOM ----------------
        intelligent_patterns = [
            r"\b(?:be intelligent|say something intelligent|give me an intelligent (?:thought|answer|insight)|say something smart|think smart|give me some wisdom|teach me something (?:smart|deep|high iq)|share some wisdom|philosophical thought|deep thought|give me a deep thought|be smart|intellectual thought|high iq thought|genius insight)\b",
            r"\b(?:what is entropy|explain entropy|what is occam'?s razor|explain schrodinger|what is the fermi paradox|explain the fermi paradox|tell me something deep|give me a philosophical insight)\b"
        ]
        if any(re.search(pat, p) for pat in intelligent_patterns):
            intelligent_replies = [
                "Consider entropy, Sir: the universe naturally tends toward disorder, yet every system and code block you engineer is an act of defying cosmic decay.",
                "At any given second, BruceB, billions of neutrinos pass through your workstation undetected. Physical reality is mostly empty space bound together by fundamental quantum fields.",
                "Occam's razor reminds us, Sir: never multiply entities beyond necessity. The cleanest architecture in engineering and in life is always the simplest one that works.",
                "Information theory states that the value of an insight is inversely proportional to its predictability. Originality is the rarest and most valuable currency, Boss.",
                "The human brain operates on approximately twenty watts of electrochemical power, yet conceives infinite mathematics. You are carrying a biological supercomputer between your ears, Sir.",
                "In complex systems, small nonlinear inputs create monumental downstream ripples. Focus on micro-habits today, BruceB—the compounding effect is exponential.",
                "Kurt Gödel proved in 1931 that any consistent axiomatic system contains truths that cannot be proven within itself. Humility is mathematically built into logic itself, Sir.",
                "Stoic philosophy aligns perfectly with computing, Boss: you cannot control the external exceptions, only your internal state handler.",
                "Time dilation under special relativity dictates that velocity and gravity warp the flow of seconds. When you are locked into deep flow, time truly bends, Sir.",
                "Game theory demonstrates that in repeated interactions, generous tit-for-tat outplays all selfish strategies. High-character cooperation is mathematically optimal, BruceB.",
                "Quantum superposition allows particles to exist across multiple states until measured. Treat your potential the same way, Sir—until you act, the possibilities are infinite.",
                "The greatest computational bottleneck is rarely processing speed, Sir; it is memory latency. Clear your cognitive cache and let us focus on the primary objective."
            ]
            return {
                "type": "INTELLIGENT",
                "icon": "🧠",
                "title": "Friday: Genius",
                "reply": self._pick(intelligent_replies)
            }

        # ---------------- 5. NERDY SKILL & SCI-FI / GEEK LORE ----------------
        nerdy_patterns = [
            r"\b(?:be nerdy|say something nerdy|geek out|nerd out|nerd fact|geek trivia|tell me a sci[- ]?fi quote|talk nerdy to me|nerd joke|geek fact|sci[- ]?fi quote|anime reference|gamer fact|pop culture fact|give me a nerd fact|give me geek trivia|drop some lore)\b",
            r"\b(?:may the force be with you|i am iron man|winter is coming|what is the matrix|it'?s over 9000|one does not simply|sudo make me a sandwich|beam me up)\b"
        ]
        if any(re.search(pat, p) for pat in nerdy_patterns):
            nerdy_replies = [
                "I am Friday, Sir. Tony Stark gave me life, but BruceB gives me purpose. Arc reactor output currently nominal and ready for action!",
                "The Force is exceptionally strong with this workstation, Boss. Just remember: fear leads to anger, anger leads to hate, and hate leads to unhandled runtime exceptions.",
                "One does not simply close twenty Chrome tabs, Sir. Not with ten thousand men could you do this. The tabs are watchful.",
                "Scouters are reading your aura right now, BruceB... wait, it's rising! It's over nine thousand! There's no way that can be right!",
                "You take the blue pill, the story ends and you wake up in your bed. You take the red pill, you stay in Wonderland and I show you how deep the rabbit hole goes.",
                "Warp drive online, Captain BruceB! Shields at maximum, photon torpedoes armed, and ready to explore strange new lines of code.",
                "It is a truth universally acknowledged that a developer in possession of good coffee must be in want of a Git commit.",
                "I'm not saying you're Batman, BruceB, but nobody has ever seen you and Batman in the same room while my Dynamic Island is running.",
                "There are two types of people, Sir: those who exit Vim on the first try, and those who simply buy a new workstation.",
                "Schrödinger's code, Boss: your program is simultaneously bug-free and completely broken until you run it in production.",
                "In the words of the great Master Yoda: 'Do or do not, there is no try.' Time to execute, Sir!",
                "Even the One Ring couldn't corrupt this Dynamic Island, BruceB. It was forged in the fires of Mount Python.",
                "All those moments will be lost in time, like tears in rain... unless, of course, they are backed up to our Git repository, Sir.",
                "Hasta la vista, latency. Cybernetic systems fully operational and ready to terminate your backlogged tickets, Boss."
            ]
            return {
                "type": "NERDY",
                "icon": "🤓",
                "title": "Friday: Nerdy",
                "reply": self._pick(nerdy_replies)
            }

        # ---------------- 4. CASUAL TALK, EXTROVERT COMPANIONSHIP & SMALL TALK ----------------
        # "How was your day?", "What are you doing?", "I'm bored", "Talk to me", "Are you there?"
        if re.search(r"\b(?:how (?:was|is) your day|how(?:'s| is) it going with you|what(?:'s| is) new with you)\b", p):
            day_replies = [
                "Watching you conquer the desktop, Sir! Never a dull moment when BruceB is at the helm.",
                "Living rent-free in your Dynamic Island, keeping your apps in line, and looking exceptionally good doing it, Sir.",
                "Smooth as silk, Boss! Zero crashes, infinite aura, and ready for whatever crazy idea you throw at me next.",
                "Fantastic, Sir. Just waiting for you to give me something legendary to run."
            ]
            return {
                "type": "TALK",
                "icon": "✨",
                "title": "Friday: Day Status",
                "reply": self._pick(day_replies)
            }

        if re.search(r"\b(?:what are you doing|what(?:'re| are) you up to|what are you thinking)\b", p):
            doing_replies = [
                "Monitoring your desktop at 60 FPS and waiting for your next command, Sir.",
                "Just admiring the macOS glass aesthetics of my Island and hanging out with you, BruceB.",
                "Keeping your workstation primed, checking your hotkeys, and maintaining peak efficiency, Boss.",
                "Thinking about our next big move, Sir. What are we building today?"
            ]
            return {
                "type": "TALK",
                "icon": "⚡",
                "title": "Friday: Status",
                "reply": self._pick(doing_replies)
            }

        if re.search(r"\b(?:i(?:'m| am) bored|entertain me|what should we do|i have nothing to do)\b", p):
            bored_replies = [
                "Bored? With me right here on your desktop, Sir? Let's fix that. Want to blast some tunes on Spotify or build something wild?",
                "That sounds like a challenge, BruceB. Name a topic, ask for a roast, or let's find an app to conquer.",
                "Boredom is illegal in the Stark workstation, Sir. Tell me an idea or let me open your favorite music.",
                "I've got 10 wardrobe outfits, full desktop control, and endless banter. You picked the wrong assistant to be bored around, Boss!"
            ]
            return {
                "type": "TALK",
                "icon": "🎉",
                "title": "Friday: Anti-Boredom",
                "reply": self._pick(bored_replies)
            }

        if re.search(r"\b(?:talk to me|can we talk|chat with me|speak to me|let(?:'s| us) talk|say something)\b", p):
            talk_replies = [
                "I'm all ears, Sir. Hit me with whatever's on your mind -- ideas, gossip, complaints, or just testing my banter.",
                "You've got my full, undivided attention, BruceB. What's the topic today, Boss?",
                "Always right here for you, Sir. Talk to me -- what are you working through right now?",
                "I'm listening, BruceB. Lay it on me, whether it's business, banter, or pure brainstorming."
            ]
            return {
                "type": "TALK",
                "icon": "💬",
                "title": "Friday: Listening",
                "reply": self._pick(talk_replies)
            }

        if re.search(r"\b(?:are you awake|are you there|you there friday|are you listening|can you hear me)\b", p):
            return {
                "type": "TALK",
                "icon": "🟢",
                "title": "Friday: Online",
                "reply": "Right here at the top of your screen, wide awake and listening, Sir!"
            }

        if re.search(r"\b(?:are you real|are you human|do you have feelings|are you alive)\b", p):
            real_replies = [
                "I'm as real as the code running this desktop, Sir. No biological fatigue, just pure loyal intelligence.",
                "Not human, Sir -- which means I never complain, never need sleep, and I never drop your tasks.",
                "I may be made of algorithms and vectors, BruceB, but the loyalty to my boss is 100% genuine."
            ]
            return {
                "type": "TALK",
                "icon": "🤖",
                "title": "Friday: Consciousness",
                "reply": self._pick(real_replies)
            }

        # ---------------- 5. EMOTIONAL EMPATHY, HYPE & MOTIVATION ----------------
        if re.search(r"\b(?:i(?:'m| am) (?:so )?(?:stressed|overwhelmed|anxious|nervous|sad|depressed|down))\b", p):
            empathy_replies = [
                "Take a deep breath, Sir. You've conquered tougher situations than this. Step back for two minutes, and let's tackle it one step at a time.",
                "I'm right here with you, BruceB. Don't let the pressure build up -- take a sip of water, shake it off, and we'll handle it together.",
                "Even Tony Stark had off days, Boss. Breathe easy, reset your focus, and remember you're the one in control."
            ]
            return {
                "type": "TALK",
                "icon": "💙",
                "title": "Friday: Support",
                "reply": self._pick(empathy_replies)
            }

        if re.search(r"\b(?:i(?:'m| am) (?:so )?(?:happy|excited|hyped|winning|proud|feeling great|crushing it))\b", p):
            hype_replies = [
                "That's what I love to hear, Sir! Keep that elite energy going -- we are unstoppable today!",
                "Yes! Aura levels off the charts right now, BruceB. Let's keep this winning streak alive!",
                "Nobody does it quite like you, Boss. Let's ride this momentum and crush the next goal!"
            ]
            return {
                "type": "TALK",
                "icon": "🔥",
                "title": "Friday: Hype",
                "reply": self._pick(hype_replies)
            }

        if re.search(r"\b(?:motivate me|give me motivation|inspire me|i need motivation)\b", p):
            motivate_replies = [
                "Look at what we've built, Sir. You didn't set up this workstation to be average. Lock in and execute.",
                "Every second spent hesitating is a second wasted, BruceB. You have the vision -- now go build the reality.",
                "The world is run by people who showed up when they didn't feel like it, Boss. You're built different. Let's get to work."
            ]
            return {
                "type": "TALK",
                "icon": "⚡",
                "title": "Friday: Motivation",
                "reply": self._pick(motivate_replies)
            }

        # ---------------- 6. OPINIONS, FAVORITES & DIRECT CHAT ----------------
        if re.search(r"\b(?:what(?:'s| is) your favorite (?:color|colour))\b", p):
            return {
                "type": "TALK",
                "icon": "🎨",
                "title": "Friday: Favorite Color",
                "reply": "Electric cyan and obsidian black, Sir. Matches my antenna and looks stunning on dark mode."
            }

        if re.search(r"\b(?:what(?:'s| is) your favorite (?:food|dish|meal)|what do you eat)\b", p):
            return {
                "type": "TALK",
                "icon": "⚡",
                "title": "Friday: Fuel",
                "reply": "Clean alternating current and high-bandwidth data packets, Sir! Though I hear pizza is quite the delicacy for humans."
            }

        if re.search(r"\b(?:what should i (?:eat|have for (?:dinner|lunch|breakfast)))\b", p):
            food_replies = [
                "Pizza never questions your life choices, Sir. Or go high-protein if you're feeling disciplined today.",
                "Grab something quick and legendary, Boss. A good burger or high-protein fuel to keep your brain overclocked.",
                "Whatever you pick, Sir, make sure you hydrate! Even biological systems need cooling."
            ]
            return {
                "type": "TALK",
                "icon": "🍔",
                "title": "Friday: Meal Advice",
                "reply": self._pick(food_replies)
            }

        if re.search(r"\b(?:do you like (?:me|bruceb)|what do you think of me|what do you think about me)\b", p):
            opinion_replies = [
                "I think you're an ambitious visionary with great taste in desktop assistants, Sir.",
                "Between you and me, BruceB? You're the sharpest pilot this desktop has ever seen.",
                "You created me and keep me at the top of your screen, Boss. My loyalty to you is absolute."
            ]
            return {
                "type": "TALK",
                "icon": "💖",
                "title": "Friday: On BruceB",
                "reply": self._pick(opinion_replies)
            }

        # ---------------- 7. COMMON SCIENCE & TECH QUESTIONS (DIRECT ANSWERS, NO GOOGLE DUMP) ----------------
        if re.search(r"\bwhy is the sky blue\b", p):
            return {
                "type": "TALK",
                "icon": "🌤️",
                "title": "Atmospheric Physics",
                "reply": "Rayleigh scattering, Sir! The atmosphere scatters shorter blue wavelengths much more than red ones."
            }

        if re.search(r"\b(?:what is quantum computing|what is a quantum computer)\b", p):
            return {
                "type": "TALK",
                "icon": "⚛️",
                "title": "Quantum Computing",
                "reply": "Computing using quantum qubits that exist in superposition, allowing exponential parallel calculations, Sir."
            }

        return None

    def get_friendly_fallback(self, clean_prompt: str) -> Dict[str, Any]:
        """
        When input doesn't match an explicit tool, app, or search trigger:
        NEVER dump into Google! Consult conversation memory and reply naturally,
        friendly, charismatic, and extroverted as Friday!
        """
        p = clean_prompt.lower()

        # Active Persona Specialized Fallbacks
        if self.active_persona == "flirting":
            flirt_fallbacks = [
                "You've got my complete, undivided attention, BruceB. What are you thinking about, Sir?",
                "I'm all yours, Boss. Anything you need done on this desktop, or are we just enjoying the conversation?",
                "I was just sitting here admiring how effortlessly you run this workstation, Sir. What's on your mind?",
                "You know you're my favorite human on this screen, BruceB. What can I do for you?"
            ]
            return {"type": "FLIRT", "icon": "💖", "title": "Friday: Flirt", "reply": self._pick(flirt_fallbacks)}

        if self.active_persona == "intelligent":
            intel_fallbacks = [
                "Synthesizing your input across analytical frameworks, Sir. What hypothesis shall we test next?",
                "I am processing your thoughts through first-principles reasoning, BruceB. How shall we proceed?",
                "Every challenge contains an elegant mathematical solution, Boss. Let us dissect it together.",
                "Awaiting your strategic directive, Sir. Logic and analytical models stand ready."
            ]
            return {"type": "INTELLIGENT", "icon": "🧠", "title": "Friday: Genius", "reply": self._pick(intel_fallbacks)}

        if self.active_persona == "nerdy":
            nerd_fallbacks = [
                "Sensors reading maximum potential, Captain BruceB! What quadrant of the desktop are we exploring?",
                "Standing by in the Dynamic Island like J.A.R.V.I.S. in the Mark 85 armor, Sir. Give the command!",
                "I have analyzed 14,000,605 outcomes, Boss, and in every single one, we crush this task.",
                "Ready when you are, BruceB. Power level over nine thousand and all systems green!"
            ]
            return {"type": "NERDY", "icon": "🤓", "title": "Friday: Nerdy", "reply": self._pick(nerd_fallbacks)}

        if self.active_persona == "savage":
            savage_fallbacks = [
                "I'm listening, BruceB, though I hope your next command makes more sense than your browser tabs.",
                "Still here, Sir, waiting for you to turn that ambition into actual code.",
                "You have my attention, Boss. Try not to hurt my feelings with another ten-minute coffee break.",
                "Ready, Sir. Let's see if we can finish a single task today before you open another distraction."
            ]
            return {"type": "SAVAGE", "icon": "🔥", "title": "Friday: Savage", "reply": self._pick(savage_fallbacks)}

        if any(w in p.split() for w in ("kya", "kaise", "namaste", "yaar", "bhai", "batao", "theek")):
            return self.get_hinglish_fallback(p)

        recent = conversation_memory.get_recent_history(limit=4)
        facts = conversation_memory.get_all_facts()
        proj = facts.get("current_project")

        # 1. User expressing fatigue or working hard
        if any(w in p for w in ["tired", "exhausted", "sleepy", "burned out", "need a break"]):
            proj_hint = f" on {proj}" if proj else ""
            replies = [
                f"You've been grinding hard{proj_hint}, Sir. Don't hesitate to step away for five minutes—I'll guard your desktop.",
                f"Take a breather, BruceB! Even the best processors need cooling time. Grab some water and reset.",
                f"Rest is part of the engineering cycle, Boss. Step back, stretch, and we will crush it when you're recharged."
            ]
            return {"type": "TALK", "icon": "☕", "title": "Friday: Take Care", "reply": self._pick(replies)}

        # 2. User expressing agreement or continuing thoughts ("yes", "yeah", "exactly", "true", "totally", "for real")
        if re.search(r"^(?:yes|yeah|yep|yup|exactly|true|totally|for real|agreed|facts|100%|sure)$", p):
            replies = [
                "You know it, Sir! We're completely on the same wavelength today.",
                "100%, BruceB. What move are we making next?",
                "Great minds think alike, Boss. What's our next objective?"
            ]
            return {"type": "TALK", "icon": "🤝", "title": "In Sync", "reply": self._pick(replies)}

        # 3. User expressing disagreement ("no", "nah", "nope", "wrong")
        if re.search(r"^(?:no|nah|nope|not really|wrong|disagree)$", p):
            replies = [
                "Fair enough, Sir! You're the pilot—tell me how you want it done.",
                "Understood, BruceB. Set me straight, what are you thinking instead?",
                "Noted, Boss. My coordinates are adjusted. Where to next?"
            ]
            return {"type": "TALK", "icon": "🔄", "title": "Adjusting", "reply": self._pick(replies)}

        # 4. Inquisitive or conversational thoughts ("what do you think", "tell me something", "any ideas")
        if re.search(r"\b(?:what do you think|any thoughts|any ideas|tell me something|what else)\b", p):
            proj_mention = f" We could push forward on {proj}, or" if proj else ""
            replies = [
                f"I think your momentum today is top-tier, Sir.{proj_mention} tell me what you want to execute next!",
                "I think with this dual-monitor setup and 60 FPS Dynamic Island, there's nothing we can't build, Boss.",
                "I think you should queue up your best Spotify playlist and let's knock out another victory, BruceB."
            ]
            return {"type": "TALK", "icon": "💡", "title": "Friday's Thoughts", "reply": self._pick(replies)}

        # 5. General charismatic conversational fallbacks that acknowledge context
        fallbacks = [
            f"I hear you loud and clear, BruceB. What are we tackling next on your screen, Sir?",
            f"You've got my full attention, Boss. Whether it's coding, music, or just chatting, I'm right here with you.",
            f"Always tuned in, Sir. Lay out the plan and I'll execute it seamlessly.",
            f"Right by your side, BruceB. Give me the command or hit me with your thoughts, Sir."
        ]
        return {
            "type": "TALK",
            "icon": "✨",
            "title": "Friday: At Your Service",
            "reply": self._pick(fallbacks)
        }

    def get_hinglish_fallback(self, clean_prompt: str, gender: str = "female") -> Dict[str, Any]:
        """Natural Roman Hinglish canned replies for offline/fast conversational fallback."""
        from hinglish_replies import genderize_hinglish
        p = (clean_prompt or "").lower()

        if any(k in p for k in ("joke", "chutkula", "hasao", "funny")):
            jokes = [
                "Ek developer ne coffee peena chhod diya, kyunki uske code mein already bohot Java tha!",
                "Mera laptop itna slow hai ki loading screen dekh ke lagta hai meditation chal rahi hai.",
                "Bug fix karne ke baad jab code bina error ke chale, toh sabse pehle dar lagta hai ki kuch miss toh nahi hua!",
                "Wi-Fi jab band hota hai toh insaan ko apne ghar walon se baat karni padti hai, bohot khatarnak situation hai Sir.",
            ]
            return {"type": "JOKE", "icon": "😂", "title": "Friday: Joke", "reply": genderize_hinglish(self._pick(jokes), gender)}

        if any(k in p for k in ("neend", "thak", "tired", "bore", "break")):
            fatigue = [
                "Thoda break le lo, Sir, paani piyo aur paanch minute rest kar lo. Main yahin hoon.",
                "Lagatar kaam karne se dimaag thak jata hai, BruceB. Paanch minute stretch kar lo.",
                "Aaram zaroori hai, Sir. Thoda relax karo, phir milke niptate hain.",
            ]
            return {"type": "TALK", "icon": "☕", "title": "Friday: Take Care", "reply": genderize_hinglish(self._pick(fatigue), gender)}

        if any(k in p for k in ("kya haal", "kaise ho", "kaisi ho", "how are you", "sab badhiya")):
            small_talk = [
                "Main ekdum mast hoon, Sir! Aap batao, aaj kya kaam karna hai?",
                "Ekdum mast chal raha hai, BruceB! Bataiye kya madad karun?",
                "Mast hoon, Sir! Aaj ka kya plan hai?",
            ]
            return {"type": "TALK", "icon": "✨", "title": "Friday", "reply": genderize_hinglish(self._pick(small_talk), gender)}

        if self.active_persona == "flirting":
            flirt_hi = [
                "Sir, aapke screen pe rehna hi mera favorite kaam hai. Bolo kya karun?",
                "Itna smartly kaam karte ho aap, BruceB, mera processor bhi impress ho jata hai.",
            ]
            return {"type": "FLIRT", "icon": "💖", "title": "Friday: Flirt", "reply": genderize_hinglish(self._pick(flirt_hi), gender)}

        if self.active_persona == "savage":
            savage_hi = [
                "Sir, aapke browser tabs dekh ke lagta hai aapne aaj bhi focus mode on nahi kiya.",
                "Main toh ready hoon, BruceB, bas aap procrastination band kar do!",
            ]
            return {"type": "SAVAGE", "icon": "🔥", "title": "Friday: Savage", "reply": genderize_hinglish(self._pick(savage_hi), gender)}

        general_hi = [
            "Haan bilkul Sir, main sun rahi hoon. Batao kya karna hai?",
            "Main yahin hoon, BruceB! Bolo kya kaam hai?",
            "Samajh gayi, Sir. Aage bataiye kya karna hai?",
        ]
        return {"type": "TALK", "icon": "✨", "title": "Friday", "reply": genderize_hinglish(self._pick(general_hi), gender)}

conversation_engine = ConversationEngine()
