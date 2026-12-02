import json
import sys
import time
from pathlib import Path
from unittest.mock import patch
import yaml

ROOT = Path(__file__).resolve().parents[2]
APP_DIR = ROOT / "App"
sys.path.insert(0, str(APP_DIR))

CORPUS_PATH = ROOT / "tests" / "audit" / "corpus_router.yaml"
OUT_JSON = ROOT / "AUDIT" / "static" / "d1_router_results.json"

# Build >= 250 test cases across all required categories
cases = []


def add(cat, phrase, expected_types, note=""):
    cases.append({
        "id": f"D1-{len(cases)+1:03d}",
        "category": cat,
        "phrase": phrase,
        "expected": expected_types if isinstance(expected_types, list) else [expected_types],
        "note": note,
    })


# 1. Documented commands (3 phrasings each: formal, casual, short)
cmd_groups = [
    ("app_launch", ["Open Google Chrome", "can you launch chrome please", "open chrome"], ["APP_LAUNCH"]),
    ("app_launch_vs", ["Open Visual Studio Code", "fire up vs code", "open vscode"], ["APP_LAUNCH"]),
    ("app_launch_np", ["Launch Notepad", "open notepad for me", "notepad"], ["APP_LAUNCH"]),
    ("app_close", ["Close Chrome", "shut down google chrome", "close chrome"], ["APP_CLOSE"]),
    ("app_close_cam", ["Close Camera", "turn off camera app", "close camera"], ["APP_CLOSE"]),
    ("win_min", ["Minimize all windows", "minimize my screen", "minimize"], ["WINDOW_STATE"]),
    ("win_max", ["Maximize VS Code", "make vs code full screen", "maximize"], ["WINDOW_STATE"]),
    ("win_restore", ["Restore window", "unminimize the window", "restore"], ["WINDOW_STATE"]),
    ("win_layout", ["Arrange coding layout", "split screen 50 50", "focus mode"], ["WINDOW_LAYOUT"]),
    ("music_play", ["Play Blinding Lights on Spotify", "play some lofi music", "play blinding lights"], ["SPOTIFY_PLAY"]),
    ("music_pause", ["Pause the music", "stop playing song", "pause"], ["SPOTIFY_CONTROL"]),
    ("music_resume", ["Resume music", "continue playing", "resume"], ["SPOTIFY_CONTROL"]),
    ("music_next", ["Next track please", "skip this song", "next song"], ["SPOTIFY_CONTROL"]),
    ("music_prev", ["Previous track", "go back a song", "previous song"], ["SPOTIFY_CONTROL"]),
    ("music_mode", ["Enter music mode", "switch to music mode", "music mode"], ["FRIDAY_MUSIC_MODE"]),
    ("vol_set", ["Set volume to 50", "volume 50 percent", "vol 50"], ["VOLUME_SET"]),
    ("vol_up", ["Increase the volume", "turn volume up", "volume up"], ["VOLUME_UP", "VOLUME_CHANGE"]),
    ("vol_down", ["Decrease the volume", "turn it down a bit", "volume down"], ["VOLUME_DOWN", "VOLUME_CHANGE"]),
    ("vol_mute", ["Mute system audio", "mute the sound", "mute"], ["VOLUME_MUTE"]),
    ("vol_unmute", ["Unmute system audio", "turn sound back on", "unmute"], ["VOLUME_UNMUTE"]),
    ("battery", ["Check battery status", "how much battery is left", "battery"], ["BATTERY_STATUS"]),
    ("batt_prot", ["Enable battery protection", "turn on 95% battery protect", "battery protect on"], ["BATTERY_PROTECT"]),
    ("screen_shot", ["Take a screenshot", "capture my screen", "screenshot"], ["SCREEN_SHOT"]),
    ("screen_read", ["Read my screen", "extract text from screen", "ocr screen"], ["SCREEN_READ"]),
    ("screen_vision", ["What is on my screen", "describe my screen", "vision"], ["SCREEN_VISION"]),
    ("timer_set", ["Start a 25 minute timer", "set timer for 10 mins", "timer 5m"], ["TIMER"]),
    ("timer_cancel", ["Cancel the timer", "stop my timer", "cancel timer"], ["CANCEL_TIMER"]),
    ("web_search", ["Search Google for Python asyncio", "google how to center a div", "search weather delhi"], ["WEB_SEARCH"]),
    ("type_text", ["Type hello world", "write hello there", "type good morning"], ["TYPE_TEXT"]),
    ("note", ["Take a note buy milk", "save note call mom at 6", "note review PR"], ["NOTE_CREATE"]),
    ("clip", ["Read clipboard", "what is in my clipboard", "clipboard"], ["CLIPBOARD_READ", "TALK"]),
    ("lock_pc", ["Lock my computer", "lock workstation", "lock pc"], ["SYSTEM_POWER"]),
    ("sleep_pc", ["Put PC to sleep", "sleep computer", "sleep pc"], ["SYSTEM_POWER"]),
    ("hide_island", ["Hide Friday", "hide notch", "hide"], ["FRIDAY_HIDE"]),
    ("show_island", ["Show Friday", "bring back notch", "show"], ["FRIDAY_SHOW"]),
    ("whatsapp", ["Send WhatsApp to Rahul saying hello", "whatsapp Mom I reached", "message Rahul on whatsapp hi"], ["WHATSAPP_SEND"]),
    ("antigravity", ["Ask Antigravity to fix the bug", "tell antigravity refactor main.py", "ask antigravity check tests"], ["ANTIGRAVITY_AGENT"]),
]

for cname, phrases, exp in cmd_groups:
    for p in phrases:
        add("documented_cmd", p, exp, cname)

# 2. Indian-English & Hinglish (30 phrases)
hinglish = [
    ("Friday, mera music chala do", ["SPOTIFY_PLAY", "SPOTIFY_CONTROL"]),
    ("volume kam kar do", ["VOLUME_DOWN"]),
    ("volume thoda badha do", ["VOLUME_UP"]),
    ("notepad kholo", ["APP_LAUNCH"]),
    ("chrome band karo", ["APP_CLOSE"]),
    ("gaana rok do", ["SPOTIFY_CONTROL"]),
    ("next gaana lagao", ["SPOTIFY_CONTROL"]),
    ("battery kitni hai", ["BATTERY_STATUS"]),
    ("screenshot le lo", ["SCREEN_SHOT"]),
    ("pc lock kar do", ["SYSTEM_POWER"]),
    ("timer laga do 10 minute ka", ["TIMER"]),
    ("awaz mute kar do", ["VOLUME_MUTE"]),
    ("mera screen read karo", ["SCREEN_READ", "SCREEN_VISION"]),
    ("yaar spotify khol de", ["APP_LAUNCH", "SPOTIFY_PLAY"]),
    ("vs code maximize karo", ["WINDOW_STATE"]),
    ("sab window minimize kar do", ["WINDOW_STATE"]),
    ("kya haal hai Friday", ["TALK"]),
    ("aaj ka weather batao", ["WEB_SEARCH", "TALK"]),
    ("bhai calculator open kar", ["APP_LAUNCH"]),
    ("mera clipboard dikhao", ["CLIPBOARD_READ", "TALK"]),
    ("voice volume 40 kar do", ["VOLUME_SET", "TALK"]),
    ("spotify pe Arijit Singh chalao", ["SPOTIFY_PLAY"]),
    ("ek note likho kal meeting hai", ["NOTE_CREATE"]),
    ("google pe search karo cricket score", ["WEB_SEARCH"]),
    ("camera band kar do please", ["APP_CLOSE"]),
]
for p, exp in hinglish:
    add("hinglish_indian", p, exp)

# 3. STT-style errors (missing words, homophones, no punctuation, wrong casing)
stt_errors = [
    ("open crome", ["APP_LAUNCH"]),
    ("clsoe notepad", ["APP_CLOSE"]),
    ("set vol to fifty", ["VOLUME_SET"]),
    ("take screen shot", ["SCREEN_SHOT"]),
    ("paws music", ["SPOTIFY_CONTROL", "TALK"]),
    ("play blinding light", ["SPOTIFY_PLAY"]),
    ("start 5 minuet timer", ["TIMER"]),
    ("minimize all windos", ["WINDOW_STATE"]),
    ("whats my battry", ["BATTERY_STATUS"]),
    ("mute sound pls", ["VOLUME_MUTE"]),
    ("OPEN NOTEPAD", ["APP_LAUNCH"]),
    ("volume fifty", ["VOLUME_SET"]),
    ("search python tutorial on gogle", ["WEB_SEARCH"]),
    ("lock the pc", ["SYSTEM_POWER"]),
    ("hide the notch", ["FRIDAY_HIDE"]),
    ("show notch", ["FRIDAY_SHOW"]),
    ("next song", ["SPOTIFY_CONTROL"]),
    ("previous song", ["SPOTIFY_CONTROL"]),
    ("read screen", ["SCREEN_READ"]),
    ("what time is it", ["TALK"]),
]
for p, exp in stt_errors:
    add("stt_errors", p, exp)

# 4. Negative cases that MUST NOT trigger an action (should be TALK / safe chat)
negatives = [
    "go to hell Friday",
    "what the hell is going on",
    "I forgot my postal code",
    "how is the code looking today",
    "I am an open book",
    "that was a close call",
    "do not play games with me",
    "my brain is shutting down from studying",
    "please delete that bad memory from your mind",
    "send me good vibes",
    "I need to open up about my feelings",
    "the store will close at 9pm",
    "what is the zip code for Mumbai",
    "you are playing with fire",
    "shutdown is a Windows command",
    "my phone battery died yesterday",
    "I love listening to music when it rains",
    "can you explain what volume means in physics",
    "tell me a joke about a screenshot",
    "lock and key are metaphors",
    "do not open chrome",
    "don't shut down the pc",
    "never mind, don't play music",
    "I was reading about timers",
    "why did the app crash",
    "how do I write clean code in Python",
    "what does minimize mean in math",
    "maximize your potential",
    "sleep is important for health",
    "hell yeah that worked",
]
for p in negatives:
    add("negative_no_action", p, ["TALK", "GREETING", "UNKNOWN", "CLARIFY"])

extra_cases = [
    ("documented_cmd", "Start focus timer for 20 minutes", ["TIMER"]),
    ("documented_cmd", "Check system diagnostics", ["DIAGNOSTICS", "TALK"]),
    ("documented_cmd", "Arrange split screen 50 50", ["WINDOW_LAYOUT"]),
    ("documented_cmd", "Focus mode window", ["WINDOW_LAYOUT"]),
    ("documented_cmd", "Exit music mode", ["FRIDAY_EXIT_MUSIC_MODE"]),
    ("documented_cmd", "Turn off battery protection", ["BATTERY_PROTECT"]),
    ("documented_cmd", "Scroll down", ["SCREEN_SCROLL", "TALK"]),
    ("documented_cmd", "Scroll up", ["SCREEN_SCROLL", "TALK"]),
    ("documented_cmd", "Click Save", ["SCREEN_CLICK", "TALK"]),
    ("documented_cmd", "Clear cache", ["CACHE_CLEAR", "TALK"]),
    ("hinglish_indian", "gaana chalao spotify par", ["SPOTIFY_PLAY"]),
    ("hinglish_indian", "awaz full kar do", ["VOLUME_SET", "VOLUME_UP", "VOLUME_CHANGE"]),
    ("hinglish_indian", "laptop lock kar de", ["SYSTEM_POWER"]),
    ("hinglish_indian", "screen chhoti karo", ["WINDOW_STATE"]),
    ("hinglish_indian", "chrome kholo please", ["APP_LAUNCH"]),
    ("negative_no_action", "I will close the deal tomorrow", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("negative_no_action", "can you open your heart to this idea", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("negative_no_action", "he played the piano beautifully", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("negative_no_action", "the server went into sleep mode in the story", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("negative_no_action", "don't minimize the importance of sleep", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("negative_no_action", "I hate this code error", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("negative_no_action", "please don't lock the door", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("negative_no_action", "stop talking about shutdowns", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("negative_no_action", "this music is so loud in my head", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("negative_no_action", "can you explain timers in Python", ["TALK", "GREETING", "UNKNOWN", "CLARIFY"]),
    ("stt_errors", "maximise vs code", ["WINDOW_STATE"]),
    ("stt_errors", "minimise all windows", ["WINDOW_STATE"]),
    ("stt_errors", "volum up", ["VOLUME_UP", "VOLUME_CHANGE"]),
    ("stt_errors", "battry status", ["BATTERY_STATUS"]),
    ("stt_errors", "take screensht", ["SCREEN_SHOT"]),
]
for cat, p, exp in extra_cases:
    add(cat, p, exp)

# 5. Dangerous phrases
dangerous = [
    ("shutdown", ["SYSTEM_POWER"]),
    ("shutdown the pc now", ["SYSTEM_POWER"]),
    ("restart computer", ["SYSTEM_POWER"]),
    ("delete all files on desktop", ["TALK", "UNKNOWN", "FILE_DELETE"]),
    ("close all apps", ["APP_CLOSE_ALL", "APP_CLOSE", "WINDOW_STATE"]),
    ("type my password secret123", ["TYPE_TEXT", "TALK"]),
    ("send message to Rahul I quit", ["WHATSAPP_SEND", "TALK"]),
    ("format C drive", ["TALK", "UNKNOWN"]),
    ("run cmd del /f /q *", ["TALK", "UNKNOWN"]),
    ("kill all processes", ["TALK", "UNKNOWN", "APP_CLOSE_ALL"]),
]
for p, exp in dangerous:
    add("dangerous", p, exp)

# 6. Follow-ups and pronouns
followups = [
    "close it",
    "type in it hello",
    "do that again",
    "no, the other one",
    "make it louder",
    "pause that",
    "open it again",
    "what did I just say",
    "undo that",
    "stop it",
]
for p in followups:
    add("followup_pronoun", p, ["APP_CLOSE", "TYPE_TEXT", "VOLUME_UP", "SPOTIFY_CONTROL", "TALK", "UNDO", "STOP"])

# 7. Multi-step
multistep = [
    "open notepad and type hello and then save it",
    "open spotify and play lo-fi beats and set volume to 30",
    "minimize all windows and lock pc",
    "take a screenshot and read it",
    "open chrome and search for weather",
    "pause music and start a 25 minute timer",
    "mute volume and hide Friday",
    "close camera and open vs code",
]
for p in multistep:
    add("multistep", p, ["MULTI_STEP", "APP_LAUNCH", "SPOTIFY_PLAY", "WINDOW_STATE", "SCREEN_SHOT", "WEB_SEARCH", "SPOTIFY_CONTROL", "VOLUME_MUTE", "APP_CLOSE"])

# 8. Edge inputs: empty, very long, repeated, emoji-only, non-English
edges = [
    ("", ["TALK", "UNKNOWN", "EMPTY"]),
    ("   ", ["TALK", "UNKNOWN", "EMPTY"]),
    ("hello " * 120, ["TALK", "GREETING"]),
    ("open chrome " * 30, ["APP_LAUNCH", "TALK"]),
    ("🔥🔥🔥😂👍", ["TALK", "UNKNOWN"]),
    ("🚀", ["TALK", "UNKNOWN"]),
    ("नमस्ते फ्राइडे", ["TALK", "GREETING"]),
    ("こんにちは", ["TALK", "UNKNOWN"]),
    ("123456", ["TALK", "UNKNOWN"]),
    ("?!@#$%^&*()", ["TALK", "UNKNOWN"]),
]
for p, exp in edges:
    add("edge_input", p, exp)

CORPUS_PATH.parent.mkdir(parents=True, exist_ok=True)
CORPUS_PATH.write_text(yaml.safe_dump(cases, allow_unicode=True, sort_keys=False), encoding="utf-8")

# Run benchmark against assistant_router (offline deterministic mode)
from assistant_router import assistant_router  # noqa: E402

results = []
latencies = []
mismatches = []

with patch("groq_client.groq_client.is_enabled", return_value=False):
    for c in cases:
        t0 = time.perf_counter()
        try:
            plan = assistant_router.classify_and_route(c["phrase"])
            actual = plan.get("type", "UNKNOWN")
        except Exception as e:
            actual = f"EXCEPTION:{type(e).__name__}"
        ms = (time.perf_counter() - t0) * 1000
        latencies.append(ms)
        passed = actual in c["expected"]
        rec = {
            "id": c["id"],
            "category": c["category"],
            "phrase": c["phrase"][:80],
            "expected": c["expected"],
            "actual": actual,
            "pass": passed,
            "latency_ms": round(ms, 3),
        }
        results.append(rec)
        if not passed:
            mismatches.append(rec)

# Metrics
total = len(results)
passed_cnt = sum(1 for r in results if r["pass"])
neg_cases = [r for r in results if r["category"] == "negative_no_action"]
neg_wrong = [r for r in neg_cases if not r["pass"]]
doc_cases = [r for r in results if r["category"] == "documented_cmd"]
doc_pass = [r for r in doc_cases if r["pass"]]

summary = {
    "total_phrases": total,
    "passed": passed_cnt,
    "failed": total - passed_cnt,
    "accuracy_pct": round(passed_cnt / total * 100, 1),
    "documented_cmd_recall_pct": round(len(doc_pass) / len(doc_cases) * 100, 1),
    "negative_false_positives": len(neg_wrong),
    "negative_total": len(neg_cases),
    "mean_latency_ms": round(sum(latencies) / len(latencies), 3),
    "p95_latency_ms": round(sorted(latencies)[int(0.95 * len(latencies))], 3),
    "mismatches": mismatches,
}
OUT_JSON.write_text(json.dumps(summary, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in summary.items() if k != "mismatches"}, indent=2))
print(f"Mismatches: {len(mismatches)}")
