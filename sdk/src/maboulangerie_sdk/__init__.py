"""Maboulangerie SDK: lets a worker tell the backend it exists, that it is still alive, and report
on the tasks it runs (with Celery: `maboulangerie_sdk.celery`; otherwise: `.simple`)."""

from maboulangerie_sdk.agent import ServiceAgent
from maboulangerie_sdk.tasks import TaskClient, TaskContext, TaskError

__all__ = ["ServiceAgent", "TaskClient", "TaskContext", "TaskError"]
