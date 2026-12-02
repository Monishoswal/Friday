"""
Unit & Integration Tests for Friday App Brain & WhatsApp Messaging
"""
import pytest
import os
import json
from unittest.mock import patch, MagicMock

from assistant_router import assistant_router
from app_brain import AppBrain, ContactManager, DesktopInputSynthesizer


def test_whatsapp_routing_phrases():
    phrases = [
        ("text Monish on whatsapp hey are you coming today", "Monish", "hey are you coming today"),
        ("send a message to Monish on whatsapp saying I will be late", "Monish", "I will be late"),
        ("send message to Dad on whatsapp: on my way home", "Dad", "on my way home"),
        ("whatsapp Sarah saying happy birthday", "Sarah", "happy birthday"),
        ("message Alex on whatsapp: check your email", "Alex", "check your email"),
        ("whatsapp 9876543210 hello there", "9876543210", "hello there"),
        ("send whatsapp message to John Doe saying see you soon", "John Doe", "see you soon"),
        ("/whatsapp Mom reached safely", "Mom", "reached safely"),
        ("type to Monish on whatsapp saying hello", "Monish", "hello"),
        ("type on whatsapp to Dad: on my way", "Dad", "on my way"),
        ("type to my chats in whatsapp hey how are you", "my chats", "hey how are you"),
        ("type to my chats in whatsapp: I'll be home late", "my chats", "I'll be home late"),
        ("type in whatsapp saying meeting at 5", "my chats", "meeting at 5"),
        ("type into my whatsapp chats hello team", "my chats", "hello team"),
        ("type in whatsapp hello", "my chats", "hello"),
        ("type to my chats in whatsapp", "my chats", "Hello from Friday! Connected and ready to type to your chats, Sir."),
    ]
    for prompt, exp_contact, exp_msg in phrases:
        plan = assistant_router.classify_and_route(prompt)
        assert plan["type"] == "WHATSAPP_SEND", f"Failed type for '{prompt}': {plan.get('type')}"
        assert plan["contact"].lower() == exp_contact.lower(), f"Failed contact for '{prompt}': got {plan['contact']}"
        assert plan["message"] == exp_msg, f"Failed message for '{prompt}': got {plan['message']}"


def test_whatsapp_permissions_query():
    for q in [
        "can you type to my chats in whatsapp",
        "can you type in whatsapp",
        "do you have permission to type in whatsapp",
        "why can't you type in whatsapp",
        "give friday perms to type in whatsapp",
    ]:
        plan = assistant_router.classify_and_route(q)
        assert plan["type"] == "WHATSAPP_PERMISSION", f"Failed type for '{q}': {plan.get('type')}"
        assert "permission" in plan["reply"].lower()


def test_contact_book_saving_and_retrieval(tmp_path):
    test_contacts_file = str(tmp_path / "test_contacts.json")
    cm = ContactManager(filepath=test_contacts_file)

    # Save contacts
    ok, msg = cm.save_contact("Mom", "+919876543210")
    assert ok is True
    assert "Saved Mom" in msg

    ok, msg = cm.save_contact("Monish", "9988776655")
    assert ok is True

    # Retrieval
    assert cm.get_contact_phone("Mom") == "+919876543210"
    assert cm.get_contact_phone("monish") == "9988776655"
    assert cm.get_contact_phone("unknown") is None

    # List
    all_c = cm.list_contacts()
    assert len(all_c) == 2
    assert "mom" in all_c


def test_contact_routing_phrases():
    # Save contact route
    plan = assistant_router.classify_and_route("save contact Mom +919876543210")
    assert plan["type"] == "CONTACT_SAVE"
    assert plan["name"].lower() == "mom"
    assert "9876543210" in plan["phone"]

    # List contacts route
    plan2 = assistant_router.classify_and_route("list contacts")
    assert plan2["type"] == "CONTACT_LIST"


def test_whatsapp_send_with_mock():
    brain = AppBrain()
    with patch.object(brain.whatsapp, "_ensure_whatsapp_active", return_value=True):
        with patch.object(DesktopInputSynthesizer, "press_hotkey") as mock_hotkey:
            with patch.object(DesktopInputSynthesizer, "paste_text") as mock_paste:
                with patch.object(DesktopInputSynthesizer, "press_key") as mock_key:
                    ok, msg = brain.send_whatsapp("Monish", "Hello Friday")
                    assert ok is True
                    assert "Monish" in msg
                    assert mock_hotkey.called
                    assert mock_paste.called
                    assert mock_key.called


def test_whatsapp_active_chat_typing_dispatch():
    brain = AppBrain()
    with patch.object(brain.whatsapp, "_ensure_whatsapp_active", return_value=True):
        with patch.object(DesktopInputSynthesizer, "paste_text") as mock_paste:
            with patch.object(DesktopInputSynthesizer, "press_key") as mock_key:
                ok, msg = brain.send_whatsapp("my chats", "Hello to my chat")
                assert ok is True
                assert "Typed into WhatsApp chat" in msg
                mock_paste.assert_called_with("Hello to my chat")
                assert mock_key.called

                # Test type_into_active with target_app="whatsapp"
                ok2, msg2 = brain.type_into_active("General whatsapp typing", target_app="whatsapp")
                assert ok2 is True
                assert "Typed into WhatsApp chat" in msg2
