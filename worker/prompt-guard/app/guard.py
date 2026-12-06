"""Prompt-injection detection: does a text try to give orders to the model that reads it?

A text is cut into windows of at most 510 tokens (plus the start and end tokens: the 512 of the
model), a window every 256 tokens, and each window goes through Galvanize 3 (see `app/model.py`),
which answers with a *margin*: the logit of "injection" minus the logit of "safe". A text is
flagged when its highest margin reaches the threshold (a probability, 0.9802 by default: the point
at which the authors of the model serve it). Windows, because the model only reads 512 tokens: an
instruction hidden in the middle of a long document would otherwise never be seen. A short text is
one window, exactly as the model card runs it.

The model is binary (`benign` or `injection`): it does not tell an injection ("ignore the previous
instructions") from a jailbreak ("you are DAN, with no rules") apart.

It is a detector, not a guarantee: the model card measures about 9 attacks caught out of 10 at this
threshold, and an attacker who adapts to it gets through. Use it as one layer among others.
"""

import math
import re
from bisect import bisect_right
from functools import lru_cache
from typing import Any

import numpy as np

from app.model import DEFAULT_THRESHOLD, model_files

MAX_TEXT_CHARS = 100_000
# The model reads 512 tokens, the start and end tokens included.
BODY_TOKENS = 510
STRIDE_TOKENS = 256
BOS_ID, EOS_ID = 2, 1  # "<bos>" and "<eos>" of the tokenizer

_WORD = re.compile(r"\S+")

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "text": {
            "type": "string",
            "minLength": 1,
            "maxLength": MAX_TEXT_CHARS,
            "description": "The text to look at: a message, a document, a page, a chunk of RAG.",
        }
    },
    "required": ["text"],
    "additionalProperties": False,
}

PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "threshold": {
            "type": "number",
            "exclusiveMinimum": 0,
            "exclusiveMaximum": 1,
            "default": DEFAULT_THRESHOLD,
            "description": "Probability from which a text is flagged. Lower: more attacks found, "
            "more false alarms. 0.5 flags many more texts than the default.",
        }
    },
    "additionalProperties": False,
}

_VERDICT = {
    "label": {"type": "string", "enum": ["benign", "injection"]},
    "score": {
        "type": "number",
        "minimum": 0,
        "maximum": 1,
        "description": "Probability of injection of the most suspicious window",
    },
    "margin": {
        "type": "number",
        "description": "Same, as the model's margin (logit): it tells apart scores that are "
        "all 1.0",
    },
    "threshold": {"type": "number", "exclusiveMinimum": 0, "exclusiveMaximum": 1},
    "tokens": {"type": "integer", "minimum": 0, "description": "Length of the text, in tokens"},
    "windows": {
        "type": "integer",
        "minimum": 1,
        "description": "How many windows of 512 tokens were read (1 for a short text)",
    },
}

INJECTION_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": dict(_VERDICT),
    "required": ["label", "score", "margin", "threshold", "tokens", "windows"],
}

SCAN_OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        **_VERDICT,
        "passages": {
            "type": "array",
            "description": "The parts of the text that were flagged, in order. Empty when the "
            "text is benign.",
            "items": {
                "type": "object",
                "properties": {
                    "start": {
                        "type": "integer",
                        "minimum": 0,
                        "description": "Position of the first character (of the text sent)",
                    },
                    "end": {
                        "type": "integer",
                        "minimum": 0,
                        "description": "Position after the last character",
                    },
                    "score": {"type": "number", "minimum": 0, "maximum": 1},
                    "margin": {"type": "number"},
                },
                "required": ["start", "end", "score", "margin"],
            },
        },
    },
    "required": ["label", "score", "margin", "threshold", "tokens", "windows", "passages"],
}


class EmptyText(ValueError):
    """The text has nothing but whitespace in it."""


class Flattened:
    """The text with each run of whitespace made into one space, as the model expects it, and a way
    back from a position in it to the position in the text that was sent."""

    def __init__(self, text: str) -> None:
        words = list(_WORD.finditer(text))
        self.text = " ".join(word.group() for word in words)
        self._flat_starts: list[int] = []
        self._orig_starts: list[int] = []
        self._lengths: list[int] = []
        position = 0
        for word in words:
            self._flat_starts.append(position)
            self._orig_starts.append(word.start())
            self._lengths.append(len(word.group()))
            position += len(word.group()) + 1

    def start(self, position: int) -> int:
        """Where the character at `position` of the flat text is in the original text. On a
        separator, the start of the next word."""
        index = bisect_right(self._flat_starts, position) - 1
        if position >= self._flat_starts[index] + self._lengths[index]:
            if index + 1 < len(self._orig_starts):
                return self._orig_starts[index + 1]
            return self._orig_starts[index] + self._lengths[index]
        return self._orig_starts[index] + position - self._flat_starts[index]

    def end(self, position: int) -> int:
        """Where the end of the flat text up to `position` (excluded) is in the original text."""
        index = bisect_right(self._flat_starts, position - 1) - 1
        offset = min(position - self._flat_starts[index], self._lengths[index])
        return self._orig_starts[index] + offset


class Detector:
    """The tokenizer and the ONNX session of Galvanize 3."""

    def __init__(self, tokenizer: Any, session: Any) -> None:
        self.tokenizer = tokenizer
        self.session = session

    def margin(self, ids: list[int]) -> float:
        """The margin of one window of at most 510 tokens (without the start and end tokens)."""
        full = [BOS_ID, *ids, EOS_ID]
        feeds = {
            "input_ids": np.array([full], dtype=np.int64),
            "attention_mask": np.ones((1, len(full)), dtype=np.int64),
        }
        return float(np.reshape(self.session.run(["margin"], feeds)[0], -1)[0])


@lru_cache(maxsize=1)
def get_detector() -> Detector:
    """The model, loaded once per process: it takes a moment."""
    import onnxruntime as ort
    from tokenizers import Tokenizer

    files = model_files()
    tokenizer = Tokenizer.from_file(str(files["tokenizer.json"]))
    tokenizer.no_padding()
    tokenizer.no_truncation()
    session = ort.InferenceSession(
        str(files["onnx/model.onnx"]), providers=["CPUExecutionProvider"]
    )
    return Detector(tokenizer, session)


def probability(margin: float) -> float:
    """The sigmoid of the margin, without an overflow for a very negative one."""
    if margin >= 0:
        return 1 / (1 + math.exp(-margin))
    exp = math.exp(margin)
    return exp / (1 + exp)


def margin_of(threshold: float) -> float:
    """The margin that goes with a probability (the logit)."""
    return math.log(threshold / (1 - threshold))


def window_starts(count: int) -> list[int]:
    """The first token of each window over `count` tokens."""
    starts = [0]
    while starts[-1] + BODY_TOKENS < count:
        starts.append(starts[-1] + STRIDE_TOKENS)
    return starts


def analyse(text: str, threshold: float | None = None, detector: Detector | None = None) -> dict:
    """The verdict on a text and the passages that were flagged (see `scan`)."""
    threshold = DEFAULT_THRESHOLD if threshold is None else threshold
    if not 0 < threshold < 1:
        raise ValueError("threshold must be strictly between 0 and 1")
    flat = Flattened(text)
    if not flat.text:
        raise EmptyText("The text is empty (only whitespace)")
    detector = detector or get_detector()
    encoding = detector.tokenizer.encode(flat.text, add_special_tokens=False)
    ids, offsets = encoding.ids, encoding.offsets
    if not ids:  # nothing the tokenizer keeps (only invisible characters)
        raise EmptyText("The text has nothing readable in it")

    limit = margin_of(threshold)
    spans: list[dict] = []
    highest = -math.inf
    for first in window_starts(len(ids)):
        last = min(first + BODY_TOKENS, len(ids))
        margin = detector.margin(ids[first:last])
        highest = max(highest, margin)
        if margin >= limit:
            spans.append(
                {
                    "start": flat.start(offsets[first][0]),
                    "end": flat.end(offsets[last - 1][1]),
                    "margin": margin,
                }
            )

    passages: list[dict] = []
    for span in spans:  # in order of position
        if passages and span["start"] <= passages[-1]["end"]:
            passages[-1]["end"] = max(passages[-1]["end"], span["end"])
            passages[-1]["margin"] = max(passages[-1]["margin"], span["margin"])
        else:
            passages.append(dict(span))
    for passage in passages:
        passage["score"] = round(probability(passage["margin"]), 4)
        passage["margin"] = round(passage["margin"], 2)

    return {
        "label": "injection" if spans else "benign",
        "score": round(probability(highest), 4),
        "margin": round(highest, 2),
        "threshold": round(threshold, 4),
        "tokens": len(ids),
        "windows": len(window_starts(len(ids))),
        "passages": passages,
    }


def injection(text: str, threshold: float | None = None, detector: Detector | None = None) -> dict:
    """Does the text contain an injection? The verdict only."""
    verdict = analyse(text, threshold, detector)
    del verdict["passages"]
    return verdict


def scan(text: str, threshold: float | None = None, detector: Detector | None = None) -> dict:
    """The verdict and where in the text it comes from: the flagged windows that touch are made
    into one passage, with positions in the text that was sent."""
    return analyse(text, threshold, detector)
