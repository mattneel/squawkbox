"""Tests for squawkbox.tts — requires pocket-tts model download."""

import pytest
import torch

from squawkbox.tts import TTS, BUILTIN_VOICES, DEFAULT_VOICE


@pytest.fixture(scope="module")
def tts():
    return TTS()


@pytest.fixture(scope="module")
def default_state(tts):
    return tts.get_voice_state()


def test_sample_rate(tts):
    assert tts.sample_rate == 24000


def test_builtin_voices_available():
    assert "alba" in BUILTIN_VOICES
    assert len(BUILTIN_VOICES) >= 8


def test_default_voice_state(tts):
    state = tts.get_voice_state()
    assert isinstance(state, dict)
    assert len(state) > 0


def test_predefined_voice_state(tts):
    for name in BUILTIN_VOICES[:2]:
        state = tts.get_voice_state(name)
        assert isinstance(state, dict)
        assert len(state) > 0


def test_synthesize_returns_tensor(tts, default_state):
    audio = tts.synthesize("Hello.", default_state)
    assert isinstance(audio, torch.Tensor)
    assert audio.dtype == torch.float32
    assert audio.ndim == 1
    assert audio.shape[0] > 0


def test_synthesize_stream_yields_chunks(tts, default_state):
    chunks = list(tts.synthesize_stream("Hello.", default_state))
    assert len(chunks) > 0
    for chunk in chunks:
        assert isinstance(chunk, torch.Tensor)
        assert chunk.dtype == torch.float32
        assert chunk.ndim == 1
        assert chunk.shape[0] > 0


def test_cache_and_reload_voice_state(tts, tmp_path):
    state = tts.get_voice_state()
    cache_path = tmp_path / "voice.safetensors"
    tts.cache_voice_state(state, cache_path)
    assert cache_path.exists()

    reloaded = tts.get_voice_state(cache_path)
    assert isinstance(reloaded, dict)
    assert len(reloaded) > 0


def test_wav_prefers_safetensors_cache(tts, tmp_path):
    """If a .safetensors file exists alongside a .wav, it should be used."""
    state = tts.get_voice_state()

    # Create a fake wav and a real safetensors cache
    wav_path = tmp_path / "test.wav"
    wav_path.write_bytes(b"fake wav")  # won't be read
    cache_path = tmp_path / "test.safetensors"
    tts.cache_voice_state(state, cache_path)

    # Should load from safetensors, not the fake wav
    reloaded = tts.get_voice_state(wav_path)
    assert isinstance(reloaded, dict)


def test_voice_cloning_from_wav(tts, tmp_path):
    """Voice cloning from arbitrary wav requires the gated model."""
    if not tts.supports_cloning:
        pytest.skip("Voice cloning not available (needs HF gated model)")

    import wave
    import numpy as np

    state = tts.get_voice_state()
    audio = tts.synthesize("This is a reference voice sample.", state)

    wav_path = tmp_path / "ref.wav"
    pcm = (audio.numpy() * 32767).astype(np.int16)
    with wave.open(str(wav_path), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(tts.sample_rate)
        wf.writeframes(pcm.tobytes())

    voice_state = tts.get_voice_state(wav_path)
    assert isinstance(voice_state, dict)
