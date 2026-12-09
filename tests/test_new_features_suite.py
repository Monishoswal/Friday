import datetime
import json
import os
import sys
from unittest.mock import MagicMock, patch

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP = os.path.join(ROOT, "App")
if APP not in sys.path:
    sys.path.insert(0, APP)

os.environ["FRIDAY_TEST_MODE"] = "1"


def test_google_calendar_create_free_reschedule_and_alert(tmp_path):
    from google_calendar import GoogleCalendarManager, _parse_ics_events

    cal = GoogleCalendarManager(store_path=str(tmp_path / "cal.json"))
    now = datetime.datetime(2026, 12, 9, 15, 52)
    start = datetime.datetime(2026, 12, 9, 16, 0)
    ok, msg, ev = cal.create_event("Design Sync", start, duration_min=30)
    assert ok is True
    assert "Design Sync" in msg

    sched = cal.format_today_schedule(now=now, include_remote=False)
    assert "Design Sync" in sched

    free_busy, busy_msg = cal.is_free_at("4:10 PM", now=now, include_remote=False)
    assert free_busy is False
    assert "Design Sync" in busy_msg

    free_ok, _ = cal.is_free_at("5:00 PM", now=now, include_remote=False)
    assert free_ok is True

    alerts = cal.get_upcoming_alerts(within_minutes=10, now=now, include_remote=False)
    assert len(alerts) == 1 and alerts[0]["title"] == "Design Sync"
    # Deduplicated second call
    assert cal.get_upcoming_alerts(within_minutes=10, now=now, include_remote=False) == []

    ok_r, _ = cal.reschedule_event("Design Sync", datetime.datetime(2026, 12, 9, 17, 0))
    assert ok_r is True

    ics_sample = "BEGIN:VCALENDAR\nBEGIN:VEVENT\nUID:u1\nSUMMARY:Standup\nDTSTART:20261209T100000\nDTEND:20261209T101500\nEND:VEVENT\nEND:VCALENDAR"
    parsed = _parse_ics_events(ics_sample)
    assert len(parsed) == 1 and parsed[0]["title"] == "Standup"


def test_voice_notes_and_daily_digest(tmp_path):
    from voice_notes import VoiceNotesManager, summarize_meeting_transcript
    from assistant_tools import build_daily_digest

    mgr = VoiceNotesManager(store_path=str(tmp_path / "notes.json"))
    note = mgr.take_note("Finish quarterly report. Send slides to team.")
    assert note["id"]
    assert "Finish quarterly report" in mgr.format_notes()

    with patch("groq_client.groq_client.chat", return_value=None):
        summary, bullets = summarize_meeting_transcript("Reviewed Q4 roadmap. Assigned calendar task to Alice.")
        assert len(bullets) >= 2 and "•" in summary

    with patch("assistant_tools.get_weather_summary", return_value=(True, "Weather in Pune: 26°C, Clear")):
        digest = build_daily_digest("morning")
        assert "Morning Daily Digest" in digest
        assert "Weather in Pune" in digest


def test_screen_context_and_smart_clipboard():
    from screen_context import analyze_active_screen
    from smart_clipboard import classify_clipboard, execute_clipboard_action

    with patch("groq_client.groq_client.chat", return_value=None):
        res = analyze_active_screen(
            question="Explain this error",
            ocr_override="OSError: PortAudio library not found",
            title_override="Friday.exe",
        )
        assert res["ok"] is True
        assert res["mode"] == "explain"
        assert "PortAudio" in res["reply"]

    c_json = classify_clipboard('{"a": 1, "b": 2}')
    assert c_json and c_json["kind"] == "json" and "Format JSON" in c_json["actions"]

    c_url = classify_clipboard("https://github.com/Monishoswal/Friday")
    assert c_url and c_url["kind"] == "url"

    c_trk = classify_clipboard("1Z999AA10123456784")
    assert c_trk and c_trk["kind"] == "tracking"

    with patch("clipboard_manager.set_clipboard_text") as mock_clip:
        ok, _ = execute_clipboard_action("Format JSON", '{"a":1}')
        assert ok is True
        mock_clip.assert_called_once()


def test_focus_profiles_wol_health_and_phone_drop(tmp_path):
    from routines import activate_focus_profile, get_active_focus_profile
    from wol_helper import build_magic_packet, parse_mac
    from health_monitor import HealthMonitor
    from phone_drop import handle_phone_drop

    ok_c, _ = activate_focus_profile("coding", execute_actions=False)
    assert ok_c is True and get_active_focus_profile() == "coding"
    ok_off, _ = activate_focus_profile("off", execute_actions=False)
    assert ok_off is True and get_active_focus_profile() == ""

    assert len(parse_mac("AA:BB:CC:DD:EE:FF")) == 6
    assert len(build_magic_packet("AA:BB:CC:DD:EE:FF")) == 102

    hm = HealthMonitor(battery_low_pct=15.0, high_load_pct=90.0, sustained_seconds=120.0, cooldown_seconds=600.0)
    a1 = hm.check_health(now=100.0, cpu_pct=95.0, ram_pct=50.0, battery_pct=12.0, plugged=False)
    assert any("Battery Low" in x for x in a1)
    assert not any("High CPU" in x for x in a1)
    a2 = hm.check_health(now=225.0, cpu_pct=95.0, ram_pct=50.0, battery_pct=12.0, plugged=False)
    assert any("High CPU" in x for x in a2)

    sample = tmp_path / "hello.txt"
    sample.write_text("hello", encoding="utf-8")
    ok_d, msg_d, meta = handle_phone_drop(str(sample), save_dir=str(tmp_path / "drops"), run_ocr=False)
    assert ok_d is True and os.path.exists(meta["saved_path"])


def test_custom_shortcuts_memory_recall_and_auto_updater(tmp_path):
    from custom_shortcuts import CustomShortcutsManager
    from conversation_memory import ConversationMemory
    from auto_updater import check_for_updates, parse_semver
    from island_style import draw_contextual_pill_badge

    sc = CustomShortcutsManager(store_path=str(tmp_path / "sc.json"))
    ok, _ = sc.add_shortcut("start my stream", "https://twitch.tv")
    assert ok is True and sc.match("Friday, start my stream") is None
    assert sc.match("Friday start my stream")["target"] == "https://twitch.tv"
    assert sc.remove_shortcut("start my stream") is True

    mem = ConversationMemory()
    mem.turns.append({"role": "user", "text": "Check https://github.com/Monishoswal/Friday", "timestamp": 9999999999.0})
    ans = mem.recall_answer("What was that link I asked you about yesterday?")
    assert "Monishoswal/Friday" in ans

    assert parse_semver("v2.1.3") > parse_semver("2.1.2")
    mock_resp = MagicMock(status_code=200)
    mock_resp.json.return_value = {
        "tag_name": "v2.2.0",
        "html_url": "https://github.com/Monishoswal/Friday/releases/tag/v2.2.0",
        "assets": [{"name": "Friday-Setup-Web.exe", "browser_download_url": "https://example.com/setup.exe"}],
    }
    with patch("auto_updater.requests.get", return_value=mock_resp):
        u = check_for_updates(current_version="2.1.2")
        assert u["update_available"] is True and u["latest"] == "2.2.0"

    canvas = MagicMock()
    draw_contextual_pill_badge(canvas, 220, 22, 1.0, spotify_playing=True, timer_progress=0.5, focus_profile="coding")
    assert canvas.create_rectangle.call_count == 4
    assert canvas.create_arc.call_count == 1
    assert canvas.create_polygon.call_count == 1


def test_router_and_dispatcher_new_commands():
    from assistant_router import assistant_router
    from dispatcher import CommandDispatcher

    assert assistant_router.classify_and_route("What's on my schedule today?")["type"] == "CALENDAR_QUERY"
    assert assistant_router.classify_and_route("Morning digest")["type"] == "DAILY_DIGEST"
    assert assistant_router.classify_and_route("Coding mode")["type"] == "FOCUS_PROFILE"

    d = CommandDispatcher()
    replies = []
    assert d.dispatch_remote_command("6352973948", "6352973948", "/health", source="telegram", on_reply=replies.append) is True
    assert "PC Health" in replies[-1]
    assert d.dispatch_remote_command("6352973948", "6352973948", "/focus night", source="telegram", on_reply=replies.append) is True
    assert "Night mode" in replies[-1]


def test_pdf_scroll_to_page_number():
    from assistant_router import assistant_router
    from screen_interactor import screen_interactor

    for phrase in ("Scroll down to page 90", "go to page 90", "jump to page 90"):
        plan = assistant_router.classify_and_route(phrase)
        assert plan["type"] == "SCREEN_SCROLL"
        assert plan["unit"] == "goto_page"
        assert plan["count"] == 90
        assert plan["target_app"] == "pdf"

    ok, msg = screen_interactor.scroll(direction="goto", unit="goto_page", count=90, target_app="pdf")
    assert ok is True
    assert "90" in msg


def test_telegram_auto_photo_pdf_drop(tmp_path):
    from telegram_extensions import attach_recent_commands_to_telegram

    bridge = MagicMock()
    bridge.allowed_user_id = "6352973948"
    bridge.bot_token = "123456:TESTTOKEN"
    bridge._handle_message = MagicMock()
    attach_recent_commands_to_telegram(bridge)

    info_resp = MagicMock()
    info_resp.json.return_value = {"ok": True, "result": {"file_path": "docs/invoice.pdf"}}
    file_resp = MagicMock(content=b"%PDF-1.4 dummy")

    with patch("requests.get", side_effect=[info_resp, file_resp]), \
         patch("phone_drop.handle_phone_drop", return_value=(True, "Saved PDF 'invoice.pdf'", {})) as mock_drop:
        bridge._handle_message({
            "from": {"id": 6352973948},
            "chat": {"id": 6352973948},
            "document": {"file_id": "file_abc", "file_name": "invoice.pdf"},
        })
        mock_drop.assert_called_once()
        bridge.send_message.assert_called_once()
        assert "Phone Drop" in bridge.send_message.call_args[0][1]


def test_hinglish_mode_and_autodetect():
    from groq_client import PERSONA_PROMPTS, _looks_like_hinglish
    from conversation_engine import ConversationEngine
    from assistant_router import assistant_router

    assert "hinglish" in PERSONA_PROMPTS
    assert _looks_like_hinglish("kya haal hai Friday") is True
    assert _looks_like_hinglish("what is the weather today") is False

    eng = ConversationEngine()
    res = eng.classify_and_respond("switch to hinglish")
    assert res and res["persona"] == "hinglish"
    eng.set_persona("default")

    assert assistant_router.classify_and_route("aaj ka schedule kya hai")["type"] == "CALENDAR_QUERY"
