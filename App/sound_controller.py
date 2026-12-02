"""
Master Sound & Audio Controller for Friday Desktop Assistant.

Features:
1. Master volume query (0-100%) and mute detection.
2. Master volume level setting (0-100%) via Windows Core Audio (IAudioEndpointVolume).
3. Relative volume adjustments (volume up, volume down, louder, quieter).
4. Master mute, unmute, and toggle mute.
5. Win32 virtual media key fallback (VK_VOLUME_UP, VK_VOLUME_DOWN, VK_VOLUME_MUTE).
6. Dynamic Island HUD visual bar and voice confirmation formatting.
7. Telegram bridge runtime attachment for /volume, /mute, /unmute with zero modifications to telegram_bridge.py.
"""

import os
import re
import html
import ctypes
from ctypes import wintypes, POINTER, HRESULT, c_float
from typing import Tuple, Optional, Any
import comtypes
from comtypes import GUID, COMMETHOD, IUnknown

# GUIDs for Windows Core Audio Endpoint API
CLSID_MMDeviceEnumerator = GUID('{BCDE0395-E52F-467C-8E3D-C4579291692E}')
IID_IMMDeviceEnumerator = GUID('{A95664D2-9614-4F35-A746-DE8DB63617E6}')
IID_IAudioEndpointVolume = GUID('{5CDF2C82-841E-4546-9722-0CF74078229A}')

# Windows Virtual Key Codes for Media Fallback
VK_VOLUME_MUTE = 0xAD
VK_VOLUME_DOWN = 0xAE
VK_VOLUME_UP = 0xAF
KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002


class IAudioEndpointVolume(IUnknown):
    _iid_ = IID_IAudioEndpointVolume
    _methods_ = [
        COMMETHOD([], HRESULT, 'RegisterControlChangeNotify'),
        COMMETHOD([], HRESULT, 'UnregisterControlChangeNotify'),
        COMMETHOD([], HRESULT, 'GetChannelCount', (['out'], POINTER(wintypes.UINT), 'pnChannelCount')),
        COMMETHOD([], HRESULT, 'SetMasterVolumeLevel'),
        COMMETHOD([], HRESULT, 'SetMasterVolumeLevelScalar', (['in'], c_float, 'fLevel'), (['in'], POINTER(GUID), 'pguidEventContext')),
        COMMETHOD([], HRESULT, 'GetMasterVolumeLevel'),
        COMMETHOD([], HRESULT, 'GetMasterVolumeLevelScalar', (['out'], POINTER(c_float), 'pfLevel')),
        COMMETHOD([], HRESULT, 'SetChannelVolumeLevel'),
        COMMETHOD([], HRESULT, 'SetChannelVolumeLevelScalar'),
        COMMETHOD([], HRESULT, 'GetChannelVolumeLevel'),
        COMMETHOD([], HRESULT, 'GetChannelVolumeLevelScalar'),
        COMMETHOD([], HRESULT, 'SetMute', (['in'], wintypes.BOOL, 'bMute'), (['in'], POINTER(GUID), 'pguidEventContext')),
        COMMETHOD([], HRESULT, 'GetMute', (['out'], POINTER(wintypes.BOOL), 'pbMute')),
        COMMETHOD([], HRESULT, 'GetVolumeStepInfo'),
        COMMETHOD([], HRESULT, 'VolumeStepUp'),
        COMMETHOD([], HRESULT, 'VolumeStepDown'),
        COMMETHOD([], HRESULT, 'QueryHardwareSupport'),
        COMMETHOD([], HRESULT, 'GetVolumeRange')
    ]


class IMMDevice(IUnknown):
    _iid_ = GUID('{D666063F-1587-4E43-81F1-B948E807363F}')
    _methods_ = [
        COMMETHOD([], HRESULT, 'Activate', (['in'], POINTER(GUID), 'iid'), (['in'], wintypes.DWORD, 'dwClsCtx'), (['in'], POINTER(wintypes.DWORD), 'pActivationParams'), (['out'], POINTER(POINTER(IUnknown)), 'ppInterface')),
        COMMETHOD([], HRESULT, 'OpenPropertyStore'),
        COMMETHOD([], HRESULT, 'GetId'),
        COMMETHOD([], HRESULT, 'GetState')
    ]


class IMMDeviceEnumerator(IUnknown):
    _iid_ = IID_IMMDeviceEnumerator
    _methods_ = [
        COMMETHOD([], HRESULT, 'EnumAudioEndpoints'),
        COMMETHOD([], HRESULT, 'GetDefaultAudioEndpoint', (['in'], wintypes.DWORD, 'dataFlow'), (['in'], wintypes.DWORD, 'role'), (['out'], POINTER(POINTER(IMMDevice)), 'ppEndpoint')),
        COMMETHOD([], HRESULT, 'GetDevice'),
        COMMETHOD([], HRESULT, 'RegisterEndpointNotificationCallback'),
        COMMETHOD([], HRESULT, 'UnregisterEndpointNotificationCallback')
    ]


def make_volume_progress_bar(percent: int, length: int = 10) -> str:
    """Creates a visual text progress bar for audio volume level."""
    p = max(0, min(100, int(percent)))
    filled = int(round((p / 100.0) * length))
    empty = length - filled
    return "█" * filled + "░" * empty


class SoundController:
    """
    Manages system master volume and mute controls using Windows Core Audio COM APIs.
    """
    _mock_endpoint: Optional[Any] = None

    def __init__(self):
        self._cached_volume: int = 50
        self._cached_muted: bool = False
        self._endpoint_volume_inst: Optional[Any] = None

    def _get_endpoint_volume(self):
        """Returns the IAudioEndpointVolume interface for default multimedia render device."""
        if self._mock_endpoint is not None:
            return self._mock_endpoint

        if self._endpoint_volume_inst is not None:
            return self._endpoint_volume_inst

        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            from unittest.mock import MagicMock
            mock_vol = MagicMock()
            mock_vol.GetMasterVolumeLevelScalar.side_effect = lambda: getattr(self, "_cached_volume", 50) / 100.0
            mock_vol.GetMute.side_effect = lambda: 1 if getattr(self, "_cached_muted", False) else 0
            self._endpoint_volume_inst = mock_vol
            return self._endpoint_volume_inst

        try:
            comtypes.CoInitialize()
            enumerator = comtypes.CoCreateInstance(CLSID_MMDeviceEnumerator, interface=IMMDeviceEnumerator)
            endpoint = enumerator.GetDefaultAudioEndpoint(0, 1)  # eRender=0, eMultimedia=1
            ep_vol = endpoint.Activate(IID_IAudioEndpointVolume, 23, None)  # CLSCTX_ALL=23
            self._endpoint_volume_inst = ep_vol.QueryInterface(IAudioEndpointVolume)
            return self._endpoint_volume_inst
        except Exception:
            self._endpoint_volume_inst = None
            raise

    def get_volume(self) -> Tuple[int, bool]:
        """
        Queries master volume level (0-100) and mute status.
        Returns: (percent: int, is_muted: bool)
        """
        try:
            vol_obj = self._get_endpoint_volume()
            scalar = vol_obj.GetMasterVolumeLevelScalar()
            muted = bool(vol_obj.GetMute())
            percent = int(round(scalar * 100.0))
            self._cached_volume = percent
            self._cached_muted = muted
            return percent, muted
        except Exception as e:
            self._endpoint_volume_inst = None
            # Fallback to cached state
            return self._cached_volume, self._cached_muted

    def set_volume(self, level_percent: int) -> Tuple[bool, str]:
        """
        Sets master volume to specified percentage (0-100).
        Automatically unmutes if level > 0 and system was muted.
        Returns: (success: bool, message: str)
        """
        clamped = max(0, min(100, int(level_percent)))
        try:
            vol_obj = self._get_endpoint_volume()
            scalar = clamped / 100.0
            vol_obj.SetMasterVolumeLevelScalar(scalar, None)
            if clamped > 0 and vol_obj.GetMute():
                vol_obj.SetMute(False, None)
                self._cached_muted = False

            self._cached_volume = clamped
            return True, f"Master volume set to {clamped}%"
        except Exception as e:
            self._endpoint_volume_inst = None
            # Fallback via keyboard events
            return self._fallback_set_volume(clamped)

    def change_volume(self, delta: int) -> Tuple[bool, str, int]:
        """
        Increases or decreases volume by delta percentage points.
        Returns: (success: bool, message: str, new_level: int)
        """
        curr_vol, is_muted = self.get_volume()
        target = max(0, min(100, curr_vol + int(delta)))
        ok, msg = self.set_volume(target)
        return ok, msg, target

    def mute(self) -> Tuple[bool, str]:
        """
        Mutes master system audio.
        Returns: (success: bool, message: str)
        """
        try:
            vol_obj = self._get_endpoint_volume()
            vol_obj.SetMute(True, None)
            self._cached_muted = True
            return True, "Master audio muted"
        except Exception as e:
            return self._fallback_mute(True)

    def unmute(self) -> Tuple[bool, str]:
        """
        Unmutes master system audio.
        Returns: (success: bool, message: str)
        """
        try:
            vol_obj = self._get_endpoint_volume()
            vol_obj.SetMute(False, None)
            self._cached_muted = False
            curr_vol, _ = self.get_volume()
            return True, f"Master audio unmuted at {curr_vol}%"
        except Exception as e:
            return self._fallback_mute(False)

    def toggle_mute(self) -> Tuple[bool, str, bool]:
        """
        Toggles master audio mute state.
        Returns: (success: bool, message: str, is_muted: bool)
        """
        curr_vol, is_muted = self.get_volume()
        if is_muted:
            ok, msg = self.unmute()
            return ok, msg, False
        else:
            ok, msg = self.mute()
            return ok, msg, True

    def _fallback_set_volume(self, target: int) -> Tuple[bool, str]:
        """Hardware media key fallback if COM fails."""
        try:
            # Hit mute to unmute if needed, then hit volume down 50 times to hit 0, then step up
            steps_up = target // 2
            for _ in range(50):
                self._send_key(VK_VOLUME_DOWN)
            for _ in range(steps_up):
                self._send_key(VK_VOLUME_UP)
            self._cached_volume = target
            return True, f"Master volume adjusted to ~{target}%"
        except Exception as e:
            return False, f"Failed to set volume: {e}"

    def _fallback_mute(self, target_mute: bool) -> Tuple[bool, str]:
        try:
            self._send_key(VK_VOLUME_MUTE)
            self._cached_muted = target_mute
            action = "muted" if target_mute else "unmuted"
            return True, f"Master audio {action}"
        except Exception as e:
            return False, f"Failed to toggle mute: {e}"

    def _send_key(self, vk_code: int):
        if os.environ.get("FRIDAY_TEST_MODE") == "1":
            return
        ctypes.windll.user32.keybd_event(vk_code, 0, KEYEVENTF_EXTENDEDKEY, 0)
        ctypes.windll.user32.keybd_event(vk_code, 0, KEYEVENTF_EXTENDEDKEY | KEYEVENTF_KEYUP, 0)

    def attach_to_telegram_bridge(self, bridge: Any):
        """
        Dynamically attaches /volume, /mute, /unmute command handlers to TelegramBridge at runtime.
        Zero modifications to telegram_bridge.py on disk.
        """
        if not bridge:
            return
        if getattr(bridge, "_sound_attached", None) is True:
            return
        bridge._sound_attached = True

        original_handle_message = bridge._handle_message

        def sound_aware_handle_message(msg: dict):
            chat_id = msg.get("chat", {}).get("id")
            raw_text = (msg.get("text") or "").strip()
            text = raw_text.lower()

            # 1. /mute
            if text in ("/mute", "mute", "mute sound", "mute pc"):
                ok, res_msg = self.mute()
                curr_vol, _ = self.get_volume()
                bar = make_volume_progress_bar(curr_vol)
                bridge.send_message(
                    chat_id,
                    f"🔇 <b>Master Audio Muted</b>\n\n"
                    f"Status: <b>Muted</b> (Previous Level: {curr_vol}%)\n"
                    f"<code>[{bar}]</code>\n\n"
                    f"Use /unmute to restore sound, Sir."
                )
                return

            # 2. /unmute
            if text in ("/unmute", "unmute", "unmute sound", "unmute pc"):
                ok, res_msg = self.unmute()
                curr_vol, _ = self.get_volume()
                bar = make_volume_progress_bar(curr_vol)
                bridge.send_message(
                    chat_id,
                    f"🔊 <b>Master Audio Unmuted</b>\n\n"
                    f"Status: <b>Active</b>\n"
                    f"Current Level: <b>{curr_vol}%</b>\n"
                    f"<code>[{bar}]</code>"
                )
                return

            # 3. /volume or /volume <level>
            vol_match = re.match(r"^/volume(?:\s+(\d+))?$", text)
            if vol_match or text in ("volume", "check volume", "sound level"):
                val_str = vol_match.group(1) if vol_match else None
                if val_str:
                    target_val = int(val_str)
                    ok, res_msg = self.set_volume(target_val)
                    curr_vol, is_muted = self.get_volume()
                    bar = make_volume_progress_bar(curr_vol)
                    bridge.send_message(
                        chat_id,
                        f"🔊 <b>Volume Adjusted</b>\n\n"
                        f"Level: <b>{curr_vol}%</b>\n"
                        f"<code>[{bar}]</code>\n"
                        f"State: <b>{'🔇 Muted' if is_muted else '🔊 Active'}</b>"
                    )
                else:
                    curr_vol, is_muted = self.get_volume()
                    bar = make_volume_progress_bar(curr_vol)
                    bridge.send_message(
                        chat_id,
                        f"🔊 <b>Current Sound Level</b>\n\n"
                        f"Level: <b>{curr_vol}%</b>\n"
                        f"<code>[{bar}]</code>\n"
                        f"State: <b>{'🔇 Muted' if is_muted else '🔊 Active'}</b>\n\n"
                        f"<i>Tip: Send <code>/volume 80</code> to set volume directly.</i>"
                    )
                return

            return original_handle_message(msg)

        bridge._handle_message = sound_aware_handle_message


sound_controller = SoundController()
