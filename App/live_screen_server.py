"""
Live Screen & Touch Trackpad Web Server for Friday Desktop AI Agent (BruceB).
Provides real-time local network streaming and an ultra-low latency,
WebSocket-powered full-screen glass trackpad with MacBook multi-touch gestures.
Accessible directly from mobile phones over Wi-Fi or via Telegram in-app browser.
"""

import os
import sys
import io
import re
import time
import json
import shutil
import socket
import subprocess
import threading
import urllib.parse
from http.server import HTTPServer, BaseHTTPRequestHandler
from socketserver import ThreadingMixIn
from typing import Optional, Tuple
from PIL import Image, ImageDraw


class ThreadedHTTPServer(ThreadingMixIn, HTTPServer):
    daemon_threads = True
    allow_reuse_address = True

try:
    from ghost_cursor import ghost_cursor
except ImportError:
    ghost_cursor = None

try:
    from screen import _ensure_desktop_access, capture_to_memory
except ImportError:
    _ensure_desktop_access = lambda: None
    capture_to_memory = lambda format="JPEG", quality=60: None


def get_local_ip() -> str:
    """Detects local LAN IPv4 address for phone connectivity."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("8.8.8.8", 80))
        ip = s.getsockname()[0]
    except Exception:
        ip = "127.0.0.1"
    finally:
        s.close()
    return ip


def capture_stream_frame(max_width: int = 960, quality: int = 60, draw_cursor: bool = True) -> Optional[bytes]:
    """Captures desktop frame, downscales for mobile bandwidth, and draws crosshair."""
    _ensure_desktop_access()
    raw = capture_to_memory(format="JPEG", quality=quality)
    if not raw:
        return None
    try:
        img = Image.open(io.BytesIO(raw)).convert("RGB")
        orig_w, orig_h = img.size

        # Cursor position in logical screen coordinates
        cx, cy = 960, 540
        sw, sh = orig_w, orig_h
        if ghost_cursor:
            cx, cy = ghost_cursor.get_position()
            sw, sh = ghost_cursor.get_screen_size()
            if sw <= 0 or sh <= 0:
                sw, sh = orig_w, orig_h

        # Resize to mobile-friendly dimensions
        target_w = min(max_width, orig_w)
        scale = target_w / float(orig_w)
        target_h = int(orig_h * scale)
        small_img = img.resize((target_w, target_h), Image.Resampling.BILINEAR)

        if draw_cursor:
            draw = ImageDraw.Draw(small_img)
            mx = int((cx / float(sw)) * target_w)
            my = int((cy / float(sh)) * target_h)
            mx = max(0, min(target_w - 1, mx))
            my = max(0, min(target_h - 1, my))

            # Neon glowing reticle
            draw.ellipse([mx - 14, my - 14, mx + 14, my + 14], outline="#00f3ff", width=2)
            draw.ellipse([mx - 4, my - 4, mx + 4, my + 4], fill="#ff0055", outline="#ffffff", width=1)
            draw.line([mx - 24, my, mx - 8, my], fill="#00f3ff", width=2)
            draw.line([mx + 8, my, mx + 24, my], fill="#00f3ff", width=2)
            draw.line([mx, my - 24, mx, my - 8], fill="#00f3ff", width=2)
            draw.line([mx, my + 8, mx, my + 24], fill="#00f3ff", width=2)

        buf = io.BytesIO()
        small_img.save(buf, format="JPEG", quality=quality)
        return buf.getvalue()
    except Exception as e:
        print(f"[LiveScreenServer] Frame error: {e}")
        return None


INDEX_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<title>Friday Glass Trackpad</title>
<style>
  * { box-sizing: border-box; -webkit-tap-highlight-color: transparent; margin: 0; padding: 0; user-select: none; }
  body {
    background: #07070A;
    color: #F8FAFC;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI Variable", Roboto, sans-serif;
    display: flex;
    flex-direction: column;
    height: 100vh;
    height: 100dvh;
    overflow: hidden;
    touch-action: none;
  }

  /* Header Bar */
  header {
    background: rgba(14, 14, 20, 0.94);
    backdrop-filter: blur(16px);
    -webkit-backdrop-filter: blur(16px);
    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
    padding: 8px 10px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    z-index: 100;
    flex-wrap: nowrap;
  }
  .brand {
    font-weight: 700;
    color: #64D2FF;
    display: flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    white-space: nowrap;
  }
  .brand-title {
    display: none;
  }
  @media (min-width: 440px) {
    .brand-title { display: inline; }
  }
  .status-pill {
    display: flex;
    align-items: center;
    gap: 5px;
    background: rgba(48, 209, 88, 0.15);
    border: 1px solid rgba(48, 209, 88, 0.3);
    padding: 3px 8px;
    border-radius: 12px;
    font-size: 11px;
    color: #30D158;
    font-weight: 600;
  }
  .status-dot {
    width: 6px;
    height: 6px;
    border-radius: 50%;
    background: #30D158;
    box-shadow: 0 0 6px #30D158;
  }
  .top-tools {
    display: flex;
    gap: 5px;
    flex-wrap: nowrap;
  }
  .tool-btn {
    background: rgba(36, 36, 44, 0.9);
    border: 1px solid rgba(255, 255, 255, 0.12);
    color: #E2E8F0;
    padding: 6px 9px;
    border-radius: 8px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
    white-space: nowrap;
    transition: all 0.1s ease;
  }
  .tool-btn:active {
    background: #64D2FF;
    color: #07070A;
    transform: scale(0.95);
  }

  /* Main Stage Container */
  #main-stage {
    position: relative;
    flex: 1;
    width: 100%;
    display: flex;
    flex-direction: column;
    padding: 6px;
    overflow: hidden;
  }

  /* Full Screen Mode adjustments */
  body.is-fullscreen header,
  body.is-fullscreen #action-bar,
  body.is-fullscreen footer {
    display: none;
  }
  body.is-fullscreen #main-stage {
    padding: 0;
  }
  body.is-fullscreen #screen-container,
  body.is-fullscreen #trackpad-surface {
    inset: 0;
    border-radius: 0;
    border: none;
  }
  #fs-float-bar {
    display: none;
    position: fixed;
    top: 10px;
    right: 10px;
    z-index: 300;
    gap: 6px;
    background: rgba(14, 14, 20, 0.8);
    backdrop-filter: blur(10px);
    padding: 5px 8px;
    border-radius: 14px;
    border: 1px solid rgba(100, 210, 255, 0.35);
  }
  body.is-fullscreen #fs-float-bar {
    display: flex;
  }

  /* Full Screen Glass Touchpad */
  #trackpad-surface {
    position: relative;
    flex: 1;
    width: 100%;
    background: radial-gradient(circle at 50% 50%, rgba(22, 26, 40, 0.65), rgba(12, 14, 22, 0.95));
    border: 1.5px solid rgba(100, 210, 255, 0.22);
    border-radius: 24px;
    box-shadow: 0 10px 40px rgba(0, 0, 0, 0.7), inset 0 1px 0 rgba(255, 255, 255, 0.1);
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    touch-action: none;
    overflow: hidden;
    transition: border-color 0.2s ease, box-shadow 0.2s ease;
  }
  #trackpad-surface.active {
    border-color: rgba(100, 210, 255, 0.7);
    box-shadow: 0 10px 45px rgba(0, 243, 255, 0.15), inset 0 1px 0 rgba(255, 255, 255, 0.2);
  }
  #trackpad-surface.dragging {
    border-color: #FF9F0A;
    box-shadow: 0 10px 45px rgba(255, 159, 10, 0.25);
  }

  /* Center Gestures Guide */
  .hint-container {
    pointer-events: none;
    text-align: center;
    padding: 20px;
    opacity: 0.75;
    transition: opacity 0.2s ease;
  }
  .hint-title {
    font-size: 15px;
    font-weight: 700;
    color: #F1F5F9;
    margin-bottom: 6px;
    letter-spacing: 0.3px;
  }
  .hint-sub {
    font-size: 12px;
    color: #94A3B8;
    line-height: 1.5;
  }

  /* Live Dynamic Gesture Banner */
  #gesture-banner {
    position: absolute;
    top: 18px;
    background: rgba(15, 23, 42, 0.88);
    backdrop-filter: blur(8px);
    border: 1px solid rgba(100, 210, 255, 0.3);
    color: #64D2FF;
    padding: 6px 16px;
    border-radius: 20px;
    font-size: 12px;
    font-weight: 700;
    opacity: 0;
    transform: translateY(-8px);
    transition: all 0.15s ease;
    pointer-events: none;
    z-index: 50;
  }
  #gesture-banner.visible {
    opacity: 1;
    transform: translateY(0);
  }

  /* Glowing Touch Follower Circle */
  #touch-follower {
    position: absolute;
    width: 48px;
    height: 48px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(100, 210, 255, 0.45) 0%, rgba(100, 210, 255, 0) 70%);
    border: 1.5px solid rgba(100, 210, 255, 0.8);
    transform: translate(-50%, -50%) scale(0);
    pointer-events: none;
    transition: transform 0.08s ease-out, opacity 0.15s ease;
    opacity: 0;
    z-index: 40;
  }
  #touch-follower.active {
    opacity: 1;
    transform: translate(-50%, -50%) scale(1);
  }

  /* Secondary Live Screen Container (Toggled via button or ?mode=screen) */
  #screen-container {
    display: none;
    position: absolute;
    inset: 4px;
    border-radius: 16px;
    background: #050508;
    overflow: hidden;
    z-index: 20;
    border: 1.5px solid rgba(100, 210, 255, 0.35);
    touch-action: none;
  }
  /* Thumb-Friendly Mouse Action Bar */
  #action-bar {
    display: flex;
    gap: 6px;
    padding: 6px 8px;
    background: rgba(16, 18, 26, 0.96);
    border-top: 1px solid rgba(255, 255, 255, 0.08);
    justify-content: space-between;
    align-items: center;
  }
  .act-btn {
    flex: 1;
    background: rgba(36, 40, 54, 0.95);
    border: 1px solid rgba(100, 210, 255, 0.22);
    color: #F1F5F9;
    padding: 10px 4px;
    border-radius: 10px;
    font-size: 12px;
    font-weight: 700;
    text-align: center;
    cursor: pointer;
  }
  .act-btn:active {
    background: #0A84FF;
    color: #FFFFFF;
    transform: scale(0.96);
  }
  .act-btn.drag-on {
    background: rgba(255, 159, 10, 0.25);
    border-color: #FF9F0A;
    color: #FFD60A;
  }
  #screen-container.active {
    border-color: rgba(100, 210, 255, 0.8);
  }
  #screen-container.dragging {
    border-color: #FF9F0A;
    box-shadow: 0 0 30px rgba(255, 159, 10, 0.3);
  }
  #screen-img {
    width: 100%;
    height: 100%;
    object-fit: contain;
    pointer-events: none;
    user-select: none;
    transform-origin: 50% 50%;
    transition: transform 0.12s ease-out;
  }

  /* Inline Keyboard Drawer */
  #kbd-drawer {
    display: none;
    position: absolute;
    bottom: 16px;
    left: 16px;
    right: 16px;
    background: rgba(18, 20, 30, 0.96);
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    border: 1px solid rgba(100, 210, 255, 0.35);
    border-radius: 16px;
    padding: 10px;
    z-index: 150;
    box-shadow: 0 12px 35px rgba(0, 0, 0, 0.75);
    flex-direction: column;
    gap: 8px;
  }
  #kbd-drawer.open {
    display: flex;
  }
  .kbd-row {
    display: flex;
    gap: 6px;
    align-items: center;
  }
  #kbd-input {
    flex: 1;
    background: rgba(255, 255, 255, 0.08);
    border: 1px solid rgba(255, 255, 255, 0.16);
    color: #F8FAFC;
    padding: 8px 12px;
    border-radius: 10px;
    font-size: 14px;
    outline: none;
    user-select: text;
  }
  #kbd-input:focus {
    border-color: #64D2FF;
  }
  .kbd-btn {
    background: rgba(56, 189, 248, 0.2);
    border: 1px solid rgba(56, 189, 248, 0.4);
    color: #E2E8F0;
    padding: 7px 11px;
    border-radius: 10px;
    font-size: 12px;
    font-weight: 600;
    cursor: pointer;
  }
  .kbd-btn.primary {
    background: #0A84FF;
    border-color: #0A84FF;
    color: #FFFFFF;
  }

  /* Toast Notification */
  .toast {
    position: absolute;
    bottom: 24px;
    left: 50%;
    transform: translateX(-50%) translateY(10px);
    background: rgba(10, 132, 255, 0.95);
    color: #FFFFFF;
    font-weight: 700;
    padding: 8px 18px;
    border-radius: 20px;
    font-size: 13px;
    opacity: 0;
    pointer-events: none;
    transition: all 0.2s ease;
    z-index: 200;
    box-shadow: 0 4px 20px rgba(0, 0, 0, 0.5);
  }
  .toast.show {
    opacity: 1;
    transform: translateX(-50%) translateY(0);
  }

  /* Bottom Utility Bar */
  footer {
    padding: 10px 16px (calc(env(safe-area-inset-bottom, 0px) + 10px));
    background: rgba(14, 14, 20, 0.95);
    border-top: 1px solid rgba(255, 255, 255, 0.06);
    display: flex;
    justify-content: space-between;
    align-items: center;
    font-size: 12px;
    color: #94A3B8;
  }
  .slider-box {
    display: flex;
    align-items: center;
    gap: 8px;
    flex: 1;
    max-width: 220px;
  }
  .slider-box input[type=range] {
    flex: 1;
    accent-color: #0A84FF;
  }
</style>
</head>
<body>

<header>
  <div class="brand">
    <div class="status-pill">
      <div class="status-dot"></div>
      <span id="latency-text">0ms</span>
    </div>
    <span class="brand-title">FRIDAY</span>
  </div>
  <div class="top-tools">
    <button class="tool-btn" onclick="cycleZoom()" id="btn-zoom">🔍 1x</button>
    <button class="tool-btn" onclick="toggleFullscreen()" id="btn-fs">⛶ Full</button>
    <button class="tool-btn" onclick="toggleScreenView()" id="btn-mode">🖥️ Screen</button>
    <button class="tool-btn" onclick="promptKeyboard()">⌨️ Type</button>
    <button class="tool-btn" onclick="sendWS({act:'center'})">🎯</button>
  </div>
</header>

<div id="fs-float-bar">
  <button class="tool-btn" onclick="cycleZoom()" id="btn-fs-zoom">🔍 1x</button>
  <button class="tool-btn" onclick="doCursorClick('left')">🖱️ Click</button>
  <button class="tool-btn" onclick="toggleDragLock()" id="btn-fs-drag">✊ Drag</button>
  <button class="tool-btn" onclick="toggleKeyboard()">⌨️</button>
  <button class="tool-btn" onclick="toggleFullscreen()">✕ Exit</button>
</div>

<div id="main-stage">
  <div id="gesture-banner">🖐️ Glide Cursor</div>
  <div id="touch-follower"></div>

  <!-- Touchpad Surface -->
  <div id="trackpad-surface">
    <div class="hint-container">
      <div class="hint-title">MacBook Tactile Glass Trackpad</div>
      <div class="hint-sub">
        • <b>1 Finger:</b> Slide to glide cursor • Tap to click<br>
        • <b>2 Fingers:</b> Tap for right-click • Slide to scroll<br>
        • <b>Press & Hold:</b> Window / selection drag lock
      </div>
    </div>
  </div>

  <!-- Screen Stream Overlay -->
  <div id="screen-container">
    <img id="screen-img" alt="Live Desktop" />
  </div>

  <!-- Inline Keyboard Drawer -->
  <div id="kbd-drawer">
    <div class="kbd-row">
      <input type="text" id="kbd-input" placeholder="Type text to send to PC..." autocomplete="off" />
      <button class="kbd-btn primary" onclick="sendTypedText()">Send</button>
      <button class="kbd-btn" onclick="toggleKeyboard(false)">✕</button>
    </div>
    <div class="kbd-row">
      <button class="kbd-btn" onclick="sendKey('enter')">⏎ Enter</button>
      <button class="kbd-btn" onclick="sendKey('backspace')">⌫ Back</button>
      <button class="kbd-btn" onclick="sendKey('escape')">⎋ Esc</button>
      <button class="kbd-btn" onclick="sendKey('tab')">⇥ Tab</button>
      <button class="kbd-btn" onclick="sendWS({act:'click',btn:'right'})">📑 Right-Click</button>
    </div>
  </div>

  <div class="toast" id="toast">Ready</div>
</div>

<div id="action-bar">
  <button class="act-btn" onclick="doCursorClick('left')">🖱️ Click</button>
  <button class="act-btn" onclick="doCursorClick('double')">👆 2x</button>
  <button class="act-btn" onclick="doCursorClick('right')">📑 Right</button>
  <button class="act-btn" onclick="toggleDragLock()" id="btn-drag-lock">✊ Drag</button>
  <button class="act-btn" onclick="sendWS({act:'scroll',dy:3})">⬆️</button>
  <button class="act-btn" onclick="sendWS({act:'scroll',dy:-3})">⬇️</button>
</div>

<footer>
  <div class="slider-box">
    <span>Speed:</span>
    <input type="range" id="sens-slider" min="0.6" max="2.6" step="0.1" value="1.3">
    <span id="sens-label">1.3x</span>
  </div>
  <div id="coords-label">X: ---, Y: ---</div>
</footer>

<script>
  const trackpad = document.getElementById('trackpad-surface');
  const follower = document.getElementById('touch-follower');
  const banner = document.getElementById('gesture-banner');
  const toastEl = document.getElementById('toast');
  const latencyLabel = document.getElementById('latency-text');
  const coordsLabel = document.getElementById('coords-label');
  const sensSlider = document.getElementById('sens-slider');
  const sensLabel = document.getElementById('sens-label');
  const screenContainer = document.getElementById('screen-container');
  const screenImg = document.getElementById('screen-img');
  const btnMode = document.getElementById('btn-mode');

  let sensitivity = parseFloat(sensSlider.value);
  sensSlider.addEventListener('input', (e) => {
    sensitivity = parseFloat(e.target.value);
    sensLabel.textContent = sensitivity.toFixed(1) + 'x';
    localStorage.setItem('friday_trackpad_sens', sensitivity);
  });
  const savedSens = localStorage.getItem('friday_trackpad_sens');
  if (savedSens) {
    sensitivity = parseFloat(savedSens);
    sensSlider.value = sensitivity;
    sensLabel.textContent = sensitivity.toFixed(1) + 'x';
  }

  function showToast(msg) {
    toastEl.textContent = msg;
    toastEl.classList.add('show');
    setTimeout(() => { toastEl.classList.remove('show'); }, 1000);
  }

  function setBanner(text, visible = true) {
    if (!visible) {
      banner.classList.remove('visible');
    } else {
      banner.textContent = text;
      banner.classList.add('visible');
    }
  }

  function vibrate(pat) {
    if ('vibrate' in navigator) {
      try { navigator.vibrate(pat); } catch(e){}
    }
  }

  // --- WebSocket Real-Time Low-Latency Client (Port 8766) ---
  let ws = null;
  let lastPing = 0;
  let pendingDx = 0, pendingDy = 0, moveFlushScheduled = false;

  function connectWebSocket() {
    if (window.location.protocol === 'https:') {
      document.querySelector('.status-dot').style.background = '#30D158';
      latencyLabel.textContent = 'HTTPS Mode';
      return;
    }
    const wsUrl = 'ws://' + window.location.hostname + ':8766';
    try {
      ws = new WebSocket(wsUrl);
      ws.onopen = () => {
        document.querySelector('.status-dot').style.background = '#30D158';
        sendPing();
      };
      ws.onmessage = (event) => {
        try {
          const msg = JSON.parse(event.data);
          if (msg.pong && lastPing > 0) {
            const rtt = Math.round(performance.now() - lastPing);
            latencyLabel.textContent = rtt + 'ms';
          }
          if (msg.x !== undefined && msg.y !== undefined) {
            updateCursorCoords(msg.x, msg.y, msg.sw, msg.sh);
          }
        } catch(e) {}
      };
      ws.onclose = () => {
        document.querySelector('.status-dot').style.background = '#FF9F0A';
        latencyLabel.textContent = 'Reconnecting';
        setTimeout(connectWebSocket, 1500);
      };
      ws.onerror = () => {
        document.querySelector('.status-dot').style.background = '#FF453A';
        latencyLabel.textContent = 'HTTP Fallback';
      };
    } catch (e) {
      document.querySelector('.status-dot').style.background = '#FF453A';
      latencyLabel.textContent = 'HTTP Mode';
    }
  }

  function sendPing() {
    if (ws && ws.readyState === WebSocket.OPEN) {
      lastPing = performance.now();
      ws.send(JSON.stringify({ act: 'ping', t: Date.now() }));
    }
  }
  setInterval(sendPing, 2500);

  function sendWS(payload) {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify(payload));
    } else {
      // Flush any pending relative move BEFORE firing click/drag/scroll over HTTPS
      if (payload.act !== 'move' && (pendingDx !== 0 || pendingDy !== 0)) {
        const dx = pendingDx, dy = pendingDy;
        pendingDx = 0; pendingDy = 0; moveFlushScheduled = false;
        fetch('/api/action?act=move&dx=' + encodeURIComponent(dx) + '&dy=' + encodeURIComponent(dy))
          .then(() => dispatchHttpAction(payload))
          .catch(() => dispatchHttpAction(payload));
        return;
      }
      // Coalesce high-frequency move events over HTTP/HTTPS
      if (payload.act === 'move') {
        pendingDx += (payload.dx || 0);
        pendingDy += (payload.dy || 0);
        if (!moveFlushScheduled) {
          moveFlushScheduled = true;
          setTimeout(() => {
            const dx = pendingDx, dy = pendingDy;
            pendingDx = 0; pendingDy = 0; moveFlushScheduled = false;
            if (dx !== 0 || dy !== 0) {
              fetch('/api/action?act=move&dx=' + encodeURIComponent(dx) + '&dy=' + encodeURIComponent(dy) + '&_ts=' + Date.now(), { cache: 'no-store' })
                .then(r => r.json())
                .then(d => { if (d && d.x !== undefined) updateCursorCoords(d.x, d.y, d.sw, d.sh); })
                .catch(() => {});
            }
          }, 25);
        }
        return;
      }
      dispatchHttpAction(payload);
    }
  }

  let zoomLevel = 1.0;
  let desktopW = 1920, desktopH = 1080;
  let cursorNx = 0.5, cursorNy = 0.5;

  function updateCursorCoords(x, y, sw, sh) {
    coordsLabel.textContent = `X: ${x}, Y: ${y}`;
    if (sw && sh) { desktopW = sw; desktopH = sh; }
    cursorNx = Math.max(0, Math.min(1, x / desktopW));
    cursorNy = Math.max(0, Math.min(1, y / desktopH));
    if (zoomLevel > 1.05) {
      screenImg.style.transformOrigin = (cursorNx * 100).toFixed(1) + '% ' + (cursorNy * 100).toFixed(1) + '%';
    }
  }

  function applyZoom(newZoom) {
    zoomLevel = Math.max(1.0, Math.min(3.5, newZoom));
    const label = '🔍 ' + (Number.isInteger(zoomLevel) ? zoomLevel + 'x' : zoomLevel.toFixed(1) + 'x');
    const bz = document.getElementById('btn-zoom');
    const bfsz = document.getElementById('btn-fs-zoom');
    if (bz) bz.textContent = label;
    if (bfsz) bfsz.textContent = label;
    if (zoomLevel <= 1.02) {
      zoomLevel = 1.0;
      screenImg.style.transform = 'scale(1)';
      screenImg.style.transformOrigin = '50% 50%';
    } else {
      screenImg.style.transformOrigin = (cursorNx * 100).toFixed(1) + '% ' + (cursorNy * 100).toFixed(1) + '%';
      screenImg.style.transform = `scale(${zoomLevel.toFixed(2)})`;
    }
  }

  function cycleZoom() {
    if (screenContainer.style.display !== 'block') {
      setScreenMode(true);
    }
    const next = zoomLevel < 1.8 ? 2.0 : (zoomLevel < 2.8 ? 3.0 : 1.0);
    applyZoom(next);
    showToast(zoomLevel > 1 ? `🔍 Zoom ${zoomLevel}x` : '🔍 Zoom Reset (1x)');
  }

  function dispatchHttpAction(payload) {
    let url = '/api/action?act=' + encodeURIComponent(payload.act || '');
    for (let k in payload) {
      if (k !== 'act') {
        url += '&' + encodeURIComponent(k) + '=' + encodeURIComponent(payload[k]);
      }
    }
    url += '&_ts=' + Date.now();
    fetch(url, { cache: 'no-store' })
      .then(r => r.json())
      .then(d => { if (d && d.x !== undefined) updateCursorCoords(d.x, d.y, d.sw, d.sh); })
      .catch(() => {});
  }

  let dragLocked = false;
  function doCursorClick(btn) {
    vibrate(15);
    if (btn === 'double') {
      sendWS({ act: 'double_click' });
      showToast('👆 Double Click');
    } else {
      sendWS({ act: 'click', btn: btn });
      showToast(btn === 'right' ? '📑 Right Click' : '🖱️ Left Click');
    }
  }

  function toggleDragLock() {
    dragLocked = !dragLocked;
    const btnMain = document.getElementById('btn-drag-lock');
    const btnFs = document.getElementById('btn-fs-drag');
    if (dragLocked) {
      sendWS({ act: 'drag_start' });
      vibrate(25);
      if (btnMain) { btnMain.classList.add('drag-on'); btnMain.textContent = '🔴 Drop'; }
      if (btnFs) { btnFs.textContent = '🔴 Drop'; }
      showToast('✊ Drag Hold Active — Slide to select/move');
    } else {
      sendWS({ act: 'drag_end' });
      vibrate(15);
      if (btnMain) { btnMain.classList.remove('drag-on'); btnMain.textContent = '✊ Drag'; }
      if (btnFs) { btnFs.textContent = '✊ Drag'; }
      showToast('Released');
    }
  }

  function toggleFullscreen() {
    const isFs = document.body.classList.contains('is-fullscreen');
    if (!isFs) {
      document.body.classList.add('is-fullscreen');
      const el = document.documentElement;
      const req = el.requestFullscreen || el.webkitRequestFullscreen;
      if (req) {
        try {
          const p = req.call(el);
          if (p && p.then) {
            p.then(() => {
              if (screen.orientation && screen.orientation.lock) {
                screen.orientation.lock('landscape').catch(() => {});
              }
            }).catch(() => {});
          }
        } catch(e) {}
      }
      showToast('⛶ Full Screen Mode');
    } else {
      document.body.classList.remove('is-fullscreen');
      const exitFn = document.exitFullscreen || document.webkitExitFullscreen;
      if (exitFn && (document.fullscreenElement || document.webkitFullscreenElement)) {
        try { exitFn.call(document); } catch(e) {}
      }
      if (screen.orientation && screen.orientation.unlock) {
        try { screen.orientation.unlock(); } catch(e) {}
      }
    }
  }

  document.addEventListener('fullscreenchange', () => {
    if (!document.fullscreenElement && document.body.classList.contains('is-fullscreen')) {
      document.body.classList.remove('is-fullscreen');
    }
  });

  // --- MacBook Multi-Touch Trackpad Gesture Engine (Shared for Trackpad & Live Screen) ---
  function getScreenNormalizedCoords(clientX, clientY) {
    const rect = screenImg.getBoundingClientRect();
    const natW = screenImg.naturalWidth || rect.width;
    const natH = screenImg.naturalHeight || rect.height;
    if (!rect.width || !rect.height || !natW || !natH) return null;

    const imgAspect = natW / natH;
    const boxAspect = rect.width / rect.height;
    let renderW = rect.width;
    let renderH = rect.height;
    let offsetX = 0;
    let offsetY = 0;

    if (imgAspect > boxAspect) {
      renderH = rect.width / imgAspect;
      offsetY = (rect.height - renderH) / 2;
    } else {
      renderW = rect.height * imgAspect;
      offsetX = (rect.width - renderW) / 2;
    }

    const nx = (clientX - rect.left - offsetX) / renderW;
    const ny = (clientY - rect.top - offsetY) / renderH;
    if (nx < 0 || nx > 1 || ny < 0 || ny > 1) return null;
    return { nx, ny };
  }

  function attachTouchSurface(surfaceEl, isScreenSurface) {
    let lastX = 0, lastY = 0;
    let last2X = 0, last2Y = 0;
    let startX = 0, startY = 0;
    let touchStartT = 0;
    let totalMoved = 0;
    let maxTouches = 0;
    let isDragging = false;
    let dragHoldTimer = null;
    let lastTapTime = 0;
    let lastPinchDist = 0;

    surfaceEl.addEventListener('touchstart', (e) => {
      const touches = e.touches;
      if (touches.length > maxTouches) maxTouches = touches.length;

      if (e.changedTouches.length === touches.length) {
        touchStartT = Date.now();
        totalMoved = 0;
        maxTouches = touches.length;
      }

      surfaceEl.classList.add('active');

      if (touches.length === 1) {
        lastX = touches[0].clientX;
        lastY = touches[0].clientY;
        startX = lastX;
        startY = lastY;

        follower.style.left = lastX + 'px';
        follower.style.top = lastY + 'px';
        follower.classList.add('active');

        clearTimeout(dragHoldTimer);
        dragHoldTimer = setTimeout(() => {
          if (totalMoved < 14 && maxTouches === 1) {
            isDragging = true;
            surfaceEl.classList.add('dragging');
            vibrate(30);
            setBanner('✊ Dragging Window / Selection');
            sendWS({ act: 'drag_start' });
          }
        }, 380);
      } else if (touches.length === 2) {
        clearTimeout(dragHoldTimer);
        last2X = (touches[0].clientX + touches[1].clientX) / 2.0;
        last2Y = (touches[0].clientY + touches[1].clientY) / 2.0;
        lastPinchDist = Math.hypot(touches[0].clientX - touches[1].clientX, touches[0].clientY - touches[1].clientY);
        setBanner(isScreenSurface ? '🤏 Pinch Zoom / ↕️ Scroll' : '↕️ 2-Finger Scroll / Tap Right-Click');
      }
    }, { passive: false });

    surfaceEl.addEventListener('touchmove', (e) => {
      e.preventDefault();
      const touches = e.touches;

      if (touches.length === 1) {
        const curX = touches[0].clientX;
        const curY = touches[0].clientY;
        const dx = curX - lastX;
        const dy = curY - lastY;
        totalMoved += Math.hypot(dx, dy);

        if (totalMoved > 12 && !isDragging) {
          clearTimeout(dragHoldTimer);
        }

        follower.style.left = curX + 'px';
        follower.style.top = curY + 'px';

        // Non-linear Apple-style acceleration curve
        const dist = Math.hypot(dx, dy);
        const accel = Math.min(2.8, 1.0 + dist * 0.04);
        const sendDx = Math.round(dx * accel * sensitivity);
        const sendDy = Math.round(dy * accel * sensitivity);

        if (sendDx !== 0 || sendDy !== 0) {
          sendWS({ act: 'move', dx: sendDx, dy: sendDy });
        }

        setBanner(isDragging ? '✊ Dragging...' : '🖐️ Moving Cursor');
        lastX = curX;
        lastY = curY;
      } else if (touches.length === 2) {
        clearTimeout(dragHoldTimer);
        const curPinchDist = Math.hypot(touches[0].clientX - touches[1].clientX, touches[0].clientY - touches[1].clientY);
        const pinchDelta = curPinchDist - lastPinchDist;
        if (isScreenSurface && lastPinchDist > 0 && Math.abs(pinchDelta) > 6) {
          applyZoom(zoomLevel + pinchDelta * 0.012);
          lastPinchDist = curPinchDist;
          totalMoved += Math.abs(pinchDelta);
          setBanner(`🔍 Zoom ${zoomLevel.toFixed(1)}x`);
          return;
        }
        const cur2X = (touches[0].clientX + touches[1].clientX) / 2.0;
        const cur2Y = (touches[0].clientY + touches[1].clientY) / 2.0;
        const dy = cur2Y - last2Y;
        totalMoved += Math.abs(dy);

        if (Math.abs(dy) >= 1.0) {
          const scrollUnits = Math.round(dy * -4);
          if (scrollUnits !== 0) {
            sendWS({ act: 'scroll', dy: scrollUnits, raw_units: true });
          }
        }

        last2X = cur2X;
        last2Y = cur2Y;
        lastPinchDist = curPinchDist;
        setBanner('↕️ Scrolling');
      }
    }, { passive: false });

    surfaceEl.addEventListener('touchend', (e) => {
      clearTimeout(dragHoldTimer);
      const duration = Date.now() - touchStartT;
      surfaceEl.classList.remove('active');
      follower.classList.remove('active');

      if (isDragging && e.touches.length === 0) {
        isDragging = false;
        surfaceEl.classList.remove('dragging');
        vibrate(15);
        sendWS({ act: 'drag_end' });
        showToast('Released');
        setBanner('', false);
        maxTouches = 0;
        return;
      }

      if (e.touches.length === 0) {
        setBanner('', false);

        // 2-Finger Tap = Right Click
        if (maxTouches === 2 && duration < 260 && totalMoved < 18) {
          vibrate([15, 25]);
          sendWS({ act: 'click', btn: 'right' });
          showToast('📑 Right Click');
          maxTouches = 0;
          return;
        }

        // 1-Finger Tap = Click / Double Click
        if (maxTouches === 1 && duration < 350 && totalMoved < 16) {
          const now = Date.now();
          const isDouble = (now - lastTapTime < 280);
          lastTapTime = isDouble ? 0 : now;

          if (isScreenSurface) {
            const coords = getScreenNormalizedCoords(startX, startY);
            if (coords) {
              vibrate(isDouble ? [15, 30, 15] : 12);
              sendWS({
                act: isDouble ? 'double_click_coord' : 'click_coord',
                nx: coords.nx.toFixed(4),
                ny: coords.ny.toFixed(4)
              });
              showToast(isDouble ? '👆 Double-Clicked Screen' : '🎯 Clicked Screen');
              maxTouches = 0;
              return;
            }
          }

          if (isDouble) {
            vibrate([15, 30, 15]);
            sendWS({ act: 'double_click' });
            showToast('👆 Double Click');
          } else {
            vibrate(12);
            sendWS({ act: 'click', btn: 'left' });
            showToast('🖱️ Left Click');
          }
        }
        maxTouches = 0;
      }
    }, { passive: false });
  }

  attachTouchSurface(trackpad, false);
  attachTouchSurface(screenContainer, true);

  function setScreenMode(enableScreen) {
    if (enableScreen) {
      screenImg.src = '/stream?t=' + Date.now();
      screenContainer.style.display = 'block';
      btnMode.textContent = '🖐️ Trackpad';
      showToast('Live Screen + Touch');
    } else {
      screenContainer.style.display = 'none';
      screenImg.removeAttribute('src');
      btnMode.textContent = '🖥️ Screen';
      showToast('Glass Trackpad');
    }
  }

  function toggleScreenView() {
    const isCurrentlyScreen = (screenContainer.style.display === 'block');
    setScreenMode(!isCurrentlyScreen);
  }

  const kbdDrawer = document.getElementById('kbd-drawer');
  const kbdInput = document.getElementById('kbd-input');

  function toggleKeyboard(forceState) {
    const open = (forceState !== undefined) ? forceState : !kbdDrawer.classList.contains('open');
    if (open) {
      kbdDrawer.classList.add('open');
      setTimeout(() => kbdInput.focus(), 50);
    } else {
      kbdDrawer.classList.remove('open');
      kbdInput.blur();
    }
  }

  function promptKeyboard() {
    toggleKeyboard();
  }

  function sendTypedText() {
    const text = kbdInput.value;
    if (text) {
      sendWS({ act: 'type', text: text });
      kbdInput.value = '';
      showToast('⌨️ Sent');
    }
  }

  function sendKey(keyName) {
    sendWS({ act: 'key', key: keyName });
    vibrate(10);
  }

  kbdInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') {
      e.preventDefault();
      if (kbdInput.value) {
        sendTypedText();
      } else {
        sendKey('enter');
      }
    }
  });

  // Auto-open Live Screen mode when ?mode=screen is passed in URL
  const urlParams = new URLSearchParams(window.location.search);
  if (urlParams.get('mode') === 'screen') {
    setScreenMode(true);
  }

  connectWebSocket();
</script>
</body>
</html>
"""


def _execute_action(data: dict) -> dict:
    """Unified action handler shared by both WebSocket and HTTP fallback."""
    act = data.get("act", "")
    cx, cy = 960, 540
    sw, sh = 1920, 1080
    if ghost_cursor:
        cx, cy = ghost_cursor.get_position()
        sw, sh = ghost_cursor.get_screen_size()

    if act in ("move", "move_rel") and ghost_cursor:
        dx = float(data.get("dx", 0))
        dy = float(data.get("dy", 0))
        cx, cy = ghost_cursor.move_relative_instant(dx, dy)

    elif act == "move_to" and ghost_cursor:
        tx = int(float(data.get("x", cx)))
        ty = int(float(data.get("y", cy)))
        ghost_cursor.move_to(tx, ty, smooth=True)
        cx, cy = ghost_cursor.get_position()

    elif act in ("click", "click_left") and ghost_cursor:
        btn = data.get("btn", "left")
        ghost_cursor.click(click_type=btn)

    elif act == "click_right" and ghost_cursor:
        ghost_cursor.right_click()

    elif act in ("double_click", "double") and ghost_cursor:
        ghost_cursor.double_click()

    elif act in ("click_coord", "double_click_coord") and ghost_cursor:
        nx = max(0.0, min(1.0, float(data.get("nx", 0.5))))
        ny = max(0.0, min(1.0, float(data.get("ny", 0.5))))
        tx = int(nx * sw)
        ty = int(ny * sh)
        ctype = "double" if act == "double_click_coord" else "left"
        ghost_cursor.click(x=tx, y=ty, click_type=ctype, smooth=False)
        cx, cy = tx, ty

    elif act == "drag_start" and ghost_cursor:
        ghost_cursor.mouse_down()

    elif act == "drag_end" and ghost_cursor:
        ghost_cursor.mouse_up()

    elif act == "scroll" and ghost_cursor:
        dy = int(float(data.get("dy", 0)))
        raw_units = bool(data.get("raw_units", False))
        if dy != 0:
            ghost_cursor.scroll(dy, raw_units=raw_units)

    elif act == "center" and ghost_cursor:
        ghost_cursor.move_to(sw // 2, sh // 2, smooth=True)
        cx, cy = ghost_cursor.get_position()

    elif act == "win":
        try:
            import pyautogui
            pyautogui.press("win")
        except Exception:
            pass

    elif act == "key":
        key_name = str(data.get("key", "")).lower().strip()
        allowed_keys = {"enter", "backspace", "escape", "tab", "win", "space", "up", "down", "left", "right"}
        if key_name in allowed_keys:
            try:
                import pyautogui
                pyautogui.press(key_name)
            except Exception:
                pass

    elif act == "type":
        text = data.get("text", "")
        if text:
            try:
                import pyautogui
                pyautogui.write(text, interval=0.01)
            except Exception:
                pass

    return {"ok": True, "x": cx, "y": cy, "sw": sw, "sh": sh}


class LiveScreenRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        # Silence routine HTTP request logging to avoid terminal clutter
        pass

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        query = urllib.parse.parse_qs(parsed.query)

        # 1. Main Touch WebApp
        if path in ("/", "/index.html", "/touchpad", "/trackpad"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-store, must-revalidate")
            self.end_headers()
            self.wfile.write(INDEX_HTML.encode("utf-8"))
            return

        # 2. Live MJPEG Stream
        elif path == "/stream":
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
            self.send_header("Cache-Control", "no-cache, private")
            self.end_headers()

            try:
                while True:
                    frame = capture_stream_frame(max_width=1280, quality=72, draw_cursor=True)
                    if frame:
                        header = (
                            b"--frame\r\n"
                            b"Content-Type: image/jpeg\r\n"
                            b"Content-Length: " + str(len(frame)).encode("ascii") + b"\r\n\r\n"
                        )
                        self.wfile.write(header + frame + b"\r\n")
                        self.wfile.flush()
                    time.sleep(0.045)  # ~22 FPS
            except (ConnectionResetError, BrokenPipeError):
                pass
            return

        # 3. Status API
        elif path == "/api/status":
            cx, cy = 960, 540
            sw, sh = 1920, 1080
            if ghost_cursor:
                cx, cy = ghost_cursor.get_position()
                sw, sh = ghost_cursor.get_screen_size()

            title = ""
            try:
                from telegram_extensions import get_hover_window_context
                ctx = get_hover_window_context(cx, cy)
                title = ctx.get("title", "")
            except Exception:
                pass

            data = {"ok": True, "x": cx, "y": cy, "sw": sw, "sh": sh, "window": title}
            resp_bytes = json.dumps(data).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(resp_bytes)
            return

        # 4. Remote Mouse Action API (HTTP Fallback)
        elif path == "/api/action":
            flat_data = {k: v[0] for k, v in query.items() if v}
            if "raw_units" in flat_data:
                flat_data["raw_units"] = flat_data["raw_units"] in ("1", "true", "True")
            resp_data = _execute_action(flat_data)
            resp_bytes = json.dumps(resp_data).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate, max-age=0")
            self.send_header("Pragma", "no-cache")
            self.end_headers()
            self.wfile.write(resp_bytes)
            return

        self.send_error(404, "Not Found")


class LiveScreenServer:
    """
    Dual-protocol real-time desktop server:
    1. HTTP Server on port 8765: Delivers responsive HTML5 Apple Glass Trackpad WebApp.
    2. WebSocket Server on port 8766: Streams 0ms real-time multi-touch finger gestures directly to Windows hardware cursor.
    """
    def __init__(self, port: int = 8765, ws_port: int = 8766):
        self.port = port
        self.ws_port = ws_port
        self.server: Optional[HTTPServer] = None
        self.ws_server = None
        self._thread: Optional[threading.Thread] = None
        self._ws_thread: Optional[threading.Thread] = None
        self._lock = threading.Lock()
        self.is_running = False
        self._tunnel_proc: Optional[subprocess.Popen] = None
        self.public_url: Optional[str] = None

    def start(self):
        with self._lock:
            if self.is_running:
                return
            if os.environ.get("FRIDAY_TEST_MODE") == "1":
                self.is_running = True
                return
            try:
                # 1. Start Multi-Threaded HTTP Server
                self.server = ThreadedHTTPServer(("0.0.0.0", self.port), LiveScreenRequestHandler)
                self._thread = threading.Thread(target=self.server.serve_forever, daemon=True, name="LiveScreenHttp")
                self._thread.start()

                # 2. Start WebSocket Server for 0ms Touchpad
                try:
                    from websockets.sync.server import serve
                    self.ws_server = serve(self._handle_ws_client, "0.0.0.0", self.ws_port)
                    self._ws_thread = threading.Thread(target=self._run_ws_loop, daemon=True, name="LiveScreenWS")
                    self._ws_thread.start()
                    print(f"[LiveScreenServer] WebSocket active at ws://{get_local_ip()}:{self.ws_port}")
                except Exception as ws_err:
                    print(f"[LiveScreenServer] WebSocket init warning: {ws_err}")

                self.is_running = True
                print(f"[LiveScreenServer] HTTP Trackpad ready at http://{get_local_ip()}:{self.port}/trackpad")
            except Exception as e:
                print(f"[LiveScreenServer] Failed to start server: {e}")
                self.is_running = False

    def _run_http_loop(self):
        while self.is_running and self.server:
            try:
                self.server.handle_request()
            except Exception:
                pass

    def _run_ws_loop(self):
        if self.ws_server:
            try:
                self.ws_server.serve_forever()
            except Exception:
                pass

    def _handle_ws_client(self, websocket):
        try:
            for message in websocket:
                try:
                    data = json.loads(message)
                    act = data.get("act")
                    if act == "ping":
                        t_client = data.get("t", 0)
                        cx, cy = ghost_cursor.get_position() if ghost_cursor else (960, 540)
                        websocket.send(json.dumps({"pong": True, "t": t_client, "x": cx, "y": cy}))
                    else:
                        res = _execute_action(data)
                        if act in ("move", "click_coord", "double_click_coord", "center", "move_to"):
                            websocket.send(json.dumps(res))
                except Exception:
                    pass
        except Exception:
            pass

    def stop(self):
        with self._lock:
            self.is_running = False
            if self._tunnel_proc:
                try:
                    self._tunnel_proc.terminate()
                except Exception:
                    pass
                self._tunnel_proc = None
            self.public_url = None
            if self.ws_server:
                try:
                    self.ws_server.shutdown()
                except Exception:
                    pass
                self.ws_server = None
            if self.server:
                try:
                    self.server.shutdown()
                    self.server.server_close()
                except Exception:
                    pass
                self.server = None

    def _find_cloudflared(self) -> Optional[str]:
        exe = shutil.which("cloudflared")
        if exe:
            return exe
        candidates = [
            r"C:\Program Files (x86)\cloudflared\cloudflared.exe",
            r"C:\Program Files\cloudflared\cloudflared.exe",
        ]
        for c in candidates:
            if os.path.exists(c):
                return c
        return None

    def start_public_tunnel(self, timeout_sec: float = 12.0) -> Optional[str]:
        """Starts a Cloudflare Quick Tunnel (port 443 HTTPS) so the link works on campus Wi-Fi & mobile data."""
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            return self.public_url
        with self._lock:
            if self.public_url and self._tunnel_proc and self._tunnel_proc.poll() is None:
                return self.public_url
            exe = self._find_cloudflared()
            if not exe:
                return None
            if self._tunnel_proc and self._tunnel_proc.poll() is None:
                try:
                    self._tunnel_proc.terminate()
                except Exception:
                    pass
            self.public_url = None
            create_flags = 0x08000000 if os.name == "nt" else 0
            try:
                self._tunnel_proc = subprocess.Popen(
                    [exe, "tunnel", "--url", f"http://127.0.0.1:{self.port}", "--protocol", "http2", "--no-autoupdate"],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    encoding="utf-8",
                    errors="ignore",
                    creationflags=create_flags,
                )
            except Exception as e:
                print(f"[LiveScreenServer] Tunnel launch failed: {e}")
                return None

            url_event = threading.Event()
            reg_event = threading.Event()
            url_pattern = re.compile(r"https://[a-zA-Z0-9-]+\.trycloudflare\.com")

            def _reader():
                proc = self._tunnel_proc
                if not proc or not proc.stdout:
                    return
                for line in proc.stdout:
                    m = url_pattern.search(line)
                    if m and not self.public_url:
                        self.public_url = m.group(0)
                        print(f"[LiveScreenServer] Public HTTPS Tunnel URL: {self.public_url}/trackpad?mode=screen")
                        url_event.set()
                    if "Registered tunnel connection" in line:
                        reg_event.set()

            threading.Thread(target=_reader, daemon=True, name="LiveScreenTunnelReader").start()
            if not url_event.wait(timeout=timeout_sec):
                return None

            # Wait briefly for edge registration + DNS propagation so phone clicks don't hit 1033/NXDOMAIN
            reg_event.wait(timeout=5.0)
            host = self.public_url.replace("https://", "").split("/")[0]
            deadline = time.time() + 8.0
            while time.time() < deadline:
                try:
                    socket.getaddrinfo(host, 443)
                    break
                except socket.gaierror:
                    time.sleep(0.5)
            return self.public_url

    def get_url(self) -> str:
        ip = get_local_ip()
        return f"http://{ip}:{self.port}/trackpad"

    def get_screen_url(self) -> str:
        ip = get_local_ip()
        return f"http://{ip}:{self.port}/trackpad?mode=screen"

    def get_public_url(self) -> Optional[str]:
        return f"{self.public_url}/trackpad" if self.public_url else None

    def get_public_screen_url(self) -> Optional[str]:
        return f"{self.public_url}/trackpad?mode=screen" if self.public_url else None

    def get_ws_url(self) -> str:
        ip = get_local_ip()
        return f"ws://{ip}:{self.ws_port}"


live_screen_server = LiveScreenServer(port=8765, ws_port=8766)
