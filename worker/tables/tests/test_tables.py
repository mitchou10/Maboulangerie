import io
import json
import os
from types import SimpleNamespace

import jsonschema
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFont

from app.tables import (
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    UnreadableDocument,
    crop_box,
    parse_table,
    read_table,
    recognise_tables,
    relative_box,
    to_grid,
    to_html,
)


class FakeS3:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.downloads = 0

    def download_fileobj(self, bucket: str, key: str, fileobj) -> None:
        self.downloads += 1
        fileobj.write(self.content)


def image_bytes(size: tuple[int, int] = (1000, 800)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, "white").save(out, format="PNG")
    return out.getvalue()


def quad(left: float, top: float, right: float, bottom: float) -> list[float]:
    """The 8 numbers of a cell box, as the model gives them (a slightly tilted quadrilateral)."""
    return [left, top, right, top + 1, right, bottom, left, bottom - 1]


class FakeEngine:
    """What RapidTable gives: the HTML, and a box for each cell in the order of the HTML."""

    def __init__(self, html: str | None, quads=None) -> None:
        self.html, self.quads, self.seen = html, quads, []

    def __call__(self, image):
        self.seen.append(image.shape)
        return SimpleNamespace(
            pred_htmls=[self.html] if self.html else [],
            cell_bboxes=[np.array(self.quads, dtype=np.float32)] if self.quads else [],
        )


TWO_BY_TWO = (
    "<html><body><table><tr><td>a</td><td>b</td></tr>"
    "<tr><td>c</td><td>d</td></tr></table></body></html>"
)


def test_parse_table_gives_the_cells_in_reading_order_with_their_place() -> None:
    cells = parse_table(TWO_BY_TWO)

    assert [(c["row"], c["column"], c["text"]) for c in cells] == [
        (0, 0, "a"), (0, 1, "b"), (1, 0, "c"), (1, 1, "d"),
    ]  # fmt: skip
    assert all(c["rowspan"] == 1 and c["colspan"] == 1 for c in cells)


def test_parse_table_places_a_cell_that_spans_rows_and_columns() -> None:
    markup = (
        '<table><tr><td colspan="2">Total</td><td rowspan="2">X</td></tr>'
        "<tr><td>a</td><td>b</td></tr></table>"
    )

    cells = parse_table(markup)

    assert [(c["row"], c["column"], c["rowspan"], c["colspan"]) for c in cells] == [
        (0, 0, 1, 2), (0, 2, 2, 1), (1, 0, 1, 1), (1, 1, 1, 1),
    ]  # fmt: skip


def test_a_cell_below_a_rowspan_is_pushed_to_the_next_free_column() -> None:
    cells = parse_table(
        '<table><tr><td rowspan="2">A</td><td>B</td></tr><tr><td>C</td></tr></table>'
    )

    assert [(c["text"], c["row"], c["column"]) for c in cells] == [
        ("A", 0, 0),
        ("B", 0, 1),
        ("C", 1, 1),
    ]


def test_parse_table_cleans_the_text_and_survives_bad_spans() -> None:
    cells = parse_table(
        '<table><tr><td colspan="x">  Bon \n  jour &amp; <b>merci</b> </td><td></td></tr></table>'
    )

    assert cells[0]["text"] == "Bon jour & merci" and cells[0]["colspan"] == 1
    assert cells[1]["text"] == ""


def test_parse_table_of_nothing_has_no_cells() -> None:
    assert parse_table("<table></table>") == []
    assert parse_table("not a table") == []


def test_the_grid_has_a_spanning_cell_in_its_first_position() -> None:
    cells = parse_table(
        '<table><tr><td colspan="2">Total</td></tr><tr><td>a</td><td>b</td></tr></table>'
    )

    assert to_grid(cells) == [["Total", ""], ["a", "b"]]
    assert to_grid([]) == []


def test_the_html_is_clean_escaped_and_keeps_the_spans() -> None:
    cells = parse_table(
        '<table><tr><td colspan="2">A &lt; B</td></tr><tr><td>1</td><td>2</td></tr></table>'
    )

    assert to_html(cells, 2) == (
        '<table><tr><td colspan="2">A &lt; B</td></tr><tr><td>1</td><td>2</td></tr></table>'
    )


def test_crop_box_adds_the_padding_and_stays_inside_the_image() -> None:
    area = {"x": 0.1, "y": 0.2, "width": 0.5, "height": 0.4}

    assert crop_box(area, (1000, 500), 10) == (90, 90, 610, 310)
    assert crop_box(area, (1000, 500), 0) == (100, 100, 600, 300)
    assert crop_box({"x": 0, "y": 0, "width": 1, "height": 1}, (1000, 500), 50) == (0, 0, 1000, 500)


def test_relative_box_is_relative_to_the_image_and_kept_inside_it() -> None:
    assert relative_box(100, 50, 300, 150, (1000, 500)) == {
        "x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2
    }  # fmt: skip
    box = relative_box(-20, 480, 1100, 600, (1000, 500))
    assert box == {"x": 0.0, "y": 0.96, "width": 1.0, "height": 0.04}


def test_read_table_locates_the_cells_on_the_whole_image() -> None:
    crop = Image.new("RGB", (400, 200), "white")
    quads = [
        quad(0, 0, 200, 100),
        quad(200, 0, 400, 100),
        quad(0, 100, 200, 200),
        quad(200, 100, 400, 200),
    ]

    table = read_table(FakeEngine(TWO_BY_TWO, quads), crop, origin=(100, 300), size=(1000, 800))

    assert (table["row_count"], table["column_count"]) == (2, 2)
    assert table["grid"] == [["a", "b"], ["c", "d"]]
    # The crop starts at (100, 300) of the image: the cells are on the image, not on the crop.
    last = table["cells"][3]["bbox"]
    assert last["x"] == pytest.approx(0.3, abs=0.001) and last["y"] == pytest.approx(0.5, abs=0.002)
    assert json.loads(json.dumps(table)) == table  # no numpy number in the result


def test_read_table_leaves_the_boxes_out_when_they_do_not_match_the_cells() -> None:
    crop = Image.new("RGB", (400, 200), "white")

    table = read_table(FakeEngine(TWO_BY_TWO, [quad(0, 0, 10, 10)]), crop, (0, 0), (400, 200))

    assert table["grid"] == [["a", "b"], ["c", "d"]]
    assert all("bbox" not in cell for cell in table["cells"])


@pytest.mark.parametrize("markup", [None, "", "<table></table>"])
def test_read_table_of_nothing_is_none(markup) -> None:
    assert read_table(FakeEngine(markup), Image.new("RGB", (50, 50)), (0, 0), (50, 50)) is None


def bboxes() -> list[dict]:
    return [
        {"x": 0.1, "y": 0.0, "width": 0.5, "height": 0.1, "score": 0.9, "label": "doc_title"},
        {"x": 0.1, "y": 0.2, "width": 0.5, "height": 0.25, "score": 0.9, "label": "table"},
        {"x": 0.1, "y": 0.5, "width": 0.5, "height": 0.1, "score": 0.9, "label": "text"},
        {"x": 0.1, "y": 0.6, "width": 0.8, "height": 0.3, "score": 0.9, "label": "table"},
    ]


def test_it_reads_the_tables_only_and_keeps_their_position_in_the_input() -> None:
    engine = FakeEngine(TWO_BY_TWO)
    result = recognise_tables(
        FakeS3(image_bytes()), "b", "scans/a.png", bboxes(), 10, engine=engine
    )

    jsonschema.validate(result, OUTPUT_SCHEMA)
    assert json.loads(json.dumps(result)) == result
    assert result["s3_key"] == "scans/a.png" and result["failed"] == []
    assert [table["index"] for table in result["tables"]] == [1, 3]
    assert result["tables"][0]["bbox"] == {"x": 0.1, "y": 0.2, "width": 0.5, "height": 0.25}
    # Two crops, each with 10 px around it: (height, width, channels).
    assert engine.seen == [(220, 520, 3), (260, 820, 3)]


def test_the_padding_is_added_around_each_table_before_it_is_read() -> None:
    engine = FakeEngine(TWO_BY_TWO)

    recognise_tables(FakeS3(image_bytes()), "b", "a.png", bboxes()[1:2], 20, engine=engine)

    assert engine.seen == [(240, 540, 3)]  # 200 + 2 x 20 high, 500 + 2 x 20 wide


def test_a_table_region_in_which_nothing_is_read_is_reported_as_failed() -> None:
    result = recognise_tables(
        FakeS3(image_bytes()), "b", "a.png", bboxes(), engine=FakeEngine(None)
    )

    assert result == {"s3_key": "a.png", "tables": [], "failed": [1, 3]}


def test_a_region_without_pixels_is_failed_without_asking_the_model() -> None:
    engine = FakeEngine(TWO_BY_TWO)
    empty = [{"x": 1.0, "y": 0.0, "width": 0.0, "height": 0.2, "label": "table"}]

    result = recognise_tables(FakeS3(image_bytes()), "b", "a.png", empty, 0, engine=engine)

    assert result["failed"] == [0] and engine.seen == []


def test_without_a_table_the_image_is_not_even_downloaded() -> None:
    s3 = FakeS3(b"not even an image")

    result = recognise_tables(s3, "b", "a.png", bboxes()[:1] + bboxes()[2:3])

    assert result == {"s3_key": "a.png", "tables": [], "failed": []} and s3.downloads == 0
    assert recognise_tables(s3, "b", "a.png", []) == {"s3_key": "a.png", "tables": [], "failed": []}


def test_something_that_is_not_an_image_fails() -> None:
    with pytest.raises(UnreadableDocument, match="scans/notes.pdf"):
        recognise_tables(
            FakeS3(b"%PDF-1.7 no"), "b", "scans/notes.pdf", bboxes(), engine=FakeEngine(None)
        )


@pytest.mark.parametrize(
    ("schema", "value", "valid"),
    [
        (INPUT_SCHEMA, {"s3_key": "a.png", "bboxes": []}, True),
        (
            INPUT_SCHEMA,
            {"s3_key": "a.png", "bboxes": bboxes()},
            True,
        ),  # the output of the layout worker
        (INPUT_SCHEMA, {"s3_key": "a.png"}, False),
        (INPUT_SCHEMA, {"s3_key": "", "bboxes": []}, False),
        (
            INPUT_SCHEMA,
            {
                "s3_key": "a",
                "bboxes": [{"x": 2, "y": 0, "width": 0, "height": 0, "label": "table"}],
            },
            False,
        ),
        (
            INPUT_SCHEMA,
            {"s3_key": "a", "bboxes": [{"x": 0, "y": 0, "width": 1, "height": 1}]},
            False,
        ),
        (PARAMS_SCHEMA, {"padding": 0}, True),
        (PARAMS_SCHEMA, {}, True),
        (PARAMS_SCHEMA, {"padding": 101}, False),
        (PARAMS_SCHEMA, {"padding": -1}, False),
    ],
)
def test_the_declared_input_and_params_schemas(schema: dict, value: dict, valid: bool) -> None:
    assert jsonschema.Draft202012Validator(schema).is_valid(value) is valid


DEJAVU = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


@pytest.mark.skipif(not os.environ.get("RUN_MODEL_TESTS"), reason="downloads the table model")
@pytest.mark.skipif(not os.path.exists(DEJAVU), reason="needs a font with accents")
def test_with_the_real_models_a_drawn_table_is_read() -> None:
    font = ImageFont.truetype(DEJAVU, 22)
    rows = [
        ["Produit", "Quantité", "Prix"],
        ["Baguette", "120", "1,10"],
        ["Croissant", "80", "1,30"],
    ]
    widths = [200, 160, 160]
    image = Image.new("RGB", (560, 240), "white")
    draw = ImageDraw.Draw(image)
    for number, row in enumerate(rows):
        x = 20
        for text, width in zip(row, widths, strict=True):
            top = 20 + number * 55
            draw.rectangle([x, top, x + width, top + 55], outline="black", width=2)
            draw.text((x + 10, top + 12), text, font=font, fill="black")
            x += width
    out = io.BytesIO()
    image.save(out, format="PNG")
    area = [{"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0, "label": "table"}]

    result = recognise_tables(FakeS3(out.getvalue()), "b", "t.png", area)

    jsonschema.validate(result, OUTPUT_SCHEMA)
    (table,) = result["tables"]
    assert (table["row_count"], table["column_count"]) == (3, 3)
    assert table["grid"][0] == ["Produit", "Quantité", "Prix"]
    assert table["grid"][1][:2] == ["Baguette", "120"]
