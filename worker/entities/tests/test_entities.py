import json
import os
import re

import jsonschema
import pytest

from app.entities import (
    INPUT_SCHEMA,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    covered_boxes,
    extract,
    page_text,
)


def box(text: str, x: float, y: float, width: float = 0.2, height: float = 0.02) -> dict:
    return {"x": x, "y": y, "width": width, "height": height, "text": text}


class FakeEngine:
    """Finds the given strings in the text, as GLiNER2 gives them (offsets in the text)."""

    def __init__(self, wanted: dict[str, list[str]], confidence: float = 0.9) -> None:
        self.wanted = wanted
        self.confidence = confidence
        self.calls: list[tuple[str, dict, float]] = []

    def extract_entities_long(self, text, schema, *, threshold, include_confidence, include_spans):
        assert include_confidence and include_spans
        self.calls.append((text, schema, threshold))
        found: dict[str, list[dict]] = {label: [] for label in schema}
        for label, strings in self.wanted.items():
            for string in strings:
                for match in re.finditer(re.escape(string), text):
                    found[label].append(
                        {
                            "text": string,
                            "confidence": self.confidence,
                            "start": match.start(),
                            "end": match.end(),
                        }
                    )
        return {"entities": found}


# A page like a scan: two lines at the top, a line below made of three boxes, and a lone box.
PAGE = [
    box("Total TTC :", 0.1, 0.5, 0.15),  # 0: the label of the amount, on the line of 1 and 2
    box("128,50", 0.3, 0.5, 0.1),  # 1
    box("EUR", 0.42, 0.5, 0.05),  # 2
    box("Facture 2026-0042", 0.1, 0.1, 0.3, 0.03),  # 3: the first line, though it comes after
    box("Client : Mme Sophie", 0.1, 0.3, 0.25),  # 4
    box("Martin", 0.1, 0.32, 0.1),  # 5: the next line, under 4
    box("  ", 0.8, 0.9),  # 6: no text, left out
]


def test_the_text_of_a_page_is_rebuilt_in_reading_order() -> None:
    text, parts = page_text(PAGE)

    assert text == "Facture 2026-0042\nClient : Mme Sophie\nMartin\nTotal TTC : 128,50 EUR"
    # Where each box is in the text, with the index of the box in the page.
    assert [(text[start:end], index) for start, end, index in parts] == [
        ("Facture 2026-0042", 3),
        ("Client : Mme Sophie", 4),
        ("Martin", 5),
        ("Total TTC :", 0),
        ("128,50", 1),
        ("EUR", 2),
    ]


def test_an_entity_inside_one_box_gives_that_box_and_its_span() -> None:
    text, parts = page_text(PAGE)
    start = text.index("2026-0042")

    [covered] = covered_boxes(PAGE, parts, start, start + len("2026-0042"))

    # The complete box, as it is on the page; the span is the part of its text in the entity.
    assert covered == {
        "box": 3,
        "x": 0.1,
        "y": 0.1,
        "width": 0.3,
        "height": 0.03,
        "span": {"start": 8, "end": 17, "text": "2026-0042"},
    }


def test_an_entity_over_several_boxes_gives_all_of_them_in_reading_order() -> None:
    text, parts = page_text(PAGE)
    start = text.index("Mme Sophie")

    covered = covered_boxes(PAGE, parts, start, text.index("Martin") + len("Martin"))

    assert [(c["box"], c["span"]["text"]) for c in covered] == [(4, "Mme Sophie"), (5, "Martin")]
    # The line break between the two boxes is not in any of them.
    assert covered[0]["span"] == {"start": 9, "end": 19, "text": "Mme Sophie"}


def test_every_occurrence_of_a_label_is_returned_in_the_order_of_the_document() -> None:
    pages = [
        {"page": 1, "bboxes": [box("Facture 2026-0042", 0.1, 0.1), box("TVA 6,70", 0.1, 0.5)]},
        {"page": 2, "bboxes": [box("Remplace la 2026-0031", 0.1, 0.2)]},
    ]
    engine = FakeEngine({"numero": ["2026-0042", "2026-0031"], "montant": ["6,70"]})

    result = extract(
        pages,
        [{"label": "numero", "description": "Un numéro de facture"}, {"label": "montant"}],
        engine=engine,
    )

    jsonschema.validate(result, OUTPUT_SCHEMA)
    assert [(e["label"], e["text"], e["page"]) for e in result["entities"]] == [
        ("numero", "2026-0042", 1),
        ("montant", "6,70", 1),
        ("numero", "2026-0031", 2),
    ]
    # Each occurrence has its own boxes; the second page is told by its own number.
    assert [e["bboxes"][0]["box"] for e in result["entities"]] == [0, 1, 0]
    assert json.loads(json.dumps(result)) == result


def test_the_engine_gets_the_descriptions_the_threshold_and_a_page_at_a_time() -> None:
    pages = [{"page": 1, "bboxes": [box("a", 0, 0)]}, {"page": 7, "bboxes": [box("b", 0, 0)]}]
    engine = FakeEngine({})
    progress: list[tuple[int, int]] = []

    extract(
        pages,
        [{"label": "client", "description": "Le client"}, {"label": "date"}],
        0.3,
        engine=engine,
        on_page=lambda done, total: progress.append((done, total)),
    )

    # A label without description stands for itself.
    assert engine.calls == [
        ("a", {"client": "Le client", "date": "date"}, 0.3),
        ("b", {"client": "Le client", "date": "date"}, 0.3),
    ]
    assert progress == [(1, 2), (2, 2)]


def test_a_page_without_text_is_skipped_and_still_counted() -> None:
    engine = FakeEngine({"client": ["Martin"]})
    pages = [{"page": 1, "bboxes": []}, {"page": 2, "bboxes": [box("Martin", 0.1, 0.1)]}]

    result = extract(pages, [{"label": "client"}], engine=engine)

    assert [(e["page"], e["text"]) for e in result["entities"]] == [(2, "Martin")]
    assert len(engine.calls) == 1


def test_an_entity_that_is_only_separators_is_dropped() -> None:
    pages = [{"page": 1, "bboxes": [box("a", 0.1, 0.1), box("b", 0.1, 0.5)]}]
    # "\n" falls between the two lines: no box to point at.
    result = extract(pages, [{"label": "x"}], engine=FakeEngine({"x": ["\n"]}))

    assert result == {"entities": []}


def test_the_labels_must_be_unique() -> None:
    with pytest.raises(ValueError, match="unique"):
        extract(
            [{"page": 1, "bboxes": []}], [{"label": "a"}, {"label": "a"}], engine=FakeEngine({})
        )


ONE_PAGE = [{"page": 1, "bboxes": [box("a", 0, 0)]}]
WANTED = [{"label": "a"}]


@pytest.mark.parametrize(
    ("schema", "value", "valid"),
    [
        (INPUT_SCHEMA, {"pages": ONE_PAGE, "entities": WANTED}, True),
        (INPUT_SCHEMA, {"pages": ONE_PAGE, "entities": []}, False),
        (INPUT_SCHEMA, {"pages": [], "entities": WANTED}, False),
        (INPUT_SCHEMA, {"pages": [{"page": 0, "bboxes": []}], "entities": WANTED}, False),
        (
            INPUT_SCHEMA,
            {"pages": [{"page": 1, "bboxes": [box("a", 1.5, 0)]}], "entities": WANTED},
            False,
        ),
        (PARAMS_SCHEMA, {"threshold": 0.2}, True),
        (PARAMS_SCHEMA, {}, True),
        (PARAMS_SCHEMA, {"threshold": 2}, False),
    ],
)
def test_the_declared_input_and_params_schemas(schema: dict, value: dict, valid: bool) -> None:
    assert jsonschema.Draft202012Validator(schema).is_valid(value) is valid


@pytest.mark.skipif(
    not os.environ.get("RUN_MODEL_TESTS"),
    reason="runs the real GLiNER2 model (about 1 GB, downloaded once): set RUN_MODEL_TESTS=1",
)
def test_the_real_model_finds_the_entities_of_an_invoice() -> None:
    pages = [
        {
            "page": 1,
            "bboxes": [
                box("Facture n° 2026-0042 du 12 mars 2026", 0.1, 0.05, 0.6),
                box("Client : Mme Sophie Martin", 0.1, 0.2, 0.4),
                box("Total TTC : 128,50 €", 0.1, 0.4, 0.3),
            ],
        }
    ]
    entities = [
        {
            "label": "numero_facture",
            "description": "Numéro unique d'une facture, par ex. 2026-0042",
        },
        {"label": "date", "description": "Une date de document"},
        {"label": "client", "description": "Nom de la personne ou de l'entreprise cliente"},
        {"label": "montant_ttc", "description": "Montant total à payer, taxes comprises"},
    ]

    result = extract(pages, entities)

    jsonschema.validate(result, OUTPUT_SCHEMA)
    found = {e["label"]: e for e in result["entities"]}
    assert (
        "2026-0042" in found["numero_facture"]["text"]
        and found["numero_facture"]["bboxes"][0]["box"] == 0
    )
    assert found["date"]["text"] == "12 mars 2026"
    assert (
        found["client"]["text"] == "Mme Sophie Martin" and found["client"]["bboxes"][0]["box"] == 1
    )
    assert (
        found["montant_ttc"]["text"] == "128,50 €" and found["montant_ttc"]["bboxes"][0]["box"] == 2
    )
    span = found["montant_ttc"]["bboxes"][0]["span"]
    assert pages[0]["bboxes"][2]["text"][span["start"] : span["end"]] == span["text"]
