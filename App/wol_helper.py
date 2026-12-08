"""
Wake-on-LAN (WoL) Remote PC Wake Helper for Friday AI (App/wol_helper.py)
Builds and broadcasts standard 102-byte AMD Magic Packets (6x 0xFF + 16x MAC)
over UDP port 9 to wake sleeping/powered-off workstations.
"""
from __future__ import annotations

import re
import socket
from typing import Optional, Tuple


def parse_mac(mac_str: str) -> Optional[bytes]:
    """Parses AA:BB:CC:DD:EE:FF or AA-BB-CC-DD-EE-FF or 12 hex chars into 6 bytes."""
    cleaned = re.sub(r"[^0-9A-Fa-f]", "", (mac_str or "").strip())
    if len(cleaned) != 12:
        return None
    try:
        return bytes.fromhex(cleaned)
    except ValueError:
        return None


def build_magic_packet(mac_str: str) -> bytes:
    mac_bytes = parse_mac(mac_str)
    if mac_bytes is None:
        raise ValueError(f"Invalid MAC address: {mac_str}")
    return b"\xff" * 6 + mac_bytes * 16


def send_magic_packet(
    mac_str: str = "",
    broadcast_ip: str = "255.255.255.255",
    port: int = 9,
) -> Tuple[bool, str]:
    """Sends a Wake-on-LAN magic packet to mac_str (or configured wol_mac in config.json)."""
    target_mac = (mac_str or "").strip()
    bcast = (broadcast_ip or "255.255.255.255").strip()

    if not target_mac:
        try:
            from config import load_config
            cfg = load_config()
            target_mac = str(cfg.get("wol_mac", "")).strip()
            bcast = str(cfg.get("wol_broadcast", bcast) or bcast).strip()
        except Exception:
            pass

    if not target_mac:
        return False, "No MAC address provided or saved in config (wol_mac). Usage: /wol AA:BB:CC:DD:EE:FF"

    try:
        packet = build_magic_packet(target_mac)
    except ValueError as e:
        return False, str(e)

    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.sendto(packet, (bcast, int(port)))
        return True, f"Wake-on-LAN magic packet sent to {target_mac} via {bcast}:{port}, Sir."
    except Exception as e:
        return False, f"Failed to send Wake-on-LAN packet: {e}"
