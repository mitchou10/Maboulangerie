import pytest

from app import model


def test_the_model_is_found_and_checked() -> None:
    files = model.model_files()  # Downloaded the first time (563 MB; a cached copy in CI)...

    assert set(files) == set(model.FILES)
    for name, path in files.items():
        assert path.parent == model.model_directory() and model._sha256(path) == model.FILES[name]
    assert model.model_files() == files  # ...and not downloaded again.


def test_a_file_with_the_wrong_hash_is_refused(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("PROMPT_GUARD_MODEL_DIR", str(tmp_path))
    sha256 = model.FILES["onnx/model.onnx"]
    (tmp_path / f"{sha256[:12]}-model.onnx").write_bytes(b"not the model")

    with pytest.raises(model.ModelIntegrityError, match="expected"):
        model.model_files()
