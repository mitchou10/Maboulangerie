"""Corner detection: the four corners of the document in a photo or a scan, like the document
scanner of iOS.

Takes the S3 key of an image and returns the key, the size of the image, the four corners of the
document and a confidence. The corners are always in the same order, as the camera sees them: top
left, top right, bottom right, bottom left (a corner is not "rotated" to follow the text). They are
relative to the image (0 to 1), so that a caller can warp the image with them (OpenCV's
getPerspectiveTransform, Pillow's Image.transform...).

The model is a MobileNetV3 run with ONNX Runtime that gives one heatmap per corner (see
`app/model.py`). The position of a corner is the centre of mass of its heatmap around the peak, and
its `score` is the height of the peak (0 to 1): a corner that is hidden, cut by the edge of the
photo or confused with the background has a low score. `confidence` is the one of the whole
document: the score of its weakest corner, or 0 when the four corners do not make a convex
quadrilateral that goes in the expected order (the document is then not usable as it is).
"""

import io
from functools import lru_cache
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

from app.model import model_path

SIZE = 224  # The model takes a square image of 224 pixels.
MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)
# A quadrilateral smaller than that (a share of the image) is not a document.
MIN_AREA = 0.01
# Half-width of the window around the peak in which the centre of mass of a heatmap is computed.
WINDOW = 3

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

_CORNER = {
    "type": "object",
    "properties": {
        # Relative to the image, always from 0 to 1.
        "x": {"type": "number", "minimum": 0, "maximum": 1},
        "y": {"type": "number", "minimum": 0, "maximum": 1},
        "score": {"type": "number", "minimum": 0, "maximum": 1},
    },
    "required": ["x", "y", "score"],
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
        "corners": {
            "type": "array",
            "description": "Top left, top right, bottom right, bottom left",
            "items": _CORNER,
            "minItems": 4,
            "maxItems": 4,
        },
        "confidence": {
            "type": "number",
            "minimum": 0,
            "maximum": 1,
            "description": "Of the whole document: its weakest corner, or 0 if the corners are "
            "not a convex quadrilateral",
        },
    },
    "required": ["s3_key", "image", "corners", "confidence"],
}


class UnreadableDocument(Exception):
    """The S3 object is not an image the corner detection can read."""


@lru_cache(maxsize=1)
def get_engine() -> Any:
    """The model, loaded once per process: it takes a moment."""
    import onnxruntime as ort

    return ort.InferenceSession(str(model_path()), providers=["CPUExecutionProvider"])


def preprocess(image: Image.Image) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    """The input of the model (1, 3, 224, 224), and where the image is in it: (left, top, width,
    height) in pixels.

    The image is resized so that its longest side is 224 pixels (its ratio is kept) and centred on
    a black square, then normalised: the model was trained like that."""
    width, height = image.size
    ratio = SIZE / max(width, height)
    new_width = min(max(1, round(width * ratio)), SIZE)
    new_height = min(max(1, round(height * ratio)), SIZE)
    small = image.resize((new_width, new_height), Image.Resampling.BILINEAR)
    left, top = (SIZE - new_width) // 2, (SIZE - new_height) // 2
    square = np.zeros((SIZE, SIZE, 3), dtype=np.float32)
    square[top : top + new_height, left : left + new_width] = np.asarray(small, dtype=np.float32)
    square = (square / 255.0 - MEAN) / STD
    return np.transpose(square, (2, 0, 1))[None].astype(np.float32), (
        left,
        top,
        new_width,
        new_height,
    )


def peak(heatmap: np.ndarray) -> tuple[float, float, float]:
    """(x, y, height) of the peak of a heatmap, in the pixels of the heatmap: x and y are the centre
    of mass of the values around the highest one, which is more precise than the pixel itself."""
    row, column = np.unravel_index(int(np.argmax(heatmap)), heatmap.shape)
    top, left = max(row - WINDOW, 0), max(column - WINDOW, 0)
    window = heatmap[top : row + WINDOW + 1, left : column + WINDOW + 1]
    weight = float(window.sum())
    if weight <= 0:
        return float(column), float(row), float(heatmap[row, column])
    rows, columns = np.mgrid[top : top + window.shape[0], left : left + window.shape[1]]
    return (
        float((columns * window).sum() / weight),
        float((rows * window).sum() / weight),
        float(heatmap[row, column]),
    )


def is_usable_quadrilateral(points: list[tuple[float, float]]) -> bool:
    """True if the points, in this order, make a convex quadrilateral that goes clockwise on the
    image (y down), as top left, top right, bottom right, bottom left do, and that is not tiny."""
    crosses = []
    for index in range(4):
        (x1, y1), (x2, y2), (x3, y3) = (points[(index + step) % 4] for step in range(3))
        crosses.append((x2 - x1) * (y3 - y2) - (y2 - y1) * (x3 - x2))
    twice_area = sum(
        points[i][0] * points[(i + 1) % 4][1] - points[(i + 1) % 4][0] * points[i][1]
        for i in range(4)
    )
    return all(cross > 0 for cross in crosses) and abs(twice_area) / 2 >= MIN_AREA


def to_corners(heatmaps: np.ndarray, placed: tuple[int, int, int, int]) -> list[dict]:
    """The corners (relative to the image, with their score) from the four heatmaps (4, 224, 224),
    `placed` being where the image is in the square (see `preprocess`)."""
    left, top, width, height = placed
    corners = []
    for heatmap in heatmaps:
        x, y, score = peak(heatmap)
        # From the pixels of the heatmap to a share of the image (the first and the last pixel of
        # the image are 0 and 1), kept inside the image: the padding around it is not the document.
        corners.append(
            {
                "x": round(min(max((x - left) / max(width - 1, 1), 0.0), 1.0), 4),
                "y": round(min(max((y - top) / max(height - 1, 1), 0.0), 1.0), 4),
                "score": round(min(max(score, 0.0), 1.0), 4),
            }
        )
    return corners


def confidence(corners: list[dict]) -> float:
    """The weakest corner, or 0 if the corners are not a usable quadrilateral."""
    if not is_usable_quadrilateral([(corner["x"], corner["y"]) for corner in corners]):
        return 0.0
    return min(corner["score"] for corner in corners)


def run_corners(s3: Any, bucket: str, s3_key: str, *, engine: Any = None) -> dict:
    """Analyses the image `s3_key` of `bucket` (`s3` is a boto3 S3 client): its four corners."""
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

    session = engine or get_engine()
    data, placed = preprocess(rgb)
    heatmaps = session.run(None, {session.get_inputs()[0].name: data})[0][0]
    corners = to_corners(heatmaps, placed)
    return {
        "s3_key": s3_key,
        "image": {"width": rgb.width, "height": rgb.height},
        "corners": corners,
        "confidence": confidence(corners),
    }
