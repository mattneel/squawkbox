from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

# Lazy-initialized globals
_tools = None


def _json_out(data: dict) -> None:
    print(json.dumps(data, indent=2))


def _init(voices_dir: str | None = None) -> None:
    global _tools
    if _tools is not None:
        return

    from squawkbox.player import Player
    from squawkbox.tts import TTS
    from squawkbox.voices import Voices

    tts = TTS()
    player = Player()
    voices = Voices(voices_dir=Path(voices_dir) if voices_dir else None)
    from squawkbox.tools import Tools

    _tools = Tools(tts=tts, player=player, voices=voices)


def _get_tools():
    if _tools is None:
        raise RuntimeError("Not initialized — call _init() first")
    return _tools


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(levelname)s: %(message)s",
        stream=sys.stderr,
    )

    parser = argparse.ArgumentParser(
        prog="squawkbox",
        description="Voice capabilities for agents — speak via pocket-tts and miniaudio.",
    )
    parser.add_argument("--voices-dir", default=None, help="Voice directory (default: ~/.squawkbox/voices/)")

    sub = parser.add_subparsers(dest="command")

    # speak
    speak_cmd = sub.add_parser("speak", help="Synthesize and play text")
    speak_cmd.add_argument("text", help="Text to speak")
    speak_cmd.add_argument("--voice", default=None, help="Voice name")
    speak_cmd.add_argument("--output", default=None, help="Save audio to wav file")
    speak_cmd.add_argument("--no-play", action="store_true", help="Don't play audio (use with --output)")

    # voice management
    voice_cmd = sub.add_parser("voice", help="Manage voices")
    voice_sub = voice_cmd.add_subparsers(dest="voice_command")

    voice_add = voice_sub.add_parser("add", help="Add a voice from a reference audio file")
    voice_add.add_argument("name", help="Voice name (kebab-case)")
    voice_add.add_argument("audio_file", help="Path to reference audio file (.wav)")

    voice_sub.add_parser("list", help="List registered voices")

    voice_rm = voice_sub.add_parser("remove", help="Remove a voice")
    voice_rm.add_argument("name", help="Voice name to remove")

    # serve (MCP)
    serve_cmd = sub.add_parser("serve", help="Start MCP server")
    serve_cmd.add_argument("--transport", choices=["stdio", "sse"], default="stdio")

    args = parser.parse_args()

    if args.command is None:
        # Default: start MCP server
        _init(voices_dir=args.voices_dir)
        _run_mcp(transport="stdio")
        return

    if args.command == "serve":
        _init(voices_dir=args.voices_dir)
        _run_mcp(transport=args.transport)
        return

    if args.command == "speak":
        _init(voices_dir=args.voices_dir)
        tools = _get_tools()
        result = tools.speak(
            text=args.text,
            voice=args.voice,
            output_path=args.output,
            no_play=args.no_play,
        )
        _json_out(result)
        return

    if args.command == "voice":
        if args.voice_command is None:
            voice_cmd.print_help()
            sys.exit(1)

        if args.voice_command == "list":
            # voice list doesn't need TTS model
            from squawkbox.voices import Voices

            voices = Voices(voices_dir=Path(args.voices_dir) if args.voices_dir else None)
            from squawkbox.tts import BUILTIN_VOICES

            custom = [
                {"name": v.name, "type": "custom", "cached": v.cached}
                for v in voices.list()
            ]
            builtin = [{"name": name, "type": "builtin"} for name in BUILTIN_VOICES]
            _json_out({"voices": builtin + custom})
            return

        if args.voice_command == "add":
            _init(voices_dir=args.voices_dir)
            tools = _get_tools()
            result = tools.add_voice(name=args.name, audio_file_path=args.audio_file)
            _json_out(result)
            return

        if args.voice_command == "remove":
            # remove doesn't need TTS model
            from squawkbox.voices import Voices

            voices = Voices(voices_dir=Path(args.voices_dir) if args.voices_dir else None)
            voices.remove(args.name)
            _json_out({"name": args.name, "removed": True})
            return


def _run_mcp(transport: str = "stdio") -> None:
    """Start the FastMCP server."""
    from squawkbox._mcp import mcp

    mcp.run(transport=transport)


if __name__ == "__main__":
    main()
