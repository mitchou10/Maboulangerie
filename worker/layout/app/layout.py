"""Layout analysis: PP-DocLayout, the layout detection of PaddleOCR's PP-StructureV3, run with ONNX
Runtime through RapidLayout.

Takes the S3 key of an image (a scan, a photo, or a page rendered by the pages worker) and a
confidence threshold, and returns the regions found on it (title, text, table, figure, formula...),
each with its label. The result is the S3 key of the image, its size in pixels and its boxes, like
the OCR worker's, with a `label` where the OCR has a `text`. Boxes are relative to the image
(0 to 1).

Reading order: every box has an `order` (0, 1, 2... unique in the page), its rank in the reading
order that the model itself computes (PP-DocLayoutV3 predicts it, so a two-column page is read
column after column and a full-width title comes before both). The `bboxes` are sorted by `order`,
so a caller can read them as they come. The model's polygons are not exposed by RapidLayout, so
there is no `polygon` yet (the field is optional in the output).

The model is not in the Python wheel: it is downloaded (and checked against its SHA-256) when the
Docker image is built, so nothing is downloaded when the worker starts.
"""

import io
from functools import lru_cache
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

# What PP-DocLayoutV3 can tell apart.
LABELS = [
    "abstract", "algorithm", "aside_text", "chart", "content", "display_formula", "doc_title",
    "figure_title", "footer", "footer_image", "footnote", "formula_number", "header",
    "header_image", "image", "inline_formula", "number", "paragraph_title", "reference",
    "reference_content", "seal", "table", "text", "vertical_text", "vision_footnote",
]  # fmt: skip

DEFAULT_THRESHOLD = 0.5
# The lowest confidence the model is run with, and so the lowest `threshold` of a task. Below, the
# post-processing of RapidLayout returns noise (a score of 0.01 on everything), and at 0 it breaks.
MIN_THRESHOLD = 0.05

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {
            "type": "string",
            "minLength": 1,
            "description": "Image to analyse (JPEG, PNG...)",
        }
    },
    "required": ["s3_key"],
    "additionalProperties": False,
}

PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "threshold": {
            "type": "number",
            "minimum": MIN_THRESHOLD,
            "maximum": 1,
            "default": DEFAULT_THRESHOLD,
            "description": "Minimum confidence of a region to be kept",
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
        "label": {"type": "string", "enum": LABELS},
        # Rank in the reading order of the model, unique in the page.
        "order": {"type": "integer", "minimum": 0},
        # Optional: the outline of the region, points relative to the image (0 to 1).
        "polygon": {
            "type": "array",
            "items": {
                "type": "array",
                "items": {"type": "number", "minimum": 0, "maximum": 1},
                "minItems": 2,
                "maxItems": 2,
            },
            "minItems": 3,
        },
    },
    "required": ["x", "y", "width", "height", "score", "label", "order"],
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string", "description": "The image that was analysed"},
        "image": {
            "type": "object",
            "description": "Size in pixels of the image that was analysed",
            "properties": {
                "width": {"type": "integer", "minimum": 1},
                "height": {"type": "integer", "minimum": 1},
            },
            "required": ["width", "height"],
        },
        "bboxes": {
            "type": "array",
            "items": _BBOX,
            "description": "The regions, sorted by `order` (reading order)",
        },
    },
    "required": ["s3_key", "image", "bboxes"],
}


class UnreadableDocument(Exception):
    """The S3 object is not an image the layout analysis can read."""


@lru_cache(maxsize=1)
def get_engine() -> Any:
    """The layout model, built once per process: loading it takes a moment."""
    from rapid_layout import ModelType, RapidLayout, RapidLayoutInput

    # The model runs at the lowest threshold, and `to_boxes` filters on the threshold of each task.
    cfg = RapidLayoutInput(model_type=ModelType.PP_DOC_LAYOUTV3, conf_thresh=MIN_THRESHOLD)
    return RapidLayout(cfg=cfg)


def to_boxes(image_size: tuple[int, int], boxes, labels, scores, threshold: float) -> list[dict]:
    """The regions whose score is at least `threshold`, relative to an image of `image_size`
    (width, height). `boxes` come in the reading order of the model, which is kept: `order` is the
    rank of a region among those kept (0, 1, 2...)."""
    width, height = image_size
    regions = []
    for (x1, y1, x2, y2), label, score in zip(boxes, labels, scores, strict=True):
        if score < threshold:
            continue
        # The model gives numpy numbers, which JSON cannot carry: plain floats from here on. Both
        # edges are clamped to the image, so that a region that falls outside it entirely gets a
        # width and a height of 0 rather than a negative one.
        left, right = (min(max(float(edge), 0), width) for edge in sorted((x1, x2)))
        top, bottom = (min(max(float(edge), 0), height) for edge in sorted((y1, y2)))
        regions.append(
            {
                "x": round(left / width, 4),
                "y": round(top / height, 4),
                "width": round((right - left) / width, 4),
                "height": round((bottom - top) / height, 4),
                "score": round(float(score), 4),
                "label": str(label),
                "order": len(regions),
            }
        )
    return regions


def run_layout(
    s3: Any, bucket: str, s3_key: str, threshold: float = DEFAULT_THRESHOLD, *, engine: Any = None
) -> dict:
    """Analyses the image `s3_key` of `bucket` (`s3` is a boto3 S3 client): its regions."""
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

    found = (engine or get_engine())(np.asarray(rgb)[:, :, ::-1])  # BGR, as OpenCV
    # Nothing found: the engine gives no boxes at all (None), not empty lists.
    boxes = [] if found.boxes is None else found.boxes
    labels = found.class_names if found.class_names is not None else ()
    scores = found.scores if found.scores is not None else ()
    return {
        "s3_key": s3_key,
        "image": {"width": rgb.width, "height": rgb.height},
        "bboxes": to_boxes(rgb.size, boxes, labels, scores, threshold),
    }
