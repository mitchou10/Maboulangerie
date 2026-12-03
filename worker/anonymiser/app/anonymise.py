"""Anonymises an image stored on S3: areas of it are blurred, filled with a colour, or replaced by a
text, and the result is stored next to it, in an `anonymised` folder.

For an image ``scans/2026/a.jpg`` the result is ``scans/2026/anonymised/a.jpg``: same name, same
format, in the folder `anonymised` of the folder of the image.

Each area is a box relative to the image (0 to 1, like the boxes of the OCR, layout and entities
workers) with what to do with it. The areas are done in the order they are given, and only the
pixels of an area are touched: what is around it stays exactly as it was.

Nothing of the original is kept in the result but its orientation: the metadata of the image (EXIF
with a position or a thumbnail of the original, text chunks...) are not copied.
"""

import io
import math
import os
import posixpath
from functools import lru_cache
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont, UnidentifiedImageError

OUTPUT_FOLDER = "anonymised"

# The formats the image can be read and written in.
FORMATS = {"JPEG": "image/jpeg", "PNG": "image/png", "WEBP": "image/webp"}
QUALITY = 92
EPSILON = 1e-6  # of a pixel

DEFAULT_STRENGTH = 0.8
DEFAULT_FILL = "#000000"
DEFAULT_TEXT_COLOR = "#000000"
DEFAULT_TEXT_BACKGROUND = "#ffffff"

# The orientation of an image is in its EXIF: it is the only thing kept, as without it a photo taken
# sideways would be shown differently from the original.
ORIENTATION = 0x0112

# Where a font that has the accents is looked for: ANONYMISER_FONT, then the usual place of DejaVu.
FONT_ENV = "ANONYMISER_FONT"
FONT_PATHS = (
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/TTF/DejaVuSans.ttf",
)

_UNIT = {"type": "number", "minimum": 0, "maximum": 1}
_COLOR = {"type": "string", "pattern": "^#[0-9a-fA-F]{6}$", "description": "A colour, #rrggbb"}


def _area(kind: str, properties: dict, required: tuple[str, ...] = ()) -> dict:
    return {
        "type": "object",
        "properties": {
            "x": _UNIT,
            "y": _UNIT,
            "width": _UNIT,
            "height": _UNIT,
            "type": {"const": kind},
            **properties,
        },
        "required": ["x", "y", "width", "height", "type", *required],
        "additionalProperties": False,
    }


INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string", "minLength": 1, "description": "Image to anonymise"},
        "bboxes": {
            "type": "array",
            "minItems": 1,
            "description": "The areas to anonymise, relative to the image (0 to 1), in this order",
            "items": {
                "oneOf": [
                    _area(
                        "blur",
                        {
                            "strength": {
                                "type": "number",
                                "exclusiveMinimum": 0,
                                "maximum": 1,
                                "default": DEFAULT_STRENGTH,
                                "description": "From a light blur to one nothing can be read "
                                "through (1)",
                            }
                        },
                    ),
                    _area("fill", {"color": {**_COLOR, "default": DEFAULT_FILL}}),
                    _area(
                        "text",
                        {
                            "text": {
                                "type": "string",
                                "minLength": 1,
                                "description": "Replaces it",
                            },
                            "color": {**_COLOR, "default": DEFAULT_TEXT_COLOR},
                            "background": {**_COLOR, "default": DEFAULT_TEXT_BACKGROUND},
                        },
                        required=("text",),
                    ),
                ]
            },
        },
    },
    "required": ["s3_key", "bboxes"],
    "additionalProperties": False,
}

PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "padding": {
            "type": "integer",
            "minimum": 0,
            "maximum": 200,
            "default": 0,
            "description": "Pixels added around each area, as the boxes of an OCR are tight",
        }
    },
    "additionalProperties": False,
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {"s3_key": {"type": "string", "description": "The anonymised image"}},
    "required": ["s3_key"],
}


class UnreadableImage(Exception):
    """The S3 object is not an image that can be anonymised."""


def output_key(s3_key: str) -> str:
    """Where the anonymised image goes: in an `anonymised` folder next to the image."""
    folder, name = posixpath.split(s3_key)
    return posixpath.join(folder, OUTPUT_FOLDER, name)


def pixel_box(area: dict, size: tuple[int, int], padding: int = 0) -> tuple[int, int, int, int]:
    """The pixels of an area, as `(left, top, right, bottom)`. The edges are rounded outwards, so
    that the whole area is covered, and kept inside the image. The box is empty (right <= left or
    bottom <= top) for an area with no size."""
    width, height = size
    # A tolerance, as (0.2 + 0.1) * 100 is 30.000000000000004, which would be rounded up to 31.
    left = math.floor(area["x"] * width + EPSILON) - padding
    top = math.floor(area["y"] * height + EPSILON) - padding
    right = math.ceil((area["x"] + area["width"]) * width - EPSILON) + padding
    bottom = math.ceil((area["y"] + area["height"]) * height - EPSILON) + padding
    return max(left, 0), max(top, 0), min(right, width), min(bottom, height)


def blur(image: Image.Image, box: tuple[int, int, int, int], strength: float) -> None:
    """Blurs the box only: the box is cut out, blurred on its own and put back, so that nothing
    around it is mixed in. The radius follows the smaller side of the box, so that a strength means
    the same for a line of text and for a block: at 1, the radius is half that side."""
    left, top, right, bottom = box
    radius = max(1.0, strength * min(right - left, bottom - top) / 2)
    image.paste(image.crop(box).filter(ImageFilter.GaussianBlur(radius)), (left, top))


def fill(image: Image.Image, box: tuple[int, int, int, int], color: str) -> None:
    left, top, right, bottom = box
    # `right` and `bottom` are included by ImageDraw.
    ImageDraw.Draw(image).rectangle(
        (left, top, right - 1, bottom - 1), fill=_rgba(color, image.mode)
    )


def _rgba(color: str, mode: str) -> tuple[int, ...]:
    channels = tuple(int(color[index : index + 2], 16) for index in (1, 3, 5))
    return (*channels, 255) if mode == "RGBA" else channels


@lru_cache(maxsize=1)
def _font_path() -> str | None:
    for path in (os.environ.get(FONT_ENV), *FONT_PATHS):
        if path and os.path.exists(path):
            return path
    return None


def font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    # Pillow's own font has no accents: it is only the last resort.
    path = _font_path()
    return ImageFont.truetype(path, size) if path else ImageFont.load_default(size)


def fit_font(text: str, width: int, height: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """The biggest font in which the text fits in `width` x `height` (down to a size of 6)."""
    low, high = 6, max(6, height)
    while low < high:
        middle = (low + high + 1) // 2
        left, top, right, bottom = font(middle).getbbox(text)
        if right - left <= width and bottom - top <= height:
            low = middle
        else:
            high = middle - 1
    return font(low)


def replace_with_text(
    image: Image.Image, box: tuple[int, int, int, int], text: str, color: str, background: str
) -> None:
    """Covers the box with the background and writes the text in it, as big as it fits and in the
    middle. A text that does not fit even at the smallest size is cut at the edges of the box."""
    left, top, right, bottom = box
    width, height = right - left, bottom - top
    patch = Image.new(image.mode, (width, height), _rgba(background, image.mode))
    ImageDraw.Draw(patch).text(
        (width / 2, height / 2),
        text,
        font=fit_font(text, width - 2, height - 2),
        fill=_rgba(color, image.mode),
        anchor="mm",
    )
    image.paste(patch, (left, top))


def apply(image: Image.Image, area: dict, padding: int = 0) -> None:
    """Anonymises one area of the image, in place."""
    box = pixel_box(area, image.size, padding)
    if box[2] <= box[0] or box[3] <= box[1]:
        return
    kind = area["type"]
    if kind == "blur":
        blur(image, box, area.get("strength", DEFAULT_STRENGTH))
    elif kind == "fill":
        fill(image, box, area.get("color", DEFAULT_FILL))
    elif kind == "text":
        replace_with_text(
            image,
            box,
            area["text"],
            area.get("color", DEFAULT_TEXT_COLOR),
            area.get("background", DEFAULT_TEXT_BACKGROUND),
        )
    else:
        raise ValueError(f"Unknown type of area: {kind}")


def encode(image: Image.Image, format: str, original: Image.Image) -> bytes:
    """The image as a file, without the metadata of the original, but its orientation and its colour
    profile (without which the colours would change)."""
    options: dict[str, Any] = {}
    orientation = original.getexif().get(ORIENTATION)
    if orientation and orientation != 1:
        exif = Image.Exif()
        exif[ORIENTATION] = orientation
        options["exif"] = exif
    if profile := original.info.get("icc_profile"):
        options["icc_profile"] = profile
    if format == "PNG":
        options["optimize"] = True
    else:
        options["quality"] = QUALITY
    out = io.BytesIO()
    image.save(out, format=format, **options)
    return out.getvalue()


def anonymise(s3: Any, bucket: str, s3_key: str, bboxes: list[dict], padding: int = 0) -> dict:
    """Anonymises the image `s3_key` of `bucket` (`s3` is a boto3 S3 client) and stores the result
    next to it; returns its S3 key."""
    body = io.BytesIO()
    s3.download_fileobj(bucket, s3_key, body)
    try:
        with Image.open(io.BytesIO(body.getvalue())) as original:
            original.load()
            format = original.format
            if format not in FORMATS:
                raise UnreadableImage(f"Not an image that can be anonymised ({format}): {s3_key}")
            # JPEG has no alpha and an image can be in a palette: RGB, or RGBA when there is alpha.
            image = original.convert("RGBA" if "A" in original.getbands() else "RGB")
            for area in bboxes:
                apply(image, area, padding)
            data = encode(image, format, original)
    except (UnidentifiedImageError, OSError) as error:
        raise UnreadableImage(f"The document is not an image that can be read: {s3_key}") from error

    key = output_key(s3_key)
    s3.put_object(Bucket=bucket, Key=key, Body=data, ContentType=FORMATS[format])
    return {"s3_key": key}
