import pytest

from app import model


def test_the_model_is_found_and_checked(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CORNERS_MODEL_DIR", str(tmp_path))
    path = model.model_path()  # Downloaded the first time (a cached copy in CI)...

    assert path.parent == tmp_path and model._sha256(path) == model.SHA256
    assert model.model_path() == path  # ...and not downloaded again.


def test_a_model_with_the_wrong_hash_is_refused(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("CORNERS_MODEL_DIR", str(tmp_path))
    (tmp_path / f"{model.SHA256[:12]}-{model.FILE}").write_bytes(b"not the model")

    with pytest.raises(model.ModelIntegrityError, match="expected"):
        model.model_path()
