import io
import wave

import jsonschema
import numpy as np
import pytest

from app.stt import (
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    SAMPLE_RATE,
    AudioTooLong,
    UnreadableAudio,
    decode,
    transcribe,
)


class FakeS3:
    def __init__(self, content: bytes) -> None:
        self.content = content

    def download_fileobj(self, bucket: str, key: str, fileobj) -> None:
        fileobj.write(self.content)


def wav(seconds: float = 2.0, rate: int = 44_100, channels: int = 2) -> bytes:
    """A WAV of a quiet tone, at a rate and with channels the engine does not take as they are."""
    t = np.arange(int(seconds * rate)) / rate
    mono = (np.sin(2 * np.pi * 440 * t) * 0.3 * 32767).astype("<i2")
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(channels)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(np.repeat(mono[:, None], channels, axis=1).tobytes())
    return out.getvalue()


class FakeEngine:
    """Stands in for `cactus.transcribe`: no model, no download."""

    def __init__(self, text="Bonjour à tous.", language="fr") -> None:
        self.reply = {
            "text": f" {text} ",
            "language": language,
            "ttft_ms": 1.0,
            "decode_tps": 1.0,
            "words": [
                {"word": " Bonjour", "start": 0.08, "end": 0.64, "probability": 0.9971},
                {"word": "à", "start": 0.7, "end": 0.9, "probability": 0.8},
            ],
        }
        self.calls: list[dict] = []

    def __call__(self, samples, **options):
        self.calls.append({"samples": samples, **options})
        reply = dict(self.reply)
        if not options["word_timestamps"]:
            reply.pop("words")
        return reply


def test_the_audio_is_decoded_to_16_khz_mono_floats() -> None:
    engine = FakeEngine()
    result = transcribe(FakeS3(wav(2.0)), "bucket", "audio/a.wav", engine=engine)
    samples = engine.calls[0]["samples"]
    assert samples.dtype == np.float32 and samples.ndim == 1
    assert abs(len(samples) - 2 * SAMPLE_RATE) < 200
    assert -1.0 <= samples.min() and samples.max() <= 1.0 and samples.max() > 0.1
    assert result["duration"] == pytest.approx(2.0, abs=0.02)


def test_it_returns_the_text_and_satisfies_the_output_schema() -> None:
    result = transcribe(FakeS3(wav()), "b", "a.wav", engine=FakeEngine())
    assert result["text"] == "Bonjour à tous."
    assert (result["model"], result["language"]) == ("whistle", "fr")
    assert "words" not in result
    jsonschema.validate(result, OUTPUT_SCHEMA)


def test_the_options_reach_the_engine_and_words_are_given_on_request() -> None:
    engine = FakeEngine()
    params = {"language": "fr", "word_timestamps": True, "keywords": ["Siobhan"]}
    jsonschema.validate(params, PARAMS_SCHEMA)
    result = transcribe(FakeS3(wav()), "b", "a.wav", params, engine=engine)
    call = engine.calls[0]
    assert (call["language"], call["keywords"], call["word_timestamps"]) == (
        "fr",
        ["Siobhan"],
        True,
    )
    assert result["words"][0] == {
        "word": "Bonjour",
        "start": 0.08,
        "end": 0.64,
        "probability": 0.997,
    }
    jsonschema.validate(result, OUTPUT_SCHEMA)


def test_the_language_is_detected_by_default() -> None:
    engine = FakeEngine()
    transcribe(FakeS3(wav()), "b", "a.wav", engine=engine)
    assert engine.calls[0]["language"] is None and engine.calls[0]["keywords"] is None


def test_silence_gives_an_empty_text() -> None:
    engine = FakeEngine(text="", language="")
    result = transcribe(FakeS3(wav()), "b", "a.wav", engine=engine)
    assert (result["text"], result["language"]) == ("", "")
    jsonschema.validate(result, OUTPUT_SCHEMA)


def test_the_progress_tells_the_audio_is_decoded() -> None:
    seen = []
    transcribe(FakeS3(wav()), "b", "a.wav", engine=FakeEngine(), progress=lambda *a: seen.append(a))
    assert seen == [(0, 1, "Audio decoded")]


def test_an_empty_file_is_refused() -> None:
    with pytest.raises(UnreadableAudio, match="empty"):
        transcribe(FakeS3(b""), "b", "a.mp3", engine=FakeEngine())


def test_a_file_that_is_not_audio_is_refused() -> None:
    with pytest.raises(UnreadableAudio, match="a.txt"):
        transcribe(FakeS3(b"this is not audio at all" * 100), "b", "a.txt", engine=FakeEngine())


def test_a_too_long_audio_is_refused(monkeypatch) -> None:
    monkeypatch.setenv("STT_MAX_DURATION_SECONDS", "1")
    with pytest.raises(AudioTooLong, match="more than the 1 s"):
        transcribe(FakeS3(wav(3.0)), "b", "a.wav", engine=FakeEngine())


def test_a_language_the_model_does_not_know_is_refused_by_the_contract() -> None:
    for language in ("fr", "en", "pl"):
        jsonschema.validate({"language": language}, PARAMS_SCHEMA)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"language": "ja"}, PARAMS_SCHEMA)
    jsonschema.validate({"s3_key": "a.mp3"}, INPUT_SCHEMA)
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({}, INPUT_SCHEMA)


def test_decode_reads_a_file(tmp_path) -> None:
    path = tmp_path / "a.wav"
    path.write_bytes(wav(1.0, rate=8000, channels=1))
    assert abs(len(decode(str(path))) - SAMPLE_RATE) < 200
