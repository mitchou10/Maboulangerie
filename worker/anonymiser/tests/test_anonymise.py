import io

import jsonschema
import pytest
from PIL import Image, ImageChops, ImageDraw, ImageStat
from PIL.PngImagePlugin import PngInfo

from app import anonymise as module
from app.anonymise import (
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    UnreadableImage,
    anonymise,
    apply,
    output_key,
    pixel_box,
)

SIZE = (200, 100)


class FakeS3:
    def __init__(self, content: bytes) -> None:
        self.content = content
        self.objects: dict[tuple[str, str], bytes] = {}
        self.content_types: dict[str, str] = {}

    def download_fileobj(self, bucket: str, key: str, fileobj) -> None:
        fileobj.write(self.content)

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:  # noqa: N803
        self.objects[(Bucket, Key)] = Body
        self.content_types[Key] = ContentType


def picture(mode: str = "RGB") -> Image.Image:
    """Stripes of text-like detail on a pale background, with a red block next to where the tests
    hide things: it must never bleed into it."""
    image = Image.new("RGB", SIZE, (235, 235, 225))
    draw = ImageDraw.Draw(image)
    for row in range(8):  # "text": dark and light lines in the middle
        draw.rectangle((40, 30 + row * 5, 120, 32 + row * 5), fill=(20, 20, 20))
    draw.rectangle((121, 0, 160, 99), fill=(255, 0, 0))
    return image.convert(mode)


def encoded(image: Image.Image, format: str = "PNG", **options) -> bytes:
    out = io.BytesIO()
    image.save(out, format=format, **options)
    return out.getvalue()


def decode(data: bytes) -> Image.Image:
    return Image.open(io.BytesIO(data)).convert("RGB")


def pixels(image: Image.Image) -> list:
    # `getdata` goes away in Pillow 14, and `get_flattened_data` is not in Pillow 11.
    return list(
        image.get_flattened_data() if hasattr(image, "get_flattened_data") else image.getdata()
    )


def outside_is_unchanged(before: Image.Image, after: Image.Image, box: tuple) -> bool:
    """No pixel differs, once the box is left out."""
    difference = ImageChops.difference(before, after)
    ImageDraw.Draw(difference).rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=(0, 0, 0))
    return difference.getbbox() is None


def test_the_result_is_in_an_anonymised_folder_next_to_the_image() -> None:
    assert output_key("scans/2026/a.jpg") == "scans/2026/anonymised/a.jpg"
    assert output_key("a.jpg") == "anonymised/a.jpg"
    assert output_key("scans/pages/doc.pdf/1.jpg") == "scans/pages/doc.pdf/anonymised/1.jpg"


def test_pixel_box_rounds_outwards_and_stays_in_the_image() -> None:
    area = {"x": 0.101, "y": 0.2, "width": 0.2, "height": 0.1}
    assert pixel_box(area, SIZE) == (20, 20, 61, 30)  # 20.2 -> 20, 60.2 -> 61
    assert pixel_box(area, SIZE, padding=3) == (17, 17, 64, 33)
    assert pixel_box({"x": 0, "y": 0, "width": 1, "height": 1}, SIZE, padding=5) == (0, 0, 200, 100)


def test_fill_paints_the_area_exactly_and_nothing_else() -> None:
    image, before = picture(), picture()
    area = {"type": "fill", "x": 0.25, "y": 0.3, "width": 0.3, "height": 0.4, "color": "#102030"}

    apply(image, area)

    box = pixel_box(area, SIZE)
    assert set(pixels(image.crop(box))) == {(16, 32, 48)}
    assert outside_is_unchanged(before, image, box)


def test_fill_is_black_by_default() -> None:
    image = picture()
    apply(image, {"type": "fill", "x": 0.25, "y": 0.3, "width": 0.3, "height": 0.4})
    assert set(
        pixels(image.crop(pixel_box({"x": 0.25, "y": 0.3, "width": 0.3, "height": 0.4}, SIZE)))
    ) == {(0, 0, 0)}


def test_blur_smooths_the_area_only_and_nothing_bleeds_in_from_around_it() -> None:
    image, before = picture(), picture()
    area = {"type": "blur", "x": 0.15, "y": 0.2, "width": 0.45, "height": 0.6, "strength": 1}
    box = pixel_box(area, SIZE)  # right up against the red block, which starts at x = 121

    apply(image, area)

    assert outside_is_unchanged(before, image, box)
    inside_before, inside_after = before.crop(box), image.crop(box)
    assert ImageChops.difference(inside_before, inside_after).getbbox() is not None
    # The lines are smeared: far less contrast than before.
    assert (
        ImageStat.Stat(inside_after.convert("L")).stddev[0]
        < ImageStat.Stat(inside_before.convert("L")).stddev[0] / 2
    )
    # And no red came in from the block next to the area (the picture is grey: red = green).
    assert max(r - g for r, g, _ in pixels(inside_after)) <= 1


def test_a_stronger_blur_hides_more() -> None:
    def contrast(strength: float) -> float:
        image = picture()
        apply(
            image,
            {
                "type": "blur",
                "x": 0.15,
                "y": 0.2,
                "width": 0.3,
                "height": 0.6,
                "strength": strength,
            },
        )
        return ImageStat.Stat(image.crop((30, 20, 90, 80)).convert("L")).stddev[0]

    assert contrast(1.0) < contrast(0.5) < contrast(0.1)


def test_text_replaces_the_area_by_the_text_on_its_background() -> None:
    image, before = picture(), picture()
    area = {
        "type": "text", "text": "NOM", "x": 0.2, "y": 0.2, "width": 0.4, "height": 0.3,
        "color": "#ff0000", "background": "#0000ff",
    }  # fmt: skip

    apply(image, area)

    box = pixel_box(area, SIZE)
    colours = set(pixels(image.crop(box)))
    assert (0, 0, 255) in colours  # the background
    assert any(r > 200 and b < 100 for r, _, b in colours)  # the text
    assert outside_is_unchanged(before, image, box)
    # The text is in the middle of the area, not stuck to a side.
    text_pixels = [
        (x, y)
        for x in range(box[0], box[2])
        for y in range(box[1], box[3])
        if image.getpixel((x, y))[0] > 200 and image.getpixel((x, y))[2] < 100
    ]
    middle = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    assert (
        abs(sum(x for x, _ in text_pixels) / len(text_pixels) - middle[0])
        < (box[2] - box[0]) * 0.15
    )
    assert (
        abs(sum(y for _, y in text_pixels) / len(text_pixels) - middle[1])
        < (box[3] - box[1]) * 0.15
    )


def test_a_text_too_long_for_the_area_is_still_inside_it() -> None:
    image, before = picture(), picture()
    area = {
        "type": "text",
        "text": "A very long replacement text " * 4,
        "x": 0.2,
        "y": 0.2,
        "width": 0.2,
        "height": 0.2,
    }

    apply(image, area)

    assert outside_is_unchanged(before, image, pixel_box(area, SIZE))


@pytest.mark.skipif(module._font_path() is None, reason="no TrueType font with the accents here")
def test_the_text_can_have_accents() -> None:
    plain, accented = picture(), picture()
    area = {"type": "text", "x": 0.2, "y": 0.2, "width": 0.5, "height": 0.4}
    apply(plain, {**area, "text": "Elodie Hebert"})
    apply(accented, {**area, "text": "Élodie Hébert"})
    # An accent has to be drawn: with a font that lacks it, it is the same empty square for both.
    box = pixel_box(area, SIZE)
    assert ImageChops.difference(plain.crop(box), accented.crop(box)).getbbox() is not None


def test_an_area_with_no_size_does_nothing() -> None:
    image, before = picture(), picture()
    apply(image, {"type": "fill", "x": 0.5, "y": 0.5, "width": 0, "height": 0.2})
    assert ImageChops.difference(image, before).getbbox() is None


def test_the_areas_are_done_in_the_order_they_are_given() -> None:
    s3 = FakeS3(encoded(picture()))
    area = {"x": 0.1, "y": 0.1, "width": 0.5, "height": 0.5}

    red = {**area, "type": "fill", "color": "#ff0000"}
    green = {**area, "type": "fill", "color": "#00ff00"}

    anonymise(s3, "b", "a.png", [red, green])

    assert decode(s3.objects[("b", "anonymised/a.png")]).getpixel((50, 30)) == (0, 255, 0)


def test_the_padding_grows_each_area() -> None:
    area = {"type": "fill", "color": "#000000", "x": 0.25, "y": 0.3, "width": 0.3, "height": 0.4}
    without, padded = FakeS3(encoded(picture())), FakeS3(encoded(picture()))

    anonymise(without, "b", "a.png", [area])
    anonymise(padded, "b", "a.png", [area], padding=4)

    box = pixel_box(area, SIZE)  # (50, 30, 110, 70)
    assert decode(without.objects[("b", "anonymised/a.png")]).getpixel((box[0] - 2, 50)) != (
        0,
        0,
        0,
    )
    assert decode(padded.objects[("b", "anonymised/a.png")]).getpixel((box[0] - 2, 50)) == (0, 0, 0)


@pytest.mark.parametrize(
    ("format", "content_type"),
    [("JPEG", "image/jpeg"), ("PNG", "image/png"), ("WEBP", "image/webp")],
)
def test_the_format_of_the_image_is_kept(format: str, content_type: str) -> None:
    s3 = FakeS3(encoded(picture(), format))

    result = anonymise(
        s3, "b", "scans/a.img", [{"type": "fill", "x": 0, "y": 0, "width": 0.2, "height": 0.2}]
    )

    assert result == {"s3_key": "scans/anonymised/a.img"}
    data = s3.objects[("b", "scans/anonymised/a.img")]
    assert Image.open(io.BytesIO(data)).format == format
    assert s3.content_types["scans/anonymised/a.img"] == content_type
    jsonschema.validate(result, OUTPUT_SCHEMA)


def test_a_png_with_transparency_keeps_it() -> None:
    image = picture("RGBA")
    image.putpixel((190, 90), (1, 2, 3, 0))
    s3 = FakeS3(encoded(image))

    anonymise(s3, "b", "a.png", [{"type": "fill", "x": 0, "y": 0, "width": 0.2, "height": 0.2}])

    out = Image.open(io.BytesIO(s3.objects[("b", "anonymised/a.png")]))
    assert out.mode == "RGBA" and out.getpixel((190, 90))[3] == 0
    assert out.getpixel((5, 5)) == (0, 0, 0, 255)  # opaque where it was filled


def test_nothing_of_the_metadata_is_kept_but_the_orientation() -> None:
    exif = Image.Exif()
    exif[0x010F] = "Camera maker"  # Make
    exif[0x0132] = "2026:03:12 10:00:00"  # DateTime
    exif[0x0112] = 6  # rotated: kept
    gps = exif.get_ifd(0x8825)  # GPS
    gps[2], gps[4] = (48.0, 51.0, 24.0), (2.0, 21.0, 8.0)
    s3 = FakeS3(encoded(picture(), "JPEG", exif=exif))
    assert Image.open(io.BytesIO(s3.content)).getexif().get(0x010F) == "Camera maker"  # it is there

    anonymise(s3, "b", "a.jpg", [{"type": "fill", "x": 0, "y": 0, "width": 0.2, "height": 0.2}])

    out = Image.open(io.BytesIO(s3.objects[("b", "anonymised/a.jpg")]))
    assert dict(out.getexif()) == {0x0112: 6}
    assert not out.getexif().get_ifd(0x8825)
    assert b"Camera maker" not in s3.objects[("b", "anonymised/a.jpg")]


def test_the_text_chunks_of_a_png_are_not_kept() -> None:
    info = PngInfo()
    info.add_text("Author", "Sophie Martin")
    s3 = FakeS3(encoded(picture(), "PNG", pnginfo=info))

    anonymise(s3, "b", "a.png", [{"type": "fill", "x": 0, "y": 0, "width": 0.2, "height": 0.2}])

    assert b"Sophie Martin" not in s3.objects[("b", "anonymised/a.png")]


@pytest.mark.parametrize(
    "content", [b"%PDF-1.7 not an image", encoded(Image.new("P", (4, 4)), "GIF")]
)
def test_something_that_cannot_be_anonymised_fails_and_stores_nothing(content: bytes) -> None:
    s3 = FakeS3(content)
    with pytest.raises(UnreadableImage):
        anonymise(
            s3, "b", "scans/x.pdf", [{"type": "fill", "x": 0, "y": 0, "width": 1, "height": 1}]
        )
    assert not s3.objects


def area(**fields) -> dict:
    return {"x": 0.1, "y": 0.1, "width": 0.2, "height": 0.2, **fields}


@pytest.mark.parametrize(
    ("bbox", "valid"),
    [
        (area(type="blur"), True),
        (area(type="blur", strength=0.3), True),
        (area(type="blur", strength=0), False),
        (area(type="blur", strength=1.5), False),
        (area(type="fill"), True),
        (area(type="fill", color="#aabbcc"), True),
        (area(type="fill", color="red"), False),
        (area(type="fill", color="#abc"), False),
        (area(type="text", text="NOM"), True),
        (area(type="text", text="NOM", color="#ffffff", background="#000000"), True),
        (area(type="text"), False),
        (area(type="text", text=""), False),
        (area(type="blur", color="#000000"), False),  # a colour makes no sense for a blur
        (area(type="pixelate"), False),
        (area(type="fill", x=1.2), False),
        ({"x": 0, "y": 0, "width": 1, "height": 1}, False),  # no type
    ],
)
def test_the_declared_input_schema(bbox: dict, valid: bool) -> None:
    value = {"s3_key": "a.png", "bboxes": [bbox]}
    assert jsonschema.Draft202012Validator(INPUT_SCHEMA).is_valid(value) is valid


@pytest.mark.parametrize(
    ("value", "valid"),
    [({"s3_key": "a.png", "bboxes": []}, False), ({"bboxes": [area(type="fill")]}, False)],
)
def test_the_input_needs_a_key_and_at_least_one_area(value: dict, valid: bool) -> None:
    assert jsonschema.Draft202012Validator(INPUT_SCHEMA).is_valid(value) is valid


@pytest.mark.parametrize(
    ("value", "valid"),
    [({"padding": 4}, True), ({}, True), ({"padding": -1}, False), ({"padding": 2.5}, False)],
)
def test_the_declared_params_schema(value: dict, valid: bool) -> None:
    assert jsonschema.Draft202012Validator(PARAMS_SCHEMA).is_valid(value) is valid
