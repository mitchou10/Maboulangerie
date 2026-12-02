"""What runs a task, whatever carried its id to the worker (Celery, a broker queue...)."""

import logging
import traceback
from collections.abc import Callable, Mapping

from maboulangerie_sdk.tasks import TaskClient, TaskContext, TaskError

logger = logging.getLogger("maboulangerie_sdk")

Handler = Callable[[TaskContext], object]


def definition(
    name: str,
    handler: Handler,
    *,
    description: str = "",
    input_schema: dict | None = None,
    params_schema: dict | None = None,
    output_schema: dict | None = None,
) -> dict:
    """A task as declared to the backend when the worker registers."""
    return {
        "name": name,
        "description": description or (handler.__doc__ or "").strip().split("\n")[0],
        "input_schema": input_schema,
        "params_schema": params_schema,
        "output_schema": output_schema,
    }


def run_task(task_id: str, tasks: TaskClient, handlers: Mapping[str, Handler]) -> None:
    """Takes the task, runs the handler of its name and reports how it went.

    `handlers` is keyed by lowercase task name. It raises only when the backend can't be asked
    for the task (`TaskError`, network): the task was not taken, so the caller may try again.
    Anything the handler does wrong fails the task instead.
    """
    context = tasks.start(task_id)
    handler = handlers.get(context.name.lower())
    if handler is None:
        message = f"This worker has no handler for the task '{context.name}'"
        logger.error("Task %s: %s", task_id, message)
        context.error(message)
        tasks.fail(task_id, message)
        return
    try:
        output = handler(context)
    except Exception as error:
        logger.exception("Task %s failed", task_id)
        context.error(traceback.format_exc())
        tasks.fail(task_id, f"{type(error).__name__}: {error}")
        return
    try:
        tasks.complete(task_id, output)
    except TaskError as error:
        # The backend refused the output (off contract): it already marked the task failed.
        logger.error("Task %s: %s", task_id, error)
        context.error(str(error))
