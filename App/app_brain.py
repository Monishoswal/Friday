"""
Friday Desktop App Brain & Universal Application Controller
Provides deep desktop app interaction:
1. WhatsApp Contact Search, Chat Navigation & Message Dispatch
2. Contact Book & Aliasing Store (App/contacts.json)
3. Active Desktop Window Typing & Hotkey Automation
4. Notepad & Document Automation
"""
import os
import sys
import time
import json
import ctypes
import urllib.parse
import threading
from typing import Dict, Any, Optional, Tuple, List

import pyperclip
from app_launcher import app_launcher, bring_window_to_foreground, find_windows_for_app

CONTACTS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "contacts.json")

user32 = ctypes.windll.user32 if hasattr(ctypes, "windll") else None

VK_CONTROL = 0x11
VK_MENU = 0x12       # Alt
VK_RETURN = 0x0D
VK_ESCAPE = 0x1B
VK_TAB = 0x09
VK_SPACE = 0x20
VK_DOWN = 0x28
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_EXTENDEDKEY = 0x0001


class DesktopInputSynthesizer:
    """Safe, ultra-fast Windows keyboard & input synthesizer."""

    @staticmethod
    def key_down(vk: int):
        if user32:
            user32.keybd_event(vk, 0, 0, 0)

    @staticmethod
    def key_up(vk: int):
        if user32:
            user32.keybd_event(vk, 0, KEYEVENTF_KEYUP, 0)

    @classmethod
    def press_key(cls, vk: int, delay: float = 0.05):
        cls.key_down(vk)
        time.sleep(delay)
        cls.key_up(vk)
        time.sleep(delay)

    @classmethod
    def press_hotkey(cls, mod_vk: int, key_vk: int, delay: float = 0.05):
        cls.key_down(mod_vk)
        cls.key_down(key_vk)
        time.sleep(delay)
        cls.key_up(key_vk)
        cls.key_up(mod_vk)
        time.sleep(delay)

    @classmethod
    def paste_text(cls, text: str, delay: float = 0.05):
        """Copies text to Windows clipboard and simulates Ctrl+V."""
        pyperclip.copy(text)
        time.sleep(delay)
        cls.press_hotkey(VK_CONTROL, ord("V"))
        time.sleep(delay)


class ContactManager:
    """Manages local contact aliases for WhatsApp and phone dispatch."""

    def __init__(self, filepath: str = CONTACTS_FILE):
        self.filepath = filepath
        self._contacts: Dict[str, str] = {}
        self._load()

    def _load(self):
        if os.path.exists(self.filepath):
            try:
                with open(self.filepath, "r", encoding="utf-8") as f:
                    self._contacts = json.load(f)
            except Exception:
                self._contacts = {}
        else:
            self._contacts = {}

    def _save(self):
        try:
            with open(self.filepath, "w", encoding="utf-8") as f:
                json.dump(self._contacts, f, indent=2, ensure_ascii=False)
        except Exception:
            pass

    def save_contact(self, name: str, phone: str) -> Tuple[bool, str]:
        clean_name = name.strip().lower()
        clean_phone = "".join(c for c in phone.strip() if c.isdigit() or c == "+")
        if not clean_name or not clean_phone:
            return False, "Contact name and phone number cannot be empty, Sir."
        self._contacts[clean_name] = clean_phone
        self._save()
        return True, f"Saved {name.title()} ({clean_phone}) to contacts, Sir."

    def get_contact_phone(self, name: str) -> Optional[str]:
        clean_name = name.strip().lower()
        return self._contacts.get(clean_name)

    def list_contacts(self) -> Dict[str, str]:
        return self._contacts.copy()


class WhatsAppDriver:
    """Automates WhatsApp Desktop: Contact search, selection, and message dispatch."""

    def __init__(self, contacts: ContactManager):
        self.contacts = contacts

    def _ensure_whatsapp_active(self, timeout_sec: float = 4.0) -> bool:
        """Launches WhatsApp if not running and brings its window to foreground."""
        hwnds = find_windows_for_app("whatsapp")
        if not hwnds:
            ok, name, msg = app_launcher.launch("whatsapp")
            if not ok:
                return False
            start_t = time.time()
            while time.time() - start_t < timeout_sec:
                time.sleep(0.3)
                hwnds = find_windows_for_app("whatsapp")
                if hwnds:
                    break

        if hwnds:
            for h in hwnds:
                bring_window_to_foreground(h)
            time.sleep(0.4)
            return True
        return False

    def send_message(self, contact: str, message: str) -> Tuple[bool, str]:
        contact_clean = (contact or "").strip()
        msg_clean = (message or "").strip()

        ACTIVE_CHAT_TARGETS = {
            "", "chat", "chats", "my chat", "my chats", "the chat", "the chats",
            "whatsapp", "whatsapp chat", "whatsapp chats", "active chat", "current chat",
            "active", "here", "this chat", "someone", "anyone"
        }

        # Strategy 0: Active / Current WhatsApp Chat Typing (Direct Dispatch into open chat)
        if not contact_clean or contact_clean.lower() in ACTIVE_CHAT_TARGETS:
            if not self._ensure_whatsapp_active():
                return False, "Could not open WhatsApp desktop application, Sir."
            time.sleep(0.3)
            # Clear any search box focus via Esc so active chat input is focused
            DesktopInputSynthesizer.press_key(VK_ESCAPE)
            time.sleep(0.15)
            send_text = msg_clean or "Hello from Friday! Connected and typing into WhatsApp for you, Sir."
            DesktopInputSynthesizer.paste_text(send_text)
            time.sleep(0.15)
            DesktopInputSynthesizer.press_key(VK_RETURN)
            return True, f"Typed into WhatsApp chat: '{send_text}', Sir."

        # Check if contact is a phone number or saved in contacts book
        known_phone = self.contacts.get_contact_phone(contact_clean)
        is_raw_phone = bool("".join(c for c in contact_clean if c.isdigit())) and len(contact_clean) >= 7

        # Strategy A: Direct URI Protocol (instant if phone number available)
        phone_target = known_phone or (contact_clean if is_raw_phone else None)
        if phone_target:
            clean_digits = "".join(c for c in phone_target if c.isdigit() or c == "+")
            enc_msg = urllib.parse.quote(msg_clean)
            uri = f"whatsapp://send?phone={clean_digits}&text={enc_msg}"
            try:
                os.startfile(uri)
                time.sleep(1.0)
                self._ensure_whatsapp_active(timeout_sec=2.0)
                DesktopInputSynthesizer.press_key(VK_RETURN)
                return True, f"Sent WhatsApp message to {contact_clean.title()}, Sir."
            except Exception:
                pass

        # Strategy B: UI Search & Send (for names like 'Monish', 'Dad', 'Sarah')
        if not self._ensure_whatsapp_active():
            return False, "Could not open WhatsApp desktop application, Sir."

        time.sleep(0.3)
        # 1. Trigger WhatsApp universal search via Ctrl+F
        DesktopInputSynthesizer.press_hotkey(VK_CONTROL, ord("F"))
        time.sleep(0.2)

        # 2. Paste contact name into search box
        DesktopInputSynthesizer.paste_text(contact_clean)
        time.sleep(0.6)  # Wait for contact list filter

        # 3. Open conversation via Enter
        DesktopInputSynthesizer.press_key(VK_RETURN)
        time.sleep(0.5)

        # 4. If message text provided, paste and send
        if msg_clean:
            DesktopInputSynthesizer.paste_text(msg_clean)
            time.sleep(0.15)
            DesktopInputSynthesizer.press_key(VK_RETURN)
            return True, f"Sent WhatsApp message to {contact_clean.title()}: '{msg_clean}'"
        else:
            return True, f"Opened chat with {contact_clean.title()} in WhatsApp, Sir."


class AppBrain:
    """Universal Desktop Application Brain for Friday."""

    def __init__(self):
        self.contacts = ContactManager()
        self.whatsapp = WhatsAppDriver(self.contacts)

    def send_whatsapp(self, contact: str, message: str) -> Tuple[bool, str]:
        return self.whatsapp.send_message(contact, message)

    def save_contact(self, name: str, phone: str) -> Tuple[bool, str]:
        return self.contacts.save_contact(name, phone)

    def list_contacts(self) -> Dict[str, str]:
        return self.contacts.list_contacts()

    def type_into_active(self, text: str, press_enter: bool = False, target_app: Optional[str] = None) -> Tuple[bool, str]:
        if not text:
            return False, "No text provided to type, Sir."

        # 1. Resolve target app from context if needed
        try:
            from context_tracker import context_tracker
            resolved_app = context_tracker.resolve_app_reference(target_app) or context_tracker.get_last_app_name()
        except Exception:
            resolved_app = target_app

        # 2. If target app is WhatsApp, delegate to WhatsApp driver for reliable chat focus & dispatch
        if resolved_app and ("whatsapp" in resolved_app.lower()):
            return self.whatsapp.send_message("my chats", text)

        # 3. If target app is known, ensure it is brought to foreground and focused
        if resolved_app:
            try:
                from app_launcher import find_windows_for_app, bring_window_to_foreground
                hwnds = find_windows_for_app(resolved_app)
                if hwnds:
                    bring_window_to_foreground(hwnds[0], maximize=False)
                    time.sleep(0.18)
            except Exception:
                pass

        DesktopInputSynthesizer.paste_text(text)
        if press_enter:
            time.sleep(0.1)
            DesktopInputSynthesizer.press_key(VK_RETURN)

        target_display = resolved_app.title() if resolved_app else "active window"
        return True, f"Typed text into {target_display}, Sir."

    def notepad_write(self, text: str) -> Tuple[bool, str]:
        app_launcher.launch("notepad")
        time.sleep(0.6)
        return self.type_into_active(text)


app_brain = AppBrain()
