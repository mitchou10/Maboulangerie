import base64
import io
import threading
from types import SimpleNamespace

import httpx
import jsonschema
import openai
import pytest
from PIL import Image

from app.vlm import (
    INPUT_SCHEMA,
    TASKS,
    BadAnswer,
    UnreadableDocument,
    VlmUnavailable,
    clean_latex,
    clean_table,
    clean_text,
    crop_box,
    output_schema,
    params_schema,
    read_regions,
    select_regions,
    to_data_url,
)


class FakeS3:
    def __init__(self, content: bytes) -> None:
        self.content, self.downloads = content, 0

    def download_fileobj(self, bucket: str, key: str, fileobj) -> None:
        self.downloads += 1
        fileobj.write(self.content)


def png(size: tuple[int, int] = (1000, 800)) -> bytes:
    out = io.BytesIO()
    Image.new("RGB", size, "white").save(out, format="PNG")
    return out.getvalue()


def answer(content, finish_reason="stop"):
    message = SimpleNamespace(content=content)
    return SimpleNamespace(choices=[SimpleNamespace(message=message, finish_reason=finish_reason)])


class FakeClient:
    """The part of the OpenAI client that is used: chat.completions.create. `reply` is a string, or
    a function of the call that gives one (or raises)."""

    def __init__(self, reply="ok") -> None:
        self.reply, self.calls, self._lock = reply, [], threading.Lock()
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))

    def _create(self, **kwargs):
        with self._lock:
            self.calls.append(kwargs)
        reply = self.reply(kwargs) if callable(self.reply) else self.reply
        return reply if not isinstance(reply, str) else answer(reply)


def sent_image(call: dict) -> Image.Image:
    url = call["messages"][0]["content"][1]["image_url"]["url"]
    assert url.startswith("data:image/png;base64,")
    return Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))


def regions() -> list[dict]:
    return [
        {"x": 0.1, "y": 0.0, "width": 0.5, "height": 0.1, "score": 0.9, "label": "doc_title"},
        {"x": 0.1, "y": 0.2, "width": 0.5, "height": 0.25, "score": 0.9, "label": "table"},
        {"x": 0.1, "y": 0.5, "width": 0.5, "height": 0.1, "score": 0.9, "label": "display_formula"},
        {"x": 0.1, "y": 0.6, "width": 0.8, "height": 0.3, "score": 0.9, "label": "table"},
    ]


def status_error(cls, code: int):
    request = httpx.Request("POST", "http://vlm/v1/chat/completions")
    return cls("nope", response=httpx.Response(code, request=request), body=None)


# --- cleaning the answers -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("answer_text", "latex"),
    [
        (r"\frac{a}{b}", r"\frac{a}{b}"),
        (r"$$\frac{a}{b}$$", r"\frac{a}{b}"),
        (r"\[ E = mc^2 \]", "E = mc^2"),
        (r"\( x \)", "x"),
        ("$x^2$", "x^2"),
        ("```latex\nx^2 + y^2\n```", "x^2 + y^2"),
        ("```\n$$\nx^2\n$$\n```", "x^2"),
        ("  x  ", "x"),
    ],
)
def test_the_latex_has_no_fence_and_no_delimiter(answer_text: str, latex: str) -> None:
    assert clean_latex(answer_text) == latex


@pytest.mark.parametrize("empty", ["", "  ", "```\n```", "$$$$"])
def test_an_empty_formula_is_a_bad_answer(empty: str) -> None:
    with pytest.raises(BadAnswer):
        clean_latex(empty)


def test_the_table_is_what_is_between_table_tags() -> None:
    markup = "<table><tr><td>a</td></tr></table>"

    assert clean_table(markup) == markup
    assert clean_table(f"```html\n{markup}\n```") == markup
    assert clean_table(f"Here it is:\n{markup}\nHope it helps") == markup
    assert clean_table("<TABLE>\n<tr><td>a</td></tr>\n</TABLE>").startswith("<TABLE>")
    with pytest.raises(BadAnswer):
        clean_table("I cannot read this table")


def test_a_description_is_kept_as_it_is() -> None:
    assert clean_text("  A bar chart. \n") == "A bar chart."
    assert clean_text("```\nA chart\n```") == "A chart"
    with pytest.raises(BadAnswer):
        clean_text("   ")


# --- choosing and cutting the regions -----------------------------------------------------------


def test_without_regions_the_whole_image_is_read() -> None:
    assert select_regions(None, ("table",)) == [
        (0, {"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0})
    ]
    assert select_regions([], ("table",)) == []


def test_only_the_regions_of_the_labels_and_those_without_a_label_are_read() -> None:
    chosen = select_regions([*regions(), {"x": 0, "y": 0, "width": 1, "height": 1}], ("table",))

    assert [index for index, _ in chosen] == [1, 3, 4]


def test_crop_box_adds_the_padding_and_stays_inside_the_image() -> None:
    area = {"x": 0.1, "y": 0.2, "width": 0.5, "height": 0.4}

    assert crop_box(area, (1000, 500), 10) == (90, 90, 610, 310)
    assert crop_box(area, (1000, 500), 0) == (100, 100, 600, 300)
    assert crop_box({"x": 0, "y": 0, "width": 1, "height": 1}, (1000, 500), 50) == (0, 0, 1000, 500)


def test_a_large_crop_is_reduced_to_the_largest_side_allowed() -> None:
    url = to_data_url(Image.new("RGB", (4000, 2000), "white"), 1000)
    image = Image.open(io.BytesIO(base64.b64decode(url.split(",", 1)[1])))

    assert image.size == (1000, 500)
    small = Image.open(
        io.BytesIO(base64.b64decode(to_data_url(Image.new("RGB", (30, 20)), 1000).split(",")[1]))
    )
    assert small.size == (30, 20)


# --- running a task -----------------------------------------------------------------------------


def test_a_formula_task_reads_the_formula_regions_and_keeps_their_position() -> None:
    client = FakeClient(r"$$\int_0^1 x\,dx$$")

    result = read_regions(
        "formula", FakeS3(png()), "b", "scans/a.png", regions(), {}, client=client, model="m"
    )

    jsonschema.validate(result, output_schema(TASKS["formula"]))
    assert result == {
        "s3_key": "scans/a.png",
        "model": "m",
        "results": [
            {
                "index": 2,
                "bbox": {"x": 0.1, "y": 0.5, "width": 0.5, "height": 0.1},
                "latex": r"\int_0^1 x\,dx",
            }
        ],
        "failed": [],
    }


def test_the_request_has_the_model_the_prompt_and_the_cropped_image() -> None:
    client = FakeClient("x")

    read_regions(
        "formula", FakeS3(png()), "b", "a.png", regions()[2:3], {}, client=client, model="m"
    )

    (call,) = client.calls
    assert call["model"] == "m" and call["temperature"] == 0 and call["max_tokens"] == 1024
    text, image = call["messages"][0]["content"]
    assert text["type"] == "text" and "LaTeX" in text["text"]
    assert image["image_url"]["detail"] == "high"
    # 500 x 80 px + 10 on each side.
    assert sent_image(call).size == (520, 100)


def test_a_table_task_gives_the_html() -> None:
    markup = '<table><tr><td colspan="2">Total</td></tr></table>'
    client = FakeClient(f"```html\n{markup}\n```")

    result = read_regions(
        "table", FakeS3(png()), "b", "a.png", regions(), {}, client=client, model="m"
    )

    jsonschema.validate(result, output_schema(TASKS["table"]))
    assert [(r["index"], r["html"]) for r in result["results"]] == [(1, markup), (3, markup)]


def test_the_results_are_in_the_order_of_the_regions_whatever_the_order_of_the_answers() -> None:
    def reply(call: dict) -> str:
        return f"<table>{sent_image(call).size}</table>"

    result = read_regions(
        "table", FakeS3(png()), "b", "a.png", regions(), {}, client=FakeClient(reply), model="m"
    )

    assert [r["index"] for r in result["results"]] == [1, 3]
    assert result["results"][0]["html"] == "<table>(520, 220)</table>"


@pytest.mark.parametrize("name", ["chart", "image"])
def test_a_description_is_asked_in_the_language_requested(name: str) -> None:
    client = FakeClient("A description.")
    area = [{"x": 0, "y": 0, "width": 0.5, "height": 0.5, "label": name}]

    result = read_regions(
        name, FakeS3(png()), "b", "a.png", area, {"language": "English"}, client=client, model="m"
    )

    assert "Answer in English" in client.calls[0]["messages"][0]["content"][0]["text"]
    assert result["results"][0]["description"] == "A description."
    jsonschema.validate(result, output_schema(TASKS[name]))


def test_the_description_is_in_french_by_default() -> None:
    client = FakeClient("Un graphique.")

    read_regions("chart", FakeS3(png()), "b", "a.png", None, {}, client=client, model="m")

    assert "Answer in French" in client.calls[0]["messages"][0]["content"][0]["text"]


def test_without_regions_the_whole_image_is_sent() -> None:
    client = FakeClient("A chart.")

    result = read_regions(
        "chart", FakeS3(png((640, 480))), "b", "a.png", None, {}, client=client, model="m"
    )

    assert sent_image(client.calls[0]).size == (640, 480)
    assert result["results"][0]["index"] == 0
    assert result["results"][0]["bbox"] == {"x": 0.0, "y": 0.0, "width": 1.0, "height": 1.0}


def test_the_parameters_change_the_labels_the_padding_and_the_length() -> None:
    client = FakeClient("<table></table>")

    result = read_regions(
        "table",
        FakeS3(png()),
        "b",
        "a.png",
        regions(),
        {"labels": ["display_formula"], "padding": 0, "max_tokens": 50},
        client=client,
        model="m",
    )

    assert [r["index"] for r in result["results"]] == [2]
    assert client.calls[0]["max_tokens"] == 50 and sent_image(client.calls[0]).size == (500, 80)


def test_without_a_region_to_read_the_image_is_not_downloaded() -> None:
    s3, client = FakeS3(b"not even an image"), FakeClient()

    result = read_regions("chart", s3, "b", "a.png", regions(), {}, client=client, model="m")

    assert result == {"s3_key": "a.png", "model": "m", "results": [], "failed": []}
    assert s3.downloads == 0 and client.calls == []


def test_a_region_that_fails_does_not_stop_the_others() -> None:
    def reply(call: dict):
        if sent_image(call).size[1] == 220:  # the first table
            raise openai.APIConnectionError(request=httpx.Request("POST", "http://vlm"))
        return "<table></table>"

    result = read_regions(
        "table", FakeS3(png()), "b", "a.png", regions(), {}, client=FakeClient(reply), model="m"
    )

    assert [r["index"] for r in result["results"]] == [3]
    assert [f["index"] for f in result["failed"]] == [1]
    assert "APIConnectionError" in result["failed"][0]["error"]
    jsonschema.validate(result, output_schema(TASKS["table"]))


@pytest.mark.parametrize(
    ("content", "finish", "message"),
    [
        ("I cannot read this", "stop", "no <table>"),
        (None, "stop", "no answer"),
        ("", "stop", "no answer"),
        ("<table><tr>", "length", "max_tokens"),
    ],
)
def test_an_answer_that_is_not_what_was_asked_is_a_failed_region(content, finish, message) -> None:
    client = FakeClient(answer(content, finish))

    result = read_regions(
        "table", FakeS3(png()), "b", "a.png", regions()[1:2], {}, client=client, model="m"
    )

    assert result["results"] == []
    assert message in result["failed"][0]["error"]


def test_a_region_without_pixels_is_failed_without_asking_the_model() -> None:
    client = FakeClient()
    empty = [{"x": 1.0, "y": 0.0, "width": 0.0, "height": 0.2, "label": "table"}]

    result = read_regions(
        "table", FakeS3(png()), "b", "a.png", empty, {"padding": 0}, client=client, model="m"
    )

    assert result["failed"] == [{"index": 0, "error": "The region has no pixels"}]
    assert client.calls == []


@pytest.mark.parametrize(
    "error", [openai.AuthenticationError, openai.PermissionDeniedError, openai.NotFoundError]
)
def test_a_bad_key_or_an_unknown_model_fails_the_task(error) -> None:
    code = {openai.AuthenticationError: 401, openai.PermissionDeniedError: 403}.get(error, 404)

    def reply(call: dict):
        raise status_error(error, code)

    with pytest.raises(VlmUnavailable):
        read_regions(
            "table", FakeS3(png()), "b", "a.png", regions(), {}, client=FakeClient(reply), model="m"
        )


def test_without_a_model_the_task_fails_with_what_to_set(monkeypatch) -> None:
    monkeypatch.delenv("VLM_MODEL", raising=False)

    with pytest.raises(VlmUnavailable, match="VLM_MODEL"):
        read_regions("chart", FakeS3(png()), "b", "a.png", None, {}, client=FakeClient())


def test_something_that_is_not_an_image_fails() -> None:
    with pytest.raises(UnreadableDocument, match="scans/notes.pdf"):
        read_regions(
            "chart",
            FakeS3(b"%PDF-1.7"),
            "b",
            "scans/notes.pdf",
            None,
            {},
            client=FakeClient(),
            model="m",
        )


def test_the_progress_is_reported_for_each_region() -> None:
    steps = []

    read_regions(
        "table",
        FakeS3(png()),
        "b",
        "a.png",
        regions(),
        {},
        client=FakeClient("<table></table>"),
        model="m",
        progress=lambda current, total=None, message="": steps.append((current, total)),
    )

    assert steps == [(1, 2), (2, 2)]


def test_the_environment_sets_the_largest_side_sent(monkeypatch) -> None:
    monkeypatch.setenv("VLM_MAX_IMAGE_SIDE", "100")
    client = FakeClient("A chart.")

    read_regions(
        "chart", FakeS3(png((1000, 500))), "b", "a.png", None, {}, client=client, model="m"
    )

    assert sent_image(client.calls[0]).size == (100, 50)


# --- the contracts ------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "valid"),
    [
        ({"s3_key": "a.png"}, True),
        ({"s3_key": "a.png", "bboxes": []}, True),
        ({"s3_key": "a.png", "bboxes": regions()}, True),  # the output of the layout worker
        ({"s3_key": "a.png", "bboxes": [{"x": 0, "y": 0, "width": 1, "height": 1}]}, True),
        ({"bboxes": []}, False),
        ({"s3_key": ""}, False),
        ({"s3_key": "a", "bboxes": [{"x": 2, "y": 0, "width": 0, "height": 0}]}, False),
    ],
)
def test_the_declared_input_schema(value: dict, valid: bool) -> None:
    assert jsonschema.Draft202012Validator(INPUT_SCHEMA).is_valid(value) is valid


@pytest.mark.parametrize("name", list(TASKS))
def test_the_declared_params_schemas(name: str) -> None:
    validator = jsonschema.Draft202012Validator(params_schema(TASKS[name]))

    assert validator.is_valid({}) and validator.is_valid({"padding": 0, "max_tokens": 16})
    assert not validator.is_valid({"padding": 201})
    assert not validator.is_valid({"max_tokens": 0})
    assert not validator.is_valid({"nope": 1})
    # Only the descriptions have a language.
    assert validator.is_valid({"language": "English"}) is TASKS[name].language


# --- with the real client, against a server of the same API --------------------------------------


def test_the_real_client_talks_to_the_server_of_openai_base_url(monkeypatch) -> None:
    import json
    from http.server import BaseHTTPRequestHandler, HTTPServer

    from app.vlm import get_client

    seen: list[dict] = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self) -> None:
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            seen.append({"path": self.path, "auth": self.headers["Authorization"], "body": body})
            reply = {
                "id": "x",
                "object": "chat.completion",
                "created": 0,
                "model": body["model"],
                "choices": [
                    {
                        "index": 0,
                        "finish_reason": "stop",
                        "message": {"role": "assistant", "content": "$$a^2 + b^2 = c^2$$"},
                    }
                ],
            }
            payload = json.dumps(reply).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args) -> None:
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    monkeypatch.setenv("OPENAI_BASE_URL", f"http://127.0.0.1:{server.server_port}/v1")
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setenv("VLM_MODEL", "qwen-vl")
    get_client.cache_clear()
    try:
        result = read_regions("formula", FakeS3(png()), "b", "a.png", regions()[2:3], {})
    finally:
        server.shutdown()
        get_client.cache_clear()

    assert result["model"] == "qwen-vl"
    assert result["results"][0]["latex"] == "a^2 + b^2 = c^2"
    (request,) = seen
    assert request["path"] == "/v1/chat/completions" and request["auth"] == "Bearer sk-test"
    content = request["body"]["messages"][0]["content"]
    assert content[1]["image_url"]["url"].startswith("data:image/png;base64,")
    assert request["body"]["temperature"] == 0
