"""A real OCR: PaddleOCR (PP-OCR) models, run with ONNX Runtime through RapidOCR.

Takes the S3 key of an image (a scan, a photo, or a page rendered by the pages worker) and a
confidence threshold, and returns the text boxes found on it. The models ship with the `rapidocr`
wheel, so nothing is downloaded when the worker starts.

The result is the S3 key of the image and its boxes, each with its text and its score. Boxes are
relative to the image (0 to 1); PaddleOCR gives quadrilaterals, reduced here to their bounding
rectangle.
"""

import io
from functools import lru_cache
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string", "minLength": 1, "description": "Image to read (JPEG, PNG...)"}
    },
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
        # Relative to the image, always from 0 to 1 (`to_boxes` clamps them to the image).
        "x": {"type": "number", "minimum": 0, "maximum": 1},
        "y": {"type": "number", "minimum": 0, "maximum": 1},
        "width": {"type": "number", "minimum": 0, "maximum": 1},
        "height": {"type": "number", "minimum": 0, "maximum": 1},
        "score": {"type": "number", "minimum": 0, "maximum": 1},
        "text": {"type": "string"},
    },
    "required": ["x", "y", "width", "height", "score", "text"],
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string", "description": "The image that was read"},
        "bboxes": {"type": "array", "items": _BBOX},
    },
    "required": ["s3_key", "bboxes"],
}


class UnreadableDocument(Exception):
    """The S3 object is not an image the OCR can read."""


@lru_cache(maxsize=1)
def get_engine() -> Any:
    """The OCR engine, built once per process: loading the ONNX models takes a moment."""
    from rapidocr import RapidOCR

    return RapidOCR(params={"Global.log_level": "warning"})


def to_boxes(image_size: tuple[int, int], quads, texts, scores, threshold: float) -> list[dict]:
    """The boxes whose score is at least `threshold`, relative to an image of `image_size`
    (width, height), in reading order (top to bottom, then left to right)."""
    width, height = image_size
    boxes = []
    for quad, text, score in zip(quads, texts, scores, strict=True):
        if score < threshold:
            continue
        # The engine gives numpy numbers, which JSON cannot carry: plain floats from here on.
        xs, ys = [float(point[0]) for point in quad], [float(point[1]) for point in quad]
        # Both edges are clamped to the image, so that a box that falls outside it entirely gets a
        # width and a height of 0 rather than a negative one.
        left, right = (min(max(edge, 0), width) for edge in (min(xs), max(xs)))
        top, bottom = (min(max(edge, 0), height) for edge in (min(ys), max(ys)))
        boxes.append(
            {
                "x": round(left / width, 4),
                "y": round(top / height, 4),
                "width": round((right - left) / width, 4),
                "height": round((bottom - top) / height, 4),
                "score": round(float(score), 4),
                "text": text,
            }
        )
    return sorted(boxes, key=lambda box: (box["y"], box["x"]))


def run_ocr(
    s3: Any, bucket: str, s3_key: str, threshold: float = 0.5, *, engine: Any = None
) -> dict:
    """Reads the image `s3_key` of `bucket` (`s3` is a boto3 S3 client) and returns its boxes."""
    body = io.BytesIO()
    s3.download_fileobj(bucket, s3_key, body)
    try:
        with Image.open(io.BytesIO(body.getvalue())) as image:
            image.load()
            rgb = image.convert("RGB")
    except (UnidentifiedImageError, OSError) as error:
        raise UnreadableDocument(
            f"The document is not an image that can be read: {s3_key}"
        ) from error

    found = (engine or get_engine())(np.asarray(rgb)[:, :, ::-1])  # RapidOCR wants BGR
    # Nothing found: the engine gives no boxes at all (None), not empty lists.
    quads = [] if found.boxes is None else found.boxes
    boxes = to_boxes(rgb.size, quads, found.txts or (), found.scores or (), threshold)
    return {"s3_key": s3_key, "bboxes": boxes}
