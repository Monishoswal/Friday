"""
Auto-Updater Check for Friday AI (App/auto_updater.py)
Checks GitHub Releases API for newer versions than CURRENT_VERSION
and supports 1-click download & launch of Friday-Setup-Web.exe.
"""
from __future__ import annotations

import os
import re
import subprocess
import tempfile
import urllib.request
from typing import Any, Dict, Tuple

import requests

CURRENT_VERSION = "2.1.2"
GITHUB_REPO = "Monishoswal/Friday"


def parse_semver(version_str: str) -> Tuple[int, int, int]:
    nums = re.findall(r"\d+", str(version_str or ""))
    parts = [int(x) for x in nums[:3]]
    while len(parts) < 3:
        parts.append(0)
    return (parts[0], parts[1], parts[2])


def check_for_updates(
    current_version: str = CURRENT_VERSION,
    repo: str = GITHUB_REPO,
    timeout: float = 5.0,
) -> Dict[str, Any]:
    """
    Checks GitHub Releases latest endpoint.
    Returns {'ok': bool, 'update_available': bool, 'current': str, 'latest': str, 'url': str, 'asset_url': str}.
    """
    url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        r = requests.get(url, headers={"User-Agent": "FridayUpdater/2.1"}, timeout=timeout)
        if r.status_code != 200:
            return {"ok": False, "update_available": False, "current": current_version, "latest": current_version, "url": "", "asset_url": ""}
        data = r.json()
        tag = str(data.get("tag_name", current_version)).lstrip("v")
        html_url = str(data.get("html_url", ""))
        asset_url = ""
        for a in data.get("assets", []):
            if str(a.get("name", "")).lower() == "friday-setup-web.exe":
                asset_url = str(a.get("browser_download_url", ""))
                break
        is_newer = parse_semver(tag) > parse_semver(current_version)
        return {
            "ok": True,
            "update_available": is_newer,
            "current": current_version,
            "latest": tag,
            "url": html_url,
            "asset_url": asset_url,
        }
    except Exception:
        return {"ok": False, "update_available": False, "current": current_version, "latest": current_version, "url": "", "asset_url": ""}


def download_and_launch_update(asset_url: str) -> Tuple[bool, str]:
    """Downloads Friday-Setup-Web.exe to %TEMP% and starts the updater."""
    url = (asset_url or "").strip()
    if not url.startswith(("http://", "https://")):
        return False, "No valid installer URL available for this release, Sir."
    try:
        dest = os.path.join(tempfile.gettempdir(), "Friday-Setup-Web-Update.exe")
        urllib.request.urlretrieve(url, dest)
        subprocess.Popen([dest], shell=False)
        return True, "Downloaded and launched the Friday updater, Sir."
    except Exception as e:
        return False, f"Update download failed: {e}"
