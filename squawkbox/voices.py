from __future__ import annotations

import re
import shutil
from dataclasses import dataclass
from pathlib import Path

_NAME_RE = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")


@dataclass
class VoiceInfo:
    name: str
    wav_path: Path
    cached: bool  # whether .safetensors file exists alongside .wav


def _validate_name(name: str) -> None:
    if "/" in name or "\\" in name or ".." in name:
        raise ValueError(f"Invalid voice name (path traversal): {name!r}")
    if not _NAME_RE.match(name):
        raise ValueError(
            f"Invalid voice name: {name!r}. "
            "Must be kebab-case (lowercase letters, digits, hyphens)."
        )


class Voices:
    """Manages voice reference files in a local directory."""

    def __init__(self, voices_dir: Path | None = None) -> None:
        self._dir = voices_dir or Path.home() / ".squawkbox" / "voices"
        self._dir.mkdir(parents=True, exist_ok=True)

    @property
    def voices_dir(self) -> Path:
        return self._dir

    def add(self, name: str, wav_path: str | Path) -> VoiceInfo:
        _validate_name(name)
        src = Path(wav_path)
        if not src.exists():
            raise FileNotFoundError(f"Audio file not found: {src}")
        dest = self._dir / f"{name}.wav"
        shutil.copy2(src, dest)
        return VoiceInfo(name=name, wav_path=dest, cached=False)

    def remove(self, name: str) -> None:
        _validate_name(name)
        wav = self._dir / f"{name}.wav"
        if not wav.exists():
            raise ValueError(f"Voice not found: {name!r}")
        wav.unlink()
        safetensors = self._dir / f"{name}.safetensors"
        if safetensors.exists():
            safetensors.unlink()

    def list(self) -> list[VoiceInfo]:
        voices = []
        for wav in sorted(self._dir.glob("*.wav")):
            name = wav.stem
            cached = wav.with_suffix(".safetensors").exists()
            voices.append(VoiceInfo(name=name, wav_path=wav, cached=cached))
        return voices

    def resolve(self, name: str) -> VoiceInfo | None:
        wav = self._dir / f"{name}.wav"
        if not wav.exists():
            return None
        cached = wav.with_suffix(".safetensors").exists()
        return VoiceInfo(name=name, wav_path=wav, cached=cached)
