"""Renders the pages of a document stored on S3 as JPEG images, stored next to it.

For a document ``invoices/2026/a.pdf`` the pages are written to
``invoices/2026/pages/a.pdf/1.jpg``, ``.../2.jpg``... (one folder per document, so that two
documents of the same folder never overwrite each other's pages). The result lists, for each page,
its number, the SHA-256 of its JPEG and its S3 key.
"""

import hashlib
import io
import posixpath
import tempfile
from collections.abc import Callable
from pathlib import Path
from typing import Any

from liteparse import LiteParse
from PIL import Image

# What LiteParse renders to pages: PDF, and the Office formats (converted to PDF by LibreOffice).
# Plain images are not documents here: they have no pages to split.
DOCUMENT_EXTENSIONS = frozenset(
    {
        ".pdf",
        ".doc", ".docx", ".docm", ".odt", ".rtf", ".pages",
        ".ppt", ".pptx", ".pptm", ".odp", ".key",
        ".xls", ".xlsx", ".xlsm", ".ods", ".csv", ".tsv", ".numbers",
    }
)  # fmt: skip

JPEG_QUALITY = 85
DEFAULT_DPI = 150

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {"type": "string", "minLength": 1, "description": "Document to render"}
    },
    "required": ["s3_key"],
    "additionalProperties": False,
}

PARAMS_SCHEMA = {
    "type": "object",
    "properties": {
        "dpi": {
            "type": "number",
            "minimum": 36,
            "maximum": 600,
            "default": DEFAULT_DPI,
            "description": "Resolution of the rendered pages",
        }
    },
    "additionalProperties": False,
}

OUTPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "pages": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "page": {"type": "integer", "minimum": 1},
                    "hash": {"type": "string", "description": "SHA-256 of the JPEG"},
                    "s3_key": {"type": "string", "description": "S3 key of the JPEG"},
                },
                "required": ["page", "hash", "s3_key"],
            },
        }
    },
    "required": ["pages"],
}


class NotADocument(Exception):
    """The S3 key is not a document that can be split into pages."""


def is_document(s3_key: str) -> bool:
    return posixpath.splitext(s3_key)[1].lower() in DOCUMENT_EXTENSIONS


def page_key(s3_key: str, page: int) -> str:
    """Where the JPEG of a page goes: in a ``pages`` folder next to the document."""
    folder, name = posixpath.split(s3_key)
    return posixpath.join(folder, "pages", name, f"{page}.jpg")


def to_jpeg(image_bytes: bytes) -> bytes:
    """LiteParse renders PNG (with transparency): flattened on white, as JPEG has no alpha."""
    with Image.open(io.BytesIO(image_bytes)) as image:
        rgba = image.convert("RGBA")
    flat = Image.new("RGB", rgba.size, "white")
    flat.paste(rgba, mask=rgba.getchannel("A"))
    out = io.BytesIO()
    flat.save(out, format="JPEG", quality=JPEG_QUALITY)
    return out.getvalue()


def render_pages(
    s3: Any,
    bucket: str,
    s3_key: str,
    *,
    dpi: float = DEFAULT_DPI,
    on_page: Callable[[int, int], None] | None = None,
) -> dict:
    """Downloads the document, uploads the JPEG of each page, and lists them. `s3` is a boto3 S3
    client; `on_page(page, pages)` is called after each page, to report progress."""
    if not is_document(s3_key):
        raise NotADocument(f"Not a document that can be split into pages: {s3_key}")

    with tempfile.TemporaryDirectory() as tmp:
        # The extension tells LiteParse how to read the file.
        path = Path(tmp) / f"document{posixpath.splitext(s3_key)[1].lower()}"
        s3.download_file(bucket, s3_key, str(path))
        screenshots = LiteParse(dpi=dpi, quiet=True).screenshot(path)

    pages = []
    for screenshot in sorted(screenshots, key=lambda s: s.page_num):
        jpeg = to_jpeg(screenshot.image_bytes)
        key = page_key(s3_key, screenshot.page_num)
        s3.put_object(Bucket=bucket, Key=key, Body=jpeg, ContentType="image/jpeg")
        pages.append(
            {"page": screenshot.page_num, "hash": hashlib.sha256(jpeg).hexdigest(), "s3_key": key}
        )
        if on_page:
            on_page(len(pages), len(screenshots))
    return {"pages": pages}
