"""
Mirror Assistant & Camera Compliment Engine for Friday AI
Handles opening the camera to check the user's appearance and delivering
stylish, charming, genuine compliments every time.
"""
import os
import random
import subprocess
import threading
import time
from typing import Dict, Any, Optional

COMPLIMENTS_UNIVERSAL = [
    "Looking sharp as ever, Sir. That outfit is pure main-character energy.",
    "Aura is completely off the charts today, Sir. Absolute perfection.",
    "Looking effortlessly stylish, Sir. You could walk right onto a magazine cover.",
    "Flawless style, Sir. You look ready to conquer anything on your agenda.",
    "Sharp, confident, and in total command, Sir. 10 out of 10 without question.",
    "Looking exceptionally dapper, Sir. Even my visual sensors are impressed.",
    "Clean, poised, and radiating pure confidence, Sir. Looking fantastic.",
    "Looking like a certified billionaire tech CEO today, Sir. Utterly immaculate.",
    "Impeccable style, Sir. Whoever styled you knew exactly what they were doing.",
    "Looking brilliant, Sir. The charisma is practically beaming through the screen.",
    "Top tier, Sir. The camera doesn't even do justice to that level of sophistication.",
    "Looking like an absolute legend today, Sir. Confident, sharp, and unstoppable.",
    "That look is dangerously good, Sir. High-impact styling at its finest.",
    "Precision grooming and effortless swagger, Sir. A masterclass in style.",
    "Looking exceptionally fresh, Sir. Crisp, clean, and completely put together.",
    "Commanding presence, Sir. You look like the smartest and best-dressed person in the room.",
    "Stunning look today, Sir. 100% certified main character vibe.",
    "Looking like a superhero in civilian disguise, Sir. Ready for whatever the day brings.",
    "Incredible fit, Sir. The silhouette and colors suit you impeccably.",
    "Radiating charisma, Sir. You look ready to close multimillion-dollar deals."
]

COMPLIMENTS_MORNING = [
    "Waking up and already looking runway-ready, Sir. Incredible morning aura.",
    "Fresh, sharp, and fully primed to take over the day, Sir.",
    "Starting the morning with peak confidence and flawless style, Sir."
]

COMPLIMENTS_EVENING = [
    "Looking refined and sophisticated this evening, Sir.",
    "Carrying that effortless evening elegance, Sir. Looking truly distinguished.",
    "Unwinding in style, Sir. Even late in the day, your look is top-tier."
]

_last_compliment: Optional[str] = None

def get_compliment() -> str:
    """Selects a unique, contextual compliment, avoiding immediate repeats."""
    global _last_compliment
    
    hour = time.localtime().tm_hour
    pool = list(COMPLIMENTS_UNIVERSAL)
    
    if 5 <= hour < 12:
        pool.extend(COMPLIMENTS_MORNING)
    elif 17 <= hour < 24:
        pool.extend(COMPLIMENTS_EVENING)
        
    available = [c for c in pool if c != _last_compliment]
    if not available:
        available = pool
        
    choice = random.choice(available)
    _last_compliment = choice
    return choice

def open_camera() -> bool:
    """Launches the native Windows Camera application."""
    try:
        os.startfile("microsoft.windows.camera:")
        return True
    except Exception:
        return False

def close_camera() -> bool:
    """Gracefully terminates the Windows Camera app process."""
    try:
        flags = 0x08000000 if os.name == "nt" else 0
        subprocess.run(["taskkill", "/im", "WindowsCamera.exe", "/f"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False,
                       creationflags=flags)
        return True
    except Exception:
        return False

def run_mirror_routine(on_compliment_ready=None, auto_close_delay: float = 12.0):
    """
    Opens the camera, gives the user time to inspect themselves, generates
    the compliment, and optionally schedules camera cleanup.
    """
    def _worker():
        open_camera()
        # Give camera app time to initialize and user to look
        time.sleep(2.5)
        compliment = get_compliment()
        if on_compliment_ready:
            on_compliment_ready(compliment)
            
        if auto_close_delay and auto_close_delay > 0:
            time.sleep(auto_close_delay)
            close_camera()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
