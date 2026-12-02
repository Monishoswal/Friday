"""
Tests for Friday's Offline Neural Voice Cloner and HEARME.wav Reference Matching.
"""
import os
import time
import pytest
import numpy as np
from voice_cloner import voice_cloner
from tts_engine import tts_engine


def test_voice_cloner_finds_reference_audio():
    """Verify voice_cloner automatically finds the user-provided HEARME.wav reference."""
    ref_path = voice_cloner.find_reference_audio()
    assert ref_path is not None, "HEARME.wav reference audio was not found"
    assert os.path.exists(ref_path), f"Reference path {ref_path} does not exist"
    assert os.path.getsize(ref_path) > 1000, "Reference audio file is empty or corrupted"


def test_voice_cloner_audio_characteristics():
    """Verify audio analysis extracts correct pitch, cadence, and pause characteristics."""
    profile = voice_cloner.get_active_profile()
    assert profile is not None
    assert profile.get("sample_rate") == 24000
    # Mean pitch must match female voice range (~180-230 Hz)
    f0 = profile.get("mean_pitch_f0", 0)
    assert 180 <= f0 <= 230, f"Unexpected mean pitch F0: {f0} Hz"
    assert 1.0 <= profile.get("speech_rate") <= 1.30
    assert profile.get("voice_key") == "af_heart"
    assert profile.get("voice_gender") == "female"


def test_voice_cloner_offline_model_available():
    """Verify Kokoro ONNX model weights and voices are present and offline."""
    assert voice_cloner.is_available() is True
    assert os.path.exists(voice_cloner.model_path), "Kokoro ONNX model missing"
    assert os.path.exists(voice_cloner.voices_path), "Voices binary missing"
    # RAM footprint check: model must be lightweight (< 350MB for FP32, < 150MB for INT8)
    model_size_mb = os.path.getsize(voice_cloner.model_path) / (1024 * 1024)
    assert model_size_mb < 350, f"Model size too large: {model_size_mb} MB"
    assert os.path.exists(voice_cloner.int8_model_path)
    assert os.path.getsize(voice_cloner.int8_model_path) / (1024 * 1024) < 150


def test_voice_cloner_synthesizes_speech():
    """Verify voice_cloner generates 24kHz float32 audio matching cloned voice."""
    res = voice_cloner.synthesize("Online, Sir.")
    assert res is not None
    samples, sr = res
    assert sr == 24000
    assert isinstance(samples, np.ndarray)
    assert len(samples) > 0
    assert samples.dtype == np.float32


def test_voice_cloner_disk_caching():
    """Verify voice_cloner caches speech to disk for zero-latency playback."""
    phrase = "Testing voice caching Sir."
    res1 = voice_cloner.synthesize(phrase)
    assert res1 is not None

    cache_file = voice_cloner._get_cache_path(phrase)
    assert os.path.exists(cache_file), f"Cache file {cache_file} was not created"

    # Second load must be instant from cache
    t0 = time.time()
    res2 = voice_cloner.synthesize(phrase)
    load_time = time.time() - t0
    assert res2 is not None
    assert load_time < 0.1, f"Cached load took too long: {load_time}s"


def test_tts_engine_integration():
    """Verify tts_engine speak_async delegates to neural voice cloner."""
    done = []
    tts_engine.speak_async("Standing by, Sir.", on_done=lambda: done.append(True))
    for _ in range(40):
        if done:
            break
        time.sleep(0.1)
    assert len(done) == 1
    assert tts_engine.is_echo("Standing by, Sir.") is True


def test_tts_engine_instant_interruption():
    """Verify tts_engine.stop() terminates audio playback immediately."""
    tts_engine.speak_async("A long monologue that should be interrupted immediately.")
    time.sleep(0.1)
    tts_engine.stop()
    assert tts_engine.is_speaking is False
    assert tts_engine.current_text == ""
