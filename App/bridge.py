"""
Antigravity Active Bridge (Dynamic Port CDP & Resilient Injection)
Submits prompts directly into Antigravity's active chat canvas via Chrome DevTools Protocol (CDP)
completely in the background. Antigravity NEVER opens, NEVER steals focus, and NEVER interrupts your work!
Dynamically detects Antigravity's ephemeral DevTools port on every call.
"""
import time
import json
import os
import subprocess
import urllib.request
import asyncio

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PROMPTS_LOG = os.path.join(BASE_DIR, "pending_prompts.jsonl")

# Cached port to avoid scanning unless invalid
_CACHED_DEVTOOLS_PORT = None

def _log_prompt(prompt_text: str):
    try:
        entry = {
            "timestamp": time.time(),
            "date": time.strftime("%Y-%m-%d %H:%M:%S"),
            "prompt": prompt_text
        }
        with open(PROMPTS_LOG, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")
    except Exception:
        pass

def get_devtools_port(force_refresh=False) -> int | None:
    """
    Dynamically discovers Antigravity's active Chrome DevTools Protocol port.
    Reads DevToolsActivePort created by Electron/Chromium, or probes local netstat ports.
    """
    global _CACHED_DEVTOOLS_PORT
    if not force_refresh and _CACHED_DEVTOOLS_PORT:
        try:
            req = urllib.request.urlopen(f"http://127.0.0.1:{_CACHED_DEVTOOLS_PORT}/json/version", timeout=0.8)
            if req.status == 200:
                return _CACHED_DEVTOOLS_PORT
        except Exception:
            _CACHED_DEVTOOLS_PORT = None

    # 1. Primary: Read DevToolsActivePort from standard Antigravity directories
    candidates = [
        os.path.expandvars(r'%APPDATA%\Antigravity\DevToolsActivePort'),
        os.path.expandvars(r'%LOCALAPPDATA%\Antigravity\DevToolsActivePort'),
        os.path.expandvars(r'%USERPROFILE%\AppData\Roaming\Antigravity\DevToolsActivePort'),
    ]
    for p in candidates:
        if os.path.isfile(p):
            try:
                with open(p, 'r', encoding='utf-8') as f:
                    port = int(f.readline().strip())
                    req = urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=1)
                    if req.status == 200:
                        _CACHED_DEVTOOLS_PORT = port
                        return port
            except Exception:
                pass

    # 2. Secondary: Netstat scan for Antigravity listening ports
    try:
        out = subprocess.check_output('netstat -ano | findstr 127.0.0.1 | findstr LISTENING', shell=True, text=True)
        for line in out.splitlines():
            parts = line.split()
            if len(parts) >= 2:
                addr = parts[1]
                if ':' in addr:
                    port_str = addr.split(':')[-1]
                    try:
                        port = int(port_str)
                        if port > 1024:
                            req = urllib.request.urlopen(f"http://127.0.0.1:{port}/json/version", timeout=0.4)
                            data = json.loads(req.read().decode())
                            if "Browser" in data or "Protocol-Version" in data:
                                _CACHED_DEVTOOLS_PORT = port
                                return port
                    except Exception:
                        continue
    except Exception:
        pass

    return None

def send_prompt_silently_cdp(prompt_text: str, conversation_query: str | None = None):
    """
    Direct in-memory DOM injection via CDP.
    Submits prompt into the active chat or a specified conversation tab.
    """
    try:
        import websockets
    except ImportError:
        return False, "websockets library not installed"

    port = get_devtools_port()
    if not port:
        # Try one forced refresh
        port = get_devtools_port(force_refresh=True)
    if not port:
        return False, "DevTools port not detected"

    async def _async_cdp_send():
        # 1. Discover inspectable pages
        req = urllib.request.urlopen(f"http://127.0.0.1:{port}/json/list", timeout=2)
        tabs = json.loads(req.read().decode())
        
        target = None
        # Target specific conversation if query specified
        if conversation_query:
            cq = conversation_query.lower().strip()
            target = next((t for t in tabs if t.get("type") == "page" and (cq in t.get("title", "").lower() or cq in t.get("url", "").lower())), None)

        # Pick the active chat conversation tab (/c/ URL path)
        if not target:
            target = next((t for t in tabs if t.get("type") == "page" and "/c/" in t.get("url", "")), None)
        if not target:
            target = next((t for t in tabs if t.get("type") == "page" and "Antigravity" in t.get("title", "")), None)
        if not target:
            target = next((t for t in tabs if t.get("type") == "page"), None)
        if not target:
            return False, "No Antigravity page tab found"

        ws_url = target.get("webSocketDebuggerUrl")
        if not ws_url:
            return False, "No WebSocket debugger URL available"

        async with websockets.connect(ws_url, close_timeout=4) as ws:
            escaped_prompt = json.dumps(prompt_text)
            
            # Step a: Insert text into Lexical editor and click Send button (NO audio patch!)
            js_script_a = f"""
            (async function() {{
                var el = document.querySelector('div[aria-label="Message input"][contenteditable="true"]') ||
                         document.querySelector('[data-lexical-editor="true"]') ||
                         document.querySelector('div[contenteditable="true"]');
                if (!el) return {{ success: false, reason: "input_element_not_found" }};
                
                el.focus();
                var sel = window.getSelection();
                var range = document.createRange();
                range.selectNodeContents(el);
                sel.removeAllRanges();
                sel.addRange(range);
                
                document.execCommand('insertText', false, {escaped_prompt});
                el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                
                await new Promise(r => setTimeout(r, 150));
                
                var sendBtn = document.querySelector('button[aria-label="Send message"]') ||
                              document.querySelector('button[aria-label*="Send"]') ||
                              document.querySelector('button[aria-label*="Submit"]') ||
                              (function() {{
                                  var card = document.querySelector('.surface-composer-card');
                                  if (!card) return null;
                                  var btns = card.querySelectorAll('button');
                                  return btns.length ? btns[btns.length - 1] : null;
                              }})();
                if (sendBtn && !sendBtn.disabled) {{
                    sendBtn.click();
                    for (var i = 0; i < 6; i++) {{
                        await new Promise(r => setTimeout(r, 100));
                        var remaining = el.innerText ? el.innerText.trim() : "";
                        if (remaining === "") {{
                            return {{ success: true, method: "send_button_click" }};
                        }}
                    }}
                    // Send button was clicked! Do NOT fall through to dispatching Enter key (which causes double-send)
                    el.innerText = "";
                    el.dispatchEvent(new Event('input', {{ bubbles: true }}));
                    return {{ success: true, method: "send_button_dispatched" }};
                }}
                return {{ success: false, reason: "needs_cdp_enter" }};
            }})();
            """
            
            await ws.send(json.dumps({
                "id": 1,
                "method": "Runtime.evaluate",
                "params": {"expression": js_script_a, "awaitPromise": True, "returnByValue": True}
            }))
            resp = json.loads(await ws.recv())
            val = resp.get("result", {}).get("result", {}).get("value", {})
            if val.get("success", False):
                return True, "send_button_click"

            # Step b: Synthetic dispatchEvent(Enter) failed/untrusted. Send REAL CDP key event (no focus needed)
            await ws.send(json.dumps({
                "id": 2,
                "method": "Input.dispatchKeyEvent",
                "params": {
                    "type": "keyDown",
                    "windowsVirtualKeyCode": 13,
                    "nativeVirtualKeyCode": 13,
                    "key": "Enter",
                    "code": "Enter",
                    "text": "\r",
                    "unmodifiedText": "\r"
                }
            }))
            await ws.recv()
            await ws.send(json.dumps({
                "id": 3,
                "method": "Input.dispatchKeyEvent",
                "params": {
                    "type": "keyUp",
                    "windowsVirtualKeyCode": 13,
                    "nativeVirtualKeyCode": 13,
                    "key": "Enter",
                    "code": "Enter"
                }
            }))
            await ws.recv()
            
            # Verify if cleared
            await ws.send(json.dumps({
                "id": 4,
                "method": "Runtime.evaluate",
                "params": {
                    "expression": "!(document.querySelector('div[aria-label=\"Message input\"][contenteditable=\"true\"]') || {}).innerText",
                    "returnByValue": True
                }
            }))
            verify_resp = json.loads(await ws.recv())
            is_empty = verify_resp.get("result", {}).get("result", {}).get("value", False)
            if is_empty:
                return True, "cdp_dispatch_key_event"

            return False, "editor_not_submitted"

    try:
        success, msg = asyncio.run(_async_cdp_send())
        return success, msg
    except Exception as e:
        global _CACHED_DEVTOOLS_PORT
        _CACHED_DEVTOOLS_PORT = None
        return False, str(e)

_LAST_INJECTED_PROMPT = None
_LAST_INJECTED_TIME = 0.0

def inject_prompt_to_antigravity(prompt_text: str, conversation_query: str | None = None, open_app: bool = False, fallback_hwnd=None, tk_clipboard_fn=None):
    """
    Submits prompt to Antigravity following the strict fallback hierarchy:
    a. CDP Insert + Send button click
    b. CDP Input.dispatchKeyEvent (Real Enter key)
    c. Win32 clipboard paste + Enter (ONLY if bridge_allow_focus_fallback is True)
    d. Copy to clipboard fallback, notify, return False (no retry loops)
    """
    global _LAST_INJECTED_PROMPT, _LAST_INJECTED_TIME
    prompt_text = prompt_text.strip()
    if not prompt_text:
        return False

    now = time.time()
    if _LAST_INJECTED_PROMPT == prompt_text and (now - _LAST_INJECTED_TIME < 2.5):
        # Debounce identical duplicate prompt within 2.5 seconds
        return True

    _LAST_INJECTED_PROMPT = prompt_text
    _LAST_INJECTED_TIME = now

    _log_prompt(prompt_text)

    # 1. Attempt silent submission via dynamic CDP (Steps a & b)
    cdp_ok, msg = send_prompt_silently_cdp(prompt_text, conversation_query=conversation_query)
    if cdp_ok:
        return True

    # 2. Step c: LAST RESORT Win32 focus fallback
    from config import load_config
    cfg = load_config()
    allow_focus_fallback = cfg.get("bridge_allow_focus_fallback", True)

    if allow_focus_fallback and not fallback_hwnd:
        try:
            from app_launcher import find_windows_for_app
            ag_hwnds = find_windows_for_app("antigravity", "Antigravity")
            if ag_hwnds:
                fallback_hwnd = ag_hwnds[0]
        except Exception:
            pass

    if allow_focus_fallback and fallback_hwnd:
        try:
            import ctypes
            user32 = ctypes.windll.user32
            prev_hwnd = user32.GetForegroundWindow()
            
            from clipboard_manager import get_clipboard_text, set_clipboard_text
            prev_clip = get_clipboard_text()
            
            set_clipboard_text(prompt_text)
            from app_launcher import bring_window_to_foreground
            bring_window_to_foreground(fallback_hwnd)
            time.sleep(0.15)
            
            # Send Ctrl+L to focus ScreenBot chat input, then Ctrl+V and Enter
            VK_CONTROL = 0x11
            VK_L = 0x4C
            VK_V = 0x56
            VK_RETURN = 0x0D
            KEYEVENTF_KEYUP = 0x0002

            # Open/Focus ScreenBot Chat input
            user32.keybd_event(VK_CONTROL, 0, 0, 0)
            user32.keybd_event(VK_L, 0, 0, 0)
            user32.keybd_event(VK_L, 0, KEYEVENTF_KEYUP, 0)
            user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
            time.sleep(0.12)
            
            # Paste prompt
            user32.keybd_event(VK_CONTROL, 0, 0, 0)
            user32.keybd_event(VK_V, 0, 0, 0)
            user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
            user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
            time.sleep(0.08)
            
            # Submit prompt
            user32.keybd_event(VK_RETURN, 0, 0, 0)
            user32.keybd_event(VK_RETURN, 0, KEYEVENTF_KEYUP, 0)
            time.sleep(0.1)
            
            # Restore previous clipboard & window focus if not intending to switch
            if prev_clip:
                set_clipboard_text(prev_clip)
            if prev_hwnd and prev_hwnd != fallback_hwnd and not open_app:
                user32.SetForegroundWindow(prev_hwnd)
                
            return True
        except Exception as e:
            print(f"[Bridge] Focus fallback error: {e}")

    # 3. Step d: Final failure path: copy to clipboard, return False (no loop retry)
    if tk_clipboard_fn:
        try:
            tk_clipboard_fn(prompt_text)
        except Exception:
            pass
    else:
        try:
            from clipboard_manager import set_clipboard_text
            set_clipboard_text(prompt_text)
        except Exception:
            pass

    return False
