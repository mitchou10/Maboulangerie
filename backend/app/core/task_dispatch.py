"""Handing a task to the workers of its service.

The backend puts a message on the service's queue (the one its workers declared when they
registered) and nothing else: the message holds the task's id only. The worker asks the backend for
the data with its key (see app.routers.registry_tasks), so what a task carries never goes through
the broker, and stays encrypted in the database.
"""

from typing import Annotated

from celery import Celery
from fastapi import Depends
from fastapi.concurrency import run_in_threadpool

from app.config import RedisSettings

# The one task name every worker answers to; the SDK registers it (maboulangerie_sdk.celery).
TASK_NAME = "maboulangerie.run"


class TaskDispatcher:
    def __init__(self) -> None:
        self._app: Celery | None = None

    def _celery(self) -> Celery:
        if self._app is None:
            self._app = Celery("maboulangerie-backend", broker=RedisSettings().CELERY_BROKER_URL)
        return self._app

    async def send(self, task_id: str, queue: str) -> None:
        """Raises if the broker can't be reached."""
        await run_in_threadpool(
            self._celery().send_task, TASK_NAME, args=[task_id], queue=queue, retry=False
        )


_dispatcher = TaskDispatcher()


def get_task_dispatcher() -> TaskDispatcher:
    return _dispatcher


Dispatcher = Annotated[TaskDispatcher, Depends(get_task_dispatcher)]
