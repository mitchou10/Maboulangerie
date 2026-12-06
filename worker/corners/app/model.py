"""The corner-detection model: where it is, and how it is fetched.

The model is a MobileNetV3 that predicts one heatmap per corner of a document (14 MB, MIT licence,
from the Hugging Face Space KennethTM/document_corner_detector). It is not in the Python wheel: it
is downloaded from a pinned revision of the Space, and checked against its SHA-256, when the Docker
image is built (`model_path()` is what the Dockerfile runs), so nothing is downloaded when the
worker starts. In development, the first call downloads it into CORNERS_MODEL_DIR (default
~/.cache/maboulangerie).
"""

import hashlib
import os
import tempfile
import urllib.request
from pathlib import Path

REVISION = "9eb1a68cb4b06c92093c023b54f7f513e6f81c44"
FILE = "timm-mobilenetv3_small_100.onnx"
URL = (
    "https://huggingface.co/spaces/KennethTM/document_corner_detector/resolve/"
    f"{REVISION}/models/{FILE}"
)
SHA256 = "17a4534bb882f167340093da1198f4916549fd22b0a674bbef96183f8345092f"


class ModelIntegrityError(Exception):
    """The model file is not the one that is expected (wrong SHA-256)."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def model_path() -> Path:
    """The model file, downloaded first if it is missing, and always checked against its SHA-256."""
    directory = Path(
        os.environ.get("CORNERS_MODEL_DIR") or Path.home() / ".cache" / "maboulangerie"
    )
    path = directory / f"{SHA256[:12]}-{FILE}"
    if not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        # Downloaded next to the final name, then renamed: an interrupted download never leaves a
        # file that looks complete.
        with tempfile.NamedTemporaryFile(dir=directory, suffix=".part", delete=False) as part:
            with urllib.request.urlopen(URL, timeout=60) as response:  # noqa: S310
                while chunk := response.read(1 << 20):
                    part.write(chunk)
        Path(part.name).replace(path)
    if (found := _sha256(path)) != SHA256:
        raise ModelIntegrityError(f"{path} has the SHA-256 {found}, expected {SHA256}")
    return path
