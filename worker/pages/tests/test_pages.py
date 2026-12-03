import hashlib
import io

import pytest
from jsonschema import validate
from PIL import Image

from app.pages import OUTPUT_SCHEMA, NotADocument, is_document, page_key, render_pages


class FakeS3:
    def __init__(self, document: bytes = b"") -> None:
        self.document = document
        self.objects: dict[tuple[str, str], bytes] = {}
        self.content_types: dict[str, str] = {}

    def download_file(self, bucket: str, key: str, filename: str) -> None:
        with open(filename, "wb") as f:
            f.write(self.document)

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:  # noqa: N803
        self.objects[(Bucket, Key)] = Body
        self.content_types[Key] = ContentType


@pytest.fixture
def pdf() -> bytes:
    """A real two-page PDF: the first page white, the second red."""
    out = io.BytesIO()
    first = Image.new("RGB", (200, 300), "white")
    first.save(
        out, format="PDF", save_all=True, append_images=[Image.new("RGB", (200, 300), "red")]
    )
    return out.getvalue()


def test_page_key_is_a_pages_folder_next_to_the_document() -> None:
    assert page_key("a/b/doc.pdf", 3) == "a/b/pages/doc.pdf/3.jpg"
    assert page_key("doc.pdf", 1) == "pages/doc.pdf/1.jpg"


def test_is_document() -> None:
    assert is_document("a/b.PDF") and is_document("x.docx") and is_document("x.xlsx")
    assert not is_document("photo.jpg") and not is_document("notes.txt")
    assert not is_document("no-extension")


def test_a_pdf_gives_one_jpeg_per_page_next_to_it(pdf: bytes) -> None:
    s3 = FakeS3(pdf)
    progress: list[tuple[int, int]] = []

    result = render_pages(s3, "bucket", "scans/doc.pdf", on_page=lambda *a: progress.append(a))

    validate(result, OUTPUT_SCHEMA)
    assert [p["page"] for p in result["pages"]] == [1, 2]
    assert [p["s3_key"] for p in result["pages"]] == [
        "scans/pages/doc.pdf/1.jpg",
        "scans/pages/doc.pdf/2.jpg",
    ]
    assert progress == [(1, 2), (2, 2)]
    for page in result["pages"]:
        jpeg = s3.objects[("bucket", page["s3_key"])]
        assert jpeg[:3] == b"\xff\xd8\xff"  # a JPEG
        assert page["hash"] == hashlib.sha256(jpeg).hexdigest()
        assert s3.content_types[page["s3_key"]] == "image/jpeg"
    # The pages are the pages of the document: white, then red.
    first, second = (
        Image.open(io.BytesIO(s3.objects[("bucket", p["s3_key"])])) for p in result["pages"]
    )
    assert first.getpixel((10, 10))[0] > 240 and first.getpixel((10, 10))[2] > 240
    assert second.getpixel((10, 10))[0] > 200 and second.getpixel((10, 10))[2] < 60


def test_something_that_is_not_a_document_is_refused_without_touching_s3() -> None:
    s3 = FakeS3()
    with pytest.raises(NotADocument):
        render_pages(s3, "bucket", "photos/cat.jpg")
    assert not s3.objects
