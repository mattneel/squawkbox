from __future__ import annotations

import logging
import wave
from pathlib import Path

import numpy as np

from squawkbox.player import Player
from squawkbox.tts import TTS, BUILTIN_VOICES
from squawkbox.voices import Voices

logger = logging.getLogger(__name__)


class Tools:
    """Stateless tool handlers wiring TTS, Player, and Voices."""

    def __init__(self, tts: TTS, player: Player, voices: Voices) -> None:
        self.tts = tts
        self.player = player
        self.voices = voices

    def _resolve_voice_state(self, voice: str | None) -> dict:
        """Resolve a voice name to a pocket-tts voice state."""
        if voice is None:
            return self.tts.get_voice_state()

        # Check built-in voices first
        if voice in BUILTIN_VOICES:
            return self.tts.get_voice_state(voice)

        # Check registered custom voices
        info = self.voices.resolve(voice)
        if info is None:
            available = BUILTIN_VOICES + [v.name for v in self.voices.list()]
            raise ValueError(
                f"Unknown voice: {voice!r}. Available: {', '.join(available)}"
            )
        return self.tts.get_voice_state(info.wav_path)

    def speak(
        self,
        text: str,
        voice: str | None = None,
        output_path: str | None = None,
        no_play: bool = False,
    ) -> dict:
        """Synthesize text to speech. Optionally save to file and/or play."""
        voice_state = self._resolve_voice_state(voice)
        voice_name = voice or "alba"

        if output_path:
            # Generate full audio for file output
            audio = self.tts.synthesize(text, voice_state)
            self._save_wav(audio, output_path)
            logger.info("Saved audio to %s", output_path)

            if not no_play:
                self.player.play_buffer(audio, sample_rate=self.tts.sample_rate)

            duration = len(audio) / self.tts.sample_rate
            return {
                "text": text,
                "voice": voice_name,
                "duration_secs": round(duration, 2),
                "output_path": output_path,
                "played": not no_play,
            }

        # Stream for playback only (no file output)
        stream = self.tts.synthesize_stream(text, voice_state)
        self.player.play_stream(stream, sample_rate=self.tts.sample_rate)

        return {
            "text": text,
            "voice": voice_name,
            "played": True,
        }

    def list_voices(self) -> dict:
        """List all available voices (built-in + custom)."""
        custom = [
            {"name": v.name, "type": "custom", "cached": v.cached}
            for v in self.voices.list()
        ]
        builtin = [
            {"name": name, "type": "builtin"}
            for name in BUILTIN_VOICES
        ]
        return {"voices": builtin + custom}

    def add_voice(self, name: str, audio_file_path: str) -> dict:
        """Register a custom voice from a reference audio file."""
        info = self.voices.add(name, audio_file_path)

        # Pre-cache the voice state as safetensors for fast reload
        if self.tts.supports_cloning:
            try:
                state = self.tts.get_voice_state(info.wav_path)
                cache_path = info.wav_path.with_suffix(".safetensors")
                self.tts.cache_voice_state(state, cache_path)
                return {"name": name, "wav_path": str(info.wav_path), "cached": True}
            except Exception as e:
                logger.warning("Could not cache voice state: %s", e)

        return {"name": name, "wav_path": str(info.wav_path), "cached": False}

    def remove_voice(self, name: str) -> dict:
        """Remove a registered custom voice."""
        self.voices.remove(name)
        return {"name": name, "removed": True}

    def _save_wav(self, audio, path: str) -> None:
        """Save a torch.Tensor as a WAV file."""
        pcm = (audio.numpy() * 32767).astype(np.int16)
        with wave.open(path, "w") as wf:
            wf.setnchannels(1)
            wf.setsampwidth(2)
            wf.setframerate(self.tts.sample_rate)
            wf.writeframes(pcm.tobytes())
