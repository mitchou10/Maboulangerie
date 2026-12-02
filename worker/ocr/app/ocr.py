"""A simulated OCR: no S3 and no model, but the shape of the real thing.

Takes an S3 key and a confidence threshold, and returns the boxes found on each page. The result
is derived from the key, so the same key always gives the same pages: easy to test and to compare.
A key containing "corrupt" fails, to try the error path.
"""

import hashlib
import random
import time
from collections.abc import Callable

# Pause per page, so that the progress of a task can be followed from the outside.
STEP_SECONDS = 0.5

INPUT_SCHEMA = {
    "type": "object",
    "properties": {"s3_key": {"type": "string", "minLength": 1, "description": "Document to read"}},
    "required": ["s3_key"],
    "additionalProperties": False,
}

PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "threshold": {
            "type": "number",
            "minimum": 0,
            "maximum": 1,
            "default": 0.5,
            "description": "Minimum confidence of a box to be kept",
        }
    },
    "additionalProperties": False,
}

_BBOX = {
    "type": "object",
    "properties": {
        # Relative to the page: 0 to 1.
        "x": {"type": "number"},
        "y": {"type": "number"},
        "width": {"type": "number"},
        "height": {"type": "number"},
        "score": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["x", "y", "width", "height", "score"],
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "pages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "page": {"type": "integer", "minimum": 1},
                    "bboxes": {"type": "array", "items": _BBOX},
                },
                "required": ["page", "bboxes"],
            },
        }
    },
    "required": ["pages"],
}


class UnreadableDocument(Exception):
    """The simulated OCR fails on a key containing "corrupt"."""


def run_ocr(
    s3_key: str,
    threshold: float = 0.5,
    *,
    on_page: Callable[[int, int, int], None] | None = None,
    step_seconds: float | None = None,
) -> dict:
    """The boxes of each page whose score is at least `threshold`. `on_page(page, pages, kept)` is
    called after each page, to report progress."""
    if "corrupt" in s3_key:
        # Lets the failure path be tried for real: a document that cannot be read.
        raise UnreadableDocument(f"The document cannot be read: {s3_key}")
    rng = random.Random(hashlib.sha256(s3_key.encode()).digest())
    pages = rng.randint(2, 4)
    pause = STEP_SECONDS if step_seconds is None else step_seconds
    result = []
    for number in range(1, pages + 1):
        boxes = [
            {
                "x": round(rng.uniform(0, 0.7), 3),
                "y": round(rng.uniform(0, 0.9), 3),
                "width": round(rng.uniform(0.05, 0.3), 3),
                "height": round(rng.uniform(0.01, 0.05), 3),
                "score": round(rng.uniform(0.2, 1), 3),
            }
            for _ in range(rng.randint(3, 8))
        ]
        kept = [box for box in boxes if box["score"] >= threshold]
        result.append({"page": number, "bboxes": kept})
        time.sleep(pause)
        if on_page:
            on_page(number, pages, len(kept))
    return {"pages": result}
