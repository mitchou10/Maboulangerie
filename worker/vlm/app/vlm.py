"""Vision language model tasks: formulas, tables, charts and images read by a VLM.

Each task takes the S3 key of an image and, optionally, regions of it (the result of the layout
worker works as it is): every region is cut out, sent to a vision language model through the
OpenAI API (`OPENAI_BASE_URL` and `OPENAI_API_KEY` point it to OpenAI or to any server with the
same API: vLLM, Ollama, LM Studio...) and the answer is cleaned up and returned:

- `formula`: the LaTeX of a formula;
- `table`: the HTML of a table, with its spans;
- `chart`: a description of a chart (type, axes, series, trends);
- `image`: a description of a picture.

Without regions the whole image is sent. With regions, only those whose `label` is one of the task's
(`display_formula` and `inline_formula` for a formula, `table`, `chart`, `image`; `labels` changes
them), and the ones that have no label. Boxes are relative to the image (0 to 1).
"""

import base64
import io
import math
import os
import re
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

import openai
from PIL import Image, UnidentifiedImageError

DEFAULT_PADDING = 10
DEFAULT_LANGUAGE = "French"
EPSILON = 1e-6
WHOLE_IMAGE = {"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0}

_RELATIVE = {"type": "number", "minimum": 0, "maximum": 1}
_BOX = {
    "type": "object",
    "properties": {"x": _RELATIVE, "y": _RELATIVE, "width": _RELATIVE, "height": _RELATIVE},
    "required": ["x", "y", "width", "height"],
}


class UnreadableDocument(Exception):
    """The S3 object is not an image that can be read."""


class VlmUnavailable(Exception):
    """The model cannot be used at all (no model set, bad key, unknown model): the task fails."""


class BadAnswer(Exception):
    """The model answered, but not with what was asked."""


# -------------------------------------------------------------------------------------------------
# What the model is asked, and what is kept of its answer


def _strip_fences(text: str) -> str:
    """The content of a ``` block, when the model wrapped its answer in one."""
    match = re.search(r"```[a-zA-Z]*\n(.*?)```", text, re.DOTALL)
    return (match.group(1) if match else text).strip()


_DELIMITERS = [("$$", "$$"), ("\\[", "\\]"), ("\\(", "\\)"), ("$", "$")]


def clean_latex(answer: str) -> str:
    """The bare LaTeX: no code fence, no $$ \\[ \\( delimiters around it."""
    text = _strip_fences(answer)
    for start, end in _DELIMITERS:
        if len(text) >= len(start) + len(end) and text.startswith(start) and text.endswith(end):
            text = text[len(start) : len(text) - len(end)].strip()
            break
    if not text:
        raise BadAnswer("The answer has no formula")
    return text


def clean_table(answer: str) -> str:
    """The <table> of the answer (what comes before or after it is dropped)."""
    text = _strip_fences(answer)
    match = re.search(r"<table\b.*</table>", text, re.DOTALL | re.IGNORECASE)
    if not match:
        raise BadAnswer("The answer has no <table>")
    return match.group(0).strip()


def clean_text(answer: str) -> str:
    text = _strip_fences(answer) if answer.lstrip().startswith("```") else answer.strip()
    if not text:
        raise BadAnswer("The answer is empty")
    return text


def _formula_prompt(params: dict) -> str:
    return (
        "Transcribe the mathematical formula in this image to LaTeX. Answer with the LaTeX code "
        "only: no delimiters ($, $$, \\[ \\]), no code fence, no explanation."
    )


def _table_prompt(params: dict) -> str:
    return (
        "Transcribe the table in this image to HTML. Use <table>, <tr>, <th> for header cells and "
        "<td> for the others, with rowspan and colspan for merged cells. Copy the text exactly as "
        "it is printed, do not translate or correct it, and leave an empty cell empty. Answer with "
        "the HTML only: no code fence, no explanation."
    )


def _chart_prompt(params: dict) -> str:
    return (
        "Describe this chart: its type, its title, what each axis shows (with units), the series "
        "or categories, the main trends and the notable values. Only give values you can read, do "
        "not guess the others. Answer in "
        f"{params.get('language') or DEFAULT_LANGUAGE}, in a short paragraph."
    )


def _image_prompt(params: dict) -> str:
    return (
        "Describe this image as it would be for someone who cannot see it: what it shows, the "
        "important details, and any text that is written on it. Do not guess what is not visible. "
        f"Answer in {params.get('language') or DEFAULT_LANGUAGE}, in a short paragraph."
    )


@dataclass(frozen=True)
class Task:
    name: str
    field: str  # the key of the answer in each result
    labels: tuple[str, ...]  # the regions of a layout analysis it reads
    prompt: Callable[[dict], str]
    clean: Callable[[str], str]
    description: str
    max_tokens: int
    detail: str  # how closely the model looks at the image ("high" for small print)
    language: bool = False


TASKS = {
    task.name: task
    for task in (
        Task(
            "formula", "latex", ("display_formula", "inline_formula"), _formula_prompt, clean_latex,
            "the LaTeX of the formulas", 1024, "high",
        ),
        Task(
            "table", "html", ("table",), _table_prompt, clean_table,
            "the HTML of the tables, with their spans", 4096, "high",
        ),
        Task(
            "chart", "description", ("chart",), _chart_prompt, clean_text,
            "a description of the charts", 1024, "auto", language=True,
        ),
        Task(
            "image", "description", ("image",), _image_prompt, clean_text,
            "a description of the images", 1024, "auto", language=True,
        ),
    )
}  # fmt: skip


# -------------------------------------------------------------------------------------------------
# The contracts

INPUT_SCHEMA = {
    "type": "object",
    "properties": {
        "s3_key": {
            "type": "string",
            "minLength": 1,
            "description": "The image (JPEG, PNG...)",
        },
        "bboxes": {
            "type": "array",
            "description": "The regions to read, relative to the image: the result of the layout "
            "worker as it is. Only those whose `label` is one of the task's are read (and those "
            "without a label). Without `bboxes`, the whole image is read.",
            "items": {
                "type": "object",
                "properties": {**_BOX["properties"], "label": {"type": "string"}},
                "required": ["x", "y", "width", "height"],
            },
        },
    },
    "required": ["s3_key"],
}


def params_schema(task: Task) -> dict:
    properties: dict[str, Any] = {
        "labels": {
            "type": "array",
            "items": {"type": "string"},
            "default": list(task.labels),
            "description": "The labels of the regions that are read",
        },
        "padding": {
            "type": "integer",
            "minimum": 0,
            "maximum": 200,
            "default": DEFAULT_PADDING,
            "description": "Pixels added around each region before it is sent",
        },
        "max_tokens": {
            "type": "integer",
            "minimum": 16,
            "maximum": 16384,
            "default": task.max_tokens,
            "description": "The most the model may write for one region",
        },
    }
    if task.language:
        properties["language"] = {
            "type": "string",
            "minLength": 1,
            "maxLength": 50,
            "default": DEFAULT_LANGUAGE,
            "description": "The language of the description (in English: French, English...)",
        }
    return {"type": "object", "properties": properties, "additionalProperties": False}


def output_schema(task: Task) -> dict:
    return {
        "type": "object",
        "properties": {
            "s3_key": {"type": "string", "description": "The image that was read"},
            "model": {"type": "string", "description": "The model that answered"},
            "results": {
                "type": "array",
                "items": {
                    "type": "object",
                    "properties": {
                        "index": {
                            "type": "integer",
                            "minimum": 0,
                            "description": "Position of the region in the `bboxes` of the input "
                            "(0 for the whole image)",
                        },
                        "bbox": _BOX,
                        task.field: {"type": "string", "description": task.description},
                    },
                    "required": ["index", "bbox", task.field],
                },
            },
            "failed": {
                "type": "array",
                "description": "The regions the model could not read, with why",
                "items": {
                    "type": "object",
                    "properties": {
                        "index": {"type": "integer", "minimum": 0},
                        "error": {"type": "string"},
                    },
                    "required": ["index", "error"],
                },
            },
        },
        "required": ["s3_key", "model", "results", "failed"],
    }


# -------------------------------------------------------------------------------------------------
# Running a task


def _int(name: str, default: int) -> int:
    return int(os.environ.get(name) or default)


@lru_cache(maxsize=1)
def get_client() -> openai.OpenAI:
    """The OpenAI client, built once per process. `OPENAI_API_KEY` and `OPENAI_BASE_URL` are read by
    the library. A local server that needs no key accepts any, so a missing one is not an error."""
    return openai.OpenAI(
        api_key=os.environ.get("OPENAI_API_KEY") or "none",
        timeout=float(os.environ.get("VLM_TIMEOUT_SECONDS") or 120),
        max_retries=_int("VLM_MAX_RETRIES", 2),
    )


def get_model() -> str:
    model = os.environ.get("VLM_MODEL")
    if not model:
        raise VlmUnavailable("VLM_MODEL is not set: it names the model that reads the images")
    return model


def select_regions(bboxes: list[dict] | None, labels: tuple[str, ...] | list[str]) -> list:
    """(position, box) of the regions to read: the whole image without `bboxes`, otherwise the
    regions of these labels, and those that have none."""
    if bboxes is None:
        return [(0, WHOLE_IMAGE)]
    return [
        (index, area)
        for index, area in enumerate(bboxes)
        if area.get("label") is None or area["label"] in labels
    ]


def crop_box(area: dict, size: tuple[int, int], padding: int) -> tuple[int, int, int, int]:
    """The pixels of a relative region, `padding` larger on each side, kept inside the image."""
    width, height = size
    left = max(0, math.floor(area["x"] * width + EPSILON) - padding)
    top = max(0, math.floor(area["y"] * height + EPSILON) - padding)
    right = min(width, math.ceil((area["x"] + area["width"]) * width - EPSILON) + padding)
    bottom = min(height, math.ceil((area["y"] + area["height"]) * height - EPSILON) + padding)
    return left, top, right, bottom


def to_data_url(crop: Image.Image, max_side: int) -> str:
    """A PNG data URL of the crop, reduced so that its longest side is at most `max_side` pixels (a
    large scan would cost a lot of tokens for no more to read)."""
    if max(crop.size) > max_side:
        crop = crop.copy()
        crop.thumbnail((max_side, max_side), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    crop.save(out, format="PNG")
    return "data:image/png;base64," + base64.b64encode(out.getvalue()).decode()


def ask(client: Any, model: str, task: Task, params: dict, data_url: str) -> str:
    """One question to the model, about one image: the text of its answer."""
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        max_tokens=params.get("max_tokens") or task.max_tokens,
        messages=[
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": task.prompt(params)},
                    {"type": "image_url", "image_url": {"url": data_url, "detail": task.detail}},
                ],
            }
        ],
    )
    choice = response.choices[0] if response.choices else None
    content = choice.message.content if choice and choice.message else None
    if not content or not content.strip():
        raise BadAnswer("The model gave no answer")
    if choice.finish_reason == "length":
        raise BadAnswer("The answer was cut by max_tokens: raise it")
    return content


def _read(client: Any, model: str, task: Task, params: dict, data_url: str) -> str:
    try:
        return task.clean(ask(client, model, task, params, data_url))
    except (
        openai.AuthenticationError,
        openai.PermissionDeniedError,
        openai.NotFoundError,
    ) as error:
        # Nothing will work with this key, or this model: no point in asking for the other regions.
        raise VlmUnavailable(f"{type(error).__name__}: {error}") from error


def read_regions(
    task_name: str,
    s3: Any,
    bucket: str,
    s3_key: str,
    bboxes: list[dict] | None,
    params: dict | None = None,
    *,
    client: Any = None,
    model: str | None = None,
    progress: Callable[[float, float | None, str], None] | None = None,
) -> dict:
    """Runs the task `task_name` on the image `s3_key` of `bucket` (`s3` is a boto3 S3 client)."""
    task, params = TASKS[task_name], params or {}
    regions = select_regions(bboxes, params.get("labels") or task.labels)
    model = model or get_model()
    if not regions:
        return {"s3_key": s3_key, "model": model, "results": [], "failed": []}

    body = io.BytesIO()
    s3.download_fileobj(bucket, s3_key, body)
    try:
        with Image.open(io.BytesIO(body.getvalue())) as image:
            image.load()
            rgb = image.convert("RGB")
    except (UnidentifiedImageError, OSError) as error:
        raise UnreadableDocument(
            f"The document is not an image that can be read: {s3_key}"
        ) from error

    client = client or get_client()
    padding = params.get("padding", DEFAULT_PADDING)
    max_side = _int("VLM_MAX_IMAGE_SIDE", 2048)
    urls: dict[int, str] = {}
    failed: dict[int, str] = {}
    for index, area in regions:
        left, top, right, bottom = crop_box(area, rgb.size, padding)
        if right - left < 2 or bottom - top < 2:
            failed[index] = "The region has no pixels"
            continue
        urls[index] = to_data_url(rgb.crop((left, top, right, bottom)), max_side)

    def answer(index: int) -> tuple[int, str | None, str | None]:
        try:
            return index, _read(client, model, task, params, urls[index]), None
        except VlmUnavailable:
            raise
        except (openai.OpenAIError, BadAnswer) as error:
            return index, None, f"{type(error).__name__}: {error}"

    answers: dict[int, str] = {}
    done = 0
    workers = max(1, _int("VLM_CONCURRENCY", 4))
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for index, text, error in pool.map(answer, list(urls)):
            done += 1
            if progress:
                progress(done, len(urls), f"{done}/{len(urls)}")
            if text is None:
                failed[index] = error or "No answer"
            else:
                answers[index] = text

    boxes = dict(regions)
    results = [
        {"index": index, "bbox": _box(boxes[index]), task.field: answers[index]}
        for index, _ in regions
        if index in answers
    ]
    return {
        "s3_key": s3_key,
        "model": model,
        "results": results,
        "failed": [
            {"index": index, "error": failed[index]} for index, _ in regions if index in failed
        ],
    }


def _box(area: dict) -> dict:
    return {name: area[name] for name in ("x", "y", "width", "height")}
