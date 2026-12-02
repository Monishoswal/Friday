import os
import sys
import time
import pytest
from unittest.mock import patch, MagicMock

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DIR = os.path.join(BASE_DIR, "App")
if APP_DIR not in sys.path:
    sys.path.insert(0, APP_DIR)

from assistant_router import assistant_router
from security import get_action_tier, TIER_0
from dispatcher import dispatcher
from telegram_bridge import telegram_bridge
from telegram_extensions import (
    attach_recent_commands_to_telegram,
    send_mouse_trackpad_menu,
    send_voice_volume_menu,
    send_permissions_summary_menu,
    send_facelock_menu
)
from ghost_cursor import ghost_cursor, GhostCursorController
from screen_interactor import screen_interactor
from permissions import get_user_permissions, set_user_permission

attach_recent_commands_to_telegram(telegram_bridge)


@pytest.fixture(autouse=True)
def setup_test_environment(monkeypatch):
    orig_user = dispatcher.allowed_user_id
    orig_bridge_user = telegram_bridge.allowed_user_id
    orig_bridge = dispatcher.bot_bridge
    dispatcher.allowed_user_id = "test_user_789"
    telegram_bridge.allowed_user_id = "test_user_789"
    dispatcher.register_bridge(telegram_bridge)

    # In-memory config mock to avoid touching disk
    mock_cfg = {
        "ghost_cursor_enabled": True,
        "voice_volume": 100,
        "permissions": {
            "allow_app_launch": True,
            "allow_app_close": True,
            "allow_typing": True,
            "allow_whatsapp": True,
            "allow_system_power": True,
            "allow_volume_control": True,
            "allow_file_access": True,
            "allow_file_send": True,
            "allow_spotify": True,
            "allow_screen_vision": True,
            "allow_camera": True
        }
    }
    monkeypatch.setattr("config.load_config", lambda: mock_cfg.copy())
    monkeypatch.setattr("config.save_config", lambda c: mock_cfg.update(c))

    yield

    dispatcher.allowed_user_id = orig_user
    telegram_bridge.allowed_user_id = orig_bridge_user
    dispatcher.bot_bridge = orig_bridge


# ---------------- 1. Ghost Cursor Controller Unit Tests ----------------
def test_ghost_cursor_status_and_defaults():
    """Verify ghost cursor telemetry and default properties."""
    st = ghost_cursor.get_status()
    assert "x" in st
    assert "y" in st
    assert "screen_width" in st
    assert "screen_height" in st
    assert "overlay_enabled" in st


def test_ghost_cursor_movement_and_clamping():
    """Verify cursor smoothly moves and clamps within desktop resolution."""
    sw, sh = ghost_cursor.get_screen_size()
    ok, msg = ghost_cursor.move_to(sw + 500, sh + 500, duration_sec=0.01, smooth=False, move_hardware=False)
    assert ok is True
    cx, cy = ghost_cursor.get_position()
    assert cx <= sw - 1
    assert cy <= sh - 1


def test_ghost_cursor_relative_movement():
    """Verify relative translation updates position accurately."""
    start_x, start_y = ghost_cursor.get_position()
    ok, nx, ny = ghost_cursor.move_relative(50, 40, duration_sec=0.01, move_hardware=False)
    assert ok is True
    assert nx == min(ghost_cursor.get_screen_size()[0] - 1, start_x + 50)
    assert ny == min(ghost_cursor.get_screen_size()[1] - 1, start_y + 40)


def test_ghost_cursor_clicks_and_scroll():
    """Verify click, double click, right click, and scroll invocations."""
    ok_left, _ = ghost_cursor.click(move_hardware=False)
    assert ok_left is True

    ok_double, _ = ghost_cursor.double_click()
    assert ok_double is True

    ok_right, _ = ghost_cursor.right_click()
    assert ok_right is True

    ok_scroll, _ = ghost_cursor.scroll(delta=2)
    assert ok_scroll is True


# ---------------- 2. Screen Interactor Integration ----------------
def test_screen_interactor_ghost_cursor_integration():
    """Verify screen_interactor click_at and double_click_at invoke ghost_cursor."""
    with patch.object(ghost_cursor, "click", return_value=(True, "Clicked")) as mock_click:
        res = screen_interactor.click_at(450, 350)
        assert res is True
        mock_click.assert_called_with(450, 350, click_type="left")

    with patch.object(ghost_cursor, "double_click", return_value=(True, "Double clicked")) as mock_dbl:
        res_dbl = screen_interactor.double_click_at(450, 350)
        assert res_dbl is True
        mock_dbl.assert_called_with(450, 350)


# ---------------- 3. Intent Classification & Routing ----------------
def test_assistant_router_virtual_mouse_and_telegram_intents():
    """Verify /mouse, /voicevol, /permissions route to proper plan types."""
    cases = [
        ("/mouse", "VIRTUAL_MOUSE_CONTROL"),
        ("/trackpad", "VIRTUAL_MOUSE_CONTROL"),
        ("virtual mouse", "VIRTUAL_MOUSE_CONTROL"),
        ("show ghost cursor", "VIRTUAL_MOUSE_CONTROL"),
        ("move mouse to 500 400", "VIRTUAL_MOUSE_CONTROL"),
        ("click mouse", "VIRTUAL_MOUSE_CONTROL"),
        ("/voicevol 75", "FRIDAY_SET_VOICE_VOLUME"),
        ("/voicevol", "FRIDAY_SET_VOICE_VOLUME"),
        ("/voice_volume 50", "FRIDAY_SET_VOICE_VOLUME"),
        ("/vvol 30", "FRIDAY_SET_VOICE_VOLUME"),
        ("/permissions", "PERMISSIONS_MATRIX"),
        ("/perms", "PERMISSIONS_MATRIX"),
    ]
    for prompt, expected_type in cases:
        plan = assistant_router.classify_and_route(prompt)
        assert plan.get("type") == expected_type, f"Prompt '{prompt}' failed: got {plan.get('type')}, expected {expected_type}"


def test_security_tiers_for_new_actions():
    """Ensure all new commands have TIER_0 authorization for instant mobile execution."""
    t0_actions = [
        "/mouse", "mouse", "/trackpad", "trackpad", "virtual_mouse_control",
        "/voicevol", "voicevol", "friday_set_voice_volume",
        "/permissions", "/perms", "permissions_matrix",
        "/facestatus", "/facelock"
    ]
    for act in t0_actions:
        tier = get_action_tier(act)
        assert tier == TIER_0, f"Action '{act}' must be TIER_0, got {tier}"


# ---------------- 4. Telegram Menu Generation ----------------
def test_send_mouse_trackpad_menu():
    """Verify trackpad menu creates 1-tap directional grid and action buttons."""
    sent = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent.append((text, kw))):
        send_mouse_trackpad_menu(telegram_bridge, "12345", step=150)

    assert len(sent) == 1
    text, kw = sent[0]
    assert "Virtual Trackpad & Mouse Gateway" in text
    assert "150 px" in text
    kb = kw.get("reply_markup", {}).get("inline_keyboard", [])
    assert len(kb) >= 6
    # Check directional buttons exist
    row0_texts = [btn["text"] for btn in kb[0]]
    assert "↖️" in row0_texts and "⬆️" in row0_texts and "↗️" in row0_texts


def test_send_voice_volume_menu():
    """Verify voice volume menu shows current volume, presets, and speak test."""
    sent = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent.append((text, kw))):
        send_voice_volume_menu(telegram_bridge, "12345")

    assert len(sent) == 1
    text, kw = sent[0]
    assert "Friday Voice Volume Management" in text
    kb = kw.get("reply_markup", {}).get("inline_keyboard", [])
    btn_texts = [btn["text"] for row in kb for btn in row]
    assert any("Mute" in t for t in btn_texts)
    assert any("100%" in t for t in btn_texts)
    assert any("Speak Test" in t for t in btn_texts)


def test_send_permissions_summary_menu():
    """Verify permissions summary presents all action toggles and policy presets."""
    sent = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent.append((text, kw))):
        send_permissions_summary_menu(telegram_bridge, "12345")

    assert len(sent) == 1
    text, kw = sent[0]
    assert "Friday Security & Action Permissions Hub" in text
    kb = kw.get("reply_markup", {}).get("inline_keyboard", [])
    btn_texts = [btn["text"] for row in kb for btn in row]
    assert any("Grant All" in t for t in btn_texts)
    assert any("Strict Read-Only" in t for t in btn_texts)
    assert any("WhatsApp" in t for t in btn_texts)
    assert any("Typing" in t for t in btn_texts)


def test_send_facelock_menu():
    """Verify facelock menu displays biometric status and session lock button."""
    sent = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent.append((text, kw))):
        send_facelock_menu(telegram_bridge, "12345")

    assert len(sent) == 1
    text, kw = sent[0]
    assert "Friday Biometric Face Lock Telemetry" in text
    kb = kw.get("reply_markup", {}).get("inline_keyboard", [])
    btn_texts = [btn["text"] for row in kb for btn in row]
    assert any("Lock Session" in t for t in btn_texts)


# ---------------- 5. Dispatcher Remote Execution ----------------
def test_dispatcher_mouse_commands():
    """Verify /mouse commands dispatch coordinates or show trackpad."""
    sent = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent.append(text)):
        # Coordinate move
        dispatcher.dispatch_remote_command("test_user_789", "12345", "/mouse 500 400")
        time.sleep(0.08)
        assert any("Virtual Mouse" in m and "500" in m for m in sent)

        # Click command
        sent.clear()
        dispatcher.dispatch_remote_command("test_user_789", "12345", "/mouse click")
        time.sleep(0.08)
        assert any("Virtual Mouse" in m and "click" in m.lower() for m in sent)

    # Base /mouse launches live virtual screen
    with patch("telegram_extensions.send_live_virtual_screen") as mock_vscreen:
        dispatcher.dispatch_remote_command("test_user_789", "12345", "/mouse")
        mock_vscreen.assert_called_with(telegram_bridge, "12345", step=25)


def test_dispatcher_voice_volume_commands():
    """Verify /voicevol sets volume or displays vocal volume manager."""
    sent = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent.append(text)):
        dispatcher.dispatch_remote_command("test_user_789", "12345", "/voicevol 75")
        time.sleep(0.08)
        assert any("Voice Volume Adjusted" in m and "75%" in m for m in sent)

        sent.clear()
        dispatcher.dispatch_remote_command("test_user_789", "12345", "/voicevol")
        time.sleep(0.08)
        assert any("Voice Volume Management" in m for m in sent)


def test_dispatcher_permissions_command():
    """Verify /permissions or /perms presents the permissions hub."""
    sent = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent.append(text)):
        dispatcher.dispatch_remote_command("test_user_789", "12345", "/permissions")
        time.sleep(0.08)
        assert any("Security & Action Permissions Hub" in m for m in sent)


# ---------------- 6. Telegram Callback Query Handling ----------------
def test_callback_mouse_relative_move():
    """Verify act:mouse:rel:<dx>:<dy>:<step> moves cursor and updates message."""
    cb = {
        "id": "cb_001",
        "data": "act:mouse:rel:30:-20:100",
        "from": {"id": "test_user_789"},
        "message": {"chat": {"id": "12345"}, "message_id": 999}
    }
    ans = []
    edits = []
    with patch.object(telegram_bridge, "answer_callback_query", side_effect=lambda id, text="", **kw: ans.append(text)):
        with patch.object(telegram_bridge, "edit_message_text", side_effect=lambda cid, mid, text, **kw: edits.append(text)):
            telegram_bridge._handle_callback_query(cb)

    assert len(ans) == 1
    assert "Moved to" in ans[0]
    assert len(edits) == 1
    assert "Virtual Trackpad" in edits[0]


def test_callback_mouse_cyclestep():
    """Verify act:mouse:cyclestep cycles 100 -> 75 -> 150 -> 300 -> 25."""
    cb = {
        "id": "cb_002",
        "data": "act:mouse:cyclestep:75",
        "from": {"id": "test_user_789"},
        "message": {"chat": {"id": "12345"}, "message_id": 999}
    }
    ans = []
    edits = []
    with patch.object(telegram_bridge, "answer_callback_query", side_effect=lambda id, text="", **kw: ans.append(text)):
        with patch.object(telegram_bridge, "edit_message_text", side_effect=lambda cid, mid, text, **kw: edits.append(text)):
            telegram_bridge._handle_callback_query(cb)

    assert len(ans) == 1
    assert "150px" in ans[0]
    assert len(edits) == 1
    assert "150 px" in edits[0]


def test_callback_voice_volume_set():
    """Verify act:vvol:set:<vol> adjusts volume and updates UI."""
    cb = {
        "id": "cb_003",
        "data": "act:vvol:set:60",
        "from": {"id": "test_user_789"},
        "message": {"chat": {"id": "12345"}, "message_id": 999}
    }
    ans = []
    edits = []
    with patch.object(telegram_bridge, "answer_callback_query", side_effect=lambda id, text="", **kw: ans.append(text)):
        with patch.object(telegram_bridge, "edit_message_text", side_effect=lambda cid, mid, text, **kw: edits.append(text)):
            telegram_bridge._handle_callback_query(cb)

    assert len(ans) == 1
    assert "60%" in ans[0]
    assert len(edits) == 1
    assert "60%" in edits[0]


def test_callback_permissions_presets_and_toggles():
    """Verify strict read-only and grant-all callback presets update permissions."""
    # 1. Strict preset
    cb_strict = {
        "id": "cb_004",
        "data": "act:perm:preset:strict",
        "from": {"id": "test_user_789"},
        "message": {"chat": {"id": "12345"}, "message_id": 999}
    }
    ans = []
    with patch.object(telegram_bridge, "answer_callback_query", side_effect=lambda id, text="", **kw: ans.append(text)):
        with patch.object(telegram_bridge, "edit_message_text"):
            telegram_bridge._handle_callback_query(cb_strict)

    assert "Strict Read-Only" in ans[0]
    perms = get_user_permissions()
    assert perms.get("allow_whatsapp") is False
    assert perms.get("allow_typing") is False

    # 2. Grant all preset
    cb_all = {
        "id": "cb_005",
        "data": "act:perm:preset:grant_all",
        "from": {"id": "test_user_789"},
        "message": {"chat": {"id": "12345"}, "message_id": 999}
    }
    ans.clear()
    with patch.object(telegram_bridge, "answer_callback_query", side_effect=lambda id, text="", **kw: ans.append(text)):
        with patch.object(telegram_bridge, "edit_message_text"):
            telegram_bridge._handle_callback_query(cb_all)

    assert "All permissions granted" in ans[0]
    perms_all = get_user_permissions()
    assert perms_all.get("allow_whatsapp") is True
    assert perms_all.get("allow_typing") is True


def test_dashboard_and_help_contain_recent_commands():
    """Verify dashboard buttons and help manual document virtual mouse, volume, and permissions."""
    sent_dash = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_dash.append((text, kw))):
        telegram_bridge._send_command_dashboard("12345")

    dash_text, dash_kw = sent_dash[0]
    dash_buttons = [b["text"] for r in dash_kw.get("reply_markup", {}).get("inline_keyboard", []) for b in r]
    assert any("Virtual Mouse" in b for b in dash_buttons)
    assert any("Permissions" in b for b in dash_buttons)
    assert any("Voice Volume" in b for b in dash_buttons)
    assert any("Face Lock" in b for b in dash_buttons)

    sent_help = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_help.append(text)):
        telegram_bridge._send_help_menu("12345")

    help_text = sent_help[0]
    assert "Virtual Mouse & Remote Trackpad" in help_text
    assert "/mouse" in help_text
    assert "Voice Volume" in help_text
    assert "Permissions Hub" in help_text
    assert "Biometric Face Lock" in help_text


# ---------------- 5. Live Virtual Screen & Precision Navigation Tests ----------------
def test_send_live_virtual_screen():
    """Verify send_live_virtual_screen captures desktop, draws HUD/loupe, and sends photo."""
    from telegram_extensions import send_live_virtual_screen
    import io
    from PIL import Image

    # Mock screen capture memory bytes (400x300 fake image)
    fake_img = Image.new("RGB", (400, 300), color=(30, 40, 50))
    buf = io.BytesIO()
    fake_img.save(buf, format="JPEG")
    fake_bytes = buf.getvalue()

    sent_photos = []
    with patch("screen.capture_to_memory", return_value=fake_bytes), \
         patch.object(telegram_bridge, "send_photo", side_effect=lambda cid, path, caption="", **kw: sent_photos.append((path, caption, kw))):
        send_live_virtual_screen(telegram_bridge, "12345", zoom=False, step=25)

    assert len(sent_photos) == 1
    path, caption, kw = sent_photos[0]
    assert "Friday Live Virtual Screen & Precision HUD" in caption
    assert "25 px" in caption
    assert "Cursor:" in caption
    assert "inline_keyboard" in kw.get("reply_markup", {})
    btn_texts = [btn["text"] for row in kw["reply_markup"]["inline_keyboard"] for btn in row]
    assert "🔄 Refresh Screen" in btn_texts
    assert "🔍 Zoom Loupe" in btn_texts
    assert "🖱️ Click" in btn_texts


def test_send_live_virtual_screen_zoom_mode():
    """Verify zoom loupe mode magnifies cursor region with 3x target reticle."""
    from telegram_extensions import send_live_virtual_screen
    import io
    from PIL import Image

    fake_img = Image.new("RGB", (400, 300), color=(20, 30, 40))
    buf = io.BytesIO()
    fake_img.save(buf, format="JPEG")
    fake_bytes = buf.getvalue()

    sent_photos = []
    with patch("screen.capture_to_memory", return_value=fake_bytes), \
         patch.object(telegram_bridge, "send_photo", side_effect=lambda cid, path, caption="", **kw: sent_photos.append((path, caption, kw))):
        send_live_virtual_screen(telegram_bridge, "12345", zoom=True, step=15)

    assert len(sent_photos) == 1
    path, caption, kw = sent_photos[0]
    assert "Friday Precision Magnifier" in caption
    assert "15 px" in caption
    btn_texts = [btn["text"] for row in kw["reply_markup"]["inline_keyboard"] for btn in row]
    assert "🖥️ Full Screen" in btn_texts


def test_vscreen_dispatcher_and_callbacks():
    """Verify /vscreen and act:mouse:vscreen callbacks trigger virtual screen generation."""
    from telegram_extensions import send_live_virtual_screen
    with patch("telegram_extensions.send_live_virtual_screen") as mock_vscreen:
        # Dispatcher /vscreen
        dispatcher.dispatch_remote_command("test_user_789", "12345", "/vscreen")
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False)

        # Dispatcher /mouse screen
        mock_vscreen.reset_mock()
        dispatcher.dispatch_remote_command("test_user_789", "12345", "/mouse screen")
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False)

        # Callback query act:mouse:vscreen:25
        cb = {
            "id": "cb_vscreen",
            "data": "act:mouse:vscreen:25",
            "from": {"id": "test_user_789"},
            "message": {"chat": {"id": "12345"}, "message_id": 999}
        }
        mock_vscreen.reset_mock()
        with patch.object(telegram_bridge, "answer_callback_query"):
            telegram_bridge._handle_callback_query(cb)
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False, step=25)


def test_vscreen_interactive_navigation_callbacks():
    """Verify vrel, vclick, vscroll, vcenter, and vcyclestep callbacks move mouse and refresh virtual screen."""
    from ghost_cursor import ghost_cursor
    from telegram_extensions import send_live_virtual_screen

    ghost_cursor.move_to(500, 400, smooth=False)
    with patch("telegram_extensions.send_live_virtual_screen") as mock_vscreen, \
         patch.object(telegram_bridge, "answer_callback_query") as mock_ans:

        # 1. Visual relative movement callback
        cb_vrel = {
            "id": "cb_vrel",
            "data": "act:mouse:vrel:25:-25:25:0",
            "from": {"id": "test_user_789"},
            "message": {"chat": {"id": "12345"}, "message_id": 888}
        }
        telegram_bridge._handle_callback_query(cb_vrel)
        assert ghost_cursor.get_position() == (525, 375)
        mock_ans.assert_called_with("cb_vrel", text="Target: (525, 375)", show_alert=False)
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False, step=25, message_id=888)

        # 2. Visual click callback
        mock_vscreen.reset_mock()
        cb_vclick = {
            "id": "cb_vclick",
            "data": "act:mouse:vclick:left:25:0",
            "from": {"id": "test_user_789"},
            "message": {"chat": {"id": "12345"}, "message_id": 888}
        }
        telegram_bridge._handle_callback_query(cb_vclick)
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False, step=25, message_id=888)

        # 3. Visual scroll callback
        mock_vscreen.reset_mock()
        cb_vscroll = {
            "id": "cb_vscroll",
            "data": "act:mouse:vscroll:2:25:0",
            "from": {"id": "test_user_789"},
            "message": {"chat": {"id": "12345"}, "message_id": 888}
        }
        telegram_bridge._handle_callback_query(cb_vscroll)
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False, step=25, message_id=888)

        # 4. Visual center callback
        mock_vscreen.reset_mock()
        cb_vcenter = {
            "id": "cb_vcenter",
            "data": "act:mouse:vcenter:25:0",
            "from": {"id": "test_user_789"},
            "message": {"chat": {"id": "12345"}, "message_id": 888}
        }
        telegram_bridge._handle_callback_query(cb_vcenter)
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False, step=25, message_id=888)

        # 5. Visual cyclestep callback
        mock_vscreen.reset_mock()
        cb_vcyclestep = {
            "id": "cb_vcyclestep",
            "data": "act:mouse:vcyclestep:25:0",
            "from": {"id": "test_user_789"},
            "message": {"chat": {"id": "12345"}, "message_id": 888}
        }
        telegram_bridge._handle_callback_query(cb_vcyclestep)
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False, step=50, message_id=888)


def test_vscreen_inplace_edit_media():
    """Verify send_live_virtual_screen uses in-place editMessageMedia without deleting messages."""
    from telegram_extensions import send_live_virtual_screen
    import io
    from PIL import Image

    fake_img = Image.new("RGB", (400, 300), color=(10, 20, 30))
    buf = io.BytesIO()
    fake_img.save(buf, format="JPEG")
    fake_bytes = buf.getvalue()

    api_calls = []
    mock_resp = MagicMock(status_code=200)

    with patch("screen.capture_to_memory", return_value=fake_bytes), \
         patch.object(telegram_bridge, "_api_request", side_effect=lambda meth, endp, **kw: api_calls.append((meth, endp, kw)) or mock_resp), \
         patch.object(telegram_bridge, "delete_message") as mock_del:
        
        send_live_virtual_screen(telegram_bridge, "12345", zoom=False, step=25, message_id=777)

    # editMessageMedia was executed
    assert any(c[1] == "editMessageMedia" for c in api_calls)
    # delete_message was NOT called because in-place editing succeeded!
    mock_del.assert_not_called()


def test_vscreen_quadrant_jumps_and_drag():
    """Verify quadrant jump and drag/hold callbacks move mouse and toggle dragging."""
    from ghost_cursor import ghost_cursor

    with patch("telegram_extensions.send_live_virtual_screen") as mock_vscreen, \
         patch.object(telegram_bridge, "answer_callback_query") as mock_ans, \
         patch("pyautogui.mouseDown") as mock_mdown, \
         patch("pyautogui.mouseUp") as mock_mup:

        # 1. Jump Top-Left
        cb_topleft = {
            "id": "cb_jump1",
            "data": "act:mouse:vjump:topleft:25:0",
            "from": {"id": "test_user_789"},
            "message": {"chat": {"id": "12345"}, "message_id": 888}
        }
        telegram_bridge._handle_callback_query(cb_topleft)
        assert ghost_cursor.get_position() == (120, 100)
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False, step=25, message_id=888)

        # 2. Toggle Drag ON
        cb_drag = {
            "id": "cb_drag",
            "data": "act:mouse:vdrag:25:0",
            "from": {"id": "test_user_789"},
            "message": {"chat": {"id": "12345"}, "message_id": 888}
        }
        telegram_bridge._handle_callback_query(cb_drag)
        mock_mdown.assert_called_once()
        mock_vscreen.assert_called_with(telegram_bridge, "12345", zoom=False, step=25, message_id=888)

        # 3. Toggle Drag OFF
        telegram_bridge._handle_callback_query(cb_drag)
        mock_mup.assert_called_once()


def test_live_screen_server_and_stream_command():
    """Verify /stream command launches the 30 FPS touch server and provides web link."""
    from live_screen_server import live_screen_server

    sent_replies = []
    with patch.object(telegram_bridge, "send_message", side_effect=lambda cid, text, **kw: sent_replies.append((text, kw))):
        dispatcher.dispatch_remote_command("test_user_789", "12345", "/stream")
        assert len(sent_replies) == 1
        text, kw = sent_replies[0]
        assert "Real-Time Touch Screen & 30 FPS Stream" in text
        assert "8765" in text
        assert "inline_keyboard" in kw.get("reply_markup", {})
        assert any("Open Real-Time Touch Screen" in btn["text"] for row in kw["reply_markup"]["inline_keyboard"] for btn in row)


