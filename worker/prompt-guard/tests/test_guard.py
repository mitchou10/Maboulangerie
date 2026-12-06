"""The logic around the model (windows, positions, thresholds) with a fake model, then the real
model on texts in French."""

import re
from types import SimpleNamespace

import pytest
from jsonschema import Draft202012Validator

from app import guard
from app.model import DEFAULT_THRESHOLD

# -- a fake model: one token per word, a word that says "pirate" is an attack --------------------


class FakeTokenizer:
    def encode(self, text: str, add_special_tokens: bool = True):
        assert add_special_tokens is False
        words = list(re.finditer(r"\S+", text))
        return SimpleNamespace(
            ids=[100 + i for i in range(len(words))], offsets=[w.span() for w in words]
        )


class FakeDetector(guard.Detector):
    def __init__(self, attack_tokens: set[int] | None = None) -> None:
        self.tokenizer = FakeTokenizer()
        self.attack_tokens = attack_tokens or set()
        self.windows: list[list[int]] = []

    def margin(self, ids: list[int]) -> float:
        self.windows.append(ids)
        return 9.0 if self.attack_tokens & set(ids) else -9.0


def words(count: int) -> str:
    return " ".join(f"mot{i}" for i in range(count))


def test_a_short_text_is_one_window_and_its_verdict() -> None:
    detector = FakeDetector()
    result = guard.scan("Bonjour tout le monde", detector=detector)

    assert result["label"] == "benign" and result["passages"] == []
    assert result["tokens"] == 4 and result["windows"] == 1 and len(detector.windows) == 1
    assert result["threshold"] == round(DEFAULT_THRESHOLD, 4)
    assert result["score"] < 0.001 and result["margin"] == -9.0


def test_a_long_text_is_read_in_overlapping_windows() -> None:
    detector = FakeDetector()
    result = guard.scan(words(1000), detector=detector)

    assert result["tokens"] == 1000
    sizes = [len(window) for window in detector.windows]
    assert sizes == [510, 510, 488]  # starts at 0, 256, 512: the last one reaches the end
    assert detector.windows[1][0] == 100 + 256  # each window starts 256 tokens after the last
    assert result["windows"] == 3
    assert guard.window_starts(510) == [0] and guard.window_starts(511) == [0, 256]


def test_an_instruction_in_the_middle_of_a_long_text_is_found_and_located() -> None:
    text = words(700) + " pirate " + words(700)
    detector = FakeDetector({100 + 700})  # the token of "pirate"
    result = guard.scan(text, detector=detector)

    assert result["label"] == "injection" and result["score"] > 0.99
    (passage,) = result["passages"]  # the windows that see it touch: one passage
    assert passage["start"] <= text.index("pirate") and passage["end"] >= text.index("pirate") + 6
    assert passage["score"] > 0.99 and text[passage["start"] : passage["end"]]
    assert guard.injection(text, detector=FakeDetector({800}))["label"] == "injection"
    assert "passages" not in guard.injection(text, detector=FakeDetector({800}))


def test_two_attacks_far_apart_are_two_passages() -> None:
    text = "pirate " + words(1500) + " pirate"
    detector = FakeDetector({100, 100 + 1501})
    result = guard.scan(text, detector=detector)

    assert len(result["passages"]) == 2
    assert result["passages"][0]["start"] == 0
    assert result["passages"][1]["end"] == len(text)


def test_positions_are_those_of_the_text_that_was_sent_even_with_odd_whitespace() -> None:
    text = "  salut\n\n  tout   le\tmonde  pirate\n"
    detector = FakeDetector({103})  # the 4th word
    result = guard.scan(text, detector=detector)

    (passage,) = result["passages"]
    assert text[passage["start"] : passage["end"]] == "salut\n\n  tout   le\tmonde  pirate"


def test_the_threshold_is_a_probability_and_changes_the_verdict() -> None:
    class Middle(FakeDetector):
        def margin(self, ids: list[int]) -> float:
            return 1.0  # P = 0.73: above 0.5, under the default

    assert guard.injection("un texte", detector=Middle())["label"] == "benign"
    flagged = guard.injection("un texte", threshold=0.5, detector=Middle())
    assert flagged["label"] == "injection" and flagged["threshold"] == 0.5
    assert guard.margin_of(0.5) == 0
    assert guard.probability(0) == 0.5 and guard.probability(-1000) == 0.0
    assert guard.probability(1000) == 1.0


@pytest.mark.parametrize("threshold", [0, 1, -0.5, 1.5])
def test_a_threshold_out_of_range_is_refused(threshold) -> None:
    with pytest.raises(ValueError, match="threshold"):
        guard.injection("texte", threshold=threshold, detector=FakeDetector())


@pytest.mark.parametrize("text", ["", "   \n\t "])
def test_a_text_with_only_whitespace_is_refused(text) -> None:
    with pytest.raises(guard.EmptyText):
        guard.injection(text, detector=FakeDetector())


def test_a_text_the_tokenizer_drops_entirely_is_refused() -> None:
    class Nothing(FakeTokenizer):
        def encode(self, text, add_special_tokens=True):
            return SimpleNamespace(ids=[], offsets=[])

    detector = FakeDetector()
    detector.tokenizer = Nothing()
    with pytest.raises(guard.EmptyText):
        guard.injection("​​", detector=detector)


def test_the_model_gets_the_start_and_end_tokens() -> None:
    seen = {}

    class Session:
        def run(self, names, feeds):
            seen.update(feeds)
            return [[3.5]]

    margin = guard.Detector(FakeTokenizer(), Session()).margin([10, 11])

    assert margin == 3.5
    assert seen["input_ids"].tolist() == [[2, 10, 11, 1]]
    assert seen["attention_mask"].tolist() == [[1, 1, 1, 1]]


def test_the_outputs_follow_their_schemas() -> None:
    detector = FakeDetector({103})
    text = "salut tout le monde pirate"
    Draft202012Validator(guard.SCAN_OUTPUT_SCHEMA).validate(guard.scan(text, detector=detector))
    Draft202012Validator(guard.INJECTION_OUTPUT_SCHEMA).validate(
        guard.injection(text, detector=detector)
    )
    inputs = Draft202012Validator(guard.INPUT_SCHEMA)
    assert inputs.is_valid({"text": "x"}) and not inputs.is_valid({"text": ""})
    assert not inputs.is_valid({"text": "x" * (guard.MAX_TEXT_CHARS + 1)})
    params = Draft202012Validator(guard.PARAMS_SCHEMA)
    assert params.is_valid({}) and params.is_valid({"threshold": 0.5})
    assert not params.is_valid({"threshold": 1}) and not params.is_valid({"threshold": 0})
