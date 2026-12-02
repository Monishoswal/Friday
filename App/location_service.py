"""
Real-Time GPS Location & Nearby Places Engine for Friday Desktop Assistant.

Features:
1. Telegram-gated GPS authorization (request_location=True button).
2. Location caching in App/location_data.json with timestamp and reverse-geocoded address.
3. OpenStreetMap Nominatim and Overpass queries with zero cloud costs.
4. Haversine distance calculations and sorting.
5. Google Maps navigation links.
6. Spoken audio summary generation and Dynamic Island notch rendering.
"""

import os
import re
import json
import time
import math
import html
import urllib.parse
import urllib.request
import threading
from typing import Dict, Any, List, Optional, Tuple

LOCATION_FILE = os.path.join(os.path.dirname(__file__), "location_data.json")
NOMINATIM_BASE = "https://nominatim.openstreetmap.org"
USER_AGENT = "Friday-Desktop-Assistant/1.0"
MAX_CACHE_HOURS = 48

# Category mapping to OSM queries and human-friendly labels
AMENITY_MAP = {
    # Medicals / Chemists
    "medical": {"query": "pharmacy", "display": "Medicals & Pharmacies", "osm_key": "amenity", "osm_val": "pharmacy"},
    "medicals": {"query": "pharmacy", "display": "Medicals & Pharmacies", "osm_key": "amenity", "osm_val": "pharmacy"},
    "pharmacy": {"query": "pharmacy", "display": "Pharmacies", "osm_key": "amenity", "osm_val": "pharmacy"},
    "pharmacies": {"query": "pharmacy", "display": "Pharmacies", "osm_key": "amenity", "osm_val": "pharmacy"},
    "chemist": {"query": "chemist", "display": "Chemists", "osm_key": "shop", "osm_val": "chemist"},
    "chemists": {"query": "chemist", "display": "Chemists", "osm_key": "shop", "osm_val": "chemist"},
    "medicine": {"query": "pharmacy", "display": "Medical Stores", "osm_key": "amenity", "osm_val": "pharmacy"},
    "medicines": {"query": "pharmacy", "display": "Medical Stores", "osm_key": "amenity", "osm_val": "pharmacy"},
    "drugstore": {"query": "pharmacy", "display": "Pharmacies", "osm_key": "amenity", "osm_val": "pharmacy"},

    # General Stores / Groceries
    "general store": {"query": "general store", "display": "General Stores", "osm_key": "shop", "osm_val": "convenience"},
    "general stores": {"query": "general store", "display": "General Stores", "osm_key": "shop", "osm_val": "convenience"},
    "grocery": {"query": "grocery", "display": "Grocery Stores", "osm_key": "shop", "osm_val": "supermarket"},
    "groceries": {"query": "grocery", "display": "Grocery Stores", "osm_key": "shop", "osm_val": "supermarket"},
    "supermarket": {"query": "supermarket", "display": "Supermarkets", "osm_key": "shop", "osm_val": "supermarket"},
    "supermarkets": {"query": "supermarket", "display": "Supermarkets", "osm_key": "shop", "osm_val": "supermarket"},
    "kirana": {"query": "general store", "display": "Kirana Stores", "osm_key": "shop", "osm_val": "convenience"},
    "kirana store": {"query": "general store", "display": "Kirana Stores", "osm_key": "shop", "osm_val": "convenience"},
    "provision": {"query": "general store", "display": "Provision Stores", "osm_key": "shop", "osm_val": "convenience"},
    "convenience store": {"query": "convenience store", "display": "Convenience Stores", "osm_key": "shop", "osm_val": "convenience"},

    # Stationery / Xerox
    "stationery": {"query": "stationery", "display": "Stationery Shops", "osm_key": "shop", "osm_val": "stationery"},
    "stationeries": {"query": "stationery", "display": "Stationery Shops", "osm_key": "shop", "osm_val": "stationery"},
    "stationery shop": {"query": "stationery", "display": "Stationery Shops", "osm_key": "shop", "osm_val": "stationery"},
    "stationery store": {"query": "stationery", "display": "Stationery Stores", "osm_key": "shop", "osm_val": "stationery"},
    "xerox": {"query": "photocopy", "display": "Xerox & Print Shops", "osm_key": "shop", "osm_val": "copyshop"},
    "photocopy": {"query": "photocopy", "display": "Photocopy Centers", "osm_key": "shop", "osm_val": "copyshop"},
    "print shop": {"query": "print shop", "display": "Print Shops", "osm_key": "shop", "osm_val": "copyshop"},
    "book store": {"query": "bookstore", "display": "Bookstores", "osm_key": "shop", "osm_val": "books"},
    "bookstore": {"query": "bookstore", "display": "Bookstores", "osm_key": "shop", "osm_val": "books"},
    "books": {"query": "bookstore", "display": "Bookstores", "osm_key": "shop", "osm_val": "books"},

    # Hospitals / Clinics
    "hospital": {"query": "hospital", "display": "Hospitals", "osm_key": "amenity", "osm_val": "hospital"},
    "hospitals": {"query": "hospital", "display": "Hospitals", "osm_key": "amenity", "osm_val": "hospital"},
    "clinic": {"query": "clinic", "display": "Clinics", "osm_key": "amenity", "osm_val": "clinic"},
    "clinics": {"query": "clinic", "display": "Clinics", "osm_key": "amenity", "osm_val": "clinic"},
    "doctor": {"query": "doctor", "display": "Doctors & Clinics", "osm_key": "amenity", "osm_val": "doctors"},
    "doctors": {"query": "doctor", "display": "Doctors & Clinics", "osm_key": "amenity", "osm_val": "doctors"},

    # Restaurants / Cafes
    "restaurant": {"query": "restaurant", "display": "Restaurants", "osm_key": "amenity", "osm_val": "restaurant"},
    "restaurants": {"query": "restaurant", "display": "Restaurants", "osm_key": "amenity", "osm_val": "restaurant"},
    "cafe": {"query": "cafe", "display": "Cafes", "osm_key": "amenity", "osm_val": "cafe"},
    "cafes": {"query": "cafe", "display": "Cafes", "osm_key": "amenity", "osm_val": "cafe"},
    "coffee": {"query": "coffee shop", "display": "Coffee Shops", "osm_key": "amenity", "osm_val": "cafe"},
    "bakery": {"query": "bakery", "display": "Bakeries", "osm_key": "shop", "osm_val": "bakery"},

    # ATMs / Banks
    "atm": {"query": "atm", "display": "ATMs", "osm_key": "amenity", "osm_val": "atm"},
    "atms": {"query": "atm", "display": "ATMs", "osm_key": "amenity", "osm_val": "atm"},
    "bank": {"query": "bank", "display": "Banks", "osm_key": "amenity", "osm_val": "bank"},
    "banks": {"query": "bank", "display": "Banks", "osm_key": "amenity", "osm_val": "bank"},

    # Fuel / Petrol Pumps
    "petrol pump": {"query": "fuel", "display": "Petrol Pumps", "osm_key": "amenity", "osm_val": "fuel"},
    "petrol pumps": {"query": "fuel", "display": "Petrol Pumps", "osm_key": "amenity", "osm_val": "fuel"},
    "gas station": {"query": "fuel", "display": "Gas Stations", "osm_key": "amenity", "osm_val": "fuel"},
    "fuel": {"query": "fuel", "display": "Fuel Stations", "osm_key": "amenity", "osm_val": "fuel"}
}


def haversine_distance(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Computes great-circle distance between two points in meters."""
    R = 6371000.0  # Earth radius in meters
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)

    a = (math.sin(delta_phi / 2.0) ** 2 +
         math.cos(phi1) * math.cos(phi2) * (math.sin(delta_lambda / 2.0) ** 2))
    c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
    return R * c


def format_distance(distance_m: float) -> str:
    """Formats distance into human-friendly string (meters or kilometers)."""
    if distance_m < 1000:
        return f"{int(round(distance_m))} m"
    else:
        km = distance_m / 1000.0
        return f"{km:.1f} km"


class LocationService:
    def __init__(self, location_file: str = LOCATION_FILE):
        self.location_file = location_file
        self._lock = threading.Lock()

    def get_location(self) -> Optional[Dict[str, Any]]:
        """Returns currently stored location dictionary or None."""
        with self._lock:
            if not os.path.exists(self.location_file):
                return None
            try:
                with open(self.location_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, dict) and "latitude" in data and "longitude" in data:
                        return data
            except Exception as e:
                print(f"[LocationService] Error reading location file: {e}")
            return None

    def is_location_granted(self) -> bool:
        """Checks if valid location coordinates exist and have not expired."""
        loc = self.get_location()
        if not loc:
            return False
        if not loc.get("granted", False):
            return False
        updated_at = loc.get("updated_at", 0)
        # Check cache validity (e.g. within MAX_CACHE_HOURS)
        if time.time() - updated_at > MAX_CACHE_HOURS * 3600:
            return False
        return True

    def update_location(
        self,
        lat: float,
        lon: float,
        accuracy: float = 0.0,
        address: str = "",
        granted: bool = True,
        is_live: bool = False,
        live_period: Optional[int] = None,
        heading: Optional[float] = None
    ) -> Dict[str, Any]:
        """Saves updated GPS coordinates and reverse-geocodes locality."""
        if not address:
            address = self.reverse_geocode(lat, lon)

        now = time.time()
        live_expires_at = (now + float(live_period)) if (is_live and live_period) else (
            self.get_location().get("live_expires_at", 0.0) if (self.get_location() and self.is_live_tracking_active()) else 0.0
        )
        is_live_tracking = bool(is_live or (live_expires_at > now))

        data = {
            "latitude": float(lat),
            "longitude": float(lon),
            "accuracy": float(accuracy),
            "address": address,
            "granted": bool(granted),
            "is_live_tracking": is_live_tracking,
            "live_expires_at": live_expires_at,
            "heading": float(heading) if heading is not None else None,
            "updated_at": now,
            "source": "telegram_live_location" if is_live_tracking else "telegram_gps"
        }

        with self._lock:
            try:
                with open(self.location_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            except Exception as e:
                print(f"[LocationService] Error saving location file: {e}")

        return data

    def is_live_tracking_active(self) -> bool:
        """Returns True if continuous live location tracking is currently active."""
        loc = self.get_location()
        if not loc:
            return False
        if not loc.get("is_live_tracking", False):
            return False
        expires_at = loc.get("live_expires_at", 0.0)
        return time.time() < expires_at

    def stop_live_tracking(self):
        """Disables continuous live tracking."""
        loc = self.get_location()
        if loc:
            loc["is_live_tracking"] = False
            loc["live_expires_at"] = 0.0
            with self._lock:
                try:
                    with open(self.location_file, "w", encoding="utf-8") as f:
                        json.dump(loc, f, indent=2)
                except Exception:
                    pass

    def _handle_live_location_update(self, bridge: Any, edited_msg: dict):
        """
        Processes real-time continuous movement updates from Telegram (edited_message with location).
        """
        user = edited_msg.get("from", {})
        user_id = str(user.get("id", ""))
        from config import load_config
        cfg = load_config()
        allowed = str(cfg.get("telegram_allowed_user_id", "")).strip()
        if allowed and user_id != allowed:
            return

        loc = edited_msg.get("location")
        if not loc:
            return

        lat = loc.get("latitude")
        lon = loc.get("longitude")
        acc = loc.get("horizontal_accuracy", 0.0)
        heading = loc.get("heading")
        live_period = loc.get("live_period")

        if lat is None or lon is None:
            return

        cur = self.get_location()
        dist_moved = 0.0
        if cur and cur.get("latitude") and cur.get("longitude"):
            dist_moved = haversine_distance(cur["latitude"], cur["longitude"], float(lat), float(lon))

        new_addr = ""
        if dist_moved > 50.0 or not cur or not cur.get("address"):
            new_addr = self.reverse_geocode(float(lat), float(lon))
        else:
            new_addr = cur.get("address", "")

        updated = self.update_location(
            lat=float(lat),
            lon=float(lon),
            accuracy=float(acc),
            address=new_addr,
            is_live=True,
            live_period=live_period,
            heading=heading
        )
        print(f"[LocationService] Live movement update: {lat:.5f}, {lon:.5f} (moved {dist_moved:.1f}m) -> {new_addr}")

        if hasattr(bridge, "island_app") and bridge.island_app:
            try:
                if dist_moved > 100.0:
                    bridge.island_app.run_on_ui(lambda: bridge.island_app._show_reply(
                        "🟢 Live GPS: Movement Detected",
                        f"Updated to {new_addr} ({lat:.4f}, {lon:.4f})",
                        action={
                            "label": "🗺️ View on Google Maps",
                            "tag": "act_open_maps",
                            "url": f"https://www.google.com/maps/@{lat},{lon},15z"
                        },
                        speak=False
                    ))
            except Exception:
                pass

    def clear_location(self):
        """Clears stored location data (revokes permission)."""
        with self._lock:
            if os.path.exists(self.location_file):
                try:
                    os.remove(self.location_file)
                except Exception:
                    pass

    def reverse_geocode(self, lat: float, lon: float) -> str:
        """Reverse geocodes lat/lon into a clean human-readable address."""
        url = f"{NOMINATIM_BASE}/reverse?format=json&lat={lat}&lon={lon}&zoom=18&addressdetails=1"
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=5) as response:
                res = json.loads(response.read().decode("utf-8"))
                addr = res.get("address", {})
                parts = []
                for k in ["road", "neighbourhood", "suburb", "city", "town", "state"]:
                    if k in addr and addr[k] not in parts:
                        parts.append(addr[k])
                if parts:
                    return ", ".join(parts)
                return res.get("display_name", f"{lat:.4f}, {lon:.4f}")
        except Exception:
            return f"{lat:.4f}, {lon:.4f}"

    def request_location_from_telegram(
        self,
        bot_token: Optional[str] = None,
        chat_id: Optional[str] = None
    ) -> bool:
        """
        Sends Telegram prompt with '📍 Share Current Location' button (request_location=True).
        """
        from config import load_config
        cfg = load_config()
        token = bot_token or cfg.get("telegram_bot_token", "")
        target_chat = chat_id or cfg.get("telegram_allowed_user_id", "")
        if not token or not target_chat:
            print("[LocationService] Telegram bot token or allowed_user_id not configured.")
            return False

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        payload = {
            "chat_id": str(target_chat),
            "text": (
                "📍 <b>Friday Location Access Options:</b>\n\n"
                "Sir, choose how you want to share your location with Friday:\n\n"
                "1️⃣ <b>Instant Snapshot:</b> Tap the button below to share your current spot.\n"
                "2️⃣ <b>Continuous Live Tracking:</b> Tap the 📎 <b>Paperclip</b> next to your chat bar, "
                "choose <b>Location</b>, and select <b>'Share My Live Location for 8 Hours'</b>.\n\n"
                "<i>Friday will track your movements and always find the nearest places around you in real time!</i>"
            ),
            "parse_mode": "HTML",
            "reply_markup": {
                "keyboard": [
                    [{"text": "📍 Share Current Location", "request_location": True}],
                    [{"text": "❌ Cancel"}]
                ],
                "resize_keyboard": True,
                "one_time_keyboard": True
            }
        }

        try:
            req = urllib.request.Request(
                url,
                data=json.dumps(payload).encode("utf-8"),
                headers={"Content-Type": "application/json"}
            )
            with urllib.request.urlopen(req, timeout=6) as resp:
                res_data = json.loads(resp.read().decode("utf-8"))
                return res_data.get("ok", False)
        except Exception as e:
            print(f"[LocationService] Failed to send Telegram GPS request: {e}")
            return False

    def attach_to_telegram_bridge(self, bridge: Any):
        """
        Hooks into TelegramBridge._handle_message, _execute_plan_direct, and _send_command_dashboard at runtime.
        Captures msg['location'], adds location buttons, and executes queries without altering telegram_bridge.py on disk.
        """
        if not bridge:
            return
        if getattr(bridge, "_location_attached", None) is True:
            return
        bridge._location_attached = True

        original_handle_message = bridge._handle_message

        def location_aware_handle_message(msg: dict):
            chat_id = msg.get("chat", {}).get("id")

            # 1. User shared live hardware GPS from their phone
            if "location" in msg:
                loc = msg["location"]
                lat = loc.get("latitude")
                lon = loc.get("longitude")
                acc = loc.get("horizontal_accuracy", 0.0)
                live_period = loc.get("live_period")
                heading = loc.get("heading")
                is_live = bool(live_period and int(live_period) > 0)

                if lat is not None and lon is not None:
                    updated = self.update_location(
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
                        if hasattr(bridge, "island_app") and bridge.island_app:
                            try:
                                bridge.island_app.run_on_ui(lambda: bridge.island_app._show_reply(
                                    f"🟢 Live GPS Active ({hrs}h)",
                                    f"Continuous tracking active for BruceB.\nInitial spot: {addr}",
                                    action={
                                        "label": "🗺️ View on Google Maps",
                                        "tag": "act_open_maps",
                                        "url": f"https://www.google.com/maps/@{lat},{lon},15z"
                                    },
                                    speak=True
                                ))
                            except Exception:
                                pass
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
                        if hasattr(bridge, "island_app") and bridge.island_app:
                            try:
                                bridge.island_app.run_on_ui(lambda: bridge.island_app._show_reply(
                                    "📍 GPS Location Granted",
                                    f"Location updated to {addr} ({lat:.4f}, {lon:.4f})",
                                    action={
                                        "label": "🗺️ View on Google Maps",
                                        "tag": "act_open_maps",
                                        "url": f"https://www.google.com/maps/@{lat},{lon},15z"
                                    },
                                    speak=True
                                ))
                            except Exception:
                                pass
                    return

            # 2. User clicked Cancel on custom keyboard
            text = msg.get("text", "").strip()
            if text == "❌ Cancel":
                bridge.send_message(
                    chat_id,
                    "Location request cancelled, Sir.",
                    reply_markup={"remove_keyboard": True}
                )
                return

            return original_handle_message(msg)

        bridge._handle_message = location_aware_handle_message

        # Wrap _execute_plan_direct for Telegram chat queries
        original_execute_plan_direct = bridge._execute_plan_direct

        def location_aware_execute_plan_direct(chat_id: Any, plan: Dict[str, Any], raw: str):
            p_type = plan.get("type", "")
            if p_type == "LOCATION_SEARCH":
                cat = plan.get("category", "medicals")
                if not self.is_location_granted():
                    self.request_location_from_telegram(bridge.bot_token, chat_id)
                    return
                res = self.find_nearby_places(cat)
                places = res.get("places", [])
                maps_url = res.get("maps_search_url", "")
                summary = res.get("voice_summary", "")

                lines = [f"📍 <b>{html.escape(res.get('display_category', cat.title()))} Near You:</b>\n"]
                if places:
                    for i, p in enumerate(places[:5], 1):
                        p_name = html.escape(p["name"])
                        p_dist = html.escape(p["distance_str"])
                        p_addr = html.escape(p["address"])
                        p_url = p["maps_url"]
                        lines.append(f"{i}. <a href=\"{p_url}\"><b>{p_name}</b></a> ({p_dist})\n   <i>{p_addr}</i>")
                    lines.append(f"\n🗺️ <a href=\"{maps_url}\"><b>Open All on Google Maps</b></a>")
                else:
                    lines.append(html.escape(summary))
                    if maps_url:
                        lines.append(f"\n🗺️ <a href=\"{maps_url}\"><b>Search on Google Maps</b></a>")
                bridge.send_message(chat_id, "\n".join(lines))
                return

            elif p_type == "LOCATION_CURRENT":
                if not self.is_location_granted():
                    self.request_location_from_telegram(bridge.bot_token, chat_id)
                    return
                loc = self.get_location() or {}
                lat = loc.get("latitude", 0.0)
                lon = loc.get("longitude", 0.0)
                addr = loc.get("address", "")
                is_live = self.is_live_tracking_active()
                maps_url = f"https://www.google.com/maps/@{lat},{lon},15z"
                live_badge = "🟢 <b>Live Tracking: Active</b>\n" if is_live else ""
                bridge.send_message(
                    chat_id,
                    f"📍 <b>Your Current Location:</b>\n\n"
                    f"{live_badge}"
                    f"Area: <b>{html.escape(addr)}</b>\n"
                    f"Coordinates: <code>{lat:.5f}, {lon:.5f}</code>\n\n"
                    f"🗺️ <a href=\"{maps_url}\"><b>View on Google Maps</b></a>"
                )
                return

            elif p_type == "LOCATION_LIVE_STATUS":
                is_active = self.is_live_tracking_active()
                loc = self.get_location() or {}
                if is_active:
                    rem_sec = max(0, int(loc.get("live_expires_at", 0) - time.time()))
                    hrs = rem_sec // 3600
                    mins = (rem_sec % 3600) // 60
                    addr = loc.get("address", "Current area")
                    lat = loc.get("latitude", 0.0)
                    lon = loc.get("longitude", 0.0)
                    bridge.send_message(
                        chat_id,
                        f"🟢 <b>Continuous Live GPS Tracking Active</b>\n\n"
                        f"Remaining Time: <b>{hrs}h {mins}m</b>\n"
                        f"Current Spot: <b>{html.escape(addr)}</b>\n"
                        f"Coordinates: <code>{lat:.5f}, {lon:.5f}</code>\n\n"
                        f"Friday is automatically receiving updates as you move."
                    )
                else:
                    bridge.send_message(
                        chat_id,
                        "📍 <b>Live Tracking Inactive</b>\n\n"
                        "Continuous tracking is currently off, Sir.\n\n"
                        "To start continuous tracking, tap the 📎 <b>Paperclip</b> next to your chat bar, select <b>Location</b>, and choose <b>'Share My Live Location for 8 Hours'</b>."
                    )
                return

            elif p_type == "LOCATION_STOP_LIVE":
                self.stop_live_tracking()
                bridge.send_message(chat_id, "⏹️ <b>Continuous Live Tracking Stopped</b>\n\nFriday has stopped tracking your live movement, Sir.")
                return

            elif p_type == "LOCATION_REQUEST":
                self.request_location_from_telegram(bridge.bot_token, chat_id)
                return

            return original_execute_plan_direct(chat_id, plan, raw)

        bridge._execute_plan_direct = location_aware_execute_plan_direct

        # Hook into bridge.session.get to stream continuous updates from edited_message
        if hasattr(bridge, "session") and hasattr(bridge.session, "get"):
            original_session_get = bridge.session.get

            def live_location_session_get(url, *args, **kwargs):
                resp = original_session_get(url, *args, **kwargs)
                if "getUpdates" in str(url) and getattr(resp, "status_code", 0) == 200:
                    try:
                        data = resp.json()
                        for update in data.get("result", []):
                            edited = update.get("edited_message")
                            if edited and "location" in edited:
                                self._handle_live_location_update(bridge, edited)
                    except Exception:
                        pass
                return resp

            bridge.session.get = live_location_session_get

        # Wrap _send_command_dashboard to add "📍 Share Location" button
        if hasattr(bridge, "_send_command_dashboard"):
            def location_aware_send_command_dashboard(chat_id: Any):
                text = (
                    "🤖 <b>Friday Command Dashboard</b>\n"
                    "<i>Tap any quick button below or type any command:</i>\n\n"
                    "🖥️ <b>PC & Controls:</b> <code>/screen</code>, <code>/lock</code>, <code>/timer</code>, <code>/stop</code>, <code>/do</code>\n"
                    "📁 <b>Files & Clip:</b> <code>/find</code>, <code>/findin</code>, <code>/get</code>, <code>/clip</code>, <code>/inbox</code>\n"
                    "⚡ <b>Routines & Tasks:</b> <code>/routines</code>, <code>/tasks</code>, <code>/cancel</code>, <code>/diag</code>, <code>/focus</code>\n"
                    "🧠 <b>AI & Memory:</b> <code>/prompt</code>, <code>/type</code>, <code>/note</code>, <code>/memory</code>, <code>/forget</code>\n"
                    "📍 <b>Location & GPS:</b> <code>/location</code>, <code>/sharelocation</code>, <code>/gps</code>\n"
                    "🔐 <b>Security:</b> <code>/setpin</code>, <code>/changepin</code>, <code>/lockbot</code>, <code>/audit</code>"
                )
                kb = {
                    "inline_keyboard": [
                        [
                            {"text": "🖥️ Screenshot", "callback_data": "act:cmd:screen"},
                            {"text": "📋 Clipboard", "callback_data": "act:cmd:clip"},
                            {"text": "⚡ Routines", "callback_data": "act:cmd:routines"}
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
                            {"text": "📍 Share Location", "callback_data": "act:cmd:location"},
                            {"text": "📖 Complete Command Manual", "callback_data": "act:cmd:help_full"}
                        ]
                    ]
                }
                bridge.send_message(chat_id, text, reply_markup=kb, parse_mode="HTML")

            bridge._send_command_dashboard = location_aware_send_command_dashboard

    def find_nearby_places(
        self,
        category_query: str,
        radius_m: int = 3500,
        limit: int = 5
    ) -> Dict[str, Any]:
        """
        Searches nearby amenities using OpenStreetMap Nominatim.
        Returns sorted places by distance, Google Maps link, and voice summary.
        """
        loc = self.get_location()
        if not loc or not self.is_location_granted():
            return {
                "status": "permission_required",
                "message": "GPS location is not authorized yet. Please authorize location via Telegram.",
                "category": category_query,
                "places": []
            }

        lat = float(loc["latitude"])
        lon = float(loc["longitude"])
        user_address = loc.get("address", "")

        clean_cat = category_query.strip().lower()
        mapping = AMENITY_MAP.get(clean_cat, {
            "query": clean_cat,
            "display": clean_cat.title(),
            "osm_key": "amenity",
            "osm_val": clean_cat
        })

        search_query = mapping["query"]
        display_category = mapping["display"]

        # Calculate bounding box for Nominatim
        dlat = radius_m / 111000.0
        cos_lat = math.cos(math.radians(lat))
        dlon = radius_m / (111000.0 * cos_lat) if abs(cos_lat) > 0.001 else dlat

        left = lon - dlon
        top = lat + dlat
        right = lon + dlon
        bottom = lat - dlat

        places = []
        try:
            encoded_q = urllib.parse.quote(search_query)
            url = (
                f"{NOMINATIM_BASE}/search?format=json&q={encoded_q}&bounded=1"
                f"&viewbox={left:.6f},{top:.6f},{right:.6f},{bottom:.6f}"
                f"&limit=12&addressdetails=1"
            )
            req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(req, timeout=6) as resp:
                data = json.loads(resp.read().decode("utf-8"))
                for item in data:
                    try:
                        plat = float(item["lat"])
                        plon = float(item["lon"])
                        dist = haversine_distance(lat, lon, plat, plon)
                        if dist <= radius_m * 1.5:
                            raw_name = item.get("name")
                            if not raw_name:
                                raw_name = item.get("display_name", "").split(",")[0]
                            
                            addr_dict = item.get("address", {})
                            parts = []
                            for k in ["road", "neighbourhood", "suburb", "city"]:
                                if k in addr_dict and addr_dict[k] not in parts:
                                    parts.append(addr_dict[k])
                            place_addr = ", ".join(parts) if parts else item.get("display_name", "").split(",")[1:3]
                            if isinstance(place_addr, list):
                                place_addr = ", ".join(x.strip() for x in place_addr)

                            place_url = f"https://www.google.com/maps/search/?api=1&query={plat},{plon}"
                            places.append({
                                "name": raw_name.strip(),
                                "distance_m": dist,
                                "distance_str": format_distance(dist),
                                "lat": plat,
                                "lon": plon,
                                "address": str(place_addr).strip(),
                                "maps_url": place_url
                            })
                    except Exception:
                        continue
        except Exception as e:
            print(f"[LocationService] Search exception: {e}")

        # Sort places by distance ascending
        places.sort(key=lambda x: x["distance_m"])
        top_places = places[:limit]

        # Multi-place Google Maps search URL
        maps_search_url = (
            f"https://www.google.com/maps/search/{urllib.parse.quote(search_query)}/"
            f"@{lat:.5f},{lon:.5f},15z"
        )

        if top_places:
            nearest = top_places[0]
            voice_summary = (
                f"Found {len(top_places)} {display_category} near you, Sir. "
                f"Nearest is {nearest['name']}, {nearest['distance_str']} away."
            )
        else:
            voice_summary = (
                f"I couldn't find specific {display_category} in your immediate area, Sir. "
                f"Opening Google Maps around your location."
            )

        return {
            "status": "success",
            "category": clean_cat,
            "display_category": display_category,
            "total_found": len(top_places),
            "places": top_places,
            "maps_search_url": maps_search_url,
            "voice_summary": voice_summary,
            "user_address": user_address
        }


location_service = LocationService()
