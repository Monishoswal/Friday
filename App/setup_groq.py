"""
Groq API Setup & Diagnostic Utility for Friday
Connects Friday to Groq's high-speed LPU cloud inference engine.
"""
import sys
import os
import argparse

# Ensure current folder in sys.path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from groq_client import groq_client, DEFAULT_GROQ_MODEL, FAST_GROQ_MODEL
from config import load_config, set_config_val


def interactive_setup():
    print("=" * 60)
    print("           FRIDAY GROQ CLOUD AI SETUP")
    print("=" * 60)
    print("Groq provides ultra-fast (~200ms) Llama 3.3 / Llama 3.1 inference.")
    print("You can get a free API key at: https://console.groq.com/keys\n")

    current_key = groq_client.get_api_key()
    if current_key:
        masked = current_key[:6] + "..." + current_key[-4:]
        print(f"Current Groq API Key: {masked}")
        change = input("Do you want to update it? (y/N): ").strip().lower()
        if change != 'y':
            print("\nTesting current connection...")
            res = groq_client.test_connection()
            if res.get("ok"):
                print(f"[SUCCESS] Connected! Model: {res['model']} | Latency: {res['latency_ms']}ms")
                print(f"Friday Response: \"{res['reply']}\"")
            else:
                print(f"[FAILED] Error: {res.get('error')}")
            return

    new_key = input("\nEnter your Groq API Key (starts with 'gsk_'): ").strip()
    if not new_key:
        print("[ERROR] No key entered. Setup cancelled.")
        return

    print("\nVerifying key with Groq...")
    test_res = groq_client.test_connection(new_key)
    if not test_res.get("ok"):
        print(f"[ERROR] Groq API verification failed: {test_res.get('error')}")
        save_anyway = input("Do you want to save this key anyway? (y/N): ").strip().lower()
        if save_anyway != 'y':
            return

    groq_client.set_api_key(new_key)
    print("\n" + "=" * 60)
    print("[SUCCESS] Groq API Key saved successfully into config.json!")
    print(f"Model: {groq_client.get_model()}")
    if test_res.get("latency_ms"):
        print(f"Response Latency: {test_res['latency_ms']}ms (Lightning fast!)")
    print("Friday is now powered by Groq Cloud AI!")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Friday Groq Setup Utility")
    parser.add_argument("--key", type=str, help="Groq API Key (gsk_...)")
    parser.add_argument("--model", type=str, default=DEFAULT_GROQ_MODEL, help="Model name (default: llama-3.3-70b-versatile)")
    parser.add_argument("--test", action="store_true", help="Test current Groq connection")
    args = parser.parse_args()

    if args.key:
        test_res = groq_client.test_connection(args.key, model_to_test=args.model)
        if test_res.get("ok"):
            groq_client.set_api_key(args.key)
            if args.model:
                set_config_val("groq_model", args.model)
            print(f"[SUCCESS] Key saved and verified! Latency: {test_res['latency_ms']}ms")
        else:
            print(f"[ERROR] Key verification failed: {test_res.get('error')}")
            sys.exit(1)
    elif args.test:
        res = groq_client.test_connection()
        if res.get("ok"):
            print(f"[OK] Connected to Groq ({res['model']}) in {res['latency_ms']}ms.")
        else:
            print(f"[ERROR] {res.get('error')}")
            sys.exit(1)
    else:
        interactive_setup()
