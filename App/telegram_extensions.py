"""
Telegram Extensions Engine for Friday AI (Dynamic Island)
Seamlessly enhances TelegramBridge at runtime with all recently added commands:
- 🔋 Battery Telemetry (/battery)
- 🔊 Master Audio Controls (/volume, /mute, /unmute)
- 📜 Precision Screen Scroll (/scroll [up|down|top|bottom])
- 📖 OCR Screen Reading (/readscreen, /screenread)
- 👁️ Vision & AI Analysis (/vision, /analyze, /screenlook)
- 🎯 GUI Precision Click (/click <target>)
- 🎵 Interactive Music Player Mode (/music, /exitmusic)
- 📍 GPS & Proximity Intelligence (/location, /whereami, /near, /gps)
- 📇 Contacts & WhatsApp Integration (/contacts, /savecontact, /whatsapp)
- 🙈 Friday Island Visibility (/hide, /show)
- 📐 Desktop Window Layouts (/layout [coding|tile|focus], /coding, /tile)
- 📱 Native Phone GPS location payload handling
Keeps telegram_bridge.py completely untouched on disk (0 git diff).
"""
import os
import re
import html
import time
import json
from typing import Any, Dict, Optional


def send_app_launcher_menu(bridge: Any, chat_id: Any):
    """Presents an interactive application launcher hub with 1-tap buttons for popular apps."""
    text = (
        "🚀 <b>Friday Desktop Launcher Hub</b>\n"
        "<i>Sir, tap any application below to launch or bring it to the foreground:</i>\n\n"
        "🌐 <b>Browsers & Dev:</b> Chrome, VS Code, Antigravity\n"
        "💬 <b>Messaging & Media:</b> WhatsApp, Spotify, Explorer\n"
        "🛠️ <b>Utilities:</b> Terminal, Calculator, Notepad, Settings\n"
        "✨ <b>Friday:</b> Summon & expand Dynamic Island on screen\n\n"
        "💡 <i>Or launch any app directly:</i>\n"
        "<code>/launch &lt;app or website&gt;</code> (e.g., <code>/launch excel</code>, <code>/launch youtube</code>, <code>/launch taskmgr</code>)"
    )
    kb = {
        "inline_keyboard": [
            [
                {"text": "🌐 Chrome", "callback_data": "act:cmd:launch chrome"},
                {"text": "💻 VS Code", "callback_data": "act:cmd:launch code"},
                {"text": "📝 Notepad", "callback_data": "act:cmd:launch notepad"}
            ],
            [
                {"text": "📁 Explorer", "callback_data": "act:cmd:launch explorer"},
                {"text": "🎵 Spotify", "callback_data": "act:cmd:launch spotify"},
                {"text": "💬 WhatsApp", "callback_data": "act:cmd:launch whatsapp"}
            ],
            [
                {"text": "🖥️ Terminal", "callback_data": "act:cmd:launch terminal"},
                {"text": "🧮 Calculator", "callback_data": "act:cmd:launch calc"},
                {"text": "⚙️ Settings", "callback_data": "act:cmd:launch settings"}
            ],
            [
                {"text": "✨ Summon Friday", "callback_data": "act:cmd:launch friday"},
                {"text": "🤖 Antigravity", "callback_data": "act:cmd:launch antigravity"},
                {"text": "🛑 Close All", "callback_data": "act:cmd:closeall"}
            ],
            [
                {"text": "📋 All Apps Info", "callback_data": "act:cmd:apps_info"},
                {"text": "🔙 Main Menu", "callback_data": "act:cmd:menu"}
            ]
        ]
    }
    bridge.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")


def send_apps_info(bridge: Any, chat_id: Any):
    """Sends a reference directory of supported desktop applications and web shortcuts."""
    text = (
        "📋 <b>Friday Supported Desktop Applications & Shortcuts</b>\n\n"
        "• <b>Web Browsers:</b> Chrome, Edge, Firefox, Brave\n"
        "• <b>Developer Tools:</b> VS Code (<code>code</code>), Antigravity, Git Bash\n"
        "• <b>Productivity:</b> Word, Excel, PowerPoint, OneNote, Notepad\n"
        "• <b>Communication:</b> WhatsApp, Discord, Steam\n"
        "• <b>Media & Sound:</b> Spotify, VLC Media Player\n"
        "• <b>System Tools:</b> Terminal, CMD, PowerShell, Calculator, Task Manager, Settings, Control Panel, Explorer\n"
        "• <b>Websites:</b> YouTube, Google, Gmail, GitHub, Reddit, Twitter / X, Netflix, Maps, Amazon\n"
        "• <b>Friday Mascot:</b> <code>/launch friday</code> (summons the Dynamic Island prompt)\n\n"
        "<i>Send <code>/launch &lt;name&gt;</code> to open any of the above, Sir.</i>"
    )
    kb = {
        "inline_keyboard": [
            [
                {"text": "🚀 Open App Launcher", "callback_data": "act:cmd:launch"},
                {"text": "🔙 Main Menu", "callback_data": "act:cmd:menu"}
            ]
        ]
    }
    bridge.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")


def get_hover_window_context(cur_x: int, cur_y: int) -> Dict[str, str]:
    """Retrieves the window title, class name, and process underneath (cur_x, cur_y)."""
    active_title = "Desktop Workspace"
    control_name = ""
    proc_name = ""
    if os.name == "nt":
        try:
            import ctypes
            from ctypes import wintypes
            user32 = ctypes.windll.user32
            class POINT(ctypes.Structure):
                _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]
            pt = POINT(int(cur_x), int(cur_y))
            hwnd = user32.WindowFromPoint(pt)
            if hwnd:
                root_hwnd = user32.GetAncestor(hwnd, 2) or hwnd
                buf = ctypes.create_unicode_buffer(512)
                user32.GetWindowTextW(root_hwnd, buf, 512)
                r_title = buf.value.strip()
                if r_title:
                    active_title = r_title
                user32.GetWindowTextW(hwnd, buf, 512)
                c_title = buf.value.strip()
                if c_title and c_title != active_title:
                    control_name = c_title
                pid = wintypes.DWORD()
                user32.GetWindowThreadProcessId(root_hwnd, ctypes.byref(pid))
                if pid.value:
                    try:
                        import psutil
                        proc_name = psutil.Process(pid.value).name()
                    except Exception:
                        pass
        except Exception:
            pass
    return {
        "title": active_title,
        "control": control_name,
        "process": proc_name
    }


def send_mouse_trackpad_menu(bridge: Any, chat_id: Any, step: int = 25, message_id: Optional[int] = None):
    """Presents an interactive mobile trackpad with fine precision navigation, click controls, and live screen view."""
    try:
        from ghost_cursor import ghost_cursor
        st = ghost_cursor.get_status()
        cur_x = st.get("x", 960)
        cur_y = st.get("y", 540)
        sw = st.get("screen_width", 1920)
        sh = st.get("screen_height", 1080)
        ghost_on = st.get("overlay_enabled", True)
    except Exception:
        cur_x, cur_y, sw, sh, ghost_on = 960, 540, 1920, 1080, True

    step = max(5, min(500, int(step)))
    ghost_str = "🟢 Enabled (Glowing Cyan)" if ghost_on else "⚪ Disabled"
    ctx = get_hover_window_context(cur_x, cur_y)
    win_str = html.escape(ctx["title"][:42])
    if ctx.get("process"):
        win_str += f" (<code>{html.escape(ctx['process'])}</code>)"

    text = (
        "🖱️ <b>Friday Virtual Trackpad & Mouse Gateway</b>\n"
        "<i>Sir, you have direct hardware mouse control over your desktop from Telegram:</i>\n\n"
        f"• <b>Cursor Position:</b> <code>({cur_x}, {cur_y})</code>\n"
        f"• <b>Hovering Window:</b> <b>{win_str}</b>\n"
        f"• <b>Desktop Resolution:</b> <code>{sw}x{sh}</code>\n"
        f"• <b>Movement Delta:</b> <b>{step} px</b>\n"
        f"• <b>Ghost Cursor:</b> <b>{ghost_str}</b>\n\n"
        "<i>Tap the precision D-pad below to move, click, or tap 📸 View Screen to see your display:</i>"
    )

    kb = {
        "inline_keyboard": [
            [
                {"text": "↖️", "callback_data": f"act:mouse:rel:-{step}:-{step}:{step}"},
                {"text": "⬆️", "callback_data": f"act:mouse:rel:0:-{step}:{step}"},
                {"text": "↗️", "callback_data": f"act:mouse:rel:{step}:-{step}:{step}"}
            ],
            [
                {"text": "⬅️", "callback_data": f"act:mouse:rel:-{step}:0:{step}"},
                {"text": "🖱️ Click", "callback_data": f"act:mouse:click:left:{step}"},
                {"text": "➡️", "callback_data": f"act:mouse:rel:{step}:0:{step}"}
            ],
            [
                {"text": "↙️", "callback_data": f"act:mouse:rel:-{step}:{step}:{step}"},
                {"text": "⬇️", "callback_data": f"act:mouse:rel:0:{step}:{step}"},
                {"text": "↘️", "callback_data": f"act:mouse:rel:{step}:{step}:{step}"}
            ],
            [
                {"text": "👆 Double Click", "callback_data": f"act:mouse:click:double:{step}"},
                {"text": "📑 Right Click", "callback_data": f"act:mouse:click:right:{step}"}
            ],
            [
                {"text": "⬆️ Scroll Up", "callback_data": f"act:mouse:scroll:2:{step}"},
                {"text": "⬇️ Scroll Down", "callback_data": f"act:mouse:scroll:-2:{step}"}
            ],
            [
                {"text": "📸 View Screen", "callback_data": f"act:mouse:vscreen:{step}"},
                {"text": "🔍 Zoom Loupe", "callback_data": f"act:mouse:zoom:{step}"}
            ],
            [
                {"text": "🎯 Center Screen", "callback_data": f"act:mouse:center:{step}"},
                {"text": f"📏 Step: {step}px 🔁", "callback_data": f"act:mouse:cyclestep:{step}"}
            ],
            [
                {"text": f"👻 Ghost Cursor: {'ON 🟢' if ghost_on else 'OFF ⚪'}", "callback_data": f"act:mouse:togglegcur:{step}"},
                {"text": "🔙 Main Menu", "callback_data": "act:cmd:menu"}
            ]
        ]
    }

    if message_id and hasattr(bridge, "edit_message_text"):
        try:
            bridge.edit_message_text(chat_id, message_id, text=text, reply_markup=kb, parse_mode="HTML")
            return
        except Exception:
            pass
    bridge.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")


_is_dragging = False


def send_live_virtual_screen(bridge: Any, chat_id: Any, zoom: bool = False, step: int = 25, message_id: Optional[int] = None):
    """
    Captures desktop and generates an ultra-fast live virtual screen with
    in-place editMessageMedia updates (no message flickering or bouncing),
    precision neon crosshair targeting, 3x loupe magnifier, quadrant jumps,
    and direct real-time web stream link.
    """
    temp_path = None
    try:
        from ghost_cursor import ghost_cursor
        st = ghost_cursor.get_status()
        cx = int(st.get("x", 960))
        cy = int(st.get("y", 540))
        sw = int(st.get("screen_width", 1920))
        sh = int(st.get("screen_height", 1080))
        step = max(5, min(500, int(step)))

        ctx = get_hover_window_context(cx, cy)
        active_title = ctx.get("title") or "Desktop Workspace"
        control_name = ctx.get("control") or ""
        proc_name = ctx.get("process") or ""

        # Ensure real-time live screen web server is running
        stream_url = ""
        screen_url = ""
        try:
            from live_screen_server import live_screen_server
            if not live_screen_server.is_running:
                live_screen_server.start()
            live_screen_server.start_public_tunnel(timeout_sec=8.0)
            stream_url = live_screen_server.get_public_url() or live_screen_server.get_url()
            screen_url = live_screen_server.get_public_screen_url() or live_screen_server.get_screen_url()
        except Exception:
            pass

        from screen import capture_to_memory, _ensure_desktop_access
        import io
        import tempfile
        from PIL import Image, ImageDraw
        _ensure_desktop_access()

        raw_bytes = capture_to_memory(format="JPEG", quality=65)
        if not raw_bytes:
            bridge.send_message(chat_id, "⚠️ Screen capture unavailable. Check permissions, Sir.")
            return

        base_img = Image.open(io.BytesIO(raw_bytes)).convert("RGB")
        img_w, img_h = base_img.size

        # Scale cursor from logical screen coordinates (sw x sh) to captured image pixels (img_w x img_h)
        scaled_cx = int((cx / float(sw)) * img_w) if sw > 0 else cx
        scaled_cy = int((cy / float(sh)) * img_h) if sh > 0 else cy
        clamped_x = max(0, min(img_w - 1, scaled_cx))
        clamped_y = max(0, min(img_h - 1, scaled_cy))

        if zoom:
            # 🔍 Zoom Magnifier Mode: high-detail 3.5x crop centered on cursor
            r = 130
            crop_box = [
                max(0, clamped_x - r),
                max(0, clamped_y - r),
                min(img_w, clamped_x + r),
                min(img_h, clamped_y + r)
            ]
            crop = base_img.crop(crop_box)
            final_img = crop.resize((720, 720), Image.Resampling.BILINEAR)
            draw = ImageDraw.Draw(final_img)
            mcx, mcy = 360, 360

            # Draw precision reticle
            draw.ellipse([mcx - 22, mcy - 22, mcx + 22, mcy + 22], outline="#00f3ff", width=3)
            draw.ellipse([mcx - 6, mcy - 6, mcx + 6, mcy + 6], fill="#ff0055", outline="#ffffff", width=1)
            draw.line([mcx - 45, mcy, mcx - 12, mcy], fill="#00f3ff", width=2)
            draw.line([mcx + 12, mcy, mcx + 45, mcy], fill="#00f3ff", width=2)
            draw.line([mcx, mcy - 45, mcx, mcy - 12], fill="#00f3ff", width=2)
            draw.line([mcx, mcy + 12, mcx, mcy + 45], fill="#00f3ff", width=2)

            # Frame header badge
            draw.rectangle([0, 0, 720, 38], fill="#0a0e17")
            draw.text((15, 10), f"🔍 PRECISION ZOOM (3.5X) | CURSOR: ({cx}, {cy})", fill="#00f3ff")
            draw.rectangle([0, 682, 720, 720], fill="#0a0e17")
            draw.text((15, 692), f"WINDOW: {active_title[:45]} | STEP: {step}px", fill="#64d2ff")

            caption_header = "🔍 <b>Friday Precision Magnifier (3.5x Zoom)</b>\n"
        else:
            # 🖥️ Full Screen Mode (Mobile Optimized 960x540 for instant delivery & zero lag)
            target_w = 960
            scale = target_w / float(img_w)
            target_h = int(img_h * scale)
            final_img = base_img.resize((target_w, target_h), Image.Resampling.BILINEAR)
            draw = ImageDraw.Draw(final_img)

            # Scaled cursor position
            mx = int(clamped_x * scale)
            my = int(clamped_y * scale)
            mx = max(0, min(target_w - 1, mx))
            my = max(0, min(target_h - 1, my))

            # 1. Neon glowing targeting reticle at exact cursor position
            draw.ellipse([mx - 15, my - 15, mx + 15, my + 15], outline="#00f3ff", width=3)
            draw.ellipse([mx - 4, my - 4, mx + 4, my + 4], fill="#ff0055", outline="#ffffff", width=1)
            draw.line([mx - 28, my, mx - 8, my], fill="#00f3ff", width=2)
            draw.line([mx + 8, my, mx + 28, my], fill="#00f3ff", width=2)
            draw.line([mx, my - 28, mx, my - 8], fill="#00f3ff", width=2)
            draw.line([mx, my + 8, mx, my + 28], fill="#00f3ff", width=2)

            # Floating cursor coordinate badge (contrast safe)
            badge_x = min(target_w - 110, mx + 18)
            badge_y = max(30, my - 24)
            draw.rectangle([badge_x, badge_y, badge_x + 95, badge_y + 18], fill="#0a0e17", outline="#00f3ff")
            draw.text((badge_x + 5, badge_y + 2), f"📍 ({cx}, {cy})", fill="#00f3ff")

            # 2. Picture-in-picture Loupe in corner (from raw uncompressed 1:1 desktop)
            lr = 55
            l_box = [
                max(0, clamped_x - lr),
                max(0, clamped_y - lr),
                min(img_w, clamped_x + lr),
                min(img_h, clamped_y + lr)
            ]
            loupe_crop = base_img.crop(l_box).resize((240, 240), Image.Resampling.BILINEAR)
            ldraw = ImageDraw.Draw(loupe_crop)
            ldraw.ellipse([120 - 14, 120 - 14, 120 + 14, 120 + 14], outline="#ff0055", width=2)
            ldraw.ellipse([120 - 4, 120 - 4, 120 + 4, 120 + 4], fill="#00f3ff", outline="#ffffff")
            ldraw.line([120 - 25, 120, 120 + 25, 120], fill="#ff0055", width=2)
            ldraw.line([120, 120 - 25, 120, 120 + 25], fill="#ff0055", width=2)

            # Loupe position: place in corner opposite cursor
            if mx > target_w - 280 and my < 260:
                lx, ly = 20, 20
            else:
                lx, ly = target_w - 260, 20

            final_img.paste(loupe_crop, (lx, ly))
            draw.rectangle([lx - 2, ly - 2, lx + 242, ly + 242], outline="#00f3ff", width=3)
            draw.rectangle([lx - 2, ly - 20, lx + 242, ly - 2], fill="#0a0e17")
            draw.text((lx + 6, ly - 17), f"🔍 3X LOUPE ({cx}, {cy})", fill="#00f3ff")

            # 3. Bottom HUD status strip
            draw.rectangle([0, target_h - 26, target_w, target_h], fill="#0a0e17")
            hud_txt = f"FRIDAY LIVE VIRTUAL SCREEN | CURSOR: ({cx}, {cy}) | {active_title[:45]} | STEP: {step}px"
            draw.text((15, target_h - 20), hud_txt, fill="#64d2ff")

            caption_header = "🖥️ <b>Friday Live Virtual Screen & Precision HUD</b>\n"

        ext = ".jpg"
        ts = time.strftime("%Y%m%d_%H%M%S")
        filename = f"friday_vscreen_{os.getpid()}_{ts}{ext}"
        temp_path = os.path.join(tempfile.gettempdir(), filename)
        final_img.save(temp_path, format="JPEG", quality=65)

        global _is_dragging
        drag_str = " (Drag Mode Active 🔴)" if _is_dragging else ""
        caption = (
            caption_header +
            f"• <b>Cursor:</b> <code>({cx}, {cy})</code> | <b>Step:</b> <b>{step} px</b>{drag_str}\n"
            f"• <b>Target Window:</b> <b>{html.escape(active_title)}</b>" + (f" (<code>{html.escape(proc_name)}</code>)" if proc_name else "") + "\n" +
            (f"• <b>Hover Element:</b> <code>{html.escape(control_name)}</code>\n" if control_name else "") +
            (f"🌐 <b>Real-Time Touch Stream:</b> <a href=\"{stream_url}\">{stream_url}</a>\n" if stream_url else "") +
            "\n<i>Tapping buttons updates photo in-place without message flickering.</i>"
        )

        z_flag = 1 if zoom else 0
        kb_rows = []
        if screen_url:
            kb_rows.append([{"text": "🖥️ Open Live Screen + Finger Touch (0ms Lag)", "url": screen_url}])
        if stream_url:
            kb_rows.append([{"text": "🖐️ Open Glass Trackpad Only", "url": stream_url}])

        kb_rows.extend([
            # 3x3 Precision Directional D-Pad
            [
                {"text": "↖️", "callback_data": f"act:mouse:vrel:-{step}:-{step}:{step}:{z_flag}"},
                {"text": "⬆️", "callback_data": f"act:mouse:vrel:0:-{step}:{step}:{z_flag}"},
                {"text": "↗️", "callback_data": f"act:mouse:vrel:{step}:-{step}:{step}:{z_flag}"}
            ],
            [
                {"text": "⬅️", "callback_data": f"act:mouse:vrel:-{step}:0:{step}:{z_flag}"},
                {"text": "🖱️ Click", "callback_data": f"act:mouse:vclick:left:{step}:{z_flag}"},
                {"text": "➡️", "callback_data": f"act:mouse:vrel:{step}:0:{step}:{z_flag}"}
            ],
            [
                {"text": "↙️", "callback_data": f"act:mouse:vrel:-{step}:{step}:{step}:{z_flag}"},
                {"text": "⬇️", "callback_data": f"act:mouse:vrel:0:{step}:{step}:{z_flag}"},
                {"text": "↘️", "callback_data": f"act:mouse:vrel:{step}:{step}:{step}:{z_flag}"}
            ],
            # Clicks & Dragging
            [
                {"text": "👆 Double Click", "callback_data": f"act:mouse:vclick:double:{step}:{z_flag}"},
                {"text": "📑 Right Click", "callback_data": f"act:mouse:vclick:right:{step}:{z_flag}"},
                {"text": "✊ Drag / Hold" if not _is_dragging else "🔴 Release Drag", "callback_data": f"act:mouse:vdrag:{step}:{z_flag}"}
            ],
            # Quick Quadrant Jumps
            [
                {"text": "↖ Top L", "callback_data": f"act:mouse:vjump:topleft:{step}:{z_flag}"},
                {"text": "🎯 Center", "callback_data": f"act:mouse:vjump:center:{step}:{z_flag}"},
                {"text": "↗ Top R", "callback_data": f"act:mouse:vjump:topright:{step}:{z_flag}"}
            ],
            [
                {"text": "↙ Start Menu", "callback_data": f"act:mouse:vjump:start:{step}:{z_flag}"},
                {"text": "⬆️ Scroll", "callback_data": f"act:mouse:vscroll:3:{step}:{z_flag}"},
                {"text": "⬇️ Scroll", "callback_data": f"act:mouse:vscroll:-3:{step}:{z_flag}"},
                {"text": "↘ System Tray", "callback_data": f"act:mouse:vjump:tray:{step}:{z_flag}"}
            ],
            # Precision Step & Loupe Controls
            [
                {"text": f"📏 Step: {step}px 🔁", "callback_data": f"act:mouse:vcyclestep:{step}:{z_flag}"},
                {"text": "🔍 Zoom Loupe" if not zoom else "🖥️ Full Screen", "callback_data": f"act:mouse:{'zoom' if not zoom else 'vscreen'}:{step}"},
                {"text": "🔄 Refresh Screen", "callback_data": f"act:mouse:vscreen:{step}"}
            ]
        ])

        kb_rows.append([
            {"text": "📝 Text D-Pad", "callback_data": "act:cmd:mouse pad"},
            {"text": "🔙 Main Menu", "callback_data": "act:cmd:menu"}
        ])

        kb = {"inline_keyboard": kb_rows}

        # 🚀 STEP 1: Attempt In-Place Photo Update via editMessageMedia
        # Prevents message deletion, screen jumping, and keyboard flickering
        edited_in_place = False
        if message_id and hasattr(bridge, "_api_request"):
            try:
                with open(temp_path, "rb") as pf:
                    media_payload = {
                        "type": "photo",
                        "media": "attach://photo",
                        "caption": caption,
                        "parse_mode": "HTML"
                    }
                    data_payload = {
                        "chat_id": chat_id,
                        "message_id": message_id,
                        "media": json.dumps(media_payload),
                        "reply_markup": json.dumps(kb)
                    }
                    resp = bridge._api_request("POST", "editMessageMedia", data=data_payload, files={"photo": pf}, timeout=15)
                    if resp and resp.status_code == 200:
                        edited_in_place = True
            except Exception as e:
                edited_in_place = False

        if edited_in_place:
            return

        # 🚀 STEP 2: Fallback to sendPhoto if in-place edit wasn't possible
        if message_id and hasattr(bridge, "delete_message"):
            try:
                bridge.delete_message(chat_id, message_id)
            except Exception:
                pass

        sent_via_api = False
        if hasattr(bridge, "_api_request"):
            try:
                with open(temp_path, "rb") as pf:
                    data_payload = {
                        "chat_id": chat_id,
                        "caption": caption,
                        "parse_mode": "HTML",
                        "reply_markup": json.dumps(kb)
                    }
                    resp = bridge._api_request("POST", "sendPhoto", data=data_payload, files={"photo": pf}, timeout=20)
                    sent_via_api = bool(resp and resp.status_code == 200)
            except Exception:
                sent_via_api = False

        if not sent_via_api:
            # Fallback / mock test path: check if send_photo accepts reply_markup or **kwargs
            import inspect
            try:
                send_sig = inspect.signature(bridge.send_photo)
                has_reply_markup = "reply_markup" in send_sig.parameters or any(
                    p.kind == inspect.Parameter.VAR_KEYWORD for p in send_sig.parameters.values()
                )
            except Exception:
                has_reply_markup = False

            if has_reply_markup:
                bridge.send_photo(chat_id, temp_path, caption=caption, reply_markup=kb, parse_mode="HTML")
            else:
                bridge.send_photo(chat_id, temp_path, caption=caption, parse_mode="HTML")
                if hasattr(bridge, "send_message"):
                    try:
                        bridge.send_message(chat_id, "🖱️ <b>Live Screen Mouse Controls:</b>", reply_markup=kb, parse_mode="HTML")
                    except Exception:
                        pass

    except Exception as e:
        bridge.send_message(chat_id, f"⚠️ Virtual screen error: {html.escape(str(e)[:45])}")
    finally:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass


def send_voice_volume_menu(bridge: Any, chat_id: Any, message_id: Optional[int] = None):
    """Presents interactive Friday voice volume manager with quick presets and speak test."""
    cur_vol = 100
    try:
        from tts_engine import tts_engine
        cur_vol = tts_engine.get_volume()
    except Exception:
        try:
            from config import load_config
            cur_vol = int(load_config().get("voice_volume", 100))
        except Exception:
            cur_vol = 100

    cur_vol = max(0, min(100, int(cur_vol)))
    filled = int(round(cur_vol / 10))
    bar = "█" * filled + "░" * (10 - filled)
    status_str = "🔇 Muted" if cur_vol == 0 else "🔊 Active Speech"

    text = (
        "🗣️ <b>Friday Voice Volume Management</b>\n"
        "<i>Sir, adjust how loudly Friday speaks her vocal responses on your workstation:</i>\n\n"
        f"• <b>Current Voice Volume:</b> <b>{cur_vol}%</b> <code>[{bar}]</code>\n"
        f"• <b>Vocal State:</b> <b>{status_str}</b>\n\n"
        "<i>Select a preset below or send <code>/voicevol &lt;0-100&gt;</code>:</i>"
    )

    kb = {
        "inline_keyboard": [
            [
                {"text": f"{'✓ ' if cur_vol == 0 else ''}🔇 Mute (0%)", "callback_data": "act:vvol:set:0"},
                {"text": f"{'✓ ' if cur_vol == 30 else ''}🔉 30%", "callback_data": "act:vvol:set:30"},
                {"text": f"{'✓ ' if cur_vol == 60 else ''}🔊 60%", "callback_data": "act:vvol:set:60"}
            ],
            [
                {"text": f"{'✓ ' if cur_vol == 85 else ''}🔊 85%", "callback_data": "act:vvol:set:85"},
                {"text": f"{'✓ ' if cur_vol == 100 else ''}📢 100% (Max)", "callback_data": "act:vvol:set:100"},
                {"text": "🧪 Speak Test", "callback_data": "act:vvol:test"}
            ],
            [
                {"text": "🔙 Main Menu", "callback_data": "act:cmd:menu"}
            ]
        ]
    }

    if message_id and hasattr(bridge, "edit_message_text"):
        bridge.edit_message_text(chat_id, message_id, text=text, reply_markup=kb, parse_mode="HTML")
    else:
        bridge.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")


def send_permissions_summary_menu(bridge: Any, chat_id: Any, message_id: Optional[int] = None):
    """Presents granular permission controls and security policies from mobile Telegram."""
    try:
        from permissions import get_user_permissions
        perms = get_user_permissions()
    except Exception:
        perms = {}

    def _st(k: str) -> str:
        return "✅ Enabled" if perms.get(k, True) else "❌ Disabled"

    text = (
        "🛡️ <b>Friday Security & Action Permissions Hub</b>\n"
        "<i>Sir, configure what actions Friday is authorized to execute on your desktop:</i>\n\n"
        f"• <b>Desktop App Launch:</b> {_st('allow_app_launch')}\n"
        f"• <b>App Termination:</b> {_st('allow_app_close')}\n"
        f"• <b>Keyboard Typing:</b> {_st('allow_typing')}\n"
        f"• <b>WhatsApp Messaging:</b> {_st('allow_whatsapp')}\n"
        f"• <b>System Power (Shutdown/Sleep):</b> {_st('allow_system_power')}\n"
        f"• <b>Volume Control:</b> {_st('allow_volume_control')}\n"
        f"• <b>File Search & Access:</b> {_st('allow_file_access')}\n"
        f"• <b>Remote File Transfer:</b> {_st('allow_file_send')}\n"
        f"• <b>Spotify & Media:</b> {_st('allow_spotify')}\n"
        f"• <b>Screen Perception & Click:</b> {_st('allow_screen_vision')}\n"
        f"• <b>Camera Look Check:</b> {_st('allow_camera')}\n\n"
        "<i>Permissions are enforced strictly across all execution pipelines. Tap below to toggle:</i>"
    )

    kb = {
        "inline_keyboard": [
            [
                {"text": "✅ Grant All Permissions", "callback_data": "act:perm:preset:grant_all"},
                {"text": "🔒 Strict Read-Only Mode", "callback_data": "act:perm:preset:strict"}
            ],
            [
                {"text": f"💬 WhatsApp: {'ON ✅' if perms.get('allow_whatsapp', True) else 'OFF ❌'}", "callback_data": "act:perm:toggle:allow_whatsapp"},
                {"text": f"⌨️ Typing: {'ON ✅' if perms.get('allow_typing', True) else 'OFF ❌'}", "callback_data": "act:perm:toggle:allow_typing"}
            ],
            [
                {"text": f"🖱️ Screen/Click: {'ON ✅' if perms.get('allow_screen_vision', True) else 'OFF ❌'}", "callback_data": "act:perm:toggle:allow_screen_vision"},
                {"text": f"🚀 App Launch: {'ON ✅' if perms.get('allow_app_launch', True) else 'OFF ❌'}", "callback_data": "act:perm:toggle:allow_app_launch"}
            ],
            [
                {"text": f"🛑 App Close: {'ON ✅' if perms.get('allow_app_close', True) else 'OFF ❌'}", "callback_data": "act:perm:toggle:allow_app_close"},
                {"text": f"⚡ Power: {'ON ✅' if perms.get('allow_system_power', True) else 'OFF ❌'}", "callback_data": "act:perm:toggle:allow_system_power"}
            ],
            [
                {"text": "🔄 Refresh", "callback_data": "act:perm:refresh"},
                {"text": "🔙 Main Menu", "callback_data": "act:cmd:menu"}
            ]
        ]
    }

    if message_id and hasattr(bridge, "edit_message_text"):
        bridge.edit_message_text(chat_id, message_id, text=text, reply_markup=kb, parse_mode="HTML")
    else:
        bridge.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")


def send_facelock_menu(bridge: Any, chat_id: Any, message_id: Optional[int] = None):
    """Presents FaceID biometric lock telemetry and quick session security controls."""
    enrolled_str = "⚪ Not Enrolled"
    enabled_str = "Disabled"
    lock_str = "🔓 Unlocked (Active)"
    cam_str = "Not Detected"
    count = 0
    try:
        from face_security import face_security
        from pin_security import pin_security
        st = face_security.get_status()
        enrolled_str = "🟢 Enrolled" if st.get("enrolled") else "⚪ Not Enrolled"
        enabled_str = "Active" if st.get("enabled") else "Disabled"
        is_locked = not pin_security.is_unlocked()
        lock_str = "🔒 Locked (Session Secured)" if is_locked else "🔓 Unlocked (Active)"
        cam_str = "Available" if st.get("camera_available") else "Not Detected"
        count = st.get("faces_enrolled", 0)
    except Exception:
        pass

    text = (
        "👤 <b>Friday Biometric Face Lock Telemetry</b>\n\n"
        f"• <b>FaceID Status:</b> <b>{enabled_str}</b>\n"
        f"• <b>Biometric Profile:</b> <b>{enrolled_str}</b> ({count} enrolled)\n"
        f"• <b>Session State:</b> <b>{lock_str}</b>\n"
        f"• <b>Camera Sensor:</b> <b>{cam_str}</b>\n\n"
        "<i>Biometric FaceID scans operate locally with zero cloud transmission, Sir.</i>"
    )

    kb = {
        "inline_keyboard": [
            [
                {"text": "🔒 Lock Session Now", "callback_data": "act:face:lock"},
                {"text": "🔄 Refresh Status", "callback_data": "act:face:refresh"}
            ],
            [
                {"text": "🔙 Main Menu", "callback_data": "act:cmd:menu"}
            ]
        ]
    }

    if message_id and hasattr(bridge, "edit_message_text"):
        bridge.edit_message_text(chat_id, message_id, text=text, reply_markup=kb, parse_mode="HTML")
    else:
        bridge.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")


def handle_extension_callback(bridge: Any, cb: dict) -> bool:
    """Handles act:mouse:*, act:vvol:*, act:perm:*, act:face:* inline callbacks. Returns True if handled."""
    cb_id = cb.get("id")
    cb_data = cb.get("data", "")
    from_user = cb.get("from", {})
    from_id = str(from_user.get("id", ""))
    msg = cb.get("message", {})
    chat_id = msg.get("chat", {}).get("id")
    message_id = msg.get("message_id")

    if getattr(bridge, "allowed_user_id", None) and from_id != bridge.allowed_user_id:
        return True

    def _ans(toast_text: str = "", alert: bool = False):
        if cb_id and hasattr(bridge, "answer_callback_query"):
            try:
                bridge.answer_callback_query(cb_id, text=toast_text, show_alert=alert)
            except Exception:
                pass

    # 🖱️ Remote Virtual Mouse Callbacks: act:mouse:...
    if cb_data.startswith("act:mouse:"):
        try:
            from ghost_cursor import ghost_cursor
            parts = cb_data.split(":")
            if len(parts) >= 6 and parts[2] == "rel":
                dx, dy, step = int(parts[3]), int(parts[4]), int(parts[5])
                ghost_cursor.move_relative(dx, dy)
                cx, cy = ghost_cursor.get_position()
                _ans(f"Moved to ({cx}, {cy})")
                send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                return True
            elif len(parts) >= 6 and parts[2] == "vrel":
                dx, dy, step = int(parts[3]), int(parts[4]), int(parts[5])
                zoom_flag = bool(int(parts[6])) if len(parts) >= 7 else False
                ghost_cursor.move_relative(dx, dy)
                cx, cy = ghost_cursor.get_position()
                _ans(f"Target: ({cx}, {cy})")
                send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                return True
            elif len(parts) >= 5 and parts[2] == "click":
                ctype, step = parts[3], int(parts[4])
                ghost_cursor.click(click_type=ctype)
                _ans(f"✨ {ctype.title()} click!")
                send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                return True
            elif len(parts) >= 5 and parts[2] == "vclick":
                ctype, step = parts[3], int(parts[4])
                zoom_flag = bool(int(parts[5])) if len(parts) >= 6 else False
                ghost_cursor.click(click_type=ctype)
                cx, cy = ghost_cursor.get_position()
                _ans(f"✨ {ctype.title()} click at ({cx}, {cy})!")
                send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                return True
            elif len(parts) >= 5 and parts[2] == "scroll":
                delta, step = int(parts[3]), int(parts[4])
                ghost_cursor.scroll(delta)
                _ans(f"Scrolled {'up' if delta > 0 else 'down'}!")
                send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                return True
            elif len(parts) >= 5 and parts[2] == "vscroll":
                delta, step = int(parts[3]), int(parts[4])
                zoom_flag = bool(int(parts[5])) if len(parts) >= 6 else False
                ghost_cursor.scroll(delta)
                _ans(f"Scrolled {'up' if delta > 0 else 'down'}!")
                send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                return True
            elif len(parts) >= 4 and parts[2] == "center":
                step = int(parts[3])
                sw, sh = ghost_cursor.get_screen_size()
                ghost_cursor.move_to(sw // 2, sh // 2, smooth=True)
                _ans("Centered on screen!")
                send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                return True
            elif len(parts) >= 4 and parts[2] == "vcenter":
                step = int(parts[3])
                zoom_flag = bool(int(parts[4])) if len(parts) >= 5 else False
                sw, sh = ghost_cursor.get_screen_size()
                ghost_cursor.move_to(sw // 2, sh // 2, smooth=True)
                _ans("Centered on screen!")
                send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                return True
            elif len(parts) >= 4 and parts[2] == "vjump":
                zone = parts[3]
                step = int(parts[4]) if len(parts) >= 5 else 25
                zoom_flag = bool(int(parts[5])) if len(parts) >= 6 else False
                sw, sh = ghost_cursor.get_screen_size()
                if zone == "topleft":
                    ghost_cursor.move_to(120, 100, smooth=True)
                    _ans("Jumped to Top-Left")
                elif zone == "topright":
                    ghost_cursor.move_to(sw - 120, 100, smooth=True)
                    _ans("Jumped to Top-Right")
                elif zone == "start":
                    ghost_cursor.move_to(35, sh - 30, smooth=True)
                    _ans("Jumped to Start Menu")
                elif zone == "tray":
                    ghost_cursor.move_to(sw - 100, sh - 30, smooth=True)
                    _ans("Jumped to System Tray")
                elif zone == "center":
                    ghost_cursor.move_to(sw // 2, sh // 2, smooth=True)
                    _ans("Centered on screen")
                send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                return True
            elif len(parts) >= 3 and parts[2] == "vdrag":
                step = int(parts[3]) if len(parts) >= 4 else 25
                zoom_flag = bool(int(parts[4])) if len(parts) >= 5 else False
                global _is_dragging
                _is_dragging = not _is_dragging
                try:
                    import pyautogui
                    if _is_dragging:
                        pyautogui.mouseDown()
                        _ans("Drag ON: Mouse button held down")
                    else:
                        pyautogui.mouseUp()
                        _ans("Drag OFF: Mouse button released")
                except Exception as e:
                    _ans(f"Drag error: {str(e)[:25]}")
                send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                return True
            elif len(parts) >= 3 and parts[2] == "vscreen":
                step = int(parts[3]) if len(parts) >= 4 else 25
                _ans("📸 Capturing live virtual screen...")
                send_live_virtual_screen(bridge, chat_id, zoom=False, step=step)
                return True
            elif len(parts) >= 3 and parts[2] == "zoom":
                step = int(parts[3]) if len(parts) >= 4 else 25
                _ans("🔍 Magnifying cursor area...")
                send_live_virtual_screen(bridge, chat_id, zoom=True, step=step)
                return True
            elif len(parts) >= 4 and parts[2] == "cyclestep":
                cur_s = int(parts[3])
                step_cycle = {10: 25, 25: 50, 50: 75, 75: 150, 150: 300, 300: 10}
                next_s = step_cycle.get(cur_s, 150 if cur_s == 75 else 25)
                _ans(f"Step delta set to {next_s}px")
                send_mouse_trackpad_menu(bridge, chat_id, step=next_s, message_id=message_id)
                return True
            elif len(parts) >= 4 and parts[2] == "vcyclestep":
                cur_s = int(parts[3])
                zoom_flag = bool(int(parts[4])) if len(parts) >= 5 else False
                step_cycle = {10: 25, 25: 50, 50: 100, 100: 250, 250: 10}
                next_s = step_cycle.get(cur_s, 25)
                _ans(f"Step delta set to {next_s}px")
                send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=next_s, message_id=message_id)
                return True
            elif len(parts) >= 4 and parts[2] == "togglegcur":
                step = int(parts[3])
                new_val = not ghost_cursor.is_enabled()
                ghost_cursor.set_enabled(new_val)
                _ans(f"Ghost Cursor {'Enabled' if new_val else 'Disabled'}")
                send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                return True
        except Exception as e:
            _ans(f"Mouse error: {str(e)[:30]}")
        return True

    # 🔊 Voice Volume Callbacks: act:vvol:...
    if cb_data.startswith("act:vvol:"):
        try:
            parts = cb_data.split(":")
            if len(parts) >= 4 and parts[2] == "set":
                vol = max(0, min(100, int(parts[3])))
                try:
                    from tts_engine import tts_engine
                    tts_engine.set_volume(vol)
                except Exception:
                    pass
                try:
                    from config import load_config, save_config
                    cfg = load_config()
                    cfg["voice_volume"] = vol
                    save_config(cfg)
                except Exception:
                    pass
                if hasattr(bridge, "island_app") and bridge.island_app:
                    try:
                        bridge.island_app.voice_volume = vol
                    except Exception:
                        pass
                _ans(f"Voice volume set to {vol}%")
                send_voice_volume_menu(bridge, chat_id, message_id=message_id)
                return True
            elif len(parts) >= 3 and parts[2] == "test":
                _ans("Speaking volume test phrase...")
                try:
                    from tts_engine import tts_engine
                    cur_v = tts_engine.get_volume()
                    tts_engine.speak(f"Testing Friday voice volume at {cur_v} percent, Sir.", force=True)
                except Exception:
                    pass
                return True
        except Exception as e:
            _ans(f"Volume error: {str(e)[:30]}")
        return True

    # 🛡️ Permissions Callbacks: act:perm:...
    if cb_data.startswith("act:perm:"):
        try:
            from permissions import get_user_permissions, set_user_permission, DEFAULT_PERMISSIONS
            parts = cb_data.split(":")
            if len(parts) >= 4 and parts[2] == "preset":
                preset = parts[3]
                if preset == "grant_all":
                    for k in DEFAULT_PERMISSIONS:
                        set_user_permission(k, True)
                    _ans("All permissions granted, Sir.")
                elif preset == "strict":
                    for k in DEFAULT_PERMISSIONS:
                        set_user_permission(k, False)
                    _ans("Strict Read-Only mode activated, Sir.")
                send_permissions_summary_menu(bridge, chat_id, message_id=message_id)
                return True
            elif len(parts) >= 4 and parts[2] == "toggle":
                pkey = parts[3]
                cur = get_user_permissions().get(pkey, True)
                set_user_permission(pkey, not cur)
                _ans(f"{pkey}: {'Enabled' if not cur else 'Disabled'}")
                send_permissions_summary_menu(bridge, chat_id, message_id=message_id)
                return True
            elif len(parts) >= 3 and parts[2] == "refresh":
                _ans("Permissions refreshed")
                send_permissions_summary_menu(bridge, chat_id, message_id=message_id)
                return True
        except Exception as e:
            _ans(f"Permissions error: {str(e)[:30]}")
        return True

    # 👤 Biometrics Face Lock Callbacks: act:face:...
    if cb_data.startswith("act:face:"):
        try:
            parts = cb_data.split(":")
            if len(parts) >= 3 and parts[2] == "lock":
                from pin_security import pin_security
                pin_security.lock()
                _ans("Friday session locked, Sir.")
                send_facelock_menu(bridge, chat_id, message_id=message_id)
                return True
            elif len(parts) >= 3 and parts[2] == "refresh":
                _ans("Face security refreshed")
                send_facelock_menu(bridge, chat_id, message_id=message_id)
                return True
        except Exception as e:
            _ans(f"Biometrics error: {str(e)[:30]}")
        return True

    # ⚡ Routines Pagination Callbacks: page:routines:<page>
    if cb_data.startswith("page:routines:"):
        parts = cb_data.split(":")
        p = int(parts[2]) if len(parts) > 2 and parts[2].isdigit() else 0
        try:
            from routines import routine_manager
            raw_routines = routine_manager.list_routines()
            r_list = list(raw_routines.values()) if isinstance(raw_routines, dict) else list(raw_routines or [])
            page_size = 10
            total_pages = max(1, (len(r_list) + page_size - 1) // page_size)
            p = max(0, min(p, total_pages - 1))
            start_i = p * page_size
            page_items = r_list[start_i:start_i + page_size]
            lines = [f"⚡ <b>Available Routines:</b> (Page {p+1}/{total_pages})\nTap to execute directly, Sir:"]
            kb_rows = []
            for r in page_items:
                badge = "🛡️ Safe" if r.get("safe", False) else "⚠️ Tier 1/2"
                name = r.get("name", "Routine")
                r_id = r.get("id", "")
                lines.append(f"• <b>{html.escape(name)}</b> (<code>{html.escape(r_id)}</code>) - {badge}")
                kb_rows.append([{"text": f"▶️ Run {name[:22]}", "callback_data": f"act:run_routine:{r_id}"}])
            if len(r_list) > page_size:
                nav_row = []
                if p > 0:
                    nav_row.append({"text": "⬅️ Prev", "callback_data": f"page:routines:{p-1}"})
                nav_row.append({"text": f"{p+1}/{total_pages}", "callback_data": "noop"})
                if start_i + page_size < len(r_list):
                    nav_row.append({"text": "Next ➡️", "callback_data": f"page:routines:{p+1}"})
                kb_rows.append(nav_row)
            bridge.edit_message_text(chat_id, message_id, text="\n".join(lines), reply_markup={"inline_keyboard": kb_rows}, parse_mode="HTML")
            _ans(f"Page {p+1}")
        except Exception as e:
            _ans(f"Routines error: {str(e)[:25]}")
        return True

    return False


def attach_recent_commands_to_telegram(bridge: Any):
    """Hooks all recently added commands into TelegramBridge at runtime."""
    if not bridge:
        return
    if getattr(bridge, "_recent_commands_attached", None) is True:
        return
    bridge._recent_commands_attached = True

    # ---------------- 0. Provide unified send_notification helper ----------------
    def send_notification(text: str, parse_mode: str = "HTML"):
        target = getattr(bridge, "allowed_user_id", None) or ""
        if not target:
            return
        if target and hasattr(bridge, "send_message"):
            return bridge.send_message(target, text, parse_mode=parse_mode)
        return None

    if not hasattr(bridge, "send_notification"):
        bridge.send_notification = send_notification

    # ---------------- 1. Hook _handle_message for Native GPS ----------------
    orig_handle_message = bridge._handle_message

    def extended_handle_message(msg: dict):
        chat_id = msg.get("chat", {}).get("id")
        from_id = str(msg.get("from", {}).get("id", ""))
        if bridge.allowed_user_id and from_id != bridge.allowed_user_id:
            return

        # Native Hardware GPS Location payload from mobile Telegram
        if "location" in msg:
            loc = msg["location"]
            lat = loc.get("latitude")
            lon = loc.get("longitude")
            acc = loc.get("horizontal_accuracy", 0.0)
            live_period = loc.get("live_period")
            heading = loc.get("heading")
            is_live = bool(live_period and int(live_period) > 0)

            if lat is not None and lon is not None:
                try:
                    from location_service import location_service
                    updated = location_service.update_location(
                        lat=float(lat),
                        lon=float(lon),
                        accuracy=float(acc),
                        is_live=is_live,
                        live_period=live_period,
                        heading=heading
                    )
                    addr = updated.get("address", "")
                    if is_live:
                        hrs = int(round(int(live_period) / 3600.0)) or 1
                        bridge.send_message(
                            chat_id,
                            f"🟢 <b>Continuous Live GPS Tracking Active!</b>\n\n"
                            f"Sir, Friday is now actively tracking your live location for the next <b>{hrs} hour{'s' if hrs > 1 else ''}</b>.\n\n"
                            f"Current Area: <b>{html.escape(addr)}</b>\n"
                            f"Coordinates: <code>{lat:.5f}, {lon:.5f}</code>\n\n"
                            f"As you move around, your coordinates will update automatically in real time without needing to tap anything.",
                            reply_markup={"remove_keyboard": True}
                        )
                    else:
                        bridge.send_message(
                            chat_id,
                            f"📍 <b>GPS Location Granted (Snapshot)!</b>\n\n"
                            f"Area: <b>{html.escape(addr)}</b>\n"
                            f"Coordinates: <code>{lat:.5f}, {lon:.5f}</code>\n\n"
                            f"Friday now has real-time access to find nearby places around you, Sir.\n\n"
                            f"💡 <i>Tip for Continuous Tracking: Tap the 📎 paperclip in Telegram, choose Location, and select 'Share My Live Location for 8 Hours'.</i>",
                            reply_markup={"remove_keyboard": True}
                        )
                except Exception as e:
                    bridge.send_message(chat_id, f"⚠️ Error updating location: {html.escape(str(e)[:40])}")
            return

        # Automatic Quick Photo / PDF / File Drop from mobile Telegram
        if "photo" in msg or "document" in msg:
            try:
                import tempfile
                import requests as _req
                from phone_drop import handle_phone_drop

                if "photo" in msg and msg["photo"]:
                    file_id = msg["photo"][-1].get("file_id", "")
                    fname = f"telegram_photo_{int(time.time())}.jpg"
                else:
                    doc = msg.get("document", {})
                    file_id = doc.get("file_id", "")
                    fname = doc.get("file_name") or f"telegram_doc_{int(time.time())}.bin"

                tok = getattr(bridge, "bot_token", "")
                if file_id and tok:
                    info = _req.get(f"https://api.telegram.org/bot{tok}/getFile", params={"file_id": file_id}, timeout=10).json()
                    fpath = (info.get("result") or {}).get("file_path", "")
                    if fpath:
                        raw_bytes = _req.get(f"https://api.telegram.org/file/bot{tok}/{fpath}", timeout=20).content
                        tmp_dest = os.path.join(tempfile.gettempdir(), os.path.basename(fname))
                        with open(tmp_dest, "wb") as f:
                            f.write(raw_bytes)
                        _, drop_reply, _ = handle_phone_drop(tmp_dest)
                        bridge.send_message(chat_id, f"📥 <b>Phone Drop:</b>\n\n{html.escape(drop_reply)}")
                        return
            except Exception as drop_err:
                bridge.send_message(chat_id, f"⚠️ Phone drop error: {html.escape(str(drop_err)[:50])}")
                return

        text = msg.get("text", "").strip()
        lower = text.lower()
        if text == "❌ Cancel":
            bridge.send_message(
                chat_id,
                "Location request cancelled, Sir.",
                reply_markup={"remove_keyboard": True}
            )
            return

        return orig_handle_message(msg)

    bridge._handle_message = extended_handle_message

    # ---------------- 2. Hook _execute_plan_direct for Action Execution ----------------
    orig_execute_plan_direct = bridge._execute_plan_direct

    def extended_execute_plan_direct(chat_id: Any, plan: Dict[str, Any], raw: str):
        p_type = plan.get("type", "")
        lower = raw.lower().strip()

        # 🚀 Application Launcher Hub & Quick Launch
        if (
            p_type in ("APP_LAUNCH_MENU", "APP_LAUNCH_HUB")
            or lower in ("/launch", "launch", "/apps", "apps", "/launcher", "launcher", "/app", "open app", "/open")
        ):
            send_app_launcher_menu(bridge, chat_id)
            return

        if lower in ("/apps_info", "apps_info", "/appsinfo"):
            send_apps_info(bridge, chat_id)
            return

        if p_type == "APP_CLOSE":
            try:
                from app_launcher import app_launcher
                ok, name, msg = app_launcher.close_app(plan.get("app_query", ""))
                icon = "🛑" if ok else "⚠️"
                bridge.send_message(chat_id, f"{icon} {html.escape(msg)}")
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Error closing app: {html.escape(str(e)[:40])}")
            return

        if p_type == "CLOSE_ALL_APPS" or lower in ("/closeall", "closeall", "/close_all", "close all", "/closeallapps", "close all apps"):
            try:
                from app_launcher import app_launcher
                ok, count, msg = app_launcher.close_all_apps()
                bridge.send_message(chat_id, f"🛑 <b>Apps Closed:</b> {html.escape(msg)}")
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Error closing apps: {html.escape(str(e)[:40])}")
            return

        # ✨ Summon / Bring Friday Dynamic Island to Foreground & Prompt Mode
        is_friday_summon = (
            lower in (
                "/summon", "summon", "summon friday", "/summon friday",
                "/start friday", "start friday", "/open friday", "open friday",
                "show friday", "/show friday", "launch friday", "/launch friday"
            )
            or lower == "✨ summon friday"
            or (
                (lower.startswith(("/launch ", "launch ", "/open ", "open ", "/start ", "start ", "/summon ", "summon ")))
                and any(t in lower for t in ("friday", "island", "notch"))
            )
        )
        if is_friday_summon:
            if hasattr(bridge, "island_app") and bridge.island_app:
                try:
                    app = bridge.island_app
                    app.is_manually_hidden = False
                    app.is_game_hidden = False
                    def _summon_ui():
                        try:
                            if hasattr(app, "_update_visibility"):
                                app._update_visibility()
                            if hasattr(app, "deiconify"):
                                app.deiconify()
                            if hasattr(app, "lift"):
                                app.lift()
                            topmost_fn = getattr(app, "wm_attributes", getattr(app, "attributes", None))
                            if topmost_fn:
                                try:
                                    topmost_fn("-topmost", True)
                                except Exception:
                                    pass
                            if hasattr(app, "_close_prompt_bar"):
                                app._close_prompt_bar()
                            if hasattr(app, "_set_idle"):
                                app._set_idle()
                        except Exception as inner_e:
                            print(f"[Telegram] Summon UI error: {inner_e}")

                    if hasattr(app, "after"):
                        app.after(0, _summon_ui)
                    elif hasattr(app, "run_on_ui"):
                        app.run_on_ui(_summon_ui)

                    bridge.send_message(
                        chat_id,
                        "✨ <b>Friday Dynamic Island Launched & Summoned!</b>\n\n"
                        "Friday has been brought to the foreground in normal mode on your desktop, Sir."
                    )
                except Exception as e:
                    bridge.send_message(chat_id, f"⚠️ Error launching Friday: {html.escape(str(e)[:40])}")
            else:
                bridge.send_message(chat_id, "✨ <b>Friday Dynamic Island is active and listening, Sir.</b>")
            return

        # Direct /launch <app_name> or "launch <app_name>"
        is_explicit_launch = lower.startswith(("/launch ", "launch "))
        is_router_launch = p_type == "APP_LAUNCH" and bool(plan.get("app_query"))

        if is_explicit_launch or is_router_launch:
            app_target = ""
            if is_explicit_launch:
                app_target = raw.strip().split(maxsplit=1)[1].strip()
            elif is_router_launch:
                app_target = str(plan.get("app_query", "")).strip()

            target_clean = app_target.lower().strip()
            # Special case: Launch / Summon Friday herself
            if target_clean in ("friday", "island", "notch", "friday dynamic island", "dynamic island", "friday island"):
                if hasattr(bridge, "island_app") and bridge.island_app:
                    try:
                        app = bridge.island_app
                        app.is_manually_hidden = False
                        app.is_game_hidden = False
                        def _summon_ui():
                            try:
                                if hasattr(app, "_update_visibility"):
                                    app._update_visibility()
                                if hasattr(app, "deiconify"):
                                    app.deiconify()
                                if hasattr(app, "lift"):
                                    app.lift()
                                topmost_fn = getattr(app, "wm_attributes", getattr(app, "attributes", None))
                                if topmost_fn:
                                    try:
                                        topmost_fn("-topmost", True)
                                    except Exception:
                                        pass
                                if hasattr(app, "_close_prompt_bar"):
                                    app._close_prompt_bar()
                                if hasattr(app, "_set_idle"):
                                    app._set_idle()
                            except Exception as inner_e:
                                print(f"[Telegram] Summon UI error: {inner_e}")

                        if hasattr(app, "after"):
                            app.after(0, _summon_ui)
                        elif hasattr(app, "run_on_ui"):
                            app.run_on_ui(_summon_ui)

                        bridge.send_message(
                            chat_id,
                            "✨ <b>Friday Dynamic Island Launched & Summoned!</b>\n\n"
                            "Friday has been brought to the foreground in normal mode on your desktop, Sir."
                        )
                    except Exception as e:
                        bridge.send_message(chat_id, f"⚠️ Error launching Friday: {html.escape(str(e)[:40])}")
                else:
                    bridge.send_message(chat_id, "✨ <b>Friday Dynamic Island is active and listening, Sir.</b>")
                return

            # Desktop application launch
            if app_target:
                try:
                    from app_launcher import app_launcher
                    ok, display_name, msg = app_launcher.launch(app_target)
                    if ok:
                        bridge.send_message(
                            chat_id,
                            f"🚀 <b>Application Launched:</b>\n\n"
                            f"Successfully opened <b>{html.escape(display_name)}</b> on your desktop workstation, Sir."
                        )
                    else:
                        bridge.send_message(
                            chat_id,
                            f"⚠️ <b>Launch Failed:</b>\n\n"
                            f"{html.escape(msg)}\n\n"
                            f"<i>Tip: Tap <code>/launch</code> to view all 1-tap quick launch buttons.</i>"
                        )
                except Exception as e:
                    bridge.send_message(chat_id, f"⚠️ Launch error: {html.escape(str(e)[:40])}")
                return

        # 🧹 Cache & History Management
        if p_type == "CACHE_CONTROL" or lower in ("/clearcache", "/clear_cache", "/cleartemp", "/cache", "clear cache", "cache status", "cache info") or lower.startswith(("/cache", "/clearcache")):
            try:
                from cache_manager import cache_manager
                if (p_type == "CACHE_CONTROL" and plan.get("action") == "status") or lower in ("/cache", "cache", "cache status", "cache info"):
                    stats = cache_manager.get_cache_stats()
                    total_mb = stats.get("total_mb", 0.0)
                    total_files = stats.get("total_files", 0)
                    turns = stats.get("conversation_turns_stored", 0)
                    cats = stats.get("categories", {})

                    details = []
                    for cat_name, cat_data in cats.items():
                        c_mb = cat_data.get("mb", 0.0)
                        c_cnt = cat_data.get("count", 0)
                        details.append(f"• <b>{cat_name.title()}:</b> {c_mb} MB ({c_cnt} items)")
                    details_str = "\n".join(details)

                    msg = (
                        f"💾 <b>Friday Cache Telemetry</b>\n\n"
                        f"• <b>Total Space:</b> <b>{total_mb} MB</b>\n"
                        f"• <b>Total Items:</b> <b>{total_files}</b>\n"
                        f"• <b>Previous Orders Recorded:</b> <b>{turns}</b>\n\n"
                        f"<b>Category Breakdown:</b>\n{details_str}\n\n"
                        f"<i>Send /clearcache to wipe all temporary files, screenshots, and past orders.</i>"
                    )
                    bridge.send_message(chat_id, msg)
                    return

                # Clear action
                clear_hist_only = (p_type == "CACHE_CONTROL" and plan.get("action") == "clear_history") or ("history" in lower and "cache" not in lower)
                if clear_hist_only:
                    res = cache_manager.clear_cache(categories=["history", "context"])
                    bridge.send_message(
                        chat_id,
                        "🧹 <b>Conversation History Reset</b>\n\n"
                        "All previous orders and conversation context have been wiped clean, Sir."
                    )
                else:
                    res = cache_manager.clear_cache()
                    mb = res.get("mb_freed", 0.0)
                    files = res.get("files_deleted", 0)
                    bridge.send_message(
                        chat_id,
                        f"🧹 <b>Friday Cache Purged</b>\n\n"
                        f"• <b>Space Freed:</b> <b>{mb} MB</b>\n"
                        f"• <b>Items Removed:</b> <b>{files}</b>\n"
                        f"• <b>Cleared:</b> Screenshots, TTS voice clips, logs, session context & past orders.\n\n"
                        f"<i>Core models, voice profile, and user facts remain 100% intact.</i>"
                    )
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Cache operation failed: {html.escape(str(e)[:40])}")
            return

        # 🔋 Battery Telemetry
        if p_type == "BATTERY_STATUS" or lower in ("/battery", "battery", "/power", "battery status", "battery level"):
            try:
                from battery_service import battery_service
                status = battery_service.get_battery_status()
                if not status.get("available"):
                    bridge.send_message(
                        chat_id,
                        "🖥️ <b>System Power Status</b>\n\n"
                        "This workstation is running on direct desktop AC power.\n"
                        "No mobile battery detected, Sir."
                    )
                    return
                pct = status.get("percent", 100)
                bar = status.get("progress_bar", "██████████")
                state = "⚡ Charging" if status.get("plugged") else "🔋 On Battery"
                summary = status.get("summary", f"Sir, your battery is at {pct}%.")
                time_left = status.get("time_left_str", "")
                time_line = f"\n• <b>Estimate:</b> {html.escape(time_left)}" if time_left else ""
                prot_status = "Active (95% Cutoff)" if status.get("protection_enabled") else "Disabled"
                msg = (
                    f"🔋 <b>Workstation Battery Telemetry</b>\n\n"
                    f"• <b>Level:</b> {pct}% <code>[{bar}]</code>\n"
                    f"• <b>State:</b> {state}\n"
                    f"• <b>Protection:</b> {prot_status}"
                    f"{time_line}\n"
                    f"• <b>Summary:</b> <i>{html.escape(summary)}</i>"
                )
                bridge.send_message(chat_id, msg)
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Battery telemetry error: {html.escape(str(e)[:40])}")
            return

        # 🛡️ 95% Battery Protection
        if p_type == "BATTERY_PROTECT" or lower in ("/battery_protect", "/protect_battery", "battery protect", "stop charging", "/stopcharging") or lower.startswith("/battery_protect"):
            try:
                from battery_service import battery_service
                is_off = "off" in lower or "disable" in lower or plan.get("action") == "disable"
                if is_off:
                    battery_service.set_charge_protection(enabled=False)
                    bridge.send_message(
                        chat_id,
                        "🛡️ <b>Battery Protection Disabled</b>\n\n"
                        "Automatic 95% charging limit protection has been deactivated, Sir."
                    )
                else:
                    battery_service.set_charge_protection(enabled=True, threshold_pct=95)
                    st = battery_service.get_battery_status()
                    pct = st.get("percent", 100)
                    plugged = st.get("plugged", False)
                    state = "⚡ Charging" if plugged else "🔋 On Battery"
                    bridge.send_message(
                        chat_id,
                        "🛡️ <b>95% Battery Protection Active</b>\n\n"
                        f"• Target Threshold: <b>95%</b>\n"
                        f"• Current Level: <b>{pct}%</b>\n"
                        f"• Power State: <b>{state}</b>\n\n"
                        f"<i>Friday will automatically prevent overcharging and signal cut-off when 95% is reached while Friday is active.</i>"
                    )
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Battery protection error: {html.escape(str(e)[:40])}")
            return

        # 🔊 Audio & Volume Controls
        if p_type in ("VOLUME_SET", "VOLUME_CHANGE", "VOLUME_MUTE", "VOLUME_UNMUTE", "VOLUME_STATUS") or lower.startswith(("/volume", "/mute", "/unmute")):
            try:
                from sound_controller import sound_controller, make_volume_progress_bar
                if p_type == "VOLUME_MUTE" or lower in ("/mute", "mute", "mute audio", "mute pc"):
                    sound_controller.mute()
                    curr_vol, _ = sound_controller.get_volume()
                    bar = make_volume_progress_bar(curr_vol)
                    bridge.send_message(
                        chat_id,
                        f"🔇 <b>Master Audio Muted</b>\n\n"
                        f"Level: <b>{curr_vol}%</b> <code>[{bar}]</code>\n"
                        f"Use <code>/unmute</code> to restore sound, Sir."
                    )
                    return
                elif p_type == "VOLUME_UNMUTE" or lower in ("/unmute", "unmute", "unmute audio", "unmute pc"):
                    sound_controller.unmute()
                    curr_vol, _ = sound_controller.get_volume()
                    bar = make_volume_progress_bar(curr_vol)
                    bridge.send_message(
                        chat_id,
                        f"🔊 <b>Master Audio Unmuted</b>\n\n"
                        f"Level: <b>{curr_vol}%</b> <code>[{bar}]</code>\n"
                        f"Sound restored, Sir."
                    )
                    return
                elif p_type == "VOLUME_SET" or (lower.startswith("/volume ") and any(c.isdigit() for c in lower)):
                    lvl = plan.get("level")
                    if lvl is None:
                        nums = re.findall(r"\d+", lower)
                        lvl = int(nums[0]) if nums else 50
                    sound_controller.set_volume(lvl)
                    curr_vol, is_muted = sound_controller.get_volume()
                    bar = make_volume_progress_bar(curr_vol)
                    state_str = "🔇 Muted" if is_muted else "🔊 Active"
                    bridge.send_message(
                        chat_id,
                        f"🔊 <b>Volume Adjusted</b>\n\n"
                        f"Level: <b>{curr_vol}%</b> <code>[{bar}]</code>\n"
                        f"State: <b>{state_str}</b>"
                    )
                    return
                elif p_type == "VOLUME_CHANGE":
                    delta = plan.get("delta", 10)
                    sound_controller.change_volume(delta)
                    curr_vol, is_muted = sound_controller.get_volume()
                    bar = make_volume_progress_bar(curr_vol)
                    act = "increased" if delta > 0 else "decreased"
                    bridge.send_message(
                        chat_id,
                        f"🔊 <b>Volume {act.title()}</b>\n\n"
                        f"Level: <b>{curr_vol}%</b> <code>[{bar}]</code>"
                    )
                    return
                else:
                    curr_vol, is_muted = sound_controller.get_volume()
                    bar = make_volume_progress_bar(curr_vol)
                    state_str = "🔇 Muted" if is_muted else "🔊 Active"
                    bridge.send_message(
                        chat_id,
                        f"🔊 <b>Current Sound Level</b>\n\n"
                        f"Level: <b>{curr_vol}%</b> <code>[{bar}]</code>\n"
                        f"State: <b>{state_str}</b>\n\n"
                        f"<i>Tip: Send <code>/volume 80</code> or <code>/mute</code>.</i>"
                    )
                    return
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Volume control error: {html.escape(str(e)[:40])}")
            return

        # 📜 Screen Scroll & Document Page Navigation
        if p_type == "SCREEN_SCROLL" or lower.startswith("/scroll"):
            try:
                from screen_interactor import screen_interactor
                direction = plan.get("direction", "down")
                if lower.startswith("/scroll"):
                    parts = lower.split()
                    if len(parts) > 1 and parts[1] in ("up", "down", "top", "bottom"):
                        direction = parts[1]
                unit = plan.get("unit", "auto")
                count = plan.get("count", 1)
                amount = plan.get("amount", 8)
                target_app = plan.get("target_app")
                ok, msg = screen_interactor.scroll(
                    direction=direction,
                    amount=amount,
                    unit=unit,
                    count=count,
                    target_app=target_app
                )
                bridge.send_message(chat_id, f"📜 <b>Screen Scroll:</b> {html.escape(msg)}")
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Scroll error: {html.escape(str(e)[:40])}")
            return

        # 📖 Screen Text Reading (OCR)
        if p_type == "SCREEN_READ" or lower in ("/screenread", "/readscreen", "read screen", "read my screen"):
            try:
                from screen_interactor import screen_interactor
                ok, text = screen_interactor.read_screen_text()
                if ok:
                    bridge.send_message(chat_id, f"📖 <b>Text on Your Desktop Screen:</b>\n\n{html.escape(text)}")
                else:
                    bridge.send_message(chat_id, f"⚠️ <b>Screen Read:</b> {html.escape(text)}")
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Screen read error: {html.escape(str(e)[:40])}")
            return

        # 👁️ Screen Vision & AI Analysis
        if p_type == "SCREEN_VISION" or lower.startswith(("/vision", "/analyze", "/screenlook")):
            try:
                from screen_interactor import screen_interactor
                query = plan.get("query")
                if not query and lower.startswith(("/vision ", "/analyze ", "/screenlook ")):
                    query = raw.split(maxsplit=1)[1]
                if not query:
                    query = "What is currently visible on my desktop screen?"
                ok, answer = screen_interactor.analyze_screen_with_ai(query)
                bridge.send_message(chat_id, f"👁️ <b>Screen Vision Analysis:</b>\n\n{html.escape(answer)}")
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Screen vision error: {html.escape(str(e)[:40])}")
            return

        # 🎯 Screen GUI Click
        if p_type == "SCREEN_CLICK" or lower.startswith("/click"):
            try:
                from screen_interactor import screen_interactor
                target = plan.get("target", "")
                if not target and lower.startswith("/click "):
                    target = raw.split(maxsplit=1)[1]
                if not target:
                    bridge.send_message(chat_id, "Usage: <code>/click &lt;button/text name&gt;</code>, Sir.")
                    return
                ok, msg = screen_interactor.click_target(target)
                icon = "🎯" if ok else "⚠️"
                bridge.send_message(chat_id, f"{icon} <b>Screen Click:</b> {html.escape(msg)}")
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Screen click error: {html.escape(str(e)[:40])}")
            return

        # 📍 Location & Proximity Intelligence
        if p_type in ("LOCATION_CURRENT", "LOCATION_SEARCH", "LOCATION_REQUEST", "LOCATION_LIVE_STATUS", "LOCATION_STOP_LIVE") or lower.startswith(("/location", "/whereami", "/gps", "/near")):
            try:
                from location_service import location_service
                if p_type == "LOCATION_STOP_LIVE" or lower in ("/location stop", "/gps stop"):
                    location_service.stop_live_tracking()
                    bridge.send_message(chat_id, "⏹️ <b>Continuous live GPS tracking has been stopped, Sir.</b>")
                    return
                elif p_type == "LOCATION_LIVE_STATUS" or lower in ("/location live", "/gps live"):
                    is_active = location_service.is_live_tracking_active()
                    loc = location_service.get_location() or {}
                    if is_active:
                        rem_sec = max(0, int(loc.get("live_expires_at", 0) - time.time()))
                        hrs = rem_sec // 3600
                        mins = (rem_sec % 3600) // 60
                        addr = loc.get("address", "Current area")
                        lat = loc.get("latitude", 0.0)
                        lon = loc.get("longitude", 0.0)
                        bridge.send_message(chat_id, f"🟢 <b>Live Tracking Active ({hrs}h {mins}m)</b>\nArea: {html.escape(addr)}\nCoords: <code>{lat:.4f}, {lon:.4f}</code>")
                    else:
                        bridge.send_message(chat_id, "📍 <i>Live GPS tracking is inactive, Sir. Share live location in Telegram to activate.</i>")
                    return
                elif p_type == "LOCATION_SEARCH" or lower.startswith("/near"):
                    cat = plan.get("category")
                    if not cat and lower.startswith("/near"):
                        parts = raw.split(maxsplit=1)
                        cat = parts[1].strip() if len(parts) > 1 else "medicals"
                    if not cat:
                        cat = "medicals"
                    res = location_service.find_nearby_places(cat)
                    places = res.get("places", [])
                    summary = res.get("voice_summary", "")
                    lines = [f"📍 <b>{cat.title()} Near You:</b>", f"<i>{html.escape(summary)}</i>\n"]
                    for i, p in enumerate(places[:5], 1):
                        lines.append(f"{i}. <b>{html.escape(p['name'])}</b> ({html.escape(p['distance_str'])})\n   <code>{html.escape(p['address'])}</code>")
                    bridge.send_message(chat_id, "\n".join(lines))
                    return
                else:
                    loc = location_service.get_location()
                    if loc and location_service.is_location_granted():
                        lat = loc.get("latitude")
                        lon = loc.get("longitude")
                        addr = loc.get("address", "Current Area")
                        maps_url = f"https://www.google.com/maps/@{lat},{lon},15z"
                        bridge.send_message(chat_id, f"📍 <b>Current Location:</b>\n{html.escape(addr)}\nCoords: <code>{lat:.4f}, {lon:.4f}</code>\n🔗 {maps_url}")
                    else:
                        location_service.request_location_from_telegram(bridge.bot_token, chat_id)
                        bridge.send_message(chat_id, "📍 <i>Location not yet authorized, Sir. Please send your location using the Telegram attachment menu (📎 -> Location).</i>")
                    return
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Location service error: {html.escape(str(e)[:40])}")
            return

        # 📇 Contacts & WhatsApp Integration
        if p_type in ("CONTACT_SAVE", "CONTACT_LIST", "WHATSAPP_SEND") or lower.startswith(("/contacts", "/contact", "/savecontact", "/whatsapp")):
            try:
                from app_brain import app_brain
                if p_type == "CONTACT_SAVE" or lower.startswith(("/savecontact", "/contact save")):
                    name = plan.get("name", "")
                    phone = plan.get("phone", "")
                    if not name:
                        parts = raw.split()
                        if lower.startswith("/savecontact") and len(parts) >= 3:
                            name, phone = parts[1], parts[2]
                        elif lower.startswith("/contact save") and len(parts) >= 4:
                            name, phone = parts[2], parts[3]
                    if not name or not phone:
                        bridge.send_message(chat_id, "Usage: <code>/savecontact &lt;name&gt; &lt;phone&gt;</code>, Sir.")
                        return
                    ok, msg = app_brain.save_contact(name, phone)
                    bridge.send_message(chat_id, f"📇 <b>Contact Saved:</b> {html.escape(msg)}")
                    return
                elif p_type == "CONTACT_LIST" or lower in ("/contacts", "/contact list"):
                    contacts = app_brain.list_contacts()
                    if contacts:
                        lines = ["📇 <b>Saved Contacts:</b>"]
                        for k, v in contacts.items():
                            lines.append(f"• <b>{html.escape(k.title())}</b>: <code>{html.escape(v)}</code>")
                        bridge.send_message(chat_id, "\n".join(lines))
                    else:
                        bridge.send_message(chat_id, "📇 <i>No contacts saved yet, Sir. Use /savecontact <name> <phone>.</i>")
                    return
                elif p_type == "WHATSAPP_SEND" or lower.startswith("/whatsapp"):
                    contact = plan.get("contact", "")
                    message = plan.get("message", "")
                    if not contact and lower.startswith("/whatsapp"):
                        parts = raw.split(maxsplit=2)
                        if len(parts) >= 3:
                            contact, message = parts[1], parts[2]
                    if not contact or not message:
                        bridge.send_message(chat_id, "Usage: <code>/whatsapp &lt;contact&gt; &lt;message&gt;</code>, Sir.")
                        return
                    ok, msg = app_brain.send_whatsapp(contact, message)
                    bridge.send_message(chat_id, f"💬 <b>WhatsApp:</b> {html.escape(msg)}")
                    return
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Contacts error: {html.escape(str(e)[:40])}")
            return

        # 🎵 Friday Interactive Music Player Mode
        if p_type == "FRIDAY_MUSIC_MODE" or lower in ("/music", "/musicmode", "music mode"):
            if hasattr(bridge, "island_app") and bridge.island_app and hasattr(bridge.island_app, "open_music_player_mode"):
                bridge.island_app.after(0, lambda: bridge.island_app.open_music_player_mode(spoken_reply="Music mode activated from Telegram, Sir."))
                bridge.send_message(chat_id, "🎵 <b>Friday Music Player Mode Activated on Desktop, Sir.</b>\nExpanded player with dancing equalizer and controls is visible on your screen.")
            else:
                bridge.send_message(chat_id, "🎵 <b>Music Mode Activated, Sir.</b>")
            return

        if p_type == "FRIDAY_EXIT_MUSIC_MODE" or lower in ("/exitmusic", "/closemusic", "exit music mode"):
            if hasattr(bridge, "island_app") and bridge.island_app and hasattr(bridge.island_app, "exit_music_mode"):
                bridge.island_app.after(0, bridge.island_app.exit_music_mode)
                bridge.send_message(chat_id, "🎵 <b>Exited Music Player Mode on Desktop, Sir.</b>")
            else:
                bridge.send_message(chat_id, "🎵 <b>Exited Music Mode, Sir.</b>")
            return

        # 🙈 Friday Dynamic Island Visibility
        if p_type == "WINDOW_STATE":
            try:
                from window_automator import set_window_state
                act = plan.get("action", "minimize")
                tgt = plan.get("target", "")
                ok, msg = set_window_state(act, tgt)
                icon = ("🗖" if act == "maximize" else "🗕") if ok else "⚠️"
                bridge.send_message(chat_id, f"{icon} <b>Window {act.title()}:</b> {html.escape(msg)}")
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Window control error: {html.escape(str(e)[:40])}")
            return

        if p_type == "FRIDAY_HIDE" or lower in ("/hide", "hide friday", "hide island", "hide"):
            if hasattr(bridge, "island_app") and bridge.island_app and hasattr(bridge.island_app, "_update_visibility"):
                bridge.island_app.is_manually_hidden = True
                bridge.island_app.after(0, bridge.island_app._update_visibility)
                bridge.send_message(chat_id, "🙈 <b>Friday Dynamic Island is now hidden on your desktop, Sir.</b>\nUse <code>/show</code> to reveal it anytime.")
            else:
                bridge.send_message(chat_id, "🙈 <b>Friday Hidden, Sir.</b>")
            return

        if p_type == "FRIDAY_SHOW" or lower in ("/show", "show friday", "show island", "show"):
            if hasattr(bridge, "island_app") and bridge.island_app and hasattr(bridge.island_app, "_update_visibility"):
                bridge.island_app.is_manually_hidden = False
                bridge.island_app.after(0, bridge.island_app._update_visibility)
                bridge.send_message(chat_id, "✨ <b>Friday Dynamic Island is now restored on your desktop, Sir.</b>")
            else:
                bridge.send_message(chat_id, "✨ <b>Friday Restored, Sir.</b>")
            return

        # 📐 Desktop Window Layouts
        if p_type == "WINDOW_LAYOUT" or lower.startswith("/layout") or lower in ("/coding", "/tile", "/focuswin"):
            try:
                from window_automator import arrange_coding_layout, tile_split_50_50, focus_active_window
                l_type = plan.get("layout_type", "") if p_type == "WINDOW_LAYOUT" else ""
                if not l_type:
                    if "tile" in lower or lower == "/tile":
                        l_type = "tile"
                    elif "focus" in lower or lower == "/focuswin":
                        l_type = "focus"
                    else:
                        l_type = "coding"

                if l_type == "coding":
                    count = arrange_coding_layout()
                    bridge.send_message(chat_id, f"📐 <b>Coding Layout Applied:</b> Arranged {count} windows (IDE 55% Left & Browser 45% Right), Sir.")
                elif l_type == "tile":
                    count = tile_split_50_50()
                    bridge.send_message(chat_id, f"📐 <b>Tile Split Applied:</b> Arranged {count} windows side-by-side (50/50), Sir.")
                elif l_type == "focus":
                    count = focus_active_window()
                    bridge.send_message(chat_id, f"🎯 <b>Focus Mode Applied:</b> Minimized {count} background windows, Sir.")
                else:
                    bridge.send_message(chat_id, "Usage: <code>/layout coding</code>, <code>/layout tile</code>, or <code>/layout focus</code>, Sir.")
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Layout error: {html.escape(str(e)[:40])}")
            return

        # 🖱️ Remote Virtual Mouse & Trackpad
        if (
            p_type in ("VIRTUAL_MOUSE_CONTROL", "FRIDAY_GHOST_CURSOR")
            or lower in ("/mouse", "mouse", "/trackpad", "trackpad", "/virtualmouse", "virtual mouse")
            or lower.startswith(("/mouse", "/trackpad"))
        ):
            try:
                from ghost_cursor import ghost_cursor
                parts = lower.split()
                if len(parts) >= 2 and parts[1] in ("screen", "vscreen", "live", "view"):
                    send_live_virtual_screen(bridge, chat_id, zoom=False)
                    return
                elif len(parts) >= 2 and parts[1] in ("zoom", "loupe"):
                    send_live_virtual_screen(bridge, chat_id, zoom=True)
                    return
                elif len(parts) >= 3 and parts[1].isdigit() and parts[2].isdigit():
                    tx, ty = int(parts[1]), int(parts[2])
                    ok, msg = ghost_cursor.move_to(tx, ty, smooth=True)
                    bridge.send_message(chat_id, f"🖱️ <b>Virtual Mouse:</b> {html.escape(msg)}")
                    return
                elif len(parts) == 2 and parts[1] == "click":
                    ok, msg = ghost_cursor.click()
                    bridge.send_message(chat_id, f"🖱️ <b>Virtual Mouse:</b> {html.escape(msg)}")
                    return
                elif len(parts) == 2 and parts[1] in ("rightclick", "right"):
                    ok, msg = ghost_cursor.right_click()
                    bridge.send_message(chat_id, f"🖱️ <b>Virtual Mouse:</b> {html.escape(msg)}")
                    return
                elif len(parts) == 2 and parts[1] in ("doubleclick", "double"):
                    ok, msg = ghost_cursor.double_click()
                    bridge.send_message(chat_id, f"🖱️ <b>Virtual Mouse:</b> {html.escape(msg)}")
                    return
                send_mouse_trackpad_menu(bridge, chat_id)
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Virtual mouse error: {html.escape(str(e)[:40])}")
            return

        # 🗣️ Friday Voice Volume Control
        if p_type == "FRIDAY_SET_VOICE_VOLUME" or lower.startswith(("/voicevol", "/voice_volume", "/vvol")):
            try:
                vol_val = None
                if p_type == "FRIDAY_SET_VOICE_VOLUME" and "volume" in plan:
                    vol_val = plan.get("volume")
                else:
                    nums = re.findall(r"\d+", lower)
                    if nums:
                        vol_val = int(nums[0])
                if vol_val is not None:
                    vol_val = max(0, min(100, int(vol_val)))
                    try:
                        from tts_engine import tts_engine
                        tts_engine.set_volume(vol_val)
                    except Exception:
                        pass
                    try:
                        from config import load_config, save_config
                        cfg = load_config()
                        cfg["voice_volume"] = vol_val
                        save_config(cfg)
                    except Exception:
                        pass
                    if hasattr(bridge, "island_app") and bridge.island_app:
                        try:
                            bridge.island_app.voice_volume = vol_val
                        except Exception:
                            pass
                    filled = int(round(vol_val / 10))
                    bar = "█" * filled + "░" * (10 - filled)
                    bridge.send_message(
                        chat_id,
                        f"🗣️ <b>Friday Voice Volume Adjusted</b>\n\n"
                        f"Level: <b>{vol_val}%</b> <code>[{bar}]</code>\n"
                        f"Speech volume updated on workstation, Sir."
                    )
                    return
                send_voice_volume_menu(bridge, chat_id)
            except Exception as e:
                bridge.send_message(chat_id, f"⚠️ Voice volume error: {html.escape(str(e)[:40])}")
            return

        # 🛡️ Security Permissions Matrix & Controls
        if p_type == "PERMISSIONS_MATRIX" or lower in ("/perms", "/permissions", "permissions"):
            send_permissions_summary_menu(bridge, chat_id)
            return

        # 👤 Biometric FaceID & Session Lock
        if p_type in ("FRIDAY_FACE_UNLOCK", "FRIDAY_LOCK_SESSION") or lower in ("/facestatus", "/facelock", "/biometrics"):
            if p_type == "FRIDAY_LOCK_SESSION" or lower == "/facelock":
                try:
                    from pin_security import pin_security
                    pin_security.lock()
                    bridge.send_message(chat_id, "🔒 <b>Friday Session Locked:</b> Desktop biometrics & PIN authentication now required, Sir.")
                except Exception as e:
                    bridge.send_message(chat_id, f"⚠️ Session lock error: {html.escape(str(e)[:40])}")
                return
            send_facelock_menu(bridge, chat_id)
            return

        # 📤 Remote File Transmission to Phone (Any Format)
        if p_type == "FILE_SEND" or lower.startswith(("/send ", "/sendfile ", "/senddoc ")):
            fname = plan.get("filename")
            folder = plan.get("folder")
            if not fname:
                body = re.sub(r"^/(?:send|sendfile|senddoc)\s+", "", raw, flags=re.IGNORECASE).strip()
                if " from " in body.lower():
                    parts = re.split(r"\s+from\s+", body, flags=re.IGNORECASE, maxsplit=1)
                    fname = parts[0].strip().strip("'\"")
                    folder = parts[1].strip().strip("'\"")
                else:
                    fname = body.strip().strip("'\"")

            from file_transfer import file_transfer
            file_transfer.register_bridge(bridge)
            file_transfer.send_file_to_telegram(
                user_id=str(chat_id),
                chat_id=str(chat_id),
                filename_or_path=fname,
                folder_hint=folder,
                on_reply=lambda t: bridge.send_message(chat_id, t, parse_mode="HTML")
            )
            return

        # Fall through to original implementation
        return orig_execute_plan_direct(chat_id, plan, raw)

    bridge._execute_plan_direct = extended_execute_plan_direct

    # ---------------- 2b. Hook _handle_callback_query for Interactive Menus ----------------
    orig_handle_callback_query = getattr(bridge, "_handle_callback_query", None)

    def extended_handle_callback_query(cb: dict):
        cb_id = cb.get("id")
        cb_data = cb.get("data", "")
        from_user = cb.get("from", {})
        from_id = str(from_user.get("id", ""))
        msg = cb.get("message", {})
        chat_id = msg.get("chat", {}).get("id")
        message_id = msg.get("message_id")

        if bridge.allowed_user_id and from_id != bridge.allowed_user_id:
            return

        if handle_extension_callback(bridge, cb):
            return

        def _ans(toast_text: str = "", alert: bool = False):
            if cb_id and hasattr(bridge, "answer_callback_query"):
                try:
                    bridge.answer_callback_query(cb_id, text=toast_text, show_alert=alert)
                except Exception:
                    pass

        # 🖱️ Remote Virtual Mouse Callbacks: act:mouse:...
        if cb_data.startswith("act:mouse:"):
            try:
                from ghost_cursor import ghost_cursor
                parts = cb_data.split(":")
                # act:mouse:rel:<dx>:<dy>:<step>
                if len(parts) >= 6 and parts[2] == "rel":
                    dx = int(parts[3])
                    dy = int(parts[4])
                    step = int(parts[5])
                    ghost_cursor.move_relative(dx, dy)
                    cx, cy = ghost_cursor.get_position()
                    _ans(f"Moved to ({cx}, {cy})")
                    send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                    return
                # act:mouse:vrel:<dx>:<dy>:<step>:<zoom> (Live Screen Visual Move)
                elif len(parts) >= 6 and parts[2] == "vrel":
                    dx = int(parts[3])
                    dy = int(parts[4])
                    step = int(parts[5])
                    zoom_flag = bool(int(parts[6])) if len(parts) >= 7 else False
                    ghost_cursor.move_relative(dx, dy)
                    cx, cy = ghost_cursor.get_position()
                    _ans(f"Target: ({cx}, {cy})")
                    send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                    return
                # act:mouse:click:<type>:<step>
                elif len(parts) >= 5 and parts[2] == "click":
                    ctype = parts[3]
                    step = int(parts[4])
                    ghost_cursor.click(click_type=ctype)
                    _ans(f"✨ {ctype.title()} click!")
                    send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                    return
                # act:mouse:vclick:<type>:<step>:<zoom> (Live Screen Visual Click)
                elif len(parts) >= 5 and parts[2] == "vclick":
                    ctype = parts[3]
                    step = int(parts[4])
                    zoom_flag = bool(int(parts[5])) if len(parts) >= 6 else False
                    ghost_cursor.click(click_type=ctype)
                    cx, cy = ghost_cursor.get_position()
                    _ans(f"✨ {ctype.title()} click at ({cx}, {cy})!")
                    send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                    return
                # act:mouse:scroll:<delta>:<step>
                elif len(parts) >= 5 and parts[2] == "scroll":
                    delta = int(parts[3])
                    step = int(parts[4])
                    ghost_cursor.scroll(delta)
                    act_name = "up" if delta > 0 else "down"
                    _ans(f"Scrolled {act_name}!")
                    send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                    return
                # act:mouse:vscroll:<delta>:<step>:<zoom> (Live Screen Visual Scroll)
                elif len(parts) >= 5 and parts[2] == "vscroll":
                    delta = int(parts[3])
                    step = int(parts[4])
                    zoom_flag = bool(int(parts[5])) if len(parts) >= 6 else False
                    ghost_cursor.scroll(delta)
                    act_name = "up" if delta > 0 else "down"
                    _ans(f"Scrolled {act_name}!")
                    send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                    return
                # act:mouse:center:<step>
                elif len(parts) >= 4 and parts[2] == "center":
                    step = int(parts[3])
                    sw, sh = ghost_cursor.get_screen_size()
                    ghost_cursor.move_to(sw // 2, sh // 2, smooth=True)
                    _ans("Centered on screen!")
                    send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                    return
                # act:mouse:vcenter:<step>:<zoom> (Live Screen Visual Center)
                elif len(parts) >= 4 and parts[2] == "vcenter":
                    step = int(parts[3])
                    zoom_flag = bool(int(parts[4])) if len(parts) >= 5 else False
                    sw, sh = ghost_cursor.get_screen_size()
                    ghost_cursor.move_to(sw // 2, sh // 2, smooth=True)
                    _ans("Centered on screen!")
                    send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                    return
                # act:mouse:vjump:<zone>:<step>:<zoom> (Direct Quadrant Jump)
                elif len(parts) >= 4 and parts[2] == "vjump":
                    zone = parts[3]
                    step = int(parts[4]) if len(parts) >= 5 else 25
                    zoom_flag = bool(int(parts[5])) if len(parts) >= 6 else False
                    sw, sh = ghost_cursor.get_screen_size()
                    if zone == "topleft":
                        ghost_cursor.move_to(120, 100, smooth=True)
                        _ans("Jumped to Top-Left")
                    elif zone == "topright":
                        ghost_cursor.move_to(sw - 120, 100, smooth=True)
                        _ans("Jumped to Top-Right")
                    elif zone == "start":
                        ghost_cursor.move_to(35, sh - 30, smooth=True)
                        _ans("Jumped to Start Menu")
                    elif zone == "tray":
                        ghost_cursor.move_to(sw - 100, sh - 30, smooth=True)
                        _ans("Jumped to System Tray")
                    elif zone == "center":
                        ghost_cursor.move_to(sw // 2, sh // 2, smooth=True)
                        _ans("Centered on screen")
                    send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                    return
                # act:mouse:vdrag:<step>:<zoom> (Hold / Release Drag)
                elif len(parts) >= 3 and parts[2] == "vdrag":
                    step = int(parts[3]) if len(parts) >= 4 else 25
                    zoom_flag = bool(int(parts[4])) if len(parts) >= 5 else False
                    global _is_dragging
                    _is_dragging = not _is_dragging
                    try:
                        import pyautogui
                        if _is_dragging:
                            pyautogui.mouseDown()
                            _ans("Drag ON: Mouse button held down")
                        else:
                            pyautogui.mouseUp()
                            _ans("Drag OFF: Mouse button released")
                    except Exception as e:
                        _ans(f"Drag error: {str(e)[:25]}")
                    send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=step, message_id=message_id)
                    return
                # act:mouse:vscreen:<step>
                elif len(parts) >= 3 and parts[2] == "vscreen":
                    step = int(parts[3]) if len(parts) >= 4 else 25
                    _ans("📸 Capturing live virtual screen...")
                    send_live_virtual_screen(bridge, chat_id, zoom=False, step=step)
                    return
                # act:mouse:zoom:<step>
                elif len(parts) >= 3 and parts[2] == "zoom":
                    step = int(parts[3]) if len(parts) >= 4 else 25
                    _ans("🔍 Magnifying cursor area...")
                    send_live_virtual_screen(bridge, chat_id, zoom=True, step=step)
                    return
                # act:mouse:cyclestep:<current_step>
                elif len(parts) >= 4 and parts[2] == "cyclestep":
                    cur_s = int(parts[3])
                    step_cycle = {10: 25, 25: 50, 50: 75, 75: 150, 150: 300, 300: 10}
                    next_s = step_cycle.get(cur_s, 150 if cur_s == 75 else 25)
                    _ans(f"Step delta set to {next_s}px")
                    send_mouse_trackpad_menu(bridge, chat_id, step=next_s, message_id=message_id)
                    return
                # act:mouse:vcyclestep:<current_step>:<zoom> (Live Screen Step Cycle)
                elif len(parts) >= 4 and parts[2] == "vcyclestep":
                    cur_s = int(parts[3])
                    zoom_flag = bool(int(parts[4])) if len(parts) >= 5 else False
                    step_cycle = {10: 25, 25: 50, 50: 100, 100: 250, 250: 10}
                    next_s = step_cycle.get(cur_s, 25)
                    _ans(f"Step delta set to {next_s}px")
                    send_live_virtual_screen(bridge, chat_id, zoom=zoom_flag, step=next_s, message_id=message_id)
                    return
                # act:mouse:togglegcur:<step>
                elif len(parts) >= 4 and parts[2] == "togglegcur":
                    step = int(parts[3])
                    new_val = not ghost_cursor.is_enabled()
                    ghost_cursor.set_enabled(new_val)
                    _ans(f"Ghost Cursor {'Enabled' if new_val else 'Disabled'}")
                    send_mouse_trackpad_menu(bridge, chat_id, step=step, message_id=message_id)
                    return
            except Exception as e:
                _ans(f"Mouse error: {str(e)[:30]}")
            return

        # 🔊 Voice Volume Callbacks: act:vvol:...
        if cb_data.startswith("act:vvol:"):
            try:
                parts = cb_data.split(":")
                if len(parts) >= 4 and parts[2] == "set":
                    vol = max(0, min(100, int(parts[3])))
                    try:
                        from tts_engine import tts_engine
                        tts_engine.set_volume(vol)
                    except Exception:
                        pass
                    try:
                        from config import load_config, save_config
                        cfg = load_config()
                        cfg["voice_volume"] = vol
                        save_config(cfg)
                    except Exception:
                        pass
                    if hasattr(bridge, "island_app") and bridge.island_app:
                        try:
                            bridge.island_app.voice_volume = vol
                        except Exception:
                            pass
                    _ans(f"Voice volume set to {vol}%")
                    send_voice_volume_menu(bridge, chat_id, message_id=message_id)
                    return
                elif len(parts) >= 3 and parts[2] == "test":
                    _ans("Speaking volume test phrase...")
                    try:
                        from tts_engine import tts_engine
                        cur_v = tts_engine.get_volume()
                        tts_engine.speak(f"Testing Friday voice volume at {cur_v} percent, Sir.", force=True)
                    except Exception:
                        pass
                    return
            except Exception as e:
                _ans(f"Volume error: {str(e)[:30]}")
            return

        # 🛡️ Permissions Callbacks: act:perm:...
        if cb_data.startswith("act:perm:"):
            try:
                from permissions import get_user_permissions, set_user_permission, DEFAULT_PERMISSIONS
                parts = cb_data.split(":")
                if len(parts) >= 4 and parts[2] == "preset":
                    preset = parts[3]
                    if preset == "grant_all":
                        for k in DEFAULT_PERMISSIONS:
                            set_user_permission(k, True)
                        _ans("All permissions granted, Sir.")
                    elif preset == "strict":
                        for k in DEFAULT_PERMISSIONS:
                            set_user_permission(k, False)
                        _ans("Strict Read-Only mode activated, Sir.")
                    send_permissions_summary_menu(bridge, chat_id, message_id=message_id)
                    return
                elif len(parts) >= 4 and parts[2] == "toggle":
                    pkey = parts[3]
                    cur = get_user_permissions().get(pkey, True)
                    set_user_permission(pkey, not cur)
                    _ans(f"{pkey}: {'Enabled' if not cur else 'Disabled'}")
                    send_permissions_summary_menu(bridge, chat_id, message_id=message_id)
                    return
                elif len(parts) >= 3 and parts[2] == "refresh":
                    _ans("Permissions refreshed")
                    send_permissions_summary_menu(bridge, chat_id, message_id=message_id)
                    return
            except Exception as e:
                _ans(f"Permissions error: {str(e)[:30]}")
            return

        # 👤 Biometrics Face Lock Callbacks: act:face:...
        if cb_data.startswith("act:face:"):
            try:
                parts = cb_data.split(":")
                if len(parts) >= 3 and parts[2] == "lock":
                    from pin_security import pin_security
                    pin_security.lock()
                    _ans("Friday session locked, Sir.")
                    send_facelock_menu(bridge, chat_id, message_id=message_id)
                    return
                elif len(parts) >= 3 and parts[2] == "refresh":
                    _ans("Face security refreshed")
                    send_facelock_menu(bridge, chat_id, message_id=message_id)
                    return
            except Exception as e:
                _ans(f"Biometrics error: {str(e)[:30]}")
            return

        if orig_handle_callback_query:
            return orig_handle_callback_query(cb)

    bridge._handle_callback_query = extended_handle_callback_query

    # ---------------- 3. Hook _send_command_dashboard for Quick-Tap Buttons ----------------
    orig_send_command_dashboard = bridge._send_command_dashboard

    def extended_send_command_dashboard(chat_id: Any):
        text = (
            "🤖 <b>Friday Command Dashboard</b>\n"
            "<i>Tap any quick button below or type any command:</i>\n\n"
            "🚀 <b>App Launcher:</b> <code>/launch</code>, <code>/launch &lt;app&gt;</code>, <code>/apps</code>, <code>/closeall</code>\n"
            "🔋 <b>Hardware & Status:</b> <code>/battery</code>, <code>/volume</code>, <code>/mute</code>, <code>/status</code>, <code>/location</code>\n"
            "🖱️ <b>Control & Security:</b> <code>/mouse</code>, <code>/trackpad</code>, <code>/permissions</code>, <code>/voicevol</code>, <code>/facestatus</code>\n"
            "🖥️ <b>Screen & Perception:</b> <code>/screen</code>, <code>/vision</code>, <code>/readscreen</code>, <code>/click</code>, <code>/scroll</code>\n"
            "🎵 <b>Media & Controls:</b> <code>/music</code>, <code>/exitmusic</code>, <code>/play</code>, <code>/lock</code>, <code>/timer</code>, <code>/stop</code>\n"
            "📇 <b>Communication & Brain:</b> <code>/contacts</code>, <code>/whatsapp</code>, <code>/hide</code>, <code>/show</code>, <code>/layout</code>\n"
            "📁 <b>Files & Clipboard:</b> <code>/find</code>, <code>/findin</code>, <code>/get</code>, <code>/clip</code>, <code>/inbox</code>\n"
            "⚡ <b>Routines & AI:</b> <code>/prompt</code>, <code>/routines</code>, <code>/tasks</code>, <code>/diag</code>, <code>/memory</code>"
        )
        kb = {
            "inline_keyboard": [
                [
                    {"text": "🚀 Launch App", "callback_data": "act:cmd:launch"},
                    {"text": "✨ Summon Friday", "callback_data": "act:cmd:launch friday"}
                ],
                [
                    {"text": "🔋 Battery", "callback_data": "act:cmd:battery"},
                    {"text": "🔊 Volume", "callback_data": "act:cmd:volume"},
                    {"text": "🎵 Music Mode", "callback_data": "act:cmd:music"}
                ],
                [
                    {"text": "🖥️ Live Screen", "callback_data": "act:cmd:stream"},
                    {"text": "🖱️ Live Virtual Mouse", "callback_data": "act:cmd:mouse"},
                    {"text": "🛡️ Permissions", "callback_data": "act:cmd:permissions"}
                ],
                [
                    {"text": "🗣️ Voice Volume", "callback_data": "act:cmd:voicevol"},
                    {"text": "👤 Face Lock", "callback_data": "act:cmd:facestatus"}
                ],
                [
                    {"text": "🖥️ Screenshot", "callback_data": "act:cmd:screen"},
                    {"text": "👁️ Screen Vision", "callback_data": "act:cmd:vision"},
                    {"text": "📖 Read Screen", "callback_data": "act:cmd:readscreen"}
                ],
                [
                    {"text": "📍 Location", "callback_data": "act:cmd:location"},
                    {"text": "📇 Contacts", "callback_data": "act:cmd:contacts"},
                    {"text": "📋 Clipboard", "callback_data": "act:cmd:clip"}
                ],
                [
                    {"text": "📋 Tasks", "callback_data": "act:cmd:tasks"},
                    {"text": "🩺 Diagnostics", "callback_data": "act:cmd:diag"},
                    {"text": "🎯 Focus App", "callback_data": "act:cmd:focus"}
                ],
                [
                    {"text": "🔍 Search Files", "callback_data": "act:cmd:find_prompt"},
                    {"text": "🧠 Memory Bank", "callback_data": "act:cmd:memory"},
                    {"text": "📥 Inbox", "callback_data": "act:cmd:inbox"}
                ],
                [
                    {"text": "🔒 Lock PC", "callback_data": "act:cmd:lock"},
                    {"text": "⏱️ Timer 25m", "callback_data": "act:cmd:timer 25m"},
                    {"text": "⏹️ Stop All", "callback_data": "act:cmd:stop"}
                ],
                [
                    {"text": "⚡ Routines", "callback_data": "act:cmd:routines"},
                    {"text": "🧹 Clear Cache", "callback_data": "act:cmd:clearcache"},
                    {"text": "💾 Cache Info", "callback_data": "act:cmd:cache"}
                ],
                [
                    {"text": "🙈 Hide Notch", "callback_data": "act:cmd:hide"},
                    {"text": "✨ Show Notch", "callback_data": "act:cmd:show"}
                ],
                [
                    {"text": "📖 Complete Command Manual & Guide", "callback_data": "act:cmd:help_full"}
                ]
            ]
        }
        bridge.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")

    bridge._send_command_dashboard = extended_send_command_dashboard

    # ---------------- 4. Hook _send_help_menu for Full Command Reference ----------------
    orig_send_help_menu = bridge._send_help_menu

    def extended_send_help_menu(chat_id: Any):
        help_text = (
            "🤖 <b>Friday Remote Gateway Command Reference</b>\n\n"
            "<b>🚀 Application Launching & Desktop Control</b>\n"
            "• <code>/launch</code> — Open interactive desktop app launcher with 1-tap buttons.\n"
            "• <code>/launch &lt;app&gt;</code> — Remotely launch any app, tool, or website (e.g. Chrome, Notepad, VS Code).\n"
            "• <code>/launch friday</code> — Summon and expand Friday Dynamic Island on your desktop.\n"
            "• <code>/closeall</code> — Close all open desktop application windows.\n\n"
            "<b>🖱️ Virtual Mouse & Remote Trackpad</b>\n"
            "• <code>/mouse</code> or <code>/trackpad</code> — Interactive mobile trackpad with fine precision steps (10-300px).\n"
            "• <code>/vscreen</code> — Live Virtual Screen with cursor crosshair targeting & 2.5x Loupe magnifier.\n"
            "• <code>/mouse &lt;x&gt; &lt;y&gt;</code> — Remotely glide cursor to specific screen coordinates.\n"
            "• <code>/mouse click</code>, <code>/mouse right</code>, <code>/mouse double</code> — Trigger mouse clicks.\n\n"
            "<b>🗣️ Friday Voice Volume Management</b>\n"
            "• <code>/voicevol</code> — Open vocal volume controls and presets (0%, 30%, 60%, 85%, 100%).\n"
            "• <code>/voicevol &lt;0-100&gt;</code> — Adjust speech volume directly from phone.\n\n"
            "<b>🛡️ Security & Permissions Hub</b>\n"
            "• <code>/permissions</code> or <code>/perms</code> — Inspect and toggle allowed action permissions (typing, WhatsApp, launch, etc.).\n\n"
            "<b>👤 Biometric Face Lock & Security</b>\n"
            "• <code>/facestatus</code> or <code>/facelock</code> — Inspect FaceID security status, enrolled profiles, and lock session.\n\n"
            "<b>🔋 Battery & System Power</b>\n"
            "• <code>/battery</code> — Workstation battery percent, telemetry & power state.\n"
            "• <code>/battery_protect [on|off]</code> — Smart 95% battery charging cutoff protection.\n"
            "• <code>/status</code> — Desktop status, foreground application & clock time.\n"
            "• <code>/lock</code> — Instantly lock your Windows workstation.\n"
            "• <code>/sleep</code> — Put PC into low-power sleep mode.\n"
            "• <code>/stop</code> — Cancel all running operations and pending approvals.\n\n"
            "<b>🔊 Audio & Sound Control</b>\n"
            "• <code>/volume [0-100]</code> — Query or adjust master system volume.\n"
            "• <code>/mute</code> — Instantly mute system audio.\n"
            "• <code>/unmute</code> — Restore system audio.\n\n"
            "<b>🎵 Music & Media Player</b>\n"
            "• <code>/music</code> — Activate interactive desktop music player with dancing equalizer.\n"
            "• <code>/exitmusic</code> — Close music player and return to compact island.\n"
            "• <code>/play &lt;query&gt;</code> — Play track or artist on Spotify.\n"
            "• <code>/pause</code>, <code>/resume</code>, <code>/next</code>, <code>/prev</code> — Media controls.\n\n"
            "<b>👁️ Vision, OCR & Screen Perception</b>\n"
            "• <code>/screen</code> — High-resolution multi-monitor desktop screenshot.\n"
            "• <code>/vision [query]</code> — Ask AI to inspect, explain, or diagnose your screen.\n"
            "• <code>/readscreen</code> — Extract and read all visible text via native OCR.\n"
            "• <code>/click &lt;target&gt;</code> — Click any button, link, or word on screen.\n"
            "• <code>/scroll [up|down|top|bottom]</code> — Navigate pages and documents.\n\n"
            "<b>📍 Location & Proximity Intelligence</b>\n"
            "• <code>/location</code> — Current coordinates and reverse geocoded address.\n"
            "• <code>/near &lt;category&gt;</code> — Find nearby medicals, hospitals, restaurants, etc.\n"
            "• <code>/location live</code> — Check live continuous GPS status.\n"
            "• <code>/location stop</code> — Stop active live tracking.\n\n"
            "<b>📇 Contacts & WhatsApp Messaging</b>\n"
            "• <code>/contacts</code> — List saved phonebook contacts.\n"
            "• <code>/savecontact &lt;name&gt; &lt;phone&gt;</code> — Store a contact in Friday's memory.\n"
            "• <code>/whatsapp &lt;contact&gt; &lt;msg&gt;</code> — Dispatch WhatsApp message.\n\n"
            "<b>📐 Window & Island Display</b>\n"
            "• <code>/layout coding</code> — Arrange IDE (55% Left) & Browser (45% Right).\n"
            "• <code>/layout tile</code> — Snap active windows 50/50 side-by-side.\n"
            "• <code>/layout focus</code> — Minimize background windows to focus.\n"
            "• <code>/hide</code> — Conceal dynamic island notch completely.\n"
            "• <code>/show</code> — Reveal and restore dynamic island notch.\n\n"
            "<b>📁 Files & Clipboard</b>\n"
            "• <code>/find &lt;name&gt;</code> — Search files by name with 1-tap download buttons.\n"
            "• <code>/findin &lt;text&gt;</code> — Search inside TXT, PDF, Word, MD documents.\n"
            "• <code>/get &lt;name&gt;</code> — Download file directly to your phone.\n"
            "• <code>/inbox</code> — List files received from your mobile device.\n"
            "• <code>/clip [search|copy|pin|delete|clear]</code> — Manage clipboard history.\n"
            "• <code>/setclip &lt;text&gt;</code> — Set workstation clipboard remotely.\n\n"
            "<b>🧹 Cache & Storage Maintenance</b>\n"
            "• <code>/clearcache</code> — Wipe all temporary screenshots, voice clips, logs & past orders.\n"
            "• <code>/cache</code> — View Friday cache size, item count & category breakdown.\n\n"
            "<b>⏱️ Tasks, Timers & AI Agent</b>\n"
            "• <code>/timer &lt;duration&gt;</code> — Start focus timer (e.g. 25m, 1h 30m, 45s).\n"
            "• <code>/timer cancel</code> — Stop active timer.\n"
            "• <code>/prompt &lt;instruction&gt;</code> — Inject instruction into Google Antigravity.\n"
            "• <code>/type &lt;text&gt;</code> — Type text directly into active desktop window.\n"
            "• <code>/note &lt;text&gt;</code> — Append quick note to Quick_Notes.txt.\n"
            "• <code>/tasks</code> — View running and queued tasks.\n"
            "• <code>/diag</code> — Run component self-check diagnostics.\n\n"
            "<b>🔐 Security & PIN Approvals</b>\n"
            "• <code>/setpin &lt;pin&gt;</code> — Create secure 6-32 char PIN.\n"
            "• <code>/changepin &lt;old&gt; &lt;new&gt;</code> — Change existing security PIN.\n"
            "• <code>/lockbot</code> — Immediately lock session PIN authorization.\n"
            "• <code>/audit [n]</code> — Review recent cryptographic audit records.\n\n"
            "<i>I remain entirely at your service, Sir.</i>"
        )
        bridge.send_message(chat_id, help_text)

    bridge._send_help_menu = extended_send_help_menu
