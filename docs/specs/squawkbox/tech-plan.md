<!-- status: locked -->
# Tech Plan: Squawkbox

## Architecture Overview

Squawkbox follows vxdb's dual-mode architecture exactly: a FastMCP server that also works as a CLI via argparse subcommands.

```
Agent (MCP client)  ──→  FastMCP server (stdio)  ──→  Tools  ──→  TTS Engine  ──→  Player
Developer (CLI)     ──→  argparse dispatch        ──→  Tools  ──→  TTS Engine  ──→  Player
```

Data flow for `speak`:
1. Complete text string arrives (MCP tool call or CLI arg)
2. TTS engine loads voice state (default or named clone)
3. TTS engine streams audio chunks (torch.Tensor float32, 24kHz mono)
4. Player feeds chunks to miniaudio PlaybackDevice via generator
5. Audio plays while remaining chunks are still being generated
6. If `--output` specified, audio is also/instead written to .wav file

State lives in two places:
- **TTS model**: Loaded once at init, held in memory for process lifetime
- **Voice directory**: `~/.squawkbox/voices/` — .wav reference files and cached .safetensors state files

## Design Decisions

| Decision | Choice | Rationale | Trade-off |
|----------|--------|-----------|-----------|
| Audio format | float32, 24kHz, mono | Native pocket-tts output; miniaudio supports it directly | No format conversion needed |
| Voice state caching | .safetensors alongside .wav | `export_model_state()` makes reload instant vs reprocessing wav every time | Extra file per voice, but eliminates repeated conditioning |
| Model loading | Eager at init (not lazy) | ~200ms load; amortized across all calls in a session | Slower cold start, but only happens once |
| Sentence chunking | Internal optimization only | For long text, split at sentence boundaries before feeding TTS so audio starts faster | Not exposed in API; caller always sends complete text |
| CLI output | JSON to stdout, logs to stderr | Matches vxdb convention; machine-readable | Playback status goes to stderr |
| Voice dir default | `~/.squawkbox/voices/` | Voices are personal/global, not project-specific | Override with `--voices-dir` flag |
| PyTorch CPU-only | `[[tool.uv.index]]` pins torch to CPU-only wheels | pocket-tts needs torch but GPU gives no speedup; CPU wheels are ~200MB vs ~2GB CUDA | Must use uv/uvx (not raw pip) for correct resolution |
| `--output` behavior | `--output` saves AND plays; `--no-play` suppresses playback | Most useful default — hear it and keep it | Explicit opt-out required for silent file generation |

## Non-Negotiables / Invariants

- TTS model is single-threaded (pocket-tts constraint) — no concurrent synthesis
- Audio playback is blocking from the caller's perspective (`speak` returns after audio finishes)
- Voice .wav files are never modified — squawkbox reads them, pocket-tts conditions on them
- MCP server on stdio must never write non-protocol data to stdout

## Data Model

```
VoiceEntry {
    name:           str              # kebab-case identifier e.g. "morgan"
    wav_path:       Path             # ~/.squawkbox/voices/morgan.wav
    safetensors:    Path | None      # ~/.squawkbox/voices/morgan.safetensors (cached state)
}

SpeakResult {
    text:           str              # Input text
    voice:          str              # Voice name used
    duration_secs:  float            # Audio duration
    output_path:    str | None       # File path if --output was specified
    played:         bool             # Whether audio was played through speakers
}

VoiceListResult {
    voices:         list[VoiceInfo]  # All registered voices
}

VoiceInfo {
    name:           str              # Voice name
    wav_path:       str              # Path to reference wav
    cached:         bool             # Whether safetensors cache exists
}
```

## Component Architecture

```
server.py          ─── FastMCP server + argparse CLI dispatch (entry point)
    │
    ├── tools.py   ─── Stateless tool handlers (speak, list_voices, add_voice, remove_voice)
    │     │
    │     ├── tts.py     ─── TTS engine wrapper (pocket-tts): load model, generate audio, stream
    │     ├── player.py  ─── Audio player wrapper (miniaudio): play from generator, play from buffer
    │     └── voices.py  ─── Voice manager: add/remove/list/resolve voices in ~/.squawkbox/voices/
    │
    └── main.py    ─── Pass-through entry: `from squawkbox.server import main; main()`
```

### server.py
Entry point. Creates FastMCP instance with tool decorators. Parses args for CLI mode. Initializes TTS + Player + Voices on startup. Dispatches to tools or runs MCP server.

### tools.py
Stateless handlers that receive initialized TTS, Player, and Voices instances. Each tool method corresponds to one MCP tool and one CLI subcommand. Returns typed dicts for JSON serialization.

### tts.py
Wraps `pocket_tts.TTSModel`. Responsibilities:
- `load()` — `TTSModel.load_model()`, store instance
- `get_voice_state(wav_path)` — `get_state_for_audio_prompt()`, with safetensors caching
- `synthesize(text, voice_state)` — `generate_audio()`, returns full tensor
- `synthesize_stream(text, voice_state)` — `generate_audio_stream()`, yields tensors

### player.py
Wraps `miniaudio.PlaybackDevice`. Responsibilities:
- `play_stream(audio_generator, sample_rate=24000)` — creates miniaudio generator adapter, starts device, blocks until done
- `play_buffer(audio_tensor, sample_rate=24000)` — plays a complete buffer
- Internal: converts torch.Tensor → numpy → bytes for miniaudio

### voices.py
Manages `~/.squawkbox/voices/` directory. Responsibilities:
- `add(name, wav_path)` — copies wav to voices dir, generates safetensors cache
- `remove(name)` — deletes wav + safetensors
- `list()` — enumerates voices dir
- `resolve(name)` — returns VoiceEntry or None
- `ensure_dir()` — creates voices dir if missing

## File Changes

### New Files
```
squawkbox/
├── squawkbox/
│   ├── __init__.py          # Package marker, version
│   ├── __main__.py          # python -m squawkbox
│   ├── server.py            # FastMCP server + CLI
│   ├── tools.py             # Tool implementations
│   ├── tts.py               # pocket-tts wrapper
│   ├── player.py            # miniaudio wrapper
│   └── voices.py            # Voice directory manager
├── skills/
│   └── squawkbox/
│       └── SKILL.md         # Claude Code skill documentation
├── tests/
│   ├── test_voices.py       # Voice management tests
│   ├── test_tts.py          # TTS wrapper tests (may need mocking)
│   └── test_tools.py        # Integration tests
├── main.py                  # Pass-through entry
├── pyproject.toml           # Package metadata + entry point
├── .mcp.json                # Generic MCP config
├── .vscode/mcp.json         # VS Code MCP config
└── README.md                # Documentation
```

### Modified Files
- `pyproject.toml` — Replace scaffold with real metadata, deps, entry point
- `main.py` — Replace hello-world with pass-through
- `README.md` — Replace empty with documentation

## Milestone Sequencing

| # | Milestone | Gate |
|---|-----------|------|
| 1 | Package scaffold | `squawkbox/` package structure, pyproject.toml with deps and entry point, `python -m squawkbox --help` works |
| 2 | TTS engine | `tts.py` loads model, synthesizes text to tensor, streams chunks; unit test passes |
| 3 | Audio player | `player.py` plays buffer and streams from generator via miniaudio; manual verification |
| 4 | Voice manager | `voices.py` add/remove/list/resolve voices with safetensors caching; unit tests pass |
| 5 | Tools + CLI | `tools.py` wires TTS+Player+Voices; CLI subcommands work end-to-end |
| 6 | MCP server | FastMCP tools exposed via `server.py`; `squawkbox serve` works over stdio |
| 7 | Skill + configs | `SKILL.md`, `.mcp.json`, `.vscode/mcp.json`, README |

## Testing Strategy

- **Unit tests**: voices.py (filesystem ops, add/remove/list — no TTS model needed), tts.py (mock model or skip if no torch)
- **Integration tests**: tools.py end-to-end with real TTS model (marked slow, optional in CI)
- **Manual verification**: Audio playback (can't assert on sound in CI)

## Performance & Resource Budgets

| Metric | Target |
|--------|--------|
| Model load time | <2s cold start |
| First audio chunk | ~200ms after synthesis starts |
| Synthesis speed | ~6x real-time on modern CPU |
| Memory (model loaded) | ~200MB (model + PyTorch overhead) |

## Risks and Mitigations

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| pocket-tts streaming API differs from docs | Low | High | Validated via source reading; test in milestone 2 |
| miniaudio generator pattern doesn't match pocket-tts chunk timing | Low | Medium | Buffer adapter between TTS generator and miniaudio generator |
| PyTorch dependency makes uvx install heavy/slow | Low | Medium | CPU-only wheels ~200MB via `[[tool.uv.index]]` pin; document in README |
| Voice cloning quality varies with reference audio quality | Medium | Low | Document recommended reference audio specs (10-30s, clean, mono) |

## Open Questions

- Exact pocket-tts `load_model()` parameters for production use (temperature, eos_threshold defaults)
- Whether safetensors caching is a meaningful speedup vs just re-processing the wav each time
- Optimal miniaudio buffer size for low-latency streaming without underruns
