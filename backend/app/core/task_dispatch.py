"""Handing a task to the workers of its service.

The backend puts a message on the service's queue (the one its workers declared when they
registered) and nothing else: the message holds the task's id only. The worker asks the backend for
the data with its key (see app.routers.registry_tasks), so what a task carries never goes through
the broker, and stays encrypted in the database.

Two kinds of service, the same principle:
- ``celery``: a Celery message (`maboulangerie.run`) on the Celery broker;
- ``simple``: a JSON message ``{"task_id": ...}`` on a queue of the simple broker (RabbitMQ for
  now, picked by the scheme of ``SIMPLE_BROKER_URL``; add a branch in `_publish_simple` for
  another one). The worker consumes it with the same SDK.
"""

from typing import Annotated

from celery import Celery
from fastapi import Depends
from fastapi.concurrency import run_in_threadpool
from kombu import Connection, Queue

from app.config import RedisSettings, SimpleBrokerSettings

# The one task name every Celery worker answers to; the SDK registers it (maboulangerie_sdk.celery).
TASK_NAME = "maboulangerie.run"


class TaskDispatcher:
    def __init__(self) -> None:
        self._app: Celery | None = None

    def _celery(self) -> Celery:
        if self._app is None:
            self._app = Celery("maboulangerie-backend", broker=RedisSettings().CELERY_BROKER_URL)
        return self._app

    async def send(self, task_id: str, queue: str, service_type: str = "celery") -> None:
        """Raises if the broker can't be reached (or none is configured for this kind)."""
        if service_type == "simple":
            await run_in_threadpool(self._publish_simple, task_id, queue)
            return
        await run_in_threadpool(
            self._celery().send_task, TASK_NAME, args=[task_id], queue=queue, retry=False
        )

    @staticmethod
    def _publish_simple(task_id: str, queue: str) -> None:
        url = SimpleBrokerSettings().SIMPLE_BROKER_URL
        if not url:
            raise RuntimeError("SIMPLE_BROKER_URL is not set")
        scheme = url.split(":", 1)[0]
        if scheme not in ("amqp", "amqps"):
            raise RuntimeError(f"No simple broker for '{scheme}://' (only RabbitMQ: amqp://)")
        with Connection(url, connect_timeout=5) as connection:
            # Declared durable, so a task sent before any worker listens waits for it.
            connection.Producer().publish(
                {"task_id": task_id},
                routing_key=queue,
                declare=[Queue(queue, durable=True)],
                delivery_mode=2,
                retry=False,
            )


_dispatcher = TaskDispatcher()


def get_task_dispatcher() -> TaskDispatcher:
    return _dispatcher


Dispatcher = Annotated[TaskDispatcher, Depends(get_task_dispatcher)]
