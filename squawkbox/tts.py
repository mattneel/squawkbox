from __future__ import annotations

import logging
from collections.abc import Generator
from pathlib import Path

import torch

from pocket_tts import TTSModel, export_model_state
from pocket_tts.models.tts_model import PREDEFINED_VOICES

logger = logging.getLogger(__name__)

DEFAULT_VOICE = "alba"
BUILTIN_VOICES = list(PREDEFINED_VOICES.keys())


class TTS:
    """Wrapper around pocket-tts TTSModel."""

    def __init__(self) -> None:
        logger.info("Loading pocket-tts model...")
        self._model = TTSModel.load_model()
        self._sample_rate: int = self._model.sample_rate
        logger.info("Model loaded (sample_rate=%d)", self._sample_rate)

    @property
    def sample_rate(self) -> int:
        return self._sample_rate

    @property
    def supports_cloning(self) -> bool:
        """Whether the loaded model supports voice cloning from arbitrary wav files.

        The default model only supports predefined voices. Voice cloning from
        custom wav files requires the gated model from HuggingFace (hf auth login).
        """
        return self._model.has_voice_cloning

    def get_voice_state(self, audio_path: Path | str | None = None) -> dict:
        """Load voice state from a predefined name, wav, or safetensors file.

        If audio_path is None, uses the default voice ("alba").
        If it's a predefined voice name (e.g. "alba", "marius"), loads from the catalog.
        If it's a .wav path with a .safetensors cache alongside it, uses the cache.
        If it's a .wav without cache, extracts state (requires voice cloning model).
        """
        if audio_path is None:
            audio_path = DEFAULT_VOICE

        # Check if it's a predefined voice name (string, no path separators, no extension)
        audio_str = str(audio_path)
        if audio_str in PREDEFINED_VOICES:
            return self._model.get_state_for_audio_prompt(audio_str)

        path = Path(audio_path) if not isinstance(audio_path, Path) else audio_path

        # If given a wav, prefer the safetensors cache if it exists
        if path.suffix == ".wav":
            cached = path.with_suffix(".safetensors")
            if cached.exists():
                logger.info("Loading cached voice state from %s", cached)
                return self._model.get_state_for_audio_prompt(cached)

        state = self._model.get_state_for_audio_prompt(audio_path)
        return state

    def cache_voice_state(self, state: dict, dest: Path) -> None:
        """Export voice state to a .safetensors file for fast reloading."""
        export_model_state(state, dest)
        logger.info("Cached voice state to %s", dest)

    def synthesize(self, text: str, voice_state: dict) -> torch.Tensor:
        """Generate complete audio tensor from text.

        Returns:
            torch.Tensor with shape [samples] at self.sample_rate (float32).
        """
        return self._model.generate_audio(voice_state, text)

    def synthesize_stream(self, text: str, voice_state: dict) -> Generator[torch.Tensor]:
        """Stream audio chunks from text.

        Yields:
            torch.Tensor chunks with shape [samples] at self.sample_rate.
        """
        yield from self._model.generate_audio_stream(voice_state, text)
