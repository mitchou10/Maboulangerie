"""Entity extraction on the OCR of a document, with GLiNER2.

The input is the OCR of each page of a document (its boxes, each with its text) and the entities to
extract, each a label with a description (GLiNER2 uses the description to tell what is wanted). The
text of a page is rebuilt from its boxes in reading order, GLiNER2 finds the entities in it with
their position, and each entity is mapped back to the boxes it covers.

An entity is a whole occurrence: all of them are returned when a label appears several times. Its
boxes are complete OCR boxes (nothing is computed inside a box), and each tells which part of its
own text belongs to the entity, as a `span` (offsets in the text of the box).

An entity is looked for in one page at a time: one that runs over two pages is not found.
"""

import logging
from functools import lru_cache
from typing import Any

logger = logging.getLogger(__name__)

MODEL = "fastino/gliner2.5-multi-v1"
# The exact version of the model, so that an image always holds the same one.
REVISION = "7b005274e82da37dcf1f5fd9d6a2ef413c6a004c"

DEFAULT_THRESHOLD = 0.5

# Relative to the image, from 0 to 1.
_UNIT = {"type": "number", "minimum": 0, "maximum": 1}

_INPUT_BOX = {
    "type": "object",
    "properties": {
        "x": _UNIT,
        "y": _UNIT,
        "width": _UNIT,
        "height": _UNIT,
        "text": {"type": "string"},
    },
    "required": ["x", "y", "width", "height", "text"],
}

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "pages": {
            "type": "array",
            "minItems": 1,
            "description": "The OCR of each page of the document",
            "items": {
                "type": "object",
                "properties": {
                    "page": {"type": "integer", "minimum": 1},
                    "bboxes": {"type": "array", "items": _INPUT_BOX},
                },
                "required": ["page", "bboxes"],
            },
        },
        "entities": {
            "type": "array",
            "minItems": 1,
            "description": "The entities to extract",
            "items": {
                "type": "object",
                "properties": {
                    "label": {"type": "string", "minLength": 1},
                    "description": {"type": "string", "description": "What the entity is"},
                },
                "required": ["label"],
            },
        },
    },
    "required": ["pages", "entities"],
}

PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "threshold": {
            "type": "number",
            "minimum": 0,
            "maximum": 1,
            "default": DEFAULT_THRESHOLD,
            "description": "Minimum confidence of an entity to be kept",
        }
    },
    "additionalProperties": False,
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "entities": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "label": {"type": "string"},
                    "text": {"type": "string", "description": "What was extracted"},
                    "score": {"type": "number", "minimum": 0, "maximum": 1},
                    "page": {"type": "integer", "minimum": 1},
                    "bboxes": {
                        "type": "array",
                        "description": "The OCR boxes the entity covers, in reading order",
                        "items": {
                            "type": "object",
                            "properties": {
                                "box": {
                                    "type": "integer",
                                    "minimum": 0,
                                    "description": "Index of the box in the `bboxes` of its page",
                                },
                                "x": _UNIT,
                                "y": _UNIT,
                                "width": _UNIT,
                                "height": _UNIT,
                                "span": {
                                    "type": "object",
                                    "description": "The part of the text of the box in the entity",
                                    "properties": {
                                        "start": {"type": "integer", "minimum": 0},
                                        "end": {"type": "integer", "minimum": 0},
                                        "text": {"type": "string"},
                                    },
                                    "required": ["start", "end", "text"],
                                },
                            },
                            "required": ["box", "x", "y", "width", "height", "span"],
                        },
                    },
                },
                "required": ["label", "text", "score", "page", "bboxes"],
            },
        }
    },
    "required": ["entities"],
}


@lru_cache(maxsize=1)
def get_engine() -> Any:
    """The GLiNER2 model, built once per process: loading it takes a moment. It comes from the
    local cache (it is put there when the Docker image is built)."""
    from gliner2 import AutoExtractor

    return AutoExtractor.from_pretrained(MODEL, revision=REVISION)


def page_text(boxes: list[dict]) -> tuple[str, list[tuple[int, int, int]]]:
    """The text of a page, and where each box is in it as `(start, end, index of the box)`.

    Boxes are put in reading order: lines from top to bottom (a box is on the line of the previous
    one while its vertical middle falls inside it), left to right in a line. The boxes of a line are
    separated by a space, the lines by a line break. A box without text is left out."""
    order = sorted(
        (index for index, box in enumerate(boxes) if box["text"].strip()),
        key=lambda index: boxes[index]["y"] + boxes[index]["height"] / 2,
    )
    lines: list[list[int]] = []
    top = bottom = 0.0
    for index in order:
        box = boxes[index]
        middle = box["y"] + box["height"] / 2
        if lines and top <= middle <= bottom:
            lines[-1].append(index)
            top, bottom = min(top, box["y"]), max(bottom, box["y"] + box["height"])
        else:
            lines.append([index])
            top, bottom = box["y"], box["y"] + box["height"]

    text, parts = "", []
    for line in lines:
        if text:
            text += "\n"
        for position, index in enumerate(sorted(line, key=lambda index: boxes[index]["x"])):
            if position:
                text += " "
            parts.append((len(text), len(text) + len(boxes[index]["text"]), index))
            text += boxes[index]["text"]
    return text, parts


def covered_boxes(
    boxes: list[dict], parts: list[tuple[int, int, int]], start: int, end: int
) -> list[dict]:
    """The boxes that overlap the characters `start` to `end` of the text of the page, in reading
    order, each with the part of its own text that is inside."""
    covered = []
    for box_start, box_end, index in parts:
        if box_start < end and box_end > start:
            inside_start = max(start, box_start) - box_start
            inside_end = min(end, box_end) - box_start
            box = boxes[index]
            covered.append(
                {
                    "box": index,
                    "x": box["x"],
                    "y": box["y"],
                    "width": box["width"],
                    "height": box["height"],
                    "span": {
                        "start": inside_start,
                        "end": inside_end,
                        "text": box["text"][inside_start:inside_end],
                    },
                }
            )
    return covered


def extract(
    pages: list[dict],
    entities: list[dict],
    threshold: float = DEFAULT_THRESHOLD,
    *,
    engine: Any = None,
    on_page: Any = None,
) -> dict:
    """Extracts `entities` (each a `label` and a `description`) from the OCR `pages` of a document.
    `on_page(done, total)` is called after each page, to report progress."""
    labels = [entity["label"] for entity in entities]
    if len(set(labels)) != len(labels):
        raise ValueError("The labels of the entities must be unique")
    # GLiNER2 takes the description of each label; a label without one stands for itself.
    schema = {entity["label"]: entity.get("description") or entity["label"] for entity in entities}
    engine = engine or get_engine()

    found = []
    for done, page in enumerate(pages, start=1):
        boxes = page["bboxes"]
        text, parts = page_text(boxes)
        if text:
            result = engine.extract_entities_long(
                text, schema, threshold=threshold, include_confidence=True, include_spans=True
            )
            for label, occurrences in result["entities"].items():
                for occurrence in occurrences:
                    where = covered_boxes(boxes, parts, occurrence["start"], occurrence["end"])
                    if not where:  # only separators: nothing to point at
                        logger.warning("Entity %r not on any box: %r", label, occurrence["text"])
                        continue
                    found.append(
                        (
                            done,
                            occurrence["start"],
                            {
                                "label": label,
                                "text": occurrence["text"],
                                "score": round(float(occurrence["confidence"]), 4),
                                "page": page["page"],
                                "bboxes": where,
                            },
                        )
                    )
        if on_page:
            on_page(done, len(pages))
    # In the order of the document: page by page, then as they come in the text.
    found.sort(key=lambda item: (item[0], item[1]))
    return {"entities": [entity for _, _, entity in found]}
