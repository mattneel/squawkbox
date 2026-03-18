<!-- status: locked -->
# Tickets: Squawkbox

## Execution Order

```
T1: Package scaffold          (no deps)
T2: TTS engine wrapper        (depends: T1)
T3: Voice manager             (depends: T1)        ← T2 and T3 can run in parallel
T4: Audio player wrapper      (depends: T2)
T5: Tools + CLI               (depends: T2, T3, T4)
T6: MCP server                (depends: T5)
T7: Skill + configs + README  (depends: T6)
```

---

### T1: Package scaffold
**Specs**: epic-brief.md §Constraints, tech-plan.md §File Changes
**Files**: `pyproject.toml`, `main.py`, `squawkbox/__init__.py`, `squawkbox/__main__.py`, `squawkbox/server.py` (stub)
**Touch list**: pyproject.toml, main.py, squawkbox/ package
**Dependencies**: None
**Effort**: Small
**Parallel group**: —

**Description**:
Replace the hello-world scaffold with a proper Python package. Set up `pyproject.toml` with metadata, dependencies (fastmcp, pocket-tts, miniaudio), entry point (`squawkbox = "squawkbox.server:main"`), and the `[[tool.uv.index]]` config for CPU-only torch. Create `squawkbox/` package with `__init__.py`, `__main__.py`, and a stub `server.py` that parses `--help` and exits.

**Acceptance Criteria**:
- [ ] `uv sync` installs all dependencies including CPU-only torch
- [ ] `python -m squawkbox --help` prints usage
- [ ] `pyproject.toml` has correct entry point, deps, and CPU-only torch index
- [ ] Package structure matches tech plan layout

**Verification**:
- `uv sync && python -m squawkbox --help`

**Rollback**: Revert commit

---

### T2: TTS engine wrapper
**Specs**: tech-plan.md §Component Architecture (tts.py), §Data Model
**Files**: `squawkbox/tts.py`, `tests/test_tts.py`
**Touch list**: squawkbox/tts.py
**Dependencies**: T1
**Effort**: Medium
**Parallel group**: A (with T3)

**Description**:
Wrap `pocket_tts.TTSModel` in a `TTS` class. Responsibilities: load model, resolve voice state from wav/safetensors path, synthesize full audio, stream audio chunks. The class holds the loaded model and exposes `synthesize(text, voice_state) -> Tensor` and `synthesize_stream(text, voice_state) -> Generator[Tensor]`. Voice state resolution (loading wav, caching safetensors) is also here since it's a pocket-tts concern.

**Acceptance Criteria**:
- [ ] `TTS()` loads the pocket-tts model successfully
- [ ] `tts.synthesize("hello", state)` returns a torch.Tensor of float32 audio at 24kHz
- [ ] `tts.synthesize_stream("hello", state)` yields torch.Tensor chunks
- [ ] `tts.get_voice_state(wav_path)` returns a valid state dict
- [ ] `tts.get_voice_state(safetensors_path)` loads cached state
- [ ] Default voice (no reference wav) produces audio
- [ ] Test covers at least synthesize + default voice

**Verification**:
- `python -m pytest tests/test_tts.py -v`
- Manual: run synthesize, check tensor shape and sample rate

**Rollback**: Revert commit

---

### T3: Voice manager
**Specs**: tech-plan.md §Component Architecture (voices.py), §Data Model (VoiceEntry)
**Files**: `squawkbox/voices.py`, `tests/test_voices.py`
**Touch list**: squawkbox/voices.py
**Dependencies**: T1
**Effort**: Small
**Parallel group**: A (with T2)

**Description**:
Manage `~/.squawkbox/voices/` directory. `Voices` class with: `add(name, wav_path)` — copies wav to voices dir; `remove(name)` — deletes wav + safetensors; `list()` — enumerates voices; `resolve(name)` — returns VoiceEntry or None; `ensure_dir()` — creates dir if missing. Voice names are kebab-case, validated on add.

**Acceptance Criteria**:
- [ ] `voices.add("morgan", "/path/to/ref.wav")` copies wav to `~/.squawkbox/voices/morgan.wav`
- [ ] `voices.list()` returns all registered voices with name, wav_path, cached status
- [ ] `voices.resolve("morgan")` returns VoiceEntry with correct paths
- [ ] `voices.resolve("nonexistent")` returns None
- [ ] `voices.remove("morgan")` deletes wav and safetensors if present
- [ ] Voice names are validated (kebab-case, no path traversal)
- [ ] Tests use a temp directory (not actual `~/.squawkbox/`)

**Verification**:
- `python -m pytest tests/test_voices.py -v`

**Rollback**: Revert commit

---

### T4: Audio player wrapper
**Specs**: tech-plan.md §Component Architecture (player.py)
**Files**: `squawkbox/player.py`
**Touch list**: squawkbox/player.py
**Dependencies**: T2 (needs to know audio format — float32, 24kHz, mono)
**Effort**: Small
**Parallel group**: —

**Description**:
Wrap `miniaudio.PlaybackDevice` in a `Player` class. Two methods: `play_buffer(audio_tensor)` — converts tensor to bytes, plays through device, blocks until done; `play_stream(chunk_generator)` — creates miniaudio-compatible generator adapter that yields bytes from torch.Tensor chunks, starts device, blocks until generator exhausted. Handles device lifecycle (create on first play, reuse across calls).

**Acceptance Criteria**:
- [ ] `player.play_buffer(tensor)` plays audio through speakers and blocks until complete
- [ ] `player.play_stream(generator)` starts playback from first chunk before generator is exhausted
- [ ] Device is configured for float32, 24kHz, mono
- [ ] No audio artifacts (pops, clicks) at chunk boundaries during streaming

**Verification**:
- Manual: play a known audio tensor, verify audible output
- Manual: stream chunks from TTS, verify audio starts before all chunks generated

**Rollback**: Revert commit

---

### T5: Tools + CLI
**Specs**: epic-brief.md §API Surface, tech-plan.md §Component Architecture (tools.py, server.py)
**Files**: `squawkbox/tools.py`, `squawkbox/server.py` (CLI portion)
**Touch list**: squawkbox/tools.py, squawkbox/server.py
**Dependencies**: T2, T3, T4
**Effort**: Medium
**Parallel group**: —

**Description**:
Wire TTS + Player + Voices into `Tools` class with methods matching the API surface: `speak(text, voice?, output_path?, no_play?)`, `list_voices()`, `add_voice(name, audio_file_path)`, `remove_voice(name)`. The `speak` method: resolves voice → synthesizes stream → plays via player (unless no_play) → writes to wav file (if output_path). Build argparse CLI in `server.py` with subcommands: `speak`, `voice add`, `voice list`, `voice remove`. JSON output to stdout.

**Acceptance Criteria**:
- [ ] `squawkbox speak "hello world"` synthesizes and plays audio
- [ ] `squawkbox speak "hello" --voice morgan` uses a registered voice
- [ ] `squawkbox speak "hello" --output hello.wav` saves wav AND plays
- [ ] `squawkbox speak "hello" --output hello.wav --no-play` saves wav only
- [ ] `squawkbox voice add morgan ./ref.wav` registers a voice
- [ ] `squawkbox voice list` prints JSON list of voices
- [ ] `squawkbox voice remove morgan` removes a voice
- [ ] All commands output JSON to stdout
- [ ] Unknown voice name produces clear error

**Verification**:
- Run each CLI command manually, verify JSON output and audio behavior
- `squawkbox voice add test ./some.wav && squawkbox voice list && squawkbox voice remove test`

**Rollback**: Revert commit

---

### T6: MCP server
**Specs**: tech-plan.md §Component Architecture (server.py FastMCP portion)
**Files**: `squawkbox/server.py` (MCP portion)
**Touch list**: squawkbox/server.py
**Dependencies**: T5
**Effort**: Small
**Parallel group**: —

**Description**:
Add FastMCP tool decorators in `server.py` for: `speak(text, voice?, output_path?)`, `list_voices()`, `add_voice(name, audio_file_path)`, `remove_voice(name)`. Default mode (no subcommand) starts MCP server on stdio. Add `serve` subcommand with `--transport` option. Follow vxdb's pattern: `mcp = FastMCP("squawkbox")`, global init, `@mcp.tool()` decorators dispatching to `Tools` methods.

**Acceptance Criteria**:
- [ ] `squawkbox` (no args) starts MCP server on stdio
- [ ] `squawkbox serve` starts MCP server on stdio
- [ ] `squawkbox serve --transport sse` starts MCP server on SSE
- [ ] All 4 MCP tools are discoverable by an MCP client
- [ ] `speak` tool synthesizes and plays audio when called via MCP
- [ ] `list_voices`, `add_voice`, `remove_voice` work via MCP

**Verification**:
- `echo '{"jsonrpc":"2.0","method":"tools/list","id":1}' | squawkbox` (verify tool listing)
- Test with an actual MCP client (Claude Code or mcp-cli)

**Rollback**: Revert commit

---

### T7: Skill + configs + README
**Specs**: epic-brief.md §Goals (distribution), tech-plan.md §File Changes
**Files**: `skills/squawkbox/SKILL.md`, `.mcp.json`, `.vscode/mcp.json`, `README.md`
**Touch list**: skills/, .mcp.json, .vscode/, README.md
**Dependencies**: T6
**Effort**: Small
**Parallel group**: —

**Description**:
Write `SKILL.md` that teaches agents the capability exists (speak, voice management) without prescribing how to use it — the user and agent figure that out. Create `.mcp.json` and `.vscode/mcp.json` with `uvx` install commands matching vxdb's pattern. Write `README.md` with install instructions, CLI usage, MCP setup, and voice management.

**Acceptance Criteria**:
- [ ] `SKILL.md` documents trigger conditions, available tools, and voice management
- [ ] `SKILL.md` does NOT prescribe specific usage patterns — presents the capability
- [ ] `.mcp.json` has correct `uvx` command for squawkbox
- [ ] `.vscode/mcp.json` has correct VS Code MCP config
- [ ] `README.md` covers: install, CLI usage, MCP setup, voice management, dependencies
- [ ] `uvx --from git+<repo> squawkbox speak "hello"` command documented

**Verification**:
- Read through docs for accuracy and completeness
- Verify `.mcp.json` command matches actual entry point

**Rollback**: Revert commit
