"""Zero-shot text classification with GLiClass: the classes (a label and a definition each) are
given with the text, and the model tells how well each one fits.

The model is `knowledgator/gliclass-multilang-mini` (Apache 2.0, about 288 M parameters, mDeBERTa,
trained on 20 languages, French among them). It reads the classes and the text together, so the
definitions of the classes take room in what it reads: it reads at most `MAX_TOKENS` tokens at a
time, classes included. A longer text is read by **windows** that overlap, each one with the classes
in front of it, and the score of a class is the one of the window where it fits best (with where
that window is in the text, to show the evidence).
"""

import logging
import math
from functools import lru_cache
from typing import Any

logger = logging.getLogger(__name__)

MODEL = "knowledgator/gliclass-multilang-mini"
# The exact version of the model, so that an image always holds the same one.
REVISION = "0bd888b6c3ef9fca5f0a9d407bddfbbc7623486b"

MAX_TEXT_CHARS = 50_000
# What the model was made for: it is trained with at most 25 classes.
MAX_CLASSES = 25
# What the model reads at once: the classes, the instruction, the text, and the special tokens.
MAX_TOKENS = 512
# The room kept for the text of a window: the classes may not take more than the rest.
MIN_TEXT_TOKENS = 128
# How much of a window is read again by the next one, so that a passage cut by one is almost whole
# in the other. A window costs about 4 seconds on a CPU: this is a quarter, not the half.
OVERLAP_FRACTION = 0.25
# Windows given to the model together.
BATCH_SIZE = 8

DEFAULT_THRESHOLD = 0.5

INPUT_SCHEMA = {
    "type": "object",
    "required": ["text", "classes"],
    "additionalProperties": False,
    "properties": {
        "text": {
            "type": "string",
            "minLength": 1,
            "maxLength": MAX_TEXT_CHARS,
            "description": "Le texte à classer, jusqu'à 50 000 caractères (un long texte est lu "
            "par fenêtres).",
        },
        "classes": {
            "type": "array",
            "minItems": 1,
            "maxItems": MAX_CLASSES,
            "description": "Les classes possibles : un nom et une définition chacune.",
            "items": {
                "type": "object",
                "required": ["label"],
                "additionalProperties": False,
                "properties": {
                    "label": {
                        "type": "string",
                        "minLength": 1,
                        "maxLength": 100,
                        "description": "Le nom de la classe : c'est lui que la tâche renvoie.",
                    },
                    "description": {
                        "type": "string",
                        "maxLength": 1000,
                        "description": "Ce qu'est la classe : ce qui la distingue des autres. Le "
                        "modèle s'en sert pour décider ; plus elle est précise, mieux il classe.",
                    },
                },
            },
        },
    },
}

PARAMS_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "multi_label": {
            "type": "boolean",
            "default": False,
            "description": "Vrai : le texte peut avoir plusieurs classes à la fois, chacune notée "
            "pour elle-même. Faux : une seule classe, la meilleure, et les scores se partagent "
            "(leur somme fait 1).",
        },
        "threshold": {
            "type": "number",
            "minimum": 0,
            "maximum": 1,
            "default": DEFAULT_THRESHOLD,
            "description": "Le score à partir duquel une classe est retenue. Avec une seule classe "
            "possible, `label` est nul si la meilleure n'atteint pas ce score (le modèle ne sait "
            "pas).",
        },
        "top_k": {
            "type": "integer",
            "minimum": 1,
            "maximum": MAX_CLASSES,
            "description": "Garde au plus ce nombre de classes dans `labels` (les mieux notées).",
        },
        "prompt": {
            "type": "string",
            "maxLength": 500,
            "description": "Une consigne qui dit au modèle ce qu'on classe (« Classe ce courrier "
            "reçu par une préfecture. »). Facultatif.",
        },
    },
}

_SCORE = {"type": "number", "minimum": 0, "maximum": 1}

OUTPUT_SCHEMA = {
    "type": "object",
    "required": ["label", "labels", "scores", "tokens", "windows"],
    "properties": {
        "label": {
            "type": ["string", "null"],
            "description": "La meilleure classe, ou nul si aucune n'atteint le seuil.",
        },
        "labels": {
            "type": "array",
            "description": "Les classes retenues (au seuil), la mieux notée d'abord.",
            "items": {
                "type": "object",
                "required": ["label", "score"],
                "properties": {"label": {"type": "string"}, "score": _SCORE},
            },
        },
        "scores": {
            "type": "array",
            "description": "Toutes les classes, la mieux notée d'abord, avec l'endroit du texte "
            "(`text[start:end]`) où elle convient le mieux.",
            "items": {
                "type": "object",
                "required": ["label", "score", "start", "end"],
                "properties": {
                    "label": {"type": "string"},
                    "score": _SCORE,
                    "start": {"type": "integer", "minimum": 0},
                    "end": {"type": "integer", "minimum": 0},
                },
            },
        },
        "tokens": {"type": "integer", "description": "La taille du texte, en jetons."},
        "windows": {
            "type": "integer",
            "description": "En combien de fenêtres le texte a été lu (1 s'il tient en une).",
        },
    },
}


class InvalidClasses(ValueError):
    """The classes can't be used (twice the same name, or too long to leave room for a text)."""


class EmptyText(ValueError):
    """The text has nothing to read (only spaces, or only characters the model ignores)."""


def class_text(label: str, description: str | None) -> str:
    """How a class is written for the model: its name, then what it is."""
    description = " ".join((description or "").split())
    label = " ".join(label.split())
    return f"{label} : {description}" if description else label


class Classifier:
    """The model and its tokenizer. One per process: loading takes a moment."""

    def __init__(self, model: Any, tokenizer: Any) -> None:
        import torch
        from gliclass import ZeroShotClassificationPipeline

        self._torch = torch
        self._tokenizer = tokenizer
        self._model = model.eval()
        # Only used for how it writes the input (the classes, then the text): `.pipe` is the
        # pipeline of this kind of model (GLiClass wraps it), with its own loop left aside.
        self._pipeline = ZeroShotClassificationPipeline(
            model,
            tokenizer,
            classification_type="multi-label",
            device="cpu",
            max_length=MAX_TOKENS,
            progress_bar=False,
        ).pipe

    def overhead(self, labels: list[str], prompt: str | None) -> int:
        """What the classes and the instruction take of what the model reads, in tokens (with the
        special ones): what is left is for the text."""
        written = self._pipeline.prepare_input("", labels, prompt=prompt)
        return len(self._tokenizer(written)["input_ids"])

    def spans(self, text: str) -> list[tuple[int, int]]:
        """The character span of each token of the text."""
        encoded = self._tokenizer(text, add_special_tokens=False, return_offsets_mapping=True)
        return [(start, end) for start, end in encoded["offset_mapping"]]

    def logits(self, texts: list[str], labels: list[str], prompt: str | None) -> list[list[float]]:
        """What the model thinks of each class, for each text (before any softmax or sigmoid)."""
        inputs = self._pipeline.prepare_inputs(texts, labels, same_labels=True, prompt=prompt)
        with self._torch.no_grad():
            output = self._model(**inputs, max_num_classes=len(labels))
        return [row[: len(labels)].tolist() for row in output.logits]


@lru_cache(maxsize=1)
def get_classifier() -> Classifier:
    """The model, built once per process. It comes from the local cache (it is put there when the
    Docker image is built)."""
    from gliclass import GLiClassModel
    from transformers import AutoTokenizer

    model = GLiClassModel.from_pretrained(MODEL, revision=REVISION)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION)
    return Classifier(model, tokenizer)


def _scores(logits: list[float], multi_label: bool) -> list[float]:
    """From what the model thinks to a score between 0 and 1: each class on its own (multi-label),
    or a share of 1 between the classes."""
    if multi_label:
        return [1 / (1 + math.exp(-x)) for x in logits]
    top = max(logits)
    exps = [math.exp(x - top) for x in logits]
    total = sum(exps)
    return [e / total for e in exps]


def window_bounds(count: int, size: int) -> list[tuple[int, int]]:
    """The windows over `count` tokens, as (first token, token after the last): `size` tokens each,
    starting every `size * (1 - OVERLAP_FRACTION)` tokens, the last one ending with the text."""
    if count <= size:
        return [(0, count)]
    stride = max(1, int(size * (1 - OVERLAP_FRACTION)))
    bounds = []
    start = 0
    while True:
        end = min(start + size, count)
        bounds.append((start, end))
        if end == count:
            return bounds
        start += stride


def classify(
    text: str,
    classes: list[dict],
    *,
    multi_label: bool = False,
    threshold: float = DEFAULT_THRESHOLD,
    top_k: int | None = None,
    prompt: str | None = None,
    classifier: Classifier | None = None,
    on_window: Any = None,
) -> dict:
    """The classes that fit the text, each with a score between 0 and 1 (see the module).

    `on_window(done, total)` is called after each batch of windows."""
    names = [" ".join(c["label"].split()) for c in classes]
    if len({n.casefold() for n in names}) != len(names):
        raise InvalidClasses("Two classes have the same name")
    if any(not n for n in names):
        raise InvalidClasses("A class has no name")
    classifier = classifier or get_classifier()
    prompt = " ".join((prompt or "").split()) or None
    written = [class_text(c["label"], c.get("description")) for c in classes]

    room = MAX_TOKENS - classifier.overhead(written, prompt) - 4  # 4: the cut may not be exact
    if room < MIN_TEXT_TOKENS:
        raise InvalidClasses(
            f"The classes and the instruction take too much room: {MAX_TOKENS - room - 4} of the "
            f"{MAX_TOKENS} tokens the model reads, and the text needs at least {MIN_TEXT_TOKENS}. "
            "Shorten the definitions, or give fewer classes."
        )

    spans = classifier.spans(text)
    if not spans:
        raise EmptyText("The text has nothing to read")
    # With one class only, sharing 1 between the classes would always give it 1.
    multi_label = multi_label or len(classes) == 1
    bounds = window_bounds(len(spans), room)
    pieces = [(spans[a][0], spans[b - 1][1]) for a, b in bounds]
    if len(pieces) == 1:
        pieces = [(0, len(text))]  # the whole text, as it was sent

    # For each class: what the model thought of it in the window where it fit best, and which one.
    # The windows are compared on what the model thinks (before the softmax), not on the shares of
    # 1: in a window where no class fits, the shares still add up to 1 and one class gets most of
    # it for nothing, which would beat a class that fits well in another window.
    best = [(-math.inf, 0)] * len(classes)
    done = 0
    for first in range(0, len(pieces), BATCH_SIZE):
        batch = pieces[first : first + BATCH_SIZE]
        logits = classifier.logits([text[a:b] for a, b in batch], written, prompt)
        for offset, row in enumerate(logits):
            for index, value in enumerate(row):
                if value > best[index][0]:
                    best[index] = (value, first + offset)
        done += len(batch)
        if on_window is not None:
            on_window(done, len(pieces))

    probabilities = _scores([value for value, _ in best], multi_label)
    ranked = sorted(range(len(classes)), key=lambda i: -best[i][0])
    scores = [
        {
            "label": names[i],
            "score": round(probabilities[i], 4),
            "start": pieces[best[i][1]][0],
            "end": pieces[best[i][1]][1],
        }
        for i in ranked
    ]
    chosen = [s for s in scores if s["score"] >= threshold]
    if not multi_label:
        chosen = chosen[:1]
    if top_k is not None:
        chosen = chosen[:top_k]
    return {
        "label": chosen[0]["label"] if chosen else None,
        "labels": [{"label": s["label"], "score": s["score"]} for s in chosen],
        "scores": scores,
        "tokens": len(spans),
        "windows": len(pieces),
    }
