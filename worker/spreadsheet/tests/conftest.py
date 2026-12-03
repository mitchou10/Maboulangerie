from pathlib import Path

import pytest


class FakeS3Storage:
    """The few methods of app.storage.Storage, over a dict."""

    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    def put(self, key: str, content: bytes) -> None:
        self.objects[key] = content

    def download(self, key: str, destination: Path) -> None:
        destination.write_bytes(self.objects[key])

    def size(self, key: str) -> int:
        return len(self.objects[key])

    def read_json(self, key: str, max_bytes: int = 0):
        import json

        return json.loads(self.objects[key])

    def upload_bytes(self, key: str, payload: bytes, content_type: str) -> None:
        self.objects[key] = payload

    def upload_file(self, key: str, source: Path, content_type: str = "") -> None:
        self.objects[key] = source.read_bytes()

    def upload_json(self, key: str, payload: bytes) -> None:
        self.objects[key] = payload


@pytest.fixture
def s3() -> FakeS3Storage:
    return FakeS3Storage()
