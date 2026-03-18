# squawkbox

Voice capabilities for agents. Wraps [pocket-tts](https://github.com/kyutai-labs/pocket-tts) and [miniaudio](https://github.com/irmen/pyminiaudio) into a CLI, MCP server, and Claude Code skill.

## Install

```bash
uvx --from git+https://github.com/mattneel/squawkbox squawkbox speak "hello"
```

Or install locally:

```bash
uv sync
uv run squawkbox speak "hello"
```

## CLI

```bash
# Speak text (streams audio — playback starts before full synthesis)
squawkbox speak "Hello world."
squawkbox speak "Hello world." --voice marius
squawkbox speak "Hello world." --output hello.wav
squawkbox speak "Hello world." --output hello.wav --no-play

# Manage voices
squawkbox voice list
squawkbox voice add my-voice ./reference.wav
squawkbox voice remove my-voice
```

All commands output JSON to stdout, logs to stderr.

## MCP Server

Default mode — starts an MCP server on stdio:

```bash
squawkbox          # starts MCP server
squawkbox serve    # same thing
squawkbox serve --transport sse
```

### Tools

| Tool | Description |
|------|-------------|
| `speak(text, voice?, output_path?)` | Synthesize and play text |
| `list_voices()` | List available voices |
| `add_voice(name, audio_file_path)` | Register custom voice |
| `remove_voice(name)` | Remove custom voice |

### IDE Configuration

**Claude Code / generic** (`.mcp.json`):
```json
{
  "mcpServers": {
    "squawkbox": {
      "command": "uvx",
      "args": ["--from", "git+https://github.com/mattneel/squawkbox", "squawkbox"]
    }
  }
}
```

**VS Code** (`.vscode/mcp.json`):
```json
{
  "servers": {
    "squawkbox": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--from", "git+https://github.com/mattneel/squawkbox", "squawkbox"]
    }
  }
}
```

## Built-in Voices

alba (default), marius, javert, jean, fantine, cosette, eponine, azelma

## Voice Cloning

The default pocket-tts model includes 8 built-in voices. To clone from your own audio:

1. Accept the terms at [huggingface.co/kyutai/pocket-tts](https://huggingface.co/kyutai/pocket-tts)
2. Log in: `uvx hf auth login`
3. Add a voice: `squawkbox voice add my-voice ./reference.wav`

Reference audio should be 10-30 seconds of clean speech.

## Dependencies

- [pocket-tts](https://pypi.org/project/pocket-tts/) — CPU-only TTS (~100M params, ~30MB model)
- [miniaudio](https://pypi.org/project/miniaudio/) — cross-platform audio playback
- [fastmcp](https://pypi.org/project/fastmcp/) — MCP server framework
- PyTorch (CPU-only, pulled automatically via `uv`)
