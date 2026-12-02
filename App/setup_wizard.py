"""
Friday AI — First-Run Setup & Credentials Wizard
=================================================
Collects and live-validates each user's own Groq API Key and Telegram Bot Token
during installation or first launch so distributed installers contain zero
hardcoded personal keys or user IDs.
"""

import os
import re
import sys
import json
import urllib.request
import urllib.error
import webbrowser
from typing import Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from config import load_config, save_config


def validate_groq_key(api_key: str, timeout: float = 8.0) -> Tuple[bool, str]:
    """Validates a Groq API key format and checks it against the Groq /models endpoint."""
    key = (api_key or "").strip()
    if not key:
        return False, "Groq API key is required."
    if not key.startswith("gsk_") or len(key) < 20:
        return False, "Invalid format: Groq API keys start with 'gsk_'."

    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return True, "Groq API key format valid (test mode)."

    req = urllib.request.Request(
        "https://api.groq.com/openai/v1/models",
        headers={
            "Authorization": f"Bearer {key}",
            "User-Agent": "Friday-Setup/1.0",
        },
        method="GET",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status == 200:
                return True, "Groq API key verified!"
            return False, f"Groq returned HTTP {resp.status}."
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return False, "Invalid Groq API key (401 Unauthorized)."
        return False, f"Groq verification failed (HTTP {e.code})."
    except Exception as e:
        return False, f"Network error checking Groq key: {str(e)[:60]}"


def validate_telegram_token(token: str, timeout: float = 8.0) -> Tuple[bool, str]:
    """Validates a Telegram Bot Token via Telegram Bot API getMe."""
    tok = (token or "").strip()
    if not tok:
        return False, "Telegram Bot Token is required."
    if not re.match(r"^\d{6,15}:[A-Za-z0-9_-]{20,}$", tok):
        return False, "Invalid token format (expected <digits>:<secret> from @BotFather)."

    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return True, "Telegram bot token format valid (test mode)."

    url = f"https://api.telegram.org/bot{tok}/getMe"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("ok"):
                username = data.get("result", {}).get("username", "bot")
                return True, f"Connected to @{username}!"
            return False, data.get("description", "Telegram rejected this token.")
    except urllib.error.HTTPError as e:
        return False, f"Invalid Telegram token (HTTP {e.code})."
    except Exception as e:
        return False, f"Network error checking Telegram token: {str(e)[:60]}"


def is_setup_complete() -> bool:
    """Returns True when Groq API key and Telegram Bot Token are configured."""
    cfg = load_config()
    has_groq = bool((cfg.get("groq_api_key") or os.environ.get("GROQ_API_KEY", "")).strip())
    has_tg = bool((cfg.get("telegram_bot_token") or os.environ.get("TELEGRAM_BOT_TOKEN", "")).strip())
    return has_groq and has_tg


def apply_setup_config(groq_key: str, tg_token: str, tg_user_id: str = "") -> Tuple[bool, str]:
    """Persists user-supplied credentials to App/config.json and App/.env."""
    g_key = (groq_key or "").strip()
    t_tok = (tg_token or "").strip()
    t_uid = (tg_user_id or "").strip()

    if t_uid and not t_uid.isdigit():
        return False, "Telegram User ID must be numeric (or leave blank to auto-pair on /start)."

    cfg = load_config()
    if g_key:
        cfg["groq_api_key"] = g_key
        cfg["groq_enabled"] = True
    if t_tok:
        cfg["telegram_bot_token"] = t_tok
        cfg["telegram_enabled"] = True
    cfg["telegram_allowed_user_id"] = t_uid
    save_config(cfg)

    env_path = os.path.join(BASE_DIR, ".env")
    existing_lines = []
    if os.path.exists(env_path):
        try:
            with open(env_path, "r", encoding="utf-8") as f:
                existing_lines = f.read().splitlines()
        except Exception:
            existing_lines = []

    updates = {}
    if g_key:
        updates["GROQ_API_KEY"] = g_key
    if t_tok:
        updates["TELEGRAM_BOT_TOKEN"] = t_tok
    if t_uid:
        updates["TELEGRAM_ALLOWED_USER_ID"] = t_uid

    seen = set()
    out_lines = []
    for line in existing_lines:
        stripped = line.strip()
        if "=" in stripped and not stripped.startswith("#"):
            k = stripped.split("=", 1)[0].strip()
            if k in updates:
                out_lines.append(f"{k}={updates[k]}")
                seen.add(k)
                continue
        out_lines.append(line)

    for k, v in updates.items():
        if k not in seen:
            out_lines.append(f"{k}={v}")

    try:
        with open(env_path, "w", encoding="utf-8") as f:
            f.write("\n".join(out_lines) + "\n")
    except Exception:
        pass

    return True, "Configuration saved successfully."


def launch_setup_wizard(force: bool = False) -> bool:
    """Opens the GUI Setup Wizard. Returns True if setup completed."""
    if not force and is_setup_complete():
        return True
    if os.environ.get("FRIDAY_TEST_MODE") == "1":
        return False

    import tkinter as tk
    from tkinter import messagebox

    cfg = load_config()
    result = {"ok": False}

    root = tk.Tk()
    root.title("Friday AI — First-Time Setup")
    root.geometry("560x560")
    root.resizable(False, False)
    root.configure(bg="#0B0D14")

    # Center on screen
    root.update_idletasks()
    sw, sh = root.winfo_screenwidth(), root.winfo_screenheight()
    root.geometry(f"560x560+{(sw - 560) // 2}+{(sh - 560) // 2}")

    tk.Label(
        root, text="FRIDAY AI SETUP", font=("Segoe UI Semibold", 18),
        bg="#0B0D14", fg="#64D2FF"
    ).pack(pady=(20, 4))
    tk.Label(
        root,
        text="Enter your own Groq API Key and Telegram Bot Token to activate Friday.",
        font=("Segoe UI", 10), bg="#0B0D14", fg="#A8B2C4"
    ).pack(pady=(0, 16))

    # --- Card 1: Groq API Key ---
    c1 = tk.Frame(root, bg="#131724", highlightbackground="#2D3342", highlightthickness=1, padx=16, pady=12)
    c1.pack(fill="x", padx=24, pady=(0, 12))

    h1 = tk.Frame(c1, bg="#131724")
    h1.pack(fill="x")
    tk.Label(h1, text="1. Groq API Key (Required)", font=("Segoe UI Semibold", 11), bg="#131724", fg="#F8FAFC").pack(side="left")
    link_groq = tk.Label(h1, text="Get free key ↗", font=("Segoe UI", 9, "underline"), bg="#131724", fg="#64D2FF", cursor="hand2")
    link_groq.pack(side="right")
    link_groq.bind("<Button-1>", lambda e: webbrowser.open("https://console.groq.com/keys"))

    v_groq = tk.StringVar(value=cfg.get("groq_api_key", ""))
    r1 = tk.Frame(c1, bg="#131724")
    r1.pack(fill="x", pady=(8, 4))
    e_groq = tk.Entry(r1, textvariable=v_groq, show="•", font=("Consolas", 10), bg="#161A26", fg="#F8FAFC", insertbackground="#64D2FF", relief="flat", bd=6)
    e_groq.pack(side="left", fill="x", expand=True)

    lbl_groq_status = tk.Label(c1, text="Starts with gsk_...", font=("Segoe UI", 9), bg="#131724", fg="#8B95A8", anchor="w")
    lbl_groq_status.pack(fill="x")

    def on_verify_groq():
        lbl_groq_status.config(text="Verifying with Groq...", fg="#FFD60A")
        root.update()
        ok, msg = validate_groq_key(v_groq.get())
        lbl_groq_status.config(text=("✅ " if ok else "❌ ") + msg, fg="#30D158" if ok else "#FF453A")
        return ok

    tk.Button(r1, text="Verify", command=on_verify_groq, bg="#1D2230", fg="#F8FAFC", relief="flat", padx=10, pady=4, cursor="hand2").pack(side="left", padx=(6, 0))

    # --- Card 2: Telegram Bot Token ---
    c2 = tk.Frame(root, bg="#131724", highlightbackground="#2D3342", highlightthickness=1, padx=16, pady=12)
    c2.pack(fill="x", padx=24, pady=(0, 12))

    h2 = tk.Frame(c2, bg="#131724")
    h2.pack(fill="x")
    tk.Label(h2, text="2. Telegram Bot Token (Required for Phone Control)", font=("Segoe UI Semibold", 11), bg="#131724", fg="#F8FAFC").pack(side="left")
    link_tg = tk.Label(h2, text="@BotFather ↗", font=("Segoe UI", 9, "underline"), bg="#131724", fg="#64D2FF", cursor="hand2")
    link_tg.pack(side="right")
    link_tg.bind("<Button-1>", lambda e: webbrowser.open("https://t.me/BotFather"))

    v_tg = tk.StringVar(value=cfg.get("telegram_bot_token", ""))
    r2 = tk.Frame(c2, bg="#131724")
    r2.pack(fill="x", pady=(8, 4))
    e_tg = tk.Entry(r2, textvariable=v_tg, show="•", font=("Consolas", 10), bg="#161A26", fg="#F8FAFC", insertbackground="#64D2FF", relief="flat", bd=6)
    e_tg.pack(side="left", fill="x", expand=True)

    lbl_tg_status = tk.Label(c2, text="Create a bot via @BotFather (/newbot) and paste the token.", font=("Segoe UI", 9), bg="#131724", fg="#8B95A8", anchor="w")
    lbl_tg_status.pack(fill="x")

    def on_verify_tg():
        lbl_tg_status.config(text="Connecting to Telegram...", fg="#FFD60A")
        root.update()
        ok, msg = validate_telegram_token(v_tg.get())
        lbl_tg_status.config(text=("✅ " if ok else "❌ ") + msg, fg="#30D158" if ok else "#FF453A")
        return ok

    tk.Button(r2, text="Verify", command=on_verify_tg, bg="#1D2230", fg="#F8FAFC", relief="flat", padx=10, pady=4, cursor="hand2").pack(side="left", padx=(6, 0))

    # --- Card 3: Optional Telegram User ID ---
    c3 = tk.Frame(root, bg="#131724", highlightbackground="#2D3342", highlightthickness=1, padx=16, pady=12)
    c3.pack(fill="x", padx=24, pady=(0, 16))
    tk.Label(c3, text="3. Your Telegram User ID (Optional)", font=("Segoe UI Semibold", 11), bg="#131724", fg="#F8FAFC", anchor="w").pack(fill="x")
    v_uid = tk.StringVar(value=cfg.get("telegram_allowed_user_id", ""))
    tk.Entry(c3, textvariable=v_uid, font=("Consolas", 10), bg="#161A26", fg="#F8FAFC", insertbackground="#64D2FF", relief="flat", bd=6).pack(fill="x", pady=(6, 4))
    tk.Label(c3, text="Leave blank to automatically pair with the first person who messages your bot.", font=("Segoe UI", 9), bg="#131724", fg="#8B95A8", anchor="w").pack(fill="x")

    def on_save():
        ok_g = on_verify_groq()
        if not ok_g:
            messagebox.showerror("Groq Key Error", "Please enter a valid Groq API key before continuing.")
            return
        ok_t = on_verify_tg()
        if not ok_t:
            messagebox.showerror("Telegram Token Error", "Please enter a valid Telegram Bot Token before continuing.")
            return
        saved, msg = apply_setup_config(v_groq.get(), v_tg.get(), v_uid.get())
        if not saved:
            messagebox.showerror("Setup Error", msg)
            return
        result["ok"] = True
        root.destroy()

    tk.Button(
        root, text="Save & Complete Setup", command=on_save,
        font=("Segoe UI Semibold", 11), bg="#64D2FF", fg="#0B0D14",
        relief="flat", padx=20, pady=10, cursor="hand2"
    ).pack(fill="x", padx=24)

    def on_open_guide():
        for cand in (
            os.path.join(os.path.dirname(BASE_DIR), "README.md"),
            os.path.join(BASE_DIR, "..", "README.md"),
            os.path.join(os.getcwd(), "README.md"),
        ):
            if os.path.exists(cand):
                try:
                    os.startfile(os.path.abspath(cand))
                except Exception:
                    webbrowser.open(os.path.abspath(cand))
                return
        messagebox.showinfo("User Guide", "Send /menu or /help in your Telegram bot after setup to view all commands.")

    tk.Button(
        root, text="📖 Open User Guide & Instructions", command=on_open_guide,
        font=("Segoe UI", 9), bg="#131724", fg="#A8B2C4",
        relief="flat", padx=12, pady=6, cursor="hand2"
    ).pack(pady=(8, 0))

    root.mainloop()
    return result["ok"]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Friday AI First-Time Setup Wizard")
    parser.add_argument("--force", action="store_true", help="Always show setup wizard even if configured")
    parser.add_argument("--check", action="store_true", help="Show wizard only if keys are missing")
    args = parser.parse_args()
    ok = launch_setup_wizard(force=args.force or not args.check)
    sys.exit(0 if ok else 1)
