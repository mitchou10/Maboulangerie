import io
import json
import math

import jsonschema
import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from app.corners import (
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    SIZE,
    UnreadableDocument,
    confidence,
    is_usable_quadrilateral,
    peak,
    preprocess,
    run_corners,
    to_corners,
)

PAGE = (420, 600)
ANGLE = 12  # degrees, counter-clockwise
PHOTO = (1200, 900)
POSITION = (330, 120)  # where the rotated page is pasted on the photo


class FakeS3:
    def __init__(self, content: bytes) -> None:
        self.content = content

    def download_fileobj(self, bucket: str, key: str, fileobj) -> None:
        fileobj.write(self.content)


def photo() -> bytes:
    """A sheet of paper with a few lines, turned by 12 degrees on a noisy brown table."""
    width, height = PHOTO
    noise = np.random.default_rng(1).normal(95, 14, (height, width, 1))
    background = (noise + np.array([40, 28, 10])).clip(0, 255).astype("uint8")
    table = Image.fromarray(background).filter(ImageFilter.GaussianBlur(2))
    page = Image.new("RGB", PAGE, (248, 248, 244))
    draw = ImageDraw.Draw(page)
    draw.text((40, 40), "FACTURE 2026-0042", font=ImageFont.load_default(34), fill="black")
    for line in range(14):
        text = "Baguette tradition   3 x 1,10"
        draw.text((40, 120 + line * 30), text, font=ImageFont.load_default(20), fill=(30, 30, 30))
    turned = page.rotate(ANGLE, expand=True, resample=Image.Resampling.BICUBIC)
    outline = Image.new("L", PAGE, 255).rotate(ANGLE, expand=True)
    table.paste(turned, POSITION, outline)
    out = io.BytesIO()
    table.save(out, format="JPEG", quality=90)
    return out.getvalue()


def expected_corners() -> list[tuple[float, float]]:
    """Top left, top right, bottom right, bottom left of the page on the photo, relative to it."""
    cos, sin = math.cos(math.radians(ANGLE)), math.sin(math.radians(ANGLE))
    box_width, box_height = PAGE[0] * cos + PAGE[1] * sin, PAGE[0] * sin + PAGE[1] * cos
    points = []
    for dx, dy in [(-1, -1), (1, -1), (1, 1), (-1, 1)]:
        dx, dy = dx * PAGE[0] / 2, dy * PAGE[1] / 2
        x = POSITION[0] + box_width / 2 + dx * cos + dy * sin
        y = POSITION[1] + box_height / 2 - dx * sin + dy * cos
        points.append((x / (PHOTO[0] - 1), y / (PHOTO[1] - 1)))
    return points


def test_it_finds_the_four_corners_of_a_page_on_a_table_with_a_confidence() -> None:
    result = run_corners(FakeS3(photo()), "bucket", "photos/invoice.jpg")

    jsonschema.validate(result, OUTPUT_SCHEMA)
    # The result goes to the backend as JSON: no numpy numbers in it.
    assert json.loads(json.dumps(result)) == result
    assert result["s3_key"] == "photos/invoice.jpg"
    assert result["image"] == {"width": PHOTO[0], "height": PHOTO[1]}
    for corner, (x, y) in zip(result["corners"], expected_corners(), strict=True):
        assert corner["x"] == pytest.approx(x, abs=0.03)
        assert corner["y"] == pytest.approx(y, abs=0.03)
        assert corner["score"] > 0.5
    # The confidence is the one of the weakest corner.
    assert result["confidence"] == min(corner["score"] for corner in result["corners"])
    assert result["confidence"] > 0.5


def test_something_that_is_not_an_image_fails() -> None:
    with pytest.raises(UnreadableDocument, match="scans/notes.pdf"):
        run_corners(FakeS3(b"%PDF-1.7 not an image"), "b", "scans/notes.pdf")


def test_preprocess_keeps_the_ratio_and_centres_the_image_on_a_square() -> None:
    data, (left, top, width, height) = preprocess(Image.new("RGB", (400, 200), "white"))

    assert data.shape == (1, 3, SIZE, SIZE) and data.dtype == np.float32
    assert (left, top, width, height) == (0, 56, 224, 112)
    # White is positive after the normalisation, the black padding around it is negative.
    assert data[0, 0, top + 1, left + 1] > 2 > 0 > data[0, 0, 0, 0]


def test_peak_is_the_centre_of_mass_around_the_highest_value() -> None:
    heatmap = np.zeros((SIZE, SIZE), dtype=np.float32)
    heatmap[50, 60], heatmap[50, 61] = 0.9, 0.9

    x, y, height = peak(heatmap)

    assert (x, y) == (pytest.approx(60.5), pytest.approx(50.0))
    assert height == pytest.approx(0.9)
    assert peak(np.zeros((SIZE, SIZE), dtype=np.float32)) == (0.0, 0.0, 0.0)


def test_to_corners_goes_back_to_the_image_and_stays_inside_it() -> None:
    heatmaps = np.zeros((4, SIZE, SIZE), dtype=np.float32)
    # A 400 x 200 image is 224 x 112 in the square, starting at row 56. First and last pixel of the
    # image, and a peak in the padding above the image (which is not the document).
    heatmaps[0, 56, 0] = 0.9
    heatmaps[1, 56, 223] = 0.8
    heatmaps[2, 167, 223] = 0.7
    heatmaps[3, 10, 0] = 0.6

    corners = to_corners(heatmaps, (0, 56, 224, 112))

    assert [(c["x"], c["y"]) for c in corners] == [(0, 0), (1, 0), (1, 1), (0, 0)]
    assert [c["score"] for c in corners] == [0.9, 0.8, 0.7, 0.6]


def corner(x: float, y: float, score: float = 0.9) -> dict:
    return {"x": x, "y": y, "score": score}


def test_the_confidence_is_the_weakest_corner() -> None:
    corners = [corner(0.1, 0.1, 0.95), corner(0.9, 0.1, 0.6), corner(0.9, 0.9), corner(0.1, 0.9)]
    assert confidence(corners) == 0.6


@pytest.mark.parametrize(
    "corners",
    [
        # Crossed: top right and bottom right swapped.
        [corner(0.1, 0.1), corner(0.9, 0.9), corner(0.9, 0.1), corner(0.1, 0.9)],
        # Anticlockwise.
        [corner(0.1, 0.1), corner(0.1, 0.9), corner(0.9, 0.9), corner(0.9, 0.1)],
        # Not convex (the bottom right corner is inside).
        [corner(0.1, 0.1), corner(0.9, 0.1), corner(0.3, 0.3), corner(0.1, 0.9)],
        # Tiny: the four corners are in the same place.
        [corner(0.5, 0.5)] * 4,
    ],
)
def test_the_confidence_is_zero_when_the_corners_are_not_a_usable_quadrilateral(
    corners: list[dict],
) -> None:
    assert not is_usable_quadrilateral([(c["x"], c["y"]) for c in corners])
    assert confidence(corners) == 0.0


def valid_output() -> dict:
    corners = [corner(0.1, 0.1), corner(0.9, 0.1), corner(0.9, 0.9), corner(0.1, 0.9)]
    return {
        "s3_key": "a.jpg",
        "image": {"width": 100, "height": 50},
        "corners": corners,
        "confidence": 0.9,
    }


def test_the_output_schema_asks_for_four_corners_inside_the_image() -> None:
    valid = jsonschema.Draft202012Validator(OUTPUT_SCHEMA).is_valid
    assert valid(valid_output())

    three = valid_output()
    three["corners"].pop()
    assert not valid(three)
    outside = valid_output()
    outside["corners"][0]["x"] = 1.1
    assert not valid(outside)
    no_image = valid_output()
    del no_image["image"]
    assert not valid(no_image)
    assert not valid({**valid_output(), "confidence": 1.5})


@pytest.mark.parametrize(
    ("value", "valid"), [({"s3_key": "a"}, True), ({}, False), ({"s3_key": ""}, False)]
)
def test_the_declared_input_schema(value: dict, valid: bool) -> None:
    assert jsonschema.Draft202012Validator(INPUT_SCHEMA).is_valid(value) is valid
