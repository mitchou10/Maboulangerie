"""The model: Galvanize 3, where it is and how it is fetched.

Galvanize 3 (https://huggingface.co/usezn/Galvanize-3, Apache-2.0) is a prompt-injection classifier
of about 140M parameters, built on mmBERT (multilingual). It is not in the Python wheel: the ONNX
graph (563 MB) and its tokenizer (34 MB) are downloaded from a pinned revision of the repository,
and checked against their SHA-256, when the Docker image is built (`model_files()` is what the
Dockerfile runs), so nothing is downloaded when the worker starts. In development, the first call
downloads them into PROMPT_GUARD_MODEL_DIR (default ~/.cache/maboulangerie).
"""

import hashlib
import os
import tempfile
import urllib.request
from pathlib import Path

REVISION = "597237be3b0fabbf5d70ff16ce95fad14a591f20"
BASE_URL = f"https://huggingface.co/usezn/Galvanize-3/resolve/{REVISION}"
# name in the repository -> SHA-256
FILES = {
    "onnx/model.onnx": "bc46a1f1146e492700a919b0f3edf7f9efa4391da75a81e2e5ac9e294373e399",
    "tokenizer.json": "8ab59b95e06d1d289dba953ef1ab95044067692bf5877f49236ebd1d8a24dcdf",
}
# thresholds.json of the model: flag a text when P(injection) >= 0.9802 (a margin of 3.9034). That
# is the point the authors serve at (about 0.6 % of false alarms on their multilingual test set);
# with 0.5 the model flags many more texts.
DEFAULT_THRESHOLD = 0.9802263879740749


class ModelIntegrityError(Exception):
    """A model file is not the one that is expected (wrong SHA-256)."""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as file:
        for chunk in iter(lambda: file.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def model_directory() -> Path:
    return Path(
        os.environ.get("PROMPT_GUARD_MODEL_DIR") or Path.home() / ".cache" / "maboulangerie"
    )


def _fetch(name: str, sha256: str) -> Path:
    directory = model_directory()
    path = directory / f"{sha256[:12]}-{Path(name).name}"
    if not path.exists():
        directory.mkdir(parents=True, exist_ok=True)
        # Downloaded next to the final name, then renamed: an interrupted download never leaves a
        # file that looks complete.
        with tempfile.NamedTemporaryFile(dir=directory, suffix=".part", delete=False) as part:
            with urllib.request.urlopen(f"{BASE_URL}/{name}", timeout=120) as response:  # noqa: S310
                while chunk := response.read(1 << 20):
                    part.write(chunk)
        Path(part.name).replace(path)
    if (found := _sha256(path)) != sha256:
        raise ModelIntegrityError(f"{path} has the SHA-256 {found}, expected {sha256}")
    return path


def model_files() -> dict[str, Path]:
    """The ONNX graph (`onnx/model.onnx`) and the tokenizer (`tokenizer.json`), downloaded first if
    they are missing, and always checked against their SHA-256."""
    return {name: _fetch(name, sha256) for name, sha256 in FILES.items()}
