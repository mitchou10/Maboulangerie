import io
import json
import textwrap

import jsonschema
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from app.layout import (
    INPUT_SCHEMA,
    LABELS,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    UnreadableDocument,
    run_layout,
    to_boxes,
)


class FakeS3:
    def __init__(self, content: bytes) -> None:
        self.content = content

    def download_fileobj(self, bucket: str, key: str, fileobj) -> None:
        fileobj.write(self.content)


def output(boxes: list[dict]) -> dict:
    return {"s3_key": "a.png", "image": {"width": 200, "height": 100}, "bboxes": boxes}


def document() -> bytes:
    """A page with a title, paragraphs, a table and a page number (Pillow's built-in font)."""
    page = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default
    draw.text((300, 80), "FACTURE N° 2026-0042", font=font(60), fill="black")
    draw.text(
        (100, 220),
        "Boulangerie du Centre - 12 rue du Pain, 75000 Paris",
        font=font(30),
        fill="black",
    )
    for line in range(8):
        text = "Lorem ipsum dolor sit amet, consectetur adipiscing elit, sed do eiusmod tempor."
        draw.text((100, 300 + line * 40), text, font=font(28), fill="black")
    for row in range(6):
        for column in range(4):
            left, top = 100 + column * 260, 720 + row * 60
            draw.rectangle([left, top, left + 260, top + 60], outline="black", width=2)
            cell = (
                ["Article", "Qté", "Prix", "Total"][column]
                if row == 0
                else f"{row * column + 1},50"
            )
            draw.text((left + 15, top + 12), cell, font=font(28), fill="black")
    for line in range(5):
        text = "Conditions de règlement: paiement à 30 jours, sans escompte pour paiement anticipé."
        draw.text((100, 1200 + line * 40), text, font=font(28), fill="black")
    draw.text((520, 1650), "Page 1 / 1", font=font(24), fill="black")
    out = io.BytesIO()
    page.save(out, format="PNG")
    return out.getvalue()


def two_columns() -> bytes:
    """A page with a full-width title over two columns of text (a short block at the top of the
    left one and at the bottom of the right one, like a newspaper)."""
    page = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(page)
    font = ImageFont.load_default
    draw.text((200, 80), "RAPPORT ANNUEL DE LA BOULANGERIE", font=font(56), fill="black")
    text = (
        "La boulangerie artisanale repose sur quatre ingrédients simples : la farine, l'eau, le "
        "sel et le levain. Chaque matin, le boulanger pétrit la pâte, la laisse reposer plusieurs "
        "heures, puis la façonne avant la cuisson au four à bois. Les clients du quartier viennent "
        "chercher leur baguette de tradition encore chaude, et discutent un moment au comptoir. "
        "Le marché du samedi permet aussi de vendre des pains spéciaux, au seigle ou aux noix."
    )
    for x, blocks in ((90, (3, 22)), (680, (22, 3))):
        y = 260
        for lines in blocks:
            for line in textwrap.wrap(text * 2, 42)[:lines]:
                draw.text((x, y), line, font=font(26), fill="black")
                y += 36
            y += 20
    out = io.BytesIO()
    page.save(out, format="PNG")
    return out.getvalue()


def test_it_finds_the_regions_of_a_page_and_satisfies_the_output_schema() -> None:
    result = run_layout(FakeS3(document()), "bucket", "scans/invoice.png", 0.5)

    jsonschema.validate(result, OUTPUT_SCHEMA)
    # The result goes to the backend as JSON: no numpy numbers in it.
    assert json.loads(json.dumps(result)) == result
    assert result["s3_key"] == "scans/invoice.png"
    boxes = result["bboxes"]
    labels = [box["label"] for box in boxes]
    assert "table" in labels and "doc_title" in labels
    assert result["image"] == {"width": 1240, "height": 1754}
    # In reading order, and the title is above the table.
    assert [box["order"] for box in boxes] == list(range(len(boxes)))
    title = next(box for box in boxes if box["label"] == "doc_title")
    table = next(box for box in boxes if box["label"] == "table")
    assert title["y"] < table["y"]
    # The table is where it was drawn (x 100 to 1140, y 720 to 1080 on a 1240 x 1754 page).
    assert table["x"] == pytest.approx(100 / 1240, abs=0.03)
    assert table["y"] == pytest.approx(720 / 1754, abs=0.03)
    assert table["width"] == pytest.approx(1040 / 1240, abs=0.05)
    assert all(box["score"] >= 0.5 for box in boxes)


def test_a_two_column_page_is_read_column_after_column_and_the_title_first() -> None:
    result = run_layout(FakeS3(two_columns()), "bucket", "scans/report.png", 0.5)

    jsonschema.validate(result, OUTPUT_SCHEMA)
    boxes = result["bboxes"]
    # The orders are unique, and the boxes come sorted by order.
    orders = [box["order"] for box in boxes]
    assert orders == list(range(len(boxes)))
    title = next(box for box in boxes if box["label"] == "doc_title")
    left = [box for box in boxes if box["label"] == "text" and box["x"] + box["width"] / 2 < 0.5]
    right = [box for box in boxes if box["label"] == "text" and box["x"] + box["width"] / 2 > 0.5]
    assert len(left) >= 2 and len(right) >= 2
    # The full-width title is before both columns, and the left column before the right one.
    assert title["order"] < min(box["order"] for box in left + right)
    assert max(box["order"] for box in left) < min(box["order"] for box in right)


def test_the_threshold_filters_the_regions() -> None:
    s3 = FakeS3(document())
    assert run_layout(s3, "b", "a.png", 0.5)["bboxes"]
    # The lowest threshold keeps more regions (a paragraph title at 0.48) than the default.
    assert len(run_layout(s3, "b", "a.png", 0.05)["bboxes"]) > len(
        run_layout(s3, "b", "a.png", 0.5)["bboxes"]
    )
    assert run_layout(s3, "b", "a.png", 1.0)["bboxes"] == []


def test_something_that_is_not_an_image_fails() -> None:
    with pytest.raises(UnreadableDocument, match="scans/notes.pdf"):
        run_layout(FakeS3(b"%PDF-1.7 not an image"), "b", "scans/notes.pdf")


def test_to_boxes_makes_relative_labelled_rectangles_in_the_order_of_the_model() -> None:
    # numpy numbers, as the model gives them: they must come out as plain floats.
    boxes = np.array([[-5, 0, 100, 40], [10, 150, 110, 190], [0, 60, 50, 80]], dtype=np.int32)
    scores = np.array([0.8, 0.9, 0.2], dtype=np.float32)

    regions = to_boxes((200, 200), boxes, ["doc_title", "text", "text"], scores, threshold=0.5)

    json.dumps(regions)
    # The order of the model is kept, whatever the position, and `order` ranks the regions kept.
    assert regions[0] == {
        "x": 0.0, "y": 0.0, "width": 0.5, "height": 0.2, "score": 0.8, "label": "doc_title",
        "order": 0,
    }  # fmt: skip
    assert regions[1]["label"] == "text" and regions[1]["y"] == 0.75 and regions[1]["order"] == 1
    assert len(regions) == 2


def test_a_region_entirely_outside_the_image_is_kept_inside_it_with_no_size() -> None:
    boxes = [[250, 10, 300, 40], [-60, -30, -10, -5]]

    right, left = to_boxes((200, 100), boxes, ["text", "text"], [0.9, 0.9], threshold=0.5)

    # Reading order is the order given. Stuck to the edge, with no size where it is outside.
    assert (left["x"], left["width"], left["y"], left["height"]) == (0.0, 0.0, 0.0, 0.0)
    assert (right["x"], right["width"], right["y"], right["height"]) == (1.0, 0.0, 0.1, 0.3)
    for box in (left, right):
        jsonschema.validate(output([box]), OUTPUT_SCHEMA)


@pytest.mark.parametrize("field", ["x", "y", "width", "height"])
@pytest.mark.parametrize("value", [-0.1, 1.1])
def test_the_output_schema_refuses_a_region_outside_the_image(field: str, value: float) -> None:
    box = {"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2, "score": 0.9, "label": "text",
           "order": 0}  # fmt: skip
    jsonschema.validate(output([box]), OUTPUT_SCHEMA)
    box[field] = value
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(output([box]), OUTPUT_SCHEMA)


def test_the_output_schema_only_accepts_the_labels_of_the_model() -> None:
    box = {"x": 0, "y": 0, "width": 1, "height": 1, "score": 0.9, "label": "unknown", "order": 0}
    assert not jsonschema.Draft202012Validator(OUTPUT_SCHEMA).is_valid(output([box]))
    assert "table" in LABELS and "doc_title" in LABELS


@pytest.mark.parametrize(
    ("schema", "value", "valid"),
    [
        (INPUT_SCHEMA, {"s3_key": "a"}, True),
        (INPUT_SCHEMA, {}, False),
        (INPUT_SCHEMA, {"s3_key": ""}, False),
        (PARAMS_SCHEMA, {"threshold": 0.2}, True),
        (PARAMS_SCHEMA, {}, True),
        (PARAMS_SCHEMA, {"threshold": 2}, False),
        (PARAMS_SCHEMA, {"threshold": 0.05}, True),
        (PARAMS_SCHEMA, {"threshold": 0}, False),
    ],
)
def test_the_declared_input_and_params_schemas(schema: dict, value: dict, valid: bool) -> None:
    assert jsonschema.Draft202012Validator(schema).is_valid(value) is valid


def test_the_output_schema_asks_for_an_order_and_the_image_size_and_allows_a_polygon() -> None:
    box = {"x": 0, "y": 0, "width": 1, "height": 1, "score": 0.9, "label": "text", "order": 0}
    valid = jsonschema.Draft202012Validator(OUTPUT_SCHEMA).is_valid
    assert valid(output([box]))
    assert not valid(output([{k: v for k, v in box.items() if k != "order"}]))
    assert not valid(output([{**box, "order": -1}]))
    assert not valid({"s3_key": "a.png", "bboxes": [box]})  # no image size
    triangle = [[0, 0], [1, 0], [0.5, 1]]
    assert valid(output([{**box, "polygon": triangle}]))
    assert not valid(output([{**box, "polygon": [[0, 0], [1.2, 0], [0.5, 1]]}]))
