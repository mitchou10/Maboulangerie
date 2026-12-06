"""The agent a worker runs: registers its instance, then heartbeats until it stops.

It never raises into the worker: an unreachable backend, a refused key or a 5xx is logged and
retried at the next beat. A worker keeps doing its job whether or not the registry is reachable.
"""

import logging
import os
import threading
import uuid
from collections.abc import Callable

import httpx

from maboulangerie_sdk import hardware

logger = logging.getLogger("maboulangerie_sdk")

URL_ENV = "MABOULANGERIE_URL"
API_KEY_ENV = "MABOULANGERIE_API_KEY"
SERVICE_ENV = "MABOULANGERIE_SERVICE"
QUEUE_ENV = "MABOULANGERIE_QUEUE"
DEFAULT_INTERVAL_SECONDS = 30.0
REQUEST_TIMEOUT_SECONDS = 10.0


class ServiceAgent:
    """One per worker process.

    ``service`` is the name of the service this worker is an instance of: the backend creates the
    service the first time one registers, and gives each instance its id. ``queue`` is the queue the
    worker consumes: it belongs to that service alone, and the backend refuses (409) another service
    on the same queue, or this service on another one. ``url``, ``api_key``,
    ``service`` and ``queue`` default to ``MABOULANGERIE_URL``, ``MABOULANGERIE_API_KEY``,
    ``MABOULANGERIE_SERVICE`` and ``MABOULANGERIE_QUEUE``. The key is a worker key made in the
    administration (it may be limited to one service name).
    """

    def __init__(
        self,
        *,
        service: str | None = None,
        queue: str | None = None,
        description: str = "",
        type: str = "celery",
        tasks: list[dict] | Callable[[], list[dict]] | None = None,
        url: str | None = None,
        api_key: str | None = None,
        version: str = "",
        info: dict | None = None,
        instance_id: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        service = service or os.environ.get(SERVICE_ENV)
        url = url or os.environ.get(URL_ENV)
        api_key = api_key or os.environ.get(API_KEY_ENV)
        queue = queue or os.environ.get(QUEUE_ENV)
        if not url or not api_key or not service or not queue:
            raise ValueError(
                f"{URL_ENV}, {API_KEY_ENV}, a service name ({SERVICE_ENV}) and a queue "
                f"({QUEUE_ENV}) are required"
            )
        self.service = service
        self.queue = queue
        self.description = description
        # How the backend hands tasks to this service: "celery" or "simple" (a broker queue).
        self.type = type
        # The tasks this worker runs: [{"name", "description", "input_schema", "params_schema",
        # "output_schema"}]. A function is called at each registration, so tasks declared after
        # the agent was made (decorators) are included.
        self.tasks = tasks
        self.version = version
        # Free-form facts about this worker (concurrency...), sent when it registers with its
        # `hardware` (see `maboulangerie_sdk.hardware`), which an entry of the same name replaces.
        self.info = info or {}
        # Made here, not by the backend, which accepts the one it is given: Celery's processes
        # run the tasks and are forked before the worker registers, so they could never learn an
        # id the backend gave later, and a task could not say which worker ran it.
        self.instance_id: str = instance_id or str(uuid.uuid4())
        self.interval = DEFAULT_INTERVAL_SECONDS
        self._registered = False
        self._hardware: dict | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._http = httpx.Client(
            base_url=url.rstrip("/") + "/api/registry",
            headers={"X-API-Key": api_key},
            timeout=REQUEST_TIMEOUT_SECONDS,
            transport=transport,
        )

    @property
    def registered(self) -> bool:
        return self._registered

    def start(self) -> None:
        """Registers (best effort) and starts the heartbeat thread. Safe to call twice."""
        if self._thread is not None and self._thread.is_alive():
            return
        self._stop.clear()
        self.tick()
        self._thread = threading.Thread(
            target=self._run, name="maboulangerie-heartbeat", daemon=True
        )
        self._thread.start()

    def stop(self) -> None:
        """Stops the heartbeat and tells the backend this instance is gone."""
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=REQUEST_TIMEOUT_SECONDS)
            self._thread = None
        if self._registered and self.instance_id:
            self._call("DELETE", f"/instances/{self.instance_id}")
            self._registered = False
        self._http.close()

    def tick(self) -> None:
        """One step: register if we are not, otherwise heartbeat (and register again if the
        backend forgot us)."""
        if not self._registered:
            self._register()
            return
        response = self._call("POST", "/heartbeat", json={"instance_id": self.instance_id})
        if response is None:
            return
        if response.status_code == 404:
            logger.info("Instance %s unknown to the backend: registering again", self.instance_id)
            self._registered = False
            self._register()
        elif not response.is_success:
            self._log_failure("heartbeat", response)

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            self.tick()

    def _info(self) -> dict:
        """What the instance tells about itself: its hardware (read once, never raising), then its
        own `info`."""
        if self._hardware is None:
            self._hardware = hardware.safe_detect()
        return {"hardware": self._hardware, **self.info} if self._hardware else dict(self.info)

    def _declared_tasks(self) -> list[dict]:
        tasks = self.tasks() if callable(self.tasks) else self.tasks
        return list(tasks or [])

    def _register(self) -> None:
        response = self._call(
            "POST",
            "/register",
            json={
                "service": self.service,
                "queue": self.queue,
                "type": self.type,
                "description": self.description,
                # The tasks of the service, each with its JSON Schema contract; the backend
                # validates them and refuses a worker whose contract differs from the declared one.
                "tasks": self._declared_tasks(),
                # The same one at every registration: lets the backend take the instance back.
                "instance_id": self.instance_id,
                "version": self.version,
                "info": self._info(),
            },
        )
        if response is None:
            return
        if not response.is_success:
            self._log_failure("registration", response)
            return
        body = response.json()
        self._registered = True
        self.instance_id = body["instance_id"]
        self.interval = float(body.get("heartbeat_interval_seconds", DEFAULT_INTERVAL_SECONDS))
        logger.info(
            "Registered as instance %s of service %s", self.instance_id, body.get("service")
        )

    def _call(self, method: str, path: str, **kwargs) -> httpx.Response | None:
        try:
            return self._http.request(method, path, **kwargs)
        except httpx.HTTPError as error:
            logger.warning("Maboulangerie backend unreachable (%s %s): %s", method, path, error)
            return None

    @staticmethod
    def _log_failure(what: str, response: httpx.Response) -> None:
        hint = " - check MABOULANGERIE_API_KEY" if response.status_code == 401 else ""
        try:
            detail = f": {response.json()['detail']}"
        except (ValueError, KeyError, TypeError):
            detail = ""
        logger.warning(
            "Backend refused the %s (HTTP %s)%s%s", what, response.status_code, hint, detail
        )
