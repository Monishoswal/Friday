"""
Unit tests for Friday GPS Location & Nearby Places Engine.
Tests:
1. Haversine distance calculations & formatting
2. Location caching, serialization, and expiration
3. Category mapping for medicals, grocery, stationery, etc.
4. Assistant Router pattern matching for location queries
5. Permissions matrix classification (Read-Only)
6. Nominatim search parsing, nearest-first sorting, Google Maps links
7. Telegram hook integration (location capture and cancellation)
"""

import os
import sys
import json
import time
import math
import pytest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "App")))

from location_service import (
    LocationService,
    haversine_distance,
    format_distance,
    AMENITY_MAP
)
from assistant_router import assistant_router
from permissions import classify_action, ActionCategory


def test_haversine_distance_and_formatting():
    # Distance between Gateway of India (18.9220, 72.8347) and Marine Drive (18.9438, 72.8232)
    # Approx 2.7 km
    dist = haversine_distance(18.9220, 72.8347, 18.9438, 72.8232)
    assert 2300 < dist < 3000
    assert "km" in format_distance(dist)

    # Short distance (e.g. 350 meters)
    assert format_distance(350.0) == "350 m"
    assert format_distance(999.0) == "999 m"
    assert format_distance(1050.0) == "1.1 km"
    assert format_distance(2500.0) == "2.5 km"


def test_location_cache_lifecycle(tmp_path):
    test_loc_file = str(tmp_path / "test_location.json")
    service = LocationService(location_file=test_loc_file)

    # 1. Initially no location
    assert service.is_location_granted() is False
    assert service.get_location() is None

    # 2. Update location with custom coordinates
    updated = service.update_location(
        lat=19.0760,
        lon=72.8777,
        accuracy=10.0,
        address="Mumbai, Maharashtra"
    )
    assert updated["latitude"] == 19.0760
    assert updated["longitude"] == 72.8777
    assert updated["address"] == "Mumbai, Maharashtra"
    assert service.is_location_granted() is True

    # 3. Read back location
    loc = service.get_location()
    assert loc is not None
    assert loc["latitude"] == 19.0760

    # 4. Clear / Revoke location
    service.clear_location()
    assert service.is_location_granted() is False
    assert service.get_location() is None


def test_location_expiration(tmp_path):
    test_loc_file = str(tmp_path / "test_location_exp.json")
    service = LocationService(location_file=test_loc_file)

    # Store expired entry (> 48 hours ago)
    old_time = time.time() - (50 * 3600)
    data = {
        "latitude": 19.0760,
        "longitude": 72.8777,
        "accuracy": 5.0,
        "address": "Old Location",
        "granted": True,
        "updated_at": old_time
    }
    with open(test_loc_file, "w", encoding="utf-8") as f:
        json.dump(data, f)

    assert service.is_location_granted() is False


def test_amenity_category_mappings():
    # Medicals
    assert "medical" in AMENITY_MAP
    assert "pharmacy" in AMENITY_MAP
    assert "chemist" in AMENITY_MAP
    assert AMENITY_MAP["medicals"]["query"] == "pharmacy"

    # General store
    assert "general store" in AMENITY_MAP
    assert "grocery" in AMENITY_MAP
    assert "kirana" in AMENITY_MAP

    # Stationery
    assert "stationery" in AMENITY_MAP
    assert "xerox" in AMENITY_MAP
    assert "bookstore" in AMENITY_MAP


def test_assistant_router_location_intents():
    # 1. Nearby search queries
    p1 = assistant_router.classify_and_route("find medicals near me")
    assert p1["type"] == "LOCATION_SEARCH"
    assert p1["category"] == "medicals"

    p2 = assistant_router.classify_and_route("where is the nearest pharmacy")
    assert p2["type"] == "LOCATION_SEARCH"
    assert p2["category"] == "pharmacy"

    p3 = assistant_router.classify_and_route("stationery shop around me")
    assert p3["type"] == "LOCATION_SEARCH"
    assert "stationery" in p3["category"]

    p4 = assistant_router.classify_and_route("general stores nearby")
    assert p4["type"] == "LOCATION_SEARCH"
    assert "general store" in p4["category"]

    # 2. Current location queries
    p5 = assistant_router.classify_and_route("where am i")
    assert p5["type"] == "LOCATION_CURRENT"

    p6 = assistant_router.classify_and_route("what is my current location")
    assert p6["type"] == "LOCATION_CURRENT"

    # 3. Update / request GPS
    p7 = assistant_router.classify_and_route("update my location")
    assert p7["type"] == "LOCATION_REQUEST"

    p8 = assistant_router.classify_and_route("request gps")
    assert p8["type"] == "LOCATION_REQUEST"

    p9 = assistant_router.classify_and_route("share my current location with friday")
    assert p9["type"] == "LOCATION_REQUEST"

    p10 = assistant_router.classify_and_route("i want friday to give me an option in telegram to share my current location with friday like we made for shutdown")
    assert p10["type"] == "LOCATION_REQUEST"

    p11 = assistant_router.classify_and_route("/location")
    assert p11["type"] == "LOCATION_REQUEST"

    p12 = assistant_router.classify_and_route("/livestatus")
    assert p12["type"] == "LOCATION_LIVE_STATUS"

    p13 = assistant_router.classify_and_route("stop live tracking")
    assert p13["type"] == "LOCATION_STOP_LIVE"

    # 4. Chrome and Maps routing
    p14 = assistant_router.classify_and_route("open medicals near me in chrome")
    assert p14["type"] == "LOCATION_SEARCH"
    assert p14["category"] == "medicals"

    p15 = assistant_router.classify_and_route("open maps for medicals near me")
    assert p15["type"] == "LOCATION_SEARCH"
    assert p15["category"] == "medicals"

    p16 = assistant_router.classify_and_route("Friday is not opening location and maps in chrom when asked for medicals near me")
    assert p16["type"] == "LOCATION_SEARCH"
    assert p16["category"] == "medicals"

    p17 = assistant_router.classify_and_route("show location on google maps")
    assert p17["type"] == "LOCATION_CURRENT"

    p18 = assistant_router.classify_and_route("open my location in maps")
    assert p18["type"] == "LOCATION_CURRENT"


def test_permissions_classification():
    cat1, _ = classify_action("LOCATION_SEARCH", {"category": "medicals"})
    assert cat1 == ActionCategory.READ_ONLY

    cat2, _ = classify_action("LOCATION_CURRENT")
    assert cat2 == ActionCategory.READ_ONLY

    cat3, _ = classify_action("LOCATION_REQUEST")
    assert cat3 == ActionCategory.READ_ONLY

    cat4, _ = classify_action("LOCATION_LIVE_STATUS")
    assert cat4 == ActionCategory.READ_ONLY

    cat5, _ = classify_action("LOCATION_STOP_LIVE")
    assert cat5 == ActionCategory.READ_ONLY


def test_continuous_live_location_tracking(tmp_path):
    test_loc_file = str(tmp_path / "test_live.json")
    service = LocationService(location_file=test_loc_file)

    # 1. Initially inactive
    assert service.is_live_tracking_active() is False

    # 2. Start 8-hour live tracking
    updated = service.update_location(
        lat=19.0760,
        lon=72.8777,
        accuracy=10.0,
        address="Bandra West, Mumbai",
        is_live=True,
        live_period=28800
    )
    assert updated["is_live_tracking"] is True
    assert updated["live_expires_at"] > time.time() + 28000
    assert service.is_live_tracking_active() is True

    # 3. Handle live movement update (Telegram edited_message)
    bridge = MagicMock()
    bridge.island_app = None
    edited_msg = {
        "from": {"id": 6352973948},
        "location": {
            "latitude": 19.0790,
            "longitude": 72.8810,
            "horizontal_accuracy": 8.0,
            "live_period": 28700
        }
    }
    with patch.object(service, "reverse_geocode", return_value="Khar West, Mumbai"):
        service._handle_live_location_update(bridge, edited_msg)

    loc = service.get_location()
    assert loc["latitude"] == 19.0790
    assert loc["longitude"] == 72.8810
    assert loc["address"] == "Khar West, Mumbai"
    assert service.is_live_tracking_active() is True

    # 4. Stop live tracking
    service.stop_live_tracking()
    assert service.is_live_tracking_active() is False


def test_find_nearby_places_with_mock(tmp_path):
    test_loc_file = str(tmp_path / "test_places.json")
    service = LocationService(location_file=test_loc_file)
    service.update_location(19.0760, 72.8777, address="Bandra, Mumbai")

    mock_osm_response = [
        {
            "name": "Apollo Pharmacy",
            "lat": "19.0780",
            "lon": "72.8790",
            "display_name": "Apollo Pharmacy, Linking Road, Bandra, Mumbai",
            "address": {"road": "Linking Road", "suburb": "Bandra"}
        },
        {
            "name": "Wellness Forever",
            "lat": "19.0820",
            "lon": "72.8810",
            "display_name": "Wellness Forever, Hill Road, Bandra, Mumbai",
            "address": {"road": "Hill Road", "suburb": "Bandra"}
        }
    ]

    mock_resp = MagicMock()
    mock_resp.read.return_value = json.dumps(mock_osm_response).encode("utf-8")
    mock_resp.__enter__.return_value = mock_resp

    with patch("urllib.request.urlopen", return_value=mock_resp):
        res = service.find_nearby_places("medicals", limit=5)

    assert res["status"] == "success"
    assert len(res["places"]) == 2
    # Verify nearest first
    assert res["places"][0]["name"] == "Apollo Pharmacy"
    assert "m" in res["places"][0]["distance_str"]
    assert "google.com/maps" in res["maps_search_url"]
    assert "Found 2" in res["voice_summary"]


def test_telegram_bridge_hook(tmp_path):
    bridge = MagicMock()
    bridge._handle_message = MagicMock()
    bridge.send_message = MagicMock()

    test_loc_file = str(tmp_path / "test_hook.json")
    service = LocationService(location_file=test_loc_file)
    service.attach_to_telegram_bridge(bridge)

    # 1. Simulate user sending phone GPS location
    location_msg = {
        "message_id": 101,
        "chat": {"id": 6352973948},
        "from": {"id": 6352973948},
        "location": {
            "latitude": 19.0760,
            "longitude": 72.8777,
            "horizontal_accuracy": 12.0
        }
    }
    with patch.object(service, "reverse_geocode", return_value="Bandra West, Mumbai"):
        bridge._handle_message(location_msg)

    loc = service.get_location()
    assert loc is not None
    assert loc["latitude"] == 19.0760
    assert loc["address"] == "Bandra West, Mumbai"
    assert bridge.send_message.called
    sent_args = bridge.send_message.call_args[0]
    assert "GPS Location Granted" in sent_args[1]

    # 2. Simulate user pressing Cancel button
    cancel_msg = {
        "message_id": 102,
        "chat": {"id": 6352973948},
        "from": {"id": 6352973948},
        "text": "❌ Cancel"
    }
    bridge._handle_message(cancel_msg)
    sent_cancel = bridge.send_message.call_args[0]
    assert "cancelled" in sent_cancel[1]

    # 3. Verify dashboard injection
    bridge._send_command_dashboard = MagicMock()
    bridge._location_attached = False
    service.attach_to_telegram_bridge(bridge)
    bridge._send_command_dashboard(6352973948)
    assert bridge.send_message.called
    dash_call = bridge.send_message.call_args
    kb = dash_call[1].get("reply_markup", {}).get("inline_keyboard", [])
    assert any("Share Location" in btn.get("text", "") for row in kb for btn in row)


def test_chrome_auto_launch_on_location_search():
    from island import AntigravityIsland
    mock_self = MagicMock()
    with patch("subprocess.Popen") as mock_popen, patch("app_launcher.watch_and_focus") as mock_focus:
        AntigravityIsland._launch_url_in_chrome(
            mock_self,
            "https://www.google.com/maps/search/medicals+near+me",
            display_name="Medicals - Google Maps"
        )
        assert mock_popen.called
        cmd = mock_popen.call_args[0][0]
        assert any("chrome" in part.lower() for part in cmd)
        assert any("medicals" in part for part in cmd)
        assert mock_focus.called

