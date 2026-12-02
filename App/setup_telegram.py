"""
Interactive Telegram Bot Setup Wizard for Friday
Guides BruceB through creating and linking his free private Telegram bot.
"""
import sys
import os
import requests

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from config import load_config, save_config

def main():
    print("=" * 65)
    print("      FRIDAY PRIVATE TELEGRAM BOT SETUP (100% FREE)")
    print("=" * 65)
    print()
    print("Follow these 3 simple steps to get your private bot token:")
    print("  1. Open Telegram on your phone or PC.")
    print("  2. Search for '@BotFather' and tap 'Start'.")
    print("  3. Send the command: /newbot")
    print("     - Name your bot: e.g. 'BruceB Friday'")
    print("     - Choose a username: e.g. 'bruceb_friday_bot'")
    print("  4. BotFather will give you a token like: 123456789:ABCdefGhIJKlmNoPQRsT...")
    print()
    print("-" * 65)

    token = input("Paste your Telegram Bot Token here: ").strip()

    if not token:
        print("\n[ERROR] No token entered. Setup cancelled.")
        input("\nPress Enter to exit...")
        return

    print("\nVerifying token with Telegram API...")
    try:
        r = requests.get(f"https://api.telegram.org/bot{token}/getMe", timeout=8)
        data = r.json()
        if data.get("ok"):
            bot_info = data["result"]
            bot_name = bot_info.get("first_name", "Friday")
            bot_user = bot_info.get("username", "FridayBot")

            # Save token to config
            cfg = load_config()
            cfg["telegram_bot_token"] = token
            cfg["telegram_allowed_user_id"] = ""  # Will auto-pair on first message!
            cfg["telegram_enabled"] = True
            save_config(cfg)

            print()
            print("=" * 65)
            print(f"  SUCCESS! CONNECTED AS: @{bot_user} ({bot_name})")
            print("=" * 65)
            print()
            print("Next Step:")
            print(f"  1. Open Telegram on your phone.")
            print(f"  2. Search for '@{bot_user}'.")
            print(f"  3. Tap 'START' or send any message (e.g. 'hi') to pair!")
            print()
            print("Friday will automatically lock exclusively to your account, Sir.")
            print("=" * 65)

            # Restart Friday to start listening immediately
            try:
                import subprocess
                subprocess.run(["taskkill", "/F", "/IM", "pythonw*"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                island_script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "island.py")
                subprocess.Popen(["pythonw", island_script])
                print("\n[OK] Friday has been restarted with your new Telegram Bot active!")
            except Exception:
                pass

        else:
            print(f"\n[ERROR] Telegram rejected this token: {data.get('description', 'Invalid token')}")
    except Exception as e:
        print(f"\n[ERROR] Connection error: {e}")

    input("\nPress Enter to finish...")

if __name__ == "__main__":
    main()
