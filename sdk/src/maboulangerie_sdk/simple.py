"""A "simple" service: no Celery, a plain consumer of a broker queue (RabbitMQ).

Same principle as a Celery service, same SDK: the backend puts the id of the task on the service's
queue (``{"task_id": "..."}``), the worker asks the backend for the data, runs the handler of the
task's name and reports back. The worker registers itself and keeps its heartbeat like any other.

    from maboulangerie_sdk.simple import SimpleWorker

    # The rest comes from MABOULANGERIE_URL, MABOULANGERIE_API_KEY and MABOULANGERIE_BROKER_URL.
    worker = SimpleWorker(service="Mail", queue="mail")

    @worker.task("send", input_schema={...}, output_schema={...})
    def send(task):
        task.progress(1, 2)
        return {"sent": True}

    worker.run()   # blocks until `worker.stop()` or a signal

Needs the ``simple`` extra (``pip install maboulangerie-sdk[simple]``). The broker is picked by
the scheme of its URL (``amqp://`` is RabbitMQ); another broker can be added here later without
changing how a worker is written.
"""

import logging
import os
import signal
import threading

import httpx
from kombu import Connection, Queue
from kombu.mixins import ConsumerMixin

from maboulangerie_sdk import carbon
from maboulangerie_sdk.agent import ServiceAgent
from maboulangerie_sdk.handlers import Handler, definition, run_task
from maboulangerie_sdk.tasks import TaskClient, TaskError

logger = logging.getLogger("maboulangerie_sdk")

BROKER_URL_ENV = "MABOULANGERIE_BROKER_URL"


class SimpleWorker(ConsumerMixin):
    """One per worker process. ``broker_url`` defaults to ``MABOULANGERIE_BROKER_URL``; the other
    options are those of `ServiceAgent` (``service``, ``queue``, ``url``, ``api_key``... and their
    environment variables)."""

    def __init__(
        self,
        *,
        broker_url: str | None = None,
        client: TaskClient | None = None,
        retry_delay: float = 5.0,
        **agent_options,
    ) -> None:
        broker_url = broker_url or os.environ.get(BROKER_URL_ENV)
        if not broker_url:
            raise ValueError(f"{BROKER_URL_ENV} is required")
        self._handlers: dict[str, Handler] = {}
        self._definitions: list[dict] = []
        # One task at a time per consumer (see `get_consumers`).
        agent_options["info"] = {"concurrency": 1, **(agent_options.get("info") or {})}
        self.agent = ServiceAgent(
            type="simple", tasks=lambda: list(self._definitions), **agent_options
        )
        self.tasks = client or TaskClient(
            url=agent_options.get("url"),
            api_key=agent_options.get("api_key"),
            transport=agent_options.get("transport"),
        )
        self.connection = Connection(broker_url)
        self.retry_delay = retry_delay
        self._stopping = threading.Event()

    @property
    def queue(self) -> str:
        return self.agent.queue

    def task(
        self,
        name: str | None = None,
        *,
        description: str = "",
        input_schema: dict | None = None,
        params_schema: dict | None = None,
        output_schema: dict | None = None,
    ):
        """Decorator: the function does one task of this service and declares it (name,
        description, JSON Schema contract) when the worker registers. It receives a
        `TaskContext` and returns the output."""

        def decorator(handler: Handler) -> Handler:
            task_name = name or handler.__name__
            if task_name.lower() in self._handlers:
                raise ValueError(f"A handler for the task '{task_name}' is already registered")
            self._handlers[task_name.lower()] = handler
            self._definitions.append(
                definition(
                    task_name,
                    handler,
                    description=description,
                    input_schema=input_schema,
                    params_schema=params_schema,
                    output_schema=output_schema,
                )
            )
            return handler

        return decorator

    # -- running ----------------------------------------------------------------------------

    def run(self, *args, **kwargs) -> None:
        """Registers, consumes the queue until `stop()` (or SIGINT/SIGTERM), then deregisters."""
        self.should_stop = False
        self._stopping.clear()
        if threading.current_thread() is threading.main_thread():
            for sig in (signal.SIGINT, signal.SIGTERM):
                signal.signal(sig, lambda *_: self.stop())
        self.agent.start()
        # Finds the hardware now, so that the first task does not wait for it (a few seconds).
        carbon.warm_up()
        try:
            super().run(*args, **kwargs)
        finally:
            self.agent.stop()
            self.connection.release()

    def stop(self) -> None:
        self._stopping.set()
        self.should_stop = True

    def get_consumers(self, Consumer, channel):
        # Durable, like the backend declares it: a task sent before any worker listens waits.
        return [
            Consumer(
                queues=[Queue(self.queue, durable=True)],
                callbacks=[self.on_message],
                accept=["json"],
                # One task at a time per consumer: the next one waits in the broker, so another
                # instance of the service can take it.
                prefetch_count=1,
            )
        ]

    def on_message(self, body, message) -> None:
        """Handles one message; it is acknowledged once the task is done (or can never be)."""
        task_id = body.get("task_id") if isinstance(body, dict) else None
        if not isinstance(task_id, str) or not task_id:
            logger.error("Ignoring a message that holds no task id: %r", body)
            message.reject()
            return
        try:
            run_task(task_id, self.tasks, self._handlers, instance_id=self.agent.instance_id)
        except TaskError as error:
            if error.status_code is not None and error.status_code < 500:
                # Unknown, already taken, already finished...: trying again will not change that.
                logger.error("Task %s dropped: %s", task_id, error)
                message.reject()
                return
            self._retry_later(task_id, error, message)
            return
        except httpx.HTTPError as error:
            self._retry_later(task_id, error, message)
            return
        message.ack()

    def _retry_later(self, task_id: str, error: Exception, message) -> None:
        logger.warning("Task %s: backend unavailable (%s), will try again", task_id, error)
        message.requeue()
        # Not a busy loop while the backend is down.
        self._stopping.wait(self.retry_delay)
