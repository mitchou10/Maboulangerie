import jsonschema
import pytest

from app.ocr import INPUT_SCHEMA, OUTPUT_SCHEMA, PARAMS_SCHEMA, UnreadableDocument, run_ocr


def test_the_result_satisfies_the_declared_output_schema() -> None:
    result = run_ocr("scans/invoice.pdf", 0.3, step_seconds=0)
    jsonschema.validate(result, OUTPUT_SCHEMA)
    assert [p["page"] for p in result["pages"]] == list(range(1, len(result["pages"]) + 1))


def test_the_same_key_always_gives_the_same_pages() -> None:
    assert run_ocr("a.pdf", step_seconds=0) == run_ocr("a.pdf", step_seconds=0)
    assert run_ocr("a.pdf", step_seconds=0) != run_ocr("b.pdf", step_seconds=0)


def test_the_threshold_filters_the_boxes() -> None:
    boxes = lambda t: sum(len(p["bboxes"]) for p in run_ocr("a.pdf", t, step_seconds=0)["pages"])  # noqa: E731
    assert boxes(0) >= boxes(0.5) >= boxes(0.9) >= boxes(1.0)
    assert boxes(0) > boxes(1.0)
    for page in run_ocr("a.pdf", 0.8, step_seconds=0)["pages"]:
        assert all(box["score"] >= 0.8 for box in page["bboxes"])


def test_progress_is_reported_after_each_page() -> None:
    seen: list[tuple[int, int, int]] = []
    result = run_ocr("a.pdf", on_page=lambda *args: seen.append(args), step_seconds=0)
    assert [(page, pages) for page, pages, _ in seen] == [
        (n, len(result["pages"])) for n in range(1, len(result["pages"]) + 1)
    ]


@pytest.mark.parametrize(
    ("schema", "value", "valid"),
    [
        (INPUT_SCHEMA, {"s3_key": "a"}, True),
        (INPUT_SCHEMA, {}, False),
        (INPUT_SCHEMA, {"s3_key": ""}, False),
        (PARAMS_SCHEMA, {"threshold": 0.2}, True),
        (PARAMS_SCHEMA, {}, True),
        (PARAMS_SCHEMA, {"threshold": 2}, False),
    ],
)
def test_the_declared_input_and_params_schemas(schema: dict, value: dict, valid: bool) -> None:
    validator = jsonschema.Draft202012Validator(schema)
    assert validator.is_valid(value) is valid


def test_a_corrupt_document_fails() -> None:
    with pytest.raises(UnreadableDocument, match="scans/corrupt-1.pdf"):
        run_ocr("scans/corrupt-1.pdf", step_seconds=0)
