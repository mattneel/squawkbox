<!-- status: locked -->
<!-- epic-slug: squawkbox -->
# Epic Brief: Squawkbox

## Problem

AI agents are text-only. When an agent needs to communicate audibly — narrate results, give voice feedback, read content aloud, or speak as a character — there's no turnkey solution. You'd have to cobble together TTS libraries, audio playback, streaming, voice management, and wire it all up to an MCP server yourself.

## Who's Affected

| Actor | Description |
|-------|-------------|
| **Agent** | Any LLM agent (Claude Code via MCP/skill, or any agent via CLI) that needs to speak |
| **Developer** | Person configuring squawkbox — installing, picking voices, adding custom voice clones |
| **End listener** | Person hearing the audio output (may be the developer, may be someone else) |

## Goals

- Give any agent the ability to speak text aloud with a single tool call or CLI command
- Support custom voice cloning from a reference audio file
- Distribute identically to vxdb: `uvx` install, FastMCP server, CLI subcommands, Claude Code skill
- Ship with sensible defaults — zero config to get a voice speaking

## Non-Goals

- Microphone input / recording / speech-to-text — not in scope, period
- Web UI or browser-based playback
- Real-time voice conversation (bidirectional)
- Training or fine-tuning TTS models
- Supporting TTS backends other than pocket-tts
- Token-level text streaming from agent to TTS (agents send complete strings)

## Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| TTS engine | pocket-tts | ~30MB, CPU-only, streaming audio generation, voice cloning built in |
| Audio I/O | miniaudio | Cross-platform, streaming playback, lightweight |
| Server framework | FastMCP | Same as vxdb, proven pattern, Claude Code native |
| Distribution | uvx / pip | Same as vxdb — `uvx --from git+... squawkbox` |
| Voice storage | `~/.squawkbox/voices/` (named .wav reference files) | Simple, portable, user-global, overridable with `--voices-dir` |
| Text input model | Always complete strings | MCP tools receive full text; internal sentence chunking is an optimization, not an API concern |
| Audio streaming | pocket-tts streams audio chunks → miniaudio plays as they arrive | First audio hits speakers before full text is synthesized; internal optimization only |

## API Surface

### CLI
```
squawkbox speak "Hello world"
squawkbox speak "Hello world" --voice morgan
squawkbox speak "Hello world" --output hello.wav --no-play
squawkbox voice add morgan ./reference.wav
squawkbox voice list
squawkbox voice remove morgan
```

### MCP Tool
```
speak(text, voice?, output_path?)
list_voices()
add_voice(name, audio_file_path)
remove_voice(name)
```

## Success Criteria

- `uvx --from git+https://... squawkbox speak "hello world"` produces audible speech with zero prior setup
- Audio playback starts before full text is synthesized (internal streaming optimization)
- `squawkbox voice add <name> <file.wav>` registers a clonable voice; `squawkbox speak --voice <name> "text"` uses it
- All MCP tools work correctly when served via `squawkbox serve` (stdio transport)
- CLI commands output JSON to stdout, logs to stderr (matching vxdb convention)

## Constraints

- Python >=3.12
- CPU-only (no GPU requirement) — pocket-tts runs on CPU
- Must work on Linux, macOS (Windows is best-effort via miniaudio)
- Minimal dependencies: fastmcp, pocket-tts, miniaudio
- Follow vxdb's architecture exactly: package structure, entry points, dual-mode server, MCP configs

## Context

- **vxdb** (`~/src/vxdb`) is the reference implementation for the CLI/MCP-tool/skill combo pattern
- **pocket-tts** is Kyutai's lightweight TTS with streaming support and voice cloning
- **miniaudio** provides cross-platform audio playback with streaming/generator APIs

## Definitions

- **Voice**: A named reference to either the default pocket-tts voice or a custom voice clone (a .wav reference file)
- **Voices dir**: Local directory (`~/.squawkbox/voices/`) where named voice reference .wav files are stored

## Assumptions & Unknowns

| Item | Type | How to Validate |
|------|------|-----------------|
| pocket-tts exposes a streaming/chunked generation API | Assumption | Read pocket-tts source/docs |
| miniaudio can accept a Python generator for streaming playback | Assumption | Read miniaudio docs/source |
| Voice cloning quality is acceptable with short reference clips (~10s) | Unknown | Test with pocket-tts directly |
| pocket-tts default voice is usable without any reference file | Assumption | Test |

## Kill Criteria / Stop Conditions

- pocket-tts does not support streaming generation (would kill the streaming value prop)
- pocket-tts voice cloning requires GPU (would violate CPU-only constraint)
- miniaudio cannot do generator-based streaming playback on the target platforms
