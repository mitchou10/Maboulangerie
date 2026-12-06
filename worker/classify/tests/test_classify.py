import math
import os
import re

import jsonschema
import pytest

from app.classify import (
    INPUT_SCHEMA,
    MAX_TOKENS,
    OUTPUT_SCHEMA,
    PARAMS_SCHEMA,
    EmptyText,
    InvalidClasses,
    class_text,
    classify,
    window_bounds,
)

CLASSES = [
    {"label": "sport", "description": "Le sport et les matchs."},
    {"label": "cuisine", "description": "La cuisine et les recettes."},
    {"label": "politique"},
]


class FakeClassifier:
    """A token is a word. A class fits a window as many times as the window holds a word that
    starts like its name (the logit is the count, minus a bias)."""

    def __init__(self, overhead: int = 40) -> None:
        self._overhead = overhead
        self.calls: list[tuple[list[str], list[str], str | None]] = []

    def overhead(self, labels, prompt):
        return self._overhead + (len(prompt.split()) if prompt else 0)

    def spans(self, text):
        return [m.span() for m in re.finditer(r"\S+", text)]

    def logits(self, texts, labels, prompt):
        self.calls.append((texts, labels, prompt))
        names = [label.split(" :")[0] for label in labels]
        return [
            [sum(w.lower().startswith(n[:4]) for w in text.split()) * 4.0 - 2 for n in names]
            for text in texts
        ]


def test_a_class_is_written_as_its_name_and_its_definition() -> None:
    assert class_text("sport", "Les  matchs\n et le sport.") == "sport : Les matchs et le sport."
    assert class_text("  politique ", None) == "politique"
    assert class_text("politique", "   ") == "politique"


def test_a_short_text_is_one_window_and_the_best_class_wins() -> None:
    text = "Le match de sport de dimanche, quel sport !"
    result = classify(text, CLASSES, classifier=FakeClassifier())

    assert result["label"] == "sport"
    assert result["windows"] == 1
    assert result["tokens"] == len(text.split())
    # One class only: the scores share 1.
    assert math.isclose(sum(s["score"] for s in result["scores"]), 1, abs_tol=1e-3)
    assert [s["label"] for s in result["scores"]][0] == "sport"
    assert (result["scores"][0]["start"], result["scores"][0]["end"]) == (0, len(text))
    jsonschema.validate(result, OUTPUT_SCHEMA)


def test_the_classifier_gets_the_classes_with_their_definitions_and_the_prompt() -> None:
    fake = FakeClassifier()
    classify("sport", CLASSES, prompt="  Classe   ce courrier. ", classifier=fake)

    _, labels, prompt = fake.calls[0]
    assert labels == [
        "sport : Le sport et les matchs.",
        "cuisine : La cuisine et les recettes.",
        "politique",
    ]
    assert prompt == "Classe ce courrier."


def test_with_one_class_only_the_label_is_null_when_the_best_does_not_reach_the_threshold() -> None:
    # Nothing in the text points to a class: the three share 1, none reaches 0.5.
    unsure = classify("un texte qui ne parle de rien", CLASSES, classifier=FakeClassifier())
    assert unsure["label"] is None
    assert unsure["labels"] == []
    # The scores are there all the same.
    assert len(unsure["scores"]) == 3
    # The same text is answered when the threshold lets it.
    assert classify("un texte", CLASSES, threshold=0.3, classifier=FakeClassifier())["label"]
    assert classify("sport sport", CLASSES, classifier=FakeClassifier())["label"] == "sport"


def test_several_classes_at_once_each_on_its_own_with_a_threshold_and_a_top_k() -> None:
    text = "sport sport cuisine cuisine cuisine politique"
    both = classify(text, CLASSES, multi_label=True, classifier=FakeClassifier())
    assert [c["label"] for c in both["labels"]] == ["cuisine", "sport", "politique"]
    assert both["label"] == "cuisine"

    strict = classify(text, CLASSES, multi_label=True, threshold=0.95, classifier=FakeClassifier())
    assert [c["label"] for c in strict["labels"]] == ["cuisine", "sport"]

    only_one = classify(text, CLASSES, multi_label=True, top_k=1, classifier=FakeClassifier())
    assert [c["label"] for c in only_one["labels"]] == ["cuisine"]

    # One class only when it is not multi-label, even if two are above the threshold.
    single = classify(text, CLASSES, threshold=0.0, classifier=FakeClassifier())
    assert len(single["labels"]) == 1


@pytest.mark.parametrize(
    ("count", "size", "expected"),
    [
        (0, 100, [(0, 0)]),
        (100, 100, [(0, 100)]),
        (101, 100, [(0, 100), (75, 101)]),
        (250, 100, [(0, 100), (75, 175), (150, 250)]),
    ],
)
def test_the_windows_overlap_by_a_quarter_and_the_last_one_ends_with_the_text(
    count, size, expected
) -> None:
    assert window_bounds(count, size) == expected


def test_a_text_with_nothing_to_read_is_refused() -> None:
    with pytest.raises(EmptyText):
        classify("  \n ", CLASSES, classifier=FakeClassifier())


def test_with_one_class_only_it_is_scored_on_its_own() -> None:
    fit = classify("sport sport", [{"label": "sport"}], classifier=FakeClassifier())
    no_fit = classify("rien du tout", [{"label": "sport"}], classifier=FakeClassifier())

    assert fit["label"] == "sport"
    assert fit["scores"][0]["score"] < 1  # not the 1 a share of one class would always be
    assert no_fit["label"] is None


def test_two_classes_with_the_same_name_are_refused() -> None:
    with pytest.raises(InvalidClasses, match="same name"):
        classify("texte", [{"label": "Sport"}, {"label": " sport "}], classifier=FakeClassifier())


def test_classes_that_leave_no_room_for_the_text_are_refused_with_what_to_do() -> None:
    with pytest.raises(InvalidClasses, match="Shorten the definitions"):
        classify("texte", CLASSES, classifier=FakeClassifier(overhead=MAX_TOKENS - 20))


@pytest.mark.parametrize(
    ("schema", "value", "valid"),
    [
        (INPUT_SCHEMA, {"text": "bonjour", "classes": [{"label": "a"}]}, True),
        (INPUT_SCHEMA, {"text": "bonjour", "classes": [{"label": "a", "description": "A."}]}, True),
        (INPUT_SCHEMA, {"text": "", "classes": [{"label": "a"}]}, False),
        (INPUT_SCHEMA, {"text": "bonjour", "classes": []}, False),
        (INPUT_SCHEMA, {"text": "bonjour"}, False),
        (INPUT_SCHEMA, {"text": "bonjour", "classes": [{"description": "sans nom"}]}, False),
        (INPUT_SCHEMA, {"text": "bonjour", "classes": [{"label": "x"}] * 26}, False),
        (INPUT_SCHEMA, {"text": "x" * 50_001, "classes": [{"label": "a"}]}, False),
        (PARAMS_SCHEMA, {}, True),
        (
            PARAMS_SCHEMA,
            {"multi_label": True, "threshold": 0.3, "top_k": 2, "prompt": "Classe."},
            True,
        ),
        (PARAMS_SCHEMA, {"threshold": 1.5}, False),
        (PARAMS_SCHEMA, {"top_k": 0}, False),
        (PARAMS_SCHEMA, {"inconnu": 1}, False),
    ],
)
def test_the_declared_input_and_params_schemas(schema: dict, value: dict, valid: bool) -> None:
    if valid:
        jsonschema.validate(value, schema)
    else:
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(value, schema)


def test_the_schemas_are_valid_json_schemas() -> None:
    for schema in (INPUT_SCHEMA, PARAMS_SCHEMA, OUTPUT_SCHEMA):
        jsonschema.Draft202012Validator.check_schema(schema)


@pytest.mark.skipif(
    not os.environ.get("RUN_MODEL_TESTS"),
    reason="runs the real GLiClass model (about 1 GB, downloaded once): set RUN_MODEL_TESTS=1",
)
def test_the_real_model_classifies_french_texts_with_definitions() -> None:
    classes = [
        {
            "label": "titre_sejour",
            "description": "Demande ou problème de titre de séjour, de visa.",
        },
        {"label": "permis_carte_grise", "description": "Permis de conduire, carte grise, amende."},
        {"label": "elections", "description": "Listes électorales, procuration, scrutin."},
    ]
    assert (
        classify("Mon titre de séjour expire et je n'ai pas de rendez-vous.", classes)["label"]
        == "titre_sejour"
    )
    assert (
        classify("Comment donner procuration pour le second tour ?", classes)["label"]
        == "elections"
    )


@pytest.mark.skipif(
    not os.environ.get("RUN_MODEL_TESTS"),
    reason="runs the real GLiClass model (about 1 GB, downloaded once): set RUN_MODEL_TESTS=1",
)
def test_the_real_model_finds_a_passage_in_a_long_text_and_says_where() -> None:
    classes = [
        {
            "label": "titre_sejour",
            "description": "Demande ou problème de titre de séjour, de visa.",
        },
        {"label": "permis_carte_grise", "description": "Permis de conduire, carte grise, amende."},
        {"label": "elections", "description": "Listes électorales, procuration, scrutin."},
    ]
    filler = "La boulangerie du coin ouvre à sept heures et propose du pain au levain. " * 40
    passage = (
        "Mon titre de séjour expire dans deux mois et la préfecture ne me donne aucun rendez-vous."
    )
    text = filler + passage + " " + filler

    result = classify(text, classes)

    assert result["windows"] > 1
    assert result["label"] == "titre_sejour"
    best = result["scores"][0]
    assert passage[:20] in text[best["start"] : best["end"]]
