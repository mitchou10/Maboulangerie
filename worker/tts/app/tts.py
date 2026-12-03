"""Text to speech: a text turned into an audio file written on S3, with Kitten TTS.

Kitten TTS 2 nano (KittenML, Apache 2.0) is a 17 MB ONNX model that runs here, on the CPU: the text
never leaves the platform. The worker speaks French (three voices).

The text is cut into sentences (the model is reliable on short inputs and drifts on long ones), each
is spoken, and the pieces are joined with a short silence. The audio is encoded and uploaded to the
folder of the bucket the caller gave; the result tells the key.
"""

import io
import os
import re
from collections.abc import Callable
from functools import lru_cache
from typing import Any

import numpy as np
import soundfile

MODEL = "KittenML/kitten-tts-2-nano"
LANGUAGE = "fr"
MAX_FOLDER_LENGTH = 500
DEFAULT_MAX_CHARACTERS = 5000
# A piece of text sent to the model: a sentence, or a few short ones (what it keeps in one go).
CHUNK_CHARACTERS = 300
PAUSE_SECONDS = 0.2
# format name -> (soundfile format, content type)
FORMATS = {
    "wav": ("WAV", "audio/wav"),
    "flac": ("FLAC", "audio/flac"),
    "ogg": ("OGG", "audio/ogg"),
    "mp3": ("MP3", "audio/mpeg"),
}

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "text": {"type": "string", "minLength": 1, "description": "The text to speak (French)"},
        "folder": {
            "type": "string",
            "minLength": 1,
            "maxLength": MAX_FOLDER_LENGTH,
            "description": "Where the audio is written in the bucket, e.g. 'documents/12/audio'. "
            "The file is named after the task.",
        },
    },
    "required": ["text", "folder"],
}

PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "voice": {
            "type": "string",
            "description": "juliette (default), gabriel or nicolas",
        },
        "speed": {"type": "number", "minimum": 0.5, "maximum": 2.0, "default": 1.0},
        "format": {"type": "string", "enum": list(FORMATS), "default": "wav"},
    },
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string", "description": "Where the audio was written"},
        "model": {"type": "string"},
        "voice": {"type": "string"},
        "format": {"type": "string"},
        "duration": {"type": "number", "description": "Seconds of audio"},
        "sample_rate": {"type": "integer"},
        "characters": {"type": "integer"},
    },
    "required": ["s3_key", "model", "format", "duration", "sample_rate", "characters"],
}


class BadText(Exception):
    """The text is empty, or too long."""


class BadFolder(Exception):
    """The folder is not a path inside the bucket."""


class UnknownVoice(Exception):
    """The language has no such voice."""


def max_characters() -> int:
    return int(os.environ.get("TTS_MAX_CHARACTERS", DEFAULT_MAX_CHARACTERS))


def output_key(folder: str, task_id: str, audio_format: str) -> str:
    """The key of the audio: `folder/task_id.format`. The folder is a path inside the bucket (a
    trailing slash is fine): no leading slash, no `.` or `..` and no empty part (`a//b`), so that it
    cannot point elsewhere."""
    path = folder.strip()
    parts = path.removesuffix("/").split("/")
    if (
        len(path) > MAX_FOLDER_LENGTH
        or path.startswith("/")
        or any(part.strip() in ("", ".", "..") for part in parts)
        or any(ord(char) < 32 for char in path)
    ):
        raise BadFolder(f"The folder is not a valid path inside the bucket: {folder!r}")
    return "/".join(parts) + f"/{task_id}.{audio_format}"


@lru_cache(maxsize=1)
def get_engine() -> Any:
    """The model, loaded once per process."""
    from kittenml import KittenTTS

    return KittenTTS(
        os.environ.get("TTS_MODEL") or MODEL, weights=os.environ.get("TTS_WEIGHTS") or "int8"
    )


_SENTENCE_END = re.compile(r"(?<=[.!?…।।。])\s+|\n+")
_SOFT_BREAK = re.compile(r"(?<=[,;:])\s+")


def split_text(text: str, limit: int = CHUNK_CHARACTERS) -> list[str]:
    """The text in pieces of at most `limit` characters, cut at the end of a sentence when it can
    be, else at a comma, else at a space. Short sentences are kept together."""
    pieces: list[str] = []
    for sentence in _SENTENCE_END.split(text):
        sentence = sentence.strip()
        if not sentence:
            continue
        pieces.extend(_cut(sentence, limit))
    chunks: list[str] = []
    for piece in pieces:
        if chunks and len(chunks[-1]) + 1 + len(piece) <= limit:
            chunks[-1] += " " + piece
        else:
            chunks.append(piece)
    return chunks


def _cut(sentence: str, limit: int) -> list[str]:
    if len(sentence) <= limit:
        return [sentence]
    for splitter in (_SOFT_BREAK, re.compile(r"\s+")):
        parts = [part for part in splitter.split(sentence) if part]
        if len(parts) > 1:
            merged: list[str] = []
            for part in parts:
                if merged and len(merged[-1]) + 1 + len(part) <= limit:
                    merged[-1] += " " + part
                else:
                    merged.append(part)
            return [piece for chunk in merged for piece in _cut(chunk, limit)]
    # One word longer than the limit: cut it where it is.
    return [sentence[i : i + limit] for i in range(0, len(sentence), limit)]


def pick_voice(engine: Any, language: str, voice: str | None) -> str | None:
    """The voice to ask the model for (its key), None for the language's first one."""
    if not voice:
        return None
    wanted = voice.strip().lower()
    voices = engine.voices(language)
    for candidate in voices:
        if wanted in (candidate["key"].lower(), candidate["name"].lower()):
            return candidate["key"]
    names = ", ".join(candidate["key"] for candidate in voices)
    raise UnknownVoice(f"No voice '{voice}': the voices are {names}")


def synthesize(
    s3: Any,
    bucket: str,
    s3_key: str,
    text: str,
    params: dict | None = None,
    *,
    engine: Any = None,
    progress: Callable[..., None] | None = None,
) -> dict:
    """Speaks `text` and writes the audio to `s3_key` of `bucket` (`s3` is a boto3 S3 client). The
    key is made with `output_key`."""
    params = params or {}
    text = " ".join(text.split()) if "\n" not in text else text.strip()
    if not text:
        raise BadText("The text is empty")
    if len(text) > max_characters():
        raise BadText(
            f"The text has {len(text)} characters, more than the {max_characters()} allowed"
        )
    language = LANGUAGE
    audio_format = params.get("format") or "wav"
    engine = engine or get_engine()
    voice = pick_voice(engine, language, params.get("voice"))
    speed = float(params.get("speed", 1.0))

    chunks = split_text(text)
    rate = int(engine.sample_rate)
    silence = np.zeros(int(PAUSE_SECONDS * rate), dtype=np.float32)
    parts: list[np.ndarray] = []
    for number, chunk in enumerate(chunks):
        if progress:
            progress(number, len(chunks), f"Piece {number + 1} of {len(chunks)}")
        audio = np.asarray(
            engine.generate(chunk, voice=voice, language=language, speed=speed), dtype=np.float32
        )
        if len(audio):
            if parts:
                parts.append(silence)
            parts.append(audio)
    if not parts:
        raise BadText("The model made no sound for this text")
    samples = np.clip(np.concatenate(parts), -1.0, 1.0)

    soundfile_format, content_type = FORMATS[audio_format]
    body = io.BytesIO()
    soundfile.write(body, samples, rate, format=soundfile_format)
    body.seek(0)
    s3.upload_fileobj(body, bucket, s3_key, ExtraArgs={"ContentType": content_type})
    return {
        "s3_key": s3_key,
        "model": os.environ.get("TTS_MODEL") or MODEL,
        "voice": voice or "",
        "format": audio_format,
        "duration": round(len(samples) / rate, 2),
        "sample_rate": rate,
        "characters": len(text),
    }
