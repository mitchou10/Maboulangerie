"""Table recognition: the tables found by the layout analysis, turned into usable data.

Takes the result of the layout worker (the S3 key of an image and its regions) and, for every region
labelled `table`, recognises the structure of the table with SLANet+ (the table recognition of
PaddleOCR's PP-StructureV3, run with ONNX Runtime through RapidTable) and reads the text of its
cells with PP-OCR (RapidOCR). Each table comes back as its cells (text, position in the grid,
spans and rectangle on the image), as a grid of texts and as HTML. Boxes are relative to the
image (0 to 1).

The models are not downloaded when the worker starts: they are fetched when the image is built.
"""

import html
import io
import math
from functools import lru_cache
from html.parser import HTMLParser
from typing import Any

import numpy as np
from PIL import Image, UnidentifiedImageError

TABLE_LABEL = "table"
DEFAULT_PADDING = 10
EPSILON = 1e-6

_RELATIVE = {"type": "number", "minimum": 0, "maximum": 1}

INPUT_SCHEMA = {
    "type": "object",
    "description": "The result of the layout worker: the image and the regions found on it. "
    "Only the regions labelled `table` are read, the others are ignored.",
    "properties": {
        "s3_key": {
            "type": "string",
            "minLength": 1,
            "description": "The image that was analysed (JPEG, PNG...)",
        },
        "bboxes": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "x": _RELATIVE,
                    "y": _RELATIVE,
                    "width": _RELATIVE,
                    "height": _RELATIVE,
                    "label": {"type": "string"},
                },
                "required": ["x", "y", "width", "height", "label"],
            },
        },
    },
    "required": ["s3_key", "bboxes"],
}

PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "padding": {
            "type": "integer",
            "minimum": 0,
            "maximum": 100,
            "default": DEFAULT_PADDING,
            "description": "Pixels added around each table before it is read, so that its borders "
            "are not cut by a tight region",
        }
    },
    "additionalProperties": False,
}

_BOX = {
    "type": "object",
    "properties": {
        "x": _RELATIVE,
        "y": _RELATIVE,
        "width": _RELATIVE,
        "height": _RELATIVE,
    },
    "required": ["x", "y", "width", "height"],
}

_CELL = {
    "type": "object",
    "properties": {
        "row": {"type": "integer", "minimum": 0, "description": "First row of the cell (from 0)"},
        "column": {
            "type": "integer",
            "minimum": 0,
            "description": "First column of the cell (from 0)",
        },
        "rowspan": {"type": "integer", "minimum": 1},
        "colspan": {"type": "integer", "minimum": 1},
        "text": {"type": "string"},
        "bbox": {
            **_BOX,
            "description": "The cell on the image. Absent when it could not be located.",
        },
    },
    "required": ["row", "column", "rowspan", "colspan", "text"],
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string", "description": "The image that was analysed"},
        "tables": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {
                        "type": "integer",
                        "minimum": 0,
                        "description": "Position of the region in the `bboxes` of the input",
                    },
                    "bbox": _BOX,
                    "row_count": {"type": "integer", "minimum": 1},
                    "column_count": {"type": "integer", "minimum": 1},
                    "cells": {"type": "array", "items": _CELL},
                    "grid": {
                        "type": "array",
                        "items": {"type": "array", "items": {"type": "string"}},
                        "description": "The texts by row and column. A cell that spans several "
                        "rows or columns is in its first position, the others are empty.",
                    },
                    "html": {
                        "type": "string",
                        "description": "A <table> with the spans of the cells",
                    },
                },
                "required": ["index", "bbox", "row_count", "column_count", "cells", "grid", "html"],
            },
        },
        "failed": {
            "type": "array",
            "items": {"type": "integer", "minimum": 0},
            "description": "Positions of the table regions in which no table could be read",
        },
    },
    "required": ["s3_key", "tables", "failed"],
}


class UnreadableDocument(Exception):
    """The S3 object is not an image that can be read."""


@lru_cache(maxsize=1)
def get_engine() -> Any:
    """The table recognition (and the OCR it reads the cells with), built once per process."""
    from rapid_table import ModelType, RapidTable, RapidTableInput

    return RapidTable(RapidTableInput(model_type=ModelType.SLANETPLUS))


class _TableParser(HTMLParser):
    """The cells of the HTML of a table, in reading order: (text, rowspan, colspan) by row."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.rows: list[list[tuple[str, int, int]]] = []
        self._text: list[str] | None = None
        self._span = (1, 1)

    def handle_starttag(self, tag: str, attrs: list) -> None:
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th"):
            if not self.rows:
                self.rows.append([])
            values = dict(attrs)
            self._span = (_span(values.get("rowspan")), _span(values.get("colspan")))
            self._text = []

    def handle_data(self, data: str) -> None:
        if self._text is not None:
            self._text.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._text is not None:
            text = " ".join("".join(self._text).split())
            self.rows[-1].append((text, *self._span))
            self._text = None


def _span(value: str | None) -> int:
    try:
        return max(1, int(value or 1))
    except ValueError:
        return 1


def parse_table(markup: str) -> list[dict]:
    """The cells of an HTML table with their place in the grid, in reading order.

    A cell with a rowspan takes the place below it in the next rows: the cells that follow are
    pushed to the next free column, as a browser does."""
    parser = _TableParser()
    parser.feed(markup)
    parser.close()
    taken: set[tuple[int, int]] = set()
    cells = []
    for row, line in enumerate(parser.rows):
        column = 0
        for text, rowspan, colspan in line:
            while (row, column) in taken:
                column += 1
            cells.append(
                {"row": row, "column": column, "rowspan": rowspan, "colspan": colspan, "text": text}
            )
            taken.update((row + r, column + c) for r in range(rowspan) for c in range(colspan))
            column += colspan
    return cells


def to_grid(cells: list[dict]) -> list[list[str]]:
    """The texts by row and column (a spanning cell is in its first position, the rest is empty)."""
    rows = max((cell["row"] + cell["rowspan"] for cell in cells), default=0)
    columns = max((cell["column"] + cell["colspan"] for cell in cells), default=0)
    grid = [[""] * columns for _ in range(rows)]
    for cell in cells:
        grid[cell["row"]][cell["column"]] = cell["text"]
    return grid


def to_html(cells: list[dict], row_count: int) -> str:
    """A clean <table> of the cells: escaped text, and the spans only where they are not 1."""
    lines = [[] for _ in range(row_count)]
    for cell in cells:
        attributes = "".join(
            f' {name}="{cell[name]}"' for name in ("rowspan", "colspan") if cell[name] > 1
        )
        lines[cell["row"]].append(f"<td{attributes}>{html.escape(cell['text'])}</td>")
    return "<table>" + "".join(f"<tr>{''.join(line)}</tr>" for line in lines) + "</table>"


def _clamp(value: float) -> float:
    return min(max(value, 0.0), 1.0)


def relative_box(
    left: float, top: float, right: float, bottom: float, size: tuple[int, int]
) -> dict:
    """A rectangle in pixels of an image of `size` (width, height), relative and kept inside it."""
    width, height = size
    left, right = (_clamp(float(edge) / width) for edge in sorted((left, right)))
    top, bottom = (_clamp(float(edge) / height) for edge in sorted((top, bottom)))
    return {
        "x": round(left, 4),
        "y": round(top, 4),
        "width": round(right - left, 4),
        "height": round(bottom - top, 4),
    }


def crop_box(area: dict, size: tuple[int, int], padding: int) -> tuple[int, int, int, int]:
    """The pixels of a relative region, `padding` larger on each side, kept inside the image."""
    width, height = size
    left = max(0, int(area["x"] * width) - padding)
    top = max(0, int(area["y"] * height) - padding)
    # The EPSILON keeps float noise (0.1 + 0.5 is 0.6000000000000001) from adding a pixel.
    right = min(width, math.ceil((area["x"] + area["width"]) * width - EPSILON) + padding)
    bottom = min(height, math.ceil((area["y"] + area["height"]) * height - EPSILON) + padding)
    return left, top, right, bottom


def read_table(
    engine: Any, crop: Image.Image, origin: tuple[int, int], size: tuple[int, int]
) -> dict | None:
    """Recognises the table in `crop`, a part of an image of `size` whose top left corner is at
    `origin`.
    Returns None when no table could be read in it."""
    found = engine(np.asarray(crop)[:, :, ::-1])  # BGR, as OpenCV does
    markup = next(iter(found.pred_htmls or ()), None)
    if not markup:
        return None
    cells = parse_table(markup)
    if not cells:
        return None
    quads = next(iter(found.cell_bboxes or ()), None)
    # The rectangles come in the order of the cells of the HTML: only trusted when there is one
    # for each.
    if quads is not None and len(quads) == len(cells):
        for cell, quad in zip(cells, quads, strict=True):
            xs, ys = np.asarray(quad, dtype=float)[0::2], np.asarray(quad, dtype=float)[1::2]
            left, right = origin[0] + xs.min(), origin[0] + xs.max()
            top, bottom = origin[1] + ys.min(), origin[1] + ys.max()
            cell["bbox"] = relative_box(left, top, right, bottom, size)
    grid = to_grid(cells)
    return {
        "row_count": len(grid),
        "column_count": len(grid[0]),
        "cells": cells,
        "grid": grid,
        "html": to_html(cells, len(grid)),
    }


def recognise_tables(
    s3: Any,
    bucket: str,
    s3_key: str,
    bboxes: list[dict],
    padding: int = DEFAULT_PADDING,
    *,
    engine: Any = None,
) -> dict:
    """Reads the tables among the regions `bboxes` of the image `s3_key` of `bucket` (`s3` is a
    boto3 S3 client). The other regions are ignored. Nothing is stored: the result is the answer."""
    tables = [(index, area) for index, area in enumerate(bboxes) if area["label"] == TABLE_LABEL]
    if not tables:
        return {"s3_key": s3_key, "tables": [], "failed": []}

    body = io.BytesIO()
    s3.download_fileobj(bucket, s3_key, body)
    try:
        with Image.open(io.BytesIO(body.getvalue())) as image:
            image.load()
            # Read as the layout worker read it (no EXIF rotation): the regions fit the image.
            rgb = image.convert("RGB")
    except (UnidentifiedImageError, OSError) as error:
        raise UnreadableDocument(
            f"The document is not an image that can be read: {s3_key}"
        ) from error

    engine = engine or get_engine()
    found, failed = [], []
    for index, area in tables:
        left, top, right, bottom = crop_box(area, rgb.size, padding)
        if right - left < 2 or bottom - top < 2:
            failed.append(index)
            continue
        table = read_table(engine, rgb.crop((left, top, right, bottom)), (left, top), rgb.size)
        if table is None:
            failed.append(index)
            continue
        box = {name: area[name] for name in ("x", "y", "width", "height")}
        found.append({"index": index, "bbox": box, **table})
    return {"s3_key": s3_key, "tables": found, "failed": failed}
