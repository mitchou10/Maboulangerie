"""Speech to text: an audio file stored on S3, transcribed with Whistle.

Whistle is a 16.9 MB speech model by Cactus Compute (Apache 2.0). It runs here, in a native engine
on the CPU (the `cactus-compute` package), so the audio never leaves the platform. It knows seven
languages: English, German, French, Spanish, Italian, Dutch and Polish.

The engine reads a 16 kHz mono WAV, or the same samples as floats. Any other audio (mp3, m4a, ogg,
flac, a video...) is decoded and resampled first, with PyAV, which bundles ffmpeg. Whistle cuts a
long audio into 30 s windows by itself. It gives the text and, on request, the time of every word;
it has no notion of segments or of who speaks.
"""

import os
import tempfile
from collections.abc import Callable
from typing import Any

import numpy as np

MODEL = "whistle"
SAMPLE_RATE = 16_000
LANGUAGES = ["en", "de", "fr", "es", "it", "nl", "pl"]
DEFAULT_MAX_DURATION_SECONDS = 3600

INPUT_SCHEMA = {
    "type": "object",
    "properties": {"s3_key": {"type": "string", "minLength": 1}},
    "required": ["s3_key"],
}

PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "language": {
            "type": "string",
            "enum": LANGUAGES,
            "description": "Spoken language; detected when absent. A wrong one gives a poor text.",
        },
        "word_timestamps": {
            "type": "boolean",
            "default": False,
            "description": "Also give the start and the end of every word (80 ms resolution)",
        },
        "keywords": {
            "type": "array",
            "items": {"type": "string", "minLength": 1},
            "maxItems": 1000,
            "description": "Names, terms and phrases to favour (people, products, jargon)",
        },
    },
}

_WORD = {
    "type": "object",
    "properties": {
        "word": {"type": "string"},
        "start": {"type": "number"},
        "end": {"type": "number"},
        "probability": {"type": "number"},
    },
    "required": ["word", "start", "end"],
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string"},
        "model": {"type": "string"},
        # Empty when the audio is silence or noise: there is nothing to detect.
        "language": {"type": "string"},
        "duration": {"type": "number"},
        "text": {"type": "string"},
        "words": {"type": "array", "items": _WORD},
    },
    "required": ["s3_key", "model", "language", "duration", "text"],
}


class UnreadableAudio(Exception):
    """The S3 object is not an audio file that can be decoded."""


class AudioTooLong(Exception):
    """The audio lasts longer than STT_MAX_DURATION_SECONDS."""


def max_duration() -> float:
    return float(os.environ.get("STT_MAX_DURATION_SECONDS", DEFAULT_MAX_DURATION_SECONDS))


def decode(path: str) -> np.ndarray:
    """The audio file as 16 kHz mono float samples in [-1, 1]."""
    import av

    try:
        with av.open(path) as container:
            if not container.streams.audio:
                raise UnreadableAudio("The file has no audio")
            resampler = av.AudioResampler(format="flt", layout="mono", rate=SAMPLE_RATE)
            chunks = []
            for frame in container.decode(audio=0):
                for resampled in resampler.resample(frame):
                    chunks.append(resampled.to_ndarray().reshape(-1))
            for resampled in resampler.resample(None):
                chunks.append(resampled.to_ndarray().reshape(-1))
    except UnreadableAudio:
        raise
    except Exception as error:  # PyAV has its own error types for what it cannot decode
        raise UnreadableAudio(f"The file is not an audio that can be read ({error})") from error
    if not chunks:
        raise UnreadableAudio("The file has no audio")
    return np.clip(np.concatenate(chunks).astype(np.float32), -1.0, 1.0)


def _engine() -> Callable[..., dict]:
    import cactus

    if threads := os.environ.get("STT_CPU_THREADS"):
        cactus.set_threads(int(threads))
    return cactus.transcribe


def _word(word: dict) -> dict:
    return {
        "word": str(word["word"]).strip(),
        "start": round(float(word["start"]), 2),
        "end": round(float(word["end"]), 2),
        "probability": round(float(word.get("probability", 0.0)), 3),
    }


def transcribe(
    s3: Any,
    bucket: str,
    s3_key: str,
    params: dict | None = None,
    *,
    engine: Callable[..., dict] | None = None,
    progress: Callable[..., None] | None = None,
) -> dict:
    """Transcribes the audio `s3_key` of `bucket` (`s3` is a boto3 S3 client)."""
    params = params or {}
    # Decoded from the disk, not from memory: a long recording can be large.
    with tempfile.NamedTemporaryFile(suffix=os.path.splitext(s3_key)[1] or ".audio") as audio:
        s3.download_fileobj(bucket, s3_key, audio)
        audio.flush()
        if os.path.getsize(audio.name) == 0:
            raise UnreadableAudio(f"The file is empty: {s3_key}")
        try:
            samples = decode(audio.name)
        except UnreadableAudio as error:
            raise UnreadableAudio(f"{error}: {s3_key}") from error
    duration = len(samples) / SAMPLE_RATE
    if duration > max_duration():
        raise AudioTooLong(
            f"The audio lasts {duration:.0f} s, more than the {max_duration():.0f} s allowed"
        )
    if progress:
        # The engine gives no progress while it works: the file is decoded, the rest is one call.
        progress(0, 1, "Audio decoded")
    word_timestamps = bool(params.get("word_timestamps", False))
    found = (engine or _engine())(
        samples,
        language=params.get("language"),
        keywords=params.get("keywords") or None,
        word_timestamps=word_timestamps,
    )
    result = {
        "s3_key": s3_key,
        "model": MODEL,
        "language": found.get("language") or "",
        "duration": round(duration, 2),
        "text": (found.get("text") or "").strip(),
    }
    if word_timestamps:
        result["words"] = [_word(word) for word in found.get("words") or []]
    return result
