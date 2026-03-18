"""FastMCP server — imported by server.py when running in MCP mode."""

from __future__ import annotations

from fastmcp import FastMCP

from squawkbox.server import _get_tools

INSTRUCTIONS = """\
Voice capabilities for agents via pocket-tts and miniaudio.

## Tools

- **speak(text, voice?, output_path?)** — Synthesize text to speech and play it. \
Optionally save to a wav file. Uses streaming synthesis so audio starts before full \
text is processed.

- **list_voices()** — List all available voices (built-in and custom).

- **add_voice(name, audio_file_path)** — Register a custom voice from a reference \
audio file. Requires the gated pocket-tts model for voice cloning.

- **remove_voice(name)** — Remove a registered custom voice.

## Built-in Voices

alba (default), marius, javert, jean, fantine, cosette, eponine, azelma

## Usage

Call speak() with text to hear it spoken aloud. Specify a voice name to change \
the speaker. Use output_path to save audio to a file.
"""

mcp = FastMCP("squawkbox", instructions=INSTRUCTIONS)


@mcp.tool()
def speak(text: str, voice: str | None = None, output_path: str | None = None) -> dict:
    """Synthesize text to speech and play it through speakers.

    Args:
        text: The text to speak.
        voice: Voice name (built-in or custom). Default: "alba".
        output_path: If provided, also save audio as a .wav file.
    """
    return _get_tools().speak(text=text, voice=voice, output_path=output_path)


@mcp.tool()
def list_voices() -> dict:
    """List all available voices (built-in and custom)."""
    return _get_tools().list_voices()


@mcp.tool()
def add_voice(name: str, audio_file_path: str) -> dict:
    """Register a custom voice from a reference audio file (.wav).

    Args:
        name: Voice name (kebab-case, e.g. "my-voice").
        audio_file_path: Path to the reference audio file.
    """
    return _get_tools().add_voice(name=name, audio_file_path=audio_file_path)


@mcp.tool()
def remove_voice(name: str) -> dict:
    """Remove a registered custom voice.

    Args:
        name: Voice name to remove.
    """
    return _get_tools().remove_voice(name=name)
