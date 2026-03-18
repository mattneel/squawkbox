import pytest
from squawkbox.voices import Voices, VoiceInfo


@pytest.fixture
def voices(tmp_path):
    return Voices(voices_dir=tmp_path / "voices")


@pytest.fixture
def sample_wav(tmp_path):
    wav = tmp_path / "sample.wav"
    wav.write_bytes(b"RIFF" + b"\x00" * 100)
    return wav


def test_creates_dir(tmp_path):
    d = tmp_path / "new" / "voices"
    v = Voices(voices_dir=d)
    assert d.is_dir()
    assert v.voices_dir == d


def test_list_empty(voices):
    assert voices.list() == []


def test_add_voice(voices, sample_wav):
    info = voices.add("morgan", sample_wav)
    assert info.name == "morgan"
    assert info.wav_path.exists()
    assert info.wav_path.name == "morgan.wav"
    assert not info.cached


def test_add_copies_file(voices, sample_wav):
    voices.add("test", sample_wav)
    dest = voices.voices_dir / "test.wav"
    assert dest.read_bytes() == sample_wav.read_bytes()


def test_add_nonexistent_file(voices):
    with pytest.raises(FileNotFoundError):
        voices.add("test", "/nonexistent/file.wav")


def test_list_one(voices, sample_wav):
    voices.add("alpha", sample_wav)
    result = voices.list()
    assert len(result) == 1
    assert result[0].name == "alpha"


def test_list_multiple_sorted(voices, sample_wav):
    voices.add("charlie", sample_wav)
    voices.add("alpha", sample_wav)
    voices.add("bravo", sample_wav)
    result = voices.list()
    assert [v.name for v in result] == ["alpha", "bravo", "charlie"]


def test_list_cached_status(voices, sample_wav):
    voices.add("test", sample_wav)
    # No cache yet
    assert not voices.list()[0].cached
    # Create a fake safetensors cache
    (voices.voices_dir / "test.safetensors").write_bytes(b"cached")
    assert voices.list()[0].cached


def test_resolve_existing(voices, sample_wav):
    voices.add("morgan", sample_wav)
    info = voices.resolve("morgan")
    assert info is not None
    assert info.name == "morgan"


def test_resolve_nonexistent(voices):
    assert voices.resolve("nonexistent") is None


def test_remove_voice(voices, sample_wav):
    voices.add("morgan", sample_wav)
    voices.remove("morgan")
    assert voices.resolve("morgan") is None
    assert not (voices.voices_dir / "morgan.wav").exists()


def test_remove_with_safetensors(voices, sample_wav):
    voices.add("morgan", sample_wav)
    (voices.voices_dir / "morgan.safetensors").write_bytes(b"cached")
    voices.remove("morgan")
    assert not (voices.voices_dir / "morgan.safetensors").exists()


def test_remove_nonexistent(voices):
    with pytest.raises(ValueError, match="Voice not found"):
        voices.remove("nonexistent")


@pytest.mark.parametrize("name", [
    "UPPER",
    "has space",
    "has.dot",
    "has_underscore",
    "-leading-hyphen",
    "trailing-",
    "",
    "123starts-with-digit",
])
def test_invalid_names(voices, sample_wav, name):
    with pytest.raises(ValueError):
        voices.add(name, sample_wav)


@pytest.mark.parametrize("name", [
    "../etc/passwd",
    "foo/bar",
    "foo\\bar",
    "..sneaky",
])
def test_path_traversal(voices, sample_wav, name):
    with pytest.raises(ValueError):
        voices.add(name, sample_wav)


@pytest.mark.parametrize("name", [
    "morgan",
    "my-voice",
    "voice1",
    "a",
    "test-voice-123",
])
def test_valid_names(voices, sample_wav, name):
    info = voices.add(name, sample_wav)
    assert info.name == name
