import io

import jsonschema
import numpy as np
import pytest
import soundfile

from app.tts import (
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    BadFolder,
    BadText,
    UnknownVoice,
    output_key,
    pick_voice,
    split_text,
    synthesize,
)

RATE = 24_000


class FakeS3:
    def __init__(self) -> None:
        self.uploads: list[tuple[str, str, bytes, dict]] = []

    def upload_fileobj(self, body, bucket: str, key: str, ExtraArgs: dict) -> None:
        self.uploads.append((bucket, key, body.read(), ExtraArgs))


class FakeEngine:
    """Stands in for KittenTTS: a tone of one second per call, no model."""

    sample_rate = RATE

    def __init__(self) -> None:
        self.calls: list[dict] = []

    def voices(self, language):
        return [
            {"key": "juliette", "name": "Juliette", "language": language},
            {"key": "gabriel", "name": "Gabriel", "language": language},
        ]

    def generate(self, text, voice=None, language=None, speed=1.0):
        self.calls.append({"text": text, "voice": voice, "language": language, "speed": speed})
        t = np.arange(RATE) / RATE
        return (np.sin(2 * np.pi * 220 * t) * 0.3).astype(np.float32)


def test_it_speaks_and_writes_the_audio_to_s3() -> None:
    s3, engine = FakeS3(), FakeEngine()
    result = synthesize(s3, "bucket", "tts/1.wav", "Bonjour à tous.", engine=engine)
    ((bucket, key, data, extra),) = s3.uploads
    assert (bucket, key, extra) == ("bucket", "tts/1.wav", {"ContentType": "audio/wav"})
    audio, rate = soundfile.read(io.BytesIO(data))
    assert rate == RATE and len(audio) == RATE
    assert result["duration"] == 1.0 and result["characters"] == 15
    assert (result["format"], result["voice"]) == ("wav", "")
    assert "language" not in result
    jsonschema.validate(result, OUTPUT_SCHEMA)


def test_the_options_reach_the_model() -> None:
    engine = FakeEngine()
    params = {"voice": "GABRIEL", "speed": 1.2, "format": "flac"}
    jsonschema.validate(params, PARAMS_SCHEMA)
    s3 = FakeS3()
    result = synthesize(s3, "b", "tts/2.flac", "Bonjour.", params, engine=engine)
    assert engine.calls[0] == {
        "text": "Bonjour.",
        "voice": "gabriel",
        "language": "fr",
        "speed": 1.2,
    }
    assert result["voice"] == "gabriel" and s3.uploads[0][3] == {"ContentType": "audio/flac"}
    assert soundfile.info(io.BytesIO(s3.uploads[0][2])).format == "FLAC"


@pytest.mark.parametrize("audio_format", ["wav", "flac", "ogg", "mp3"])
def test_every_format_is_a_readable_file(audio_format) -> None:
    s3 = FakeS3()
    synthesize(s3, "b", "k", "Bonjour.", {"format": audio_format}, engine=FakeEngine())
    info = soundfile.info(io.BytesIO(s3.uploads[0][2]))
    assert info.format == audio_format.upper() and info.duration == pytest.approx(1.0, abs=0.1)


def test_a_long_text_is_spoken_by_pieces_joined_with_a_pause() -> None:
    engine, seen = FakeEngine(), []
    text = " ".join(f"Phrase numéro {n}, assez longue pour compter." for n in range(30))
    result = synthesize(FakeS3(), "b", "k", text, engine=engine, progress=lambda *a: seen.append(a))
    pieces = len(engine.calls)
    assert pieces > 1 and all(len(call["text"]) <= 300 for call in engine.calls)
    assert result["duration"] == pytest.approx(pieces + 0.2 * (pieces - 1), abs=0.01)
    assert seen[0][:2] == (0, pieces) and seen[-1][:2] == (pieces - 1, pieces)


def test_an_empty_text_is_refused() -> None:
    with pytest.raises(BadText, match="empty"):
        synthesize(FakeS3(), "b", "k", "  \n ", engine=FakeEngine())


def test_a_too_long_text_is_refused(monkeypatch) -> None:
    monkeypatch.setenv("TTS_MAX_CHARACTERS", "10")
    with pytest.raises(BadText, match="more than the 10"):
        synthesize(FakeS3(), "b", "k", "Bonjour tout le monde", engine=FakeEngine())


def test_an_unknown_voice_lists_the_voices() -> None:
    with pytest.raises(UnknownVoice, match="juliette, gabriel"):
        pick_voice(FakeEngine(), "fr", "nobody")
    assert pick_voice(FakeEngine(), "fr", None) is None
    assert pick_voice(FakeEngine(), "fr", "Juliette") == "juliette"


def test_the_voice_is_always_french() -> None:
    engine = FakeEngine()
    synthesize(FakeS3(), "b", "k", "Bonjour.", engine=engine)
    assert engine.calls[0]["language"] == "fr"


@pytest.mark.parametrize(
    ("folder", "key"),
    [
        ("audio", "audio/T.mp3"),
        ("documents/12/audio/", "documents/12/audio/T.mp3"),
        (" a/b ", "a/b/T.mp3"),
    ],
)
def test_the_key_is_the_folder_and_the_task(folder, key) -> None:
    assert output_key(folder, "T", "mp3") == key


@pytest.mark.parametrize("folder", ["", "  ", "/", "/abs", "a/../b", "..", "a//b", "a/./b", "a\nb"])
def test_a_folder_that_leaves_the_bucket_is_refused(folder) -> None:
    with pytest.raises(BadFolder):
        output_key(folder, "T", "wav")


def test_split_text() -> None:
    assert split_text("Un. Deux ! Trois ?") == ["Un. Deux ! Trois ?"]
    assert split_text("a" * 10 + ". " + "b" * 10, limit=15) == ["a" * 10 + ".", "b" * 10]
    long = "mot " * 200
    pieces = split_text(long, limit=100)
    assert all(len(piece) <= 100 for piece in pieces) and " ".join(pieces).split() == long.split()
    assert [len(p) for p in split_text("x" * 250, limit=100)] == [100, 100, 50]
    assert split_text("   ") == []


def test_the_contracts() -> None:
    jsonschema.validate({"text": "Bonjour", "folder": "audio/1"}, INPUT_SCHEMA)
    for bad in (
        {},
        {"text": "Bonjour"},
        {"folder": "a"},
        {"text": "", "folder": "a"},
        {"text": "x", "folder": ""},
    ):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, INPUT_SCHEMA)
    for bad in ({"speed": 3}, {"format": "aac"}):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, PARAMS_SCHEMA)
