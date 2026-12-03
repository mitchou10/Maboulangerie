import io
import json

import jsonschema
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from app.ocr import (
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    UnreadableDocument,
    run_ocr,
    to_boxes,
)


class FakeS3:
    def __init__(self, content: bytes) -> None:
        self.content = content

    def download_fileobj(self, bucket: str, key: str, fileobj) -> None:
        fileobj.write(self.content)


def png(*lines: str, size: tuple[int, int] = (1000, 300)) -> bytes:
    """A white image with one line of text per entry (Pillow's built-in font, no system font)."""
    image = Image.new("RGB", size, "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(40)
    for number, line in enumerate(lines):
        draw.text((40, 40 + number * 100), line, font=font, fill="black")
    out = io.BytesIO()
    image.save(out, format="PNG")
    return out.getvalue()


def test_it_reads_the_text_of_an_image_and_satisfies_the_output_schema() -> None:
    s3 = FakeS3(png("Facture 2026-0042", "Total: 128,50 EUR"))

    result = run_ocr(s3, "bucket", "scans/invoice.png", 0.5)

    jsonschema.validate(result, OUTPUT_SCHEMA)
    # The result goes to the backend as JSON: no numpy numbers in it.
    assert json.loads(json.dumps(result)) == result
    assert result["s3_key"] == "scans/invoice.png"
    boxes = result["bboxes"]
    # In reading order, and relative to the image.
    assert [box["text"] for box in boxes] == ["Facture 2026-0042", "Total: 128,50 EUR"]
    for box in boxes:
        assert 0 <= box["x"] <= 1 and 0 <= box["y"] <= 1
        assert box["x"] + box["width"] <= 1 and box["y"] + box["height"] <= 1
        assert box["score"] > 0.5
    assert boxes[0]["y"] < boxes[1]["y"]


def test_the_threshold_filters_the_boxes() -> None:
    s3 = FakeS3(png("Facture 2026-0042"))
    assert run_ocr(s3, "b", "a.png", 0)["bboxes"]
    assert run_ocr(s3, "b", "a.png", 1.0)["bboxes"] == []


def test_an_image_without_text_gives_no_boxes() -> None:
    assert run_ocr(FakeS3(png()), "b", "blank.png") == {"s3_key": "blank.png", "bboxes": []}


def test_something_that_is_not_an_image_fails() -> None:
    with pytest.raises(UnreadableDocument, match="scans/notes.pdf"):
        run_ocr(FakeS3(b"%PDF-1.7 not an image"), "b", "scans/notes.pdf")


def test_to_boxes_makes_relative_rectangles_in_reading_order_and_clamps_them() -> None:
    quad_low = [[10, 150], [110, 150], [110, 190], [10, 190]]
    # A tilted quadrilateral that goes slightly out of the image: reduced to its rectangle, clamped.
    quad_high = [[-5, 10], [100, 0], [105, 30], [0, 40]]

    # numpy float32, as the engine gives them: they must come out as plain floats.
    quads = np.array([quad_low, quad_high], dtype=np.float32)
    scores = np.array([0.9, 0.8], dtype=np.float32)

    boxes = to_boxes((200, 200), quads, ["low", "high"], scores, threshold=0.5)

    json.dumps(boxes)

    assert [box["text"] for box in boxes] == ["high", "low"]
    assert boxes[0] == {
        "x": 0.0, "y": 0.0, "width": 0.525, "height": 0.2, "score": 0.8, "text": "high"
    }  # fmt: skip
    assert boxes[1]["x"] == 0.05 and boxes[1]["y"] == 0.75 and boxes[1]["height"] == 0.2


@pytest.mark.parametrize(
    ("schema", "value", "valid"),
    [
        (INPUT_SCHEMA, {"s3_key": "a"}, True),
        (INPUT_SCHEMA, {}, False),
        (INPUT_SCHEMA, {"s3_key": ""}, False),
        (PARAMS_SCHEMA, {"threshold": 0.2}, True),
        (PARAMS_SCHEMA, {}, True),
        (PARAMS_SCHEMA, {"threshold": 2}, False),
    ],
)
def test_the_declared_input_and_params_schemas(schema: dict, value: dict, valid: bool) -> None:
    validator = jsonschema.Draft202012Validator(schema)
    assert validator.is_valid(value) is valid


@pytest.mark.parametrize("field", ["x", "y", "width", "height"])
@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_the_output_schema_refuses_a_box_outside_the_image(field: str, value: float) -> None:
    box = {"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2, "score": 0.9, "text": "a"}
    jsonschema.validate({"s3_key": "a.png", "bboxes": [box]}, OUTPUT_SCHEMA)
    box[field] = value
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({"s3_key": "a.png", "bboxes": [box]}, OUTPUT_SCHEMA)


def test_a_box_entirely_outside_the_image_is_kept_inside_it_with_no_size() -> None:
    right_of_it = [[250, 10], [300, 10], [300, 40], [250, 40]]
    above_left_of_it = [[-60, -30], [-10, -30], [-10, -5], [-60, -5]]

    # Reading order: the one above comes first.
    left, right = to_boxes(
        (200, 100), [right_of_it, above_left_of_it], ["right", "left"], [0.9, 0.9], threshold=0.5
    )

    # Stuck to the edge of the image, with no width where it is out sideways, no height where above.
    assert (right["x"], right["width"], right["y"], right["height"]) == (1.0, 0.0, 0.1, 0.3)
    assert (left["x"], left["width"], left["y"], left["height"]) == (0.0, 0.0, 0.0, 0.0)
    for box in (right, left):
        jsonschema.validate({"s3_key": "a.png", "bboxes": [box]}, OUTPUT_SCHEMA)
