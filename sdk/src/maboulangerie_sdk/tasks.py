"""What a worker does with a task it was handed: take it, report on it, finish it.

The queue only carries the task's id. The worker asks the backend for the data (`TaskClient.start`)
and reports back through a `TaskContext`: logs and progress are best effort (a hiccup in the
reporting never fails the job), while taking and finishing the task raise when the backend refuses.
"""

import logging
import os

import httpx

from maboulangerie_sdk.agent import API_KEY_ENV, REQUEST_TIMEOUT_SECONDS, URL_ENV

logger = logging.getLogger("maboulangerie_sdk")

# The one task name the backend sends to a service's queue (see backend app.core.task_dispatch).
TASK_NAME = "maboulangerie.run"


class TaskError(Exception):
    """The backend refused something about a task (unknown, already finished, off contract...)."""

    def __init__(self, message: str, status_code: int | None = None) -> None:
        super().__init__(message)
        # The HTTP status of the refusal: 4xx will not change by trying again, 5xx might.
        self.status_code = status_code


class TaskContext:
    """What a handler receives: the data of the task, and how to report on it."""

    def __init__(
        self, client: "TaskClient", task_id: str, name: str, input: dict, params: dict
    ) -> None:
        self._client = client
        self.id = task_id
        self.name = name
        self.input = input
        self.params = params

    def log(self, message: str, level: str = "info") -> None:
        """Adds a line to the task's log, seen by whoever follows the task."""
        self._client.send_log(self.id, level, message)

    def debug(self, message: str) -> None:
        self.log(message, "debug")

    def info(self, message: str) -> None:
        self.log(message, "info")

    def warning(self, message: str) -> None:
        self.log(message, "warning")

    def error(self, message: str) -> None:
        self.log(message, "error")

    def progress(self, current: float, total: float | None = None, message: str = "") -> None:
        """`progress(2, 5)` is 40 %; without `total`, `current` is already a percentage."""
        percent = current if total is None else (current / total * 100 if total else 0)
        self._client.send_progress(self.id, max(0, min(100, int(percent))), message)


class TaskClient:
    def __init__(
        self,
        *,
        url: str | None = None,
        api_key: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        url = url or os.environ.get(URL_ENV)
        api_key = api_key or os.environ.get(API_KEY_ENV)
        if not url or not api_key:
            raise ValueError(f"{URL_ENV} and {API_KEY_ENV} are required to run a task")
        self._http = httpx.Client(
            base_url=url.rstrip("/") + "/api/registry/tasks/",
            headers={"X-API-Key": api_key},
            timeout=REQUEST_TIMEOUT_SECONDS,
            transport=transport,
        )

    def start(self, task_id: str, instance_id: str | None = None) -> TaskContext:
        """Takes the task (it becomes `running`) and gets its data. `instance_id` is the id of this
        worker's instance, which the backend keeps on the task to know where it ran."""
        response = self._http.post(
            f"{task_id}/start", json={"instance_id": instance_id} if instance_id else None
        )
        self._raise_for(response, "take the task")
        body = response.json()
        return TaskContext(self, task_id, body["name"], body["input"], body["params"])

    def complete(self, task_id: str, output: object, emissions: dict | None = None) -> None:
        """Finishes the task with its output, and what it consumed if it was measured."""
        body: dict = {"output": output}
        if emissions:
            body["emissions"] = emissions
        response = self._http.post(f"{task_id}/complete", json=body)
        self._raise_for(response, "complete the task")

    def fail(self, task_id: str, error: str, emissions: dict | None = None) -> None:
        """Fails the task: it consumed energy too, so what it consumed goes with it."""
        body: dict = {"error": error[:10_000] or "failed"}
        if emissions:
            body["emissions"] = emissions
        response = self._http.post(f"{task_id}/fail", json=body)
        self._raise_for(response, "fail the task")

    def send_log(self, task_id: str, level: str, message: str) -> None:
        self._best_effort(
            f"{task_id}/logs", {"entries": [{"level": level, "message": message[:10_000] or " "}]}
        )

    def send_progress(self, task_id: str, progress: int, message: str) -> None:
        self._best_effort(f"{task_id}/progress", {"progress": progress, "message": message[:1000]})

    def _best_effort(self, path: str, body: dict) -> None:
        try:
            response = self._http.post(path, json=body)
        except httpx.HTTPError as error:
            logger.warning("Could not report to the backend (%s): %s", path, error)
            return
        if not response.is_success:
            logger.warning("Backend refused a report (%s): HTTP %s", path, response.status_code)

    @staticmethod
    def _raise_for(response: httpx.Response, what: str) -> None:
        if response.is_success:
            return
        try:
            detail = response.json().get("detail", "")
        except ValueError:
            detail = ""
        raise TaskError(
            f"Could not {what}: HTTP {response.status_code} {detail}".strip(), response.status_code
        )
